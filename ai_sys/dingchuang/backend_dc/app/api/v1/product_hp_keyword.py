"""货盘关键词 API：按货盘供应商归属的关键词列表、Excel 导入与批次回溯。

- 幂等键 (supplier_id, keyword, market)：重复导入覆盖更新，不产生重复行；
- 导入分两步：/import/preview 只解析预览（展示新增/更新/异常），/import 按勾选写库；
- 归属供应商必须是 types 含 hp 的供应商；分类未指定时取该供应商第一个关联货盘分类。
"""

import csv
import io
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models import (
    ProductHPCategory,
    ProductHPCategorySupplier,
    ProductHpKeyword,
    ProductHpKeywordBatch,
    Supplier,
)
from app.models.product_hp_keyword import KEYWORD_SOURCE_IMPORT, KEYWORD_SOURCE_MANUAL
from app.schemas.product_hp_keyword import (
    HpKeywordBatchOut,
    HpKeywordCreate,
    HpKeywordImportResult,
    HpKeywordOut,
    HpKeywordPage,
    HpKeywordPreviewOut,
    HpKeywordPreviewRow,
    HpKeywordUpdate,
)

router = APIRouter(prefix="/product-hp-keywords", tags=["货盘关键词"])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_FILE_BYTES = 10 * 1024 * 1024

HEADER_ALIASES = {
    "keyword": {"关键词", "keyword", "搜索词", "词"},
    "market": {"站点", "市场", "market", "站点代码"},
    "search_volume": {"月搜索量", "搜索量", "searchvolume", "search_volume"},
    "competition": {"竞品数", "竞品", "competition", "竞品数量"},
    "cpc": {"cpc", "点击成本", "单次点击成本"},
    "relevance": {"相关性", "relevance"},
    "remark": {"备注", "remark", "note"},
}
HEADERS = ["关键词", "站点", "月搜索量", "竞品数", "CPC", "相关性", "备注"]


# ---------- 工具 ----------
def _norm(value: object) -> str:
    return re.sub(r"\s+", "", str(value or "")).strip().lower()


def _to_int(value: object) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(Decimal(str(value).replace(",", "").strip()))
    except (InvalidOperation, ValueError):
        return None


def _to_dec(value: object) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value).replace(",", "").strip())
    except InvalidOperation:
        return None


def _parse_file(filename: str, content: bytes) -> list[dict]:
    """解析 Excel/CSV，返回原始行字典；表头找不到「关键词」直接报错。"""
    ext = (filename or "").lower().rsplit(".", 1)[-1]
    if ext in {"xlsx", "xlsm"}:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        grid = [list(row) for row in workbook.active.iter_rows(values_only=True)]
    elif ext == "csv":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("gbk", errors="replace")
        grid = list(csv.reader(io.StringIO(text)))
    else:
        raise ValueError("仅支持 .xlsx / .xlsm / .csv 文件，旧版 .xls 请另存为 .xlsx")

    if not grid:
        return []
    header = [_norm(v) for v in grid[0]]
    mapping: dict[str, int] = {}
    for idx, name in enumerate(header):
        for field, aliases in HEADER_ALIASES.items():
            if name in aliases and field not in mapping:
                mapping[field] = idx
                break
    if "keyword" not in mapping:
        raise ValueError("未找到「关键词」列，请使用下载模板或检查表头")

    rows: list[dict] = []
    for line, raw in enumerate(grid[1:], start=2):
        def cell(field: str) -> object:
            idx = mapping.get(field)
            return raw[idx] if idx is not None and idx < len(raw) else None

        keyword = str(cell("keyword") or "").strip()
        market = str(cell("market") or "").strip().upper()[:16] or "US"
        if not keyword and not any(v not in (None, "") for v in raw):
            continue
        rows.append(
            {
                "idx": line,
                "keyword": keyword,
                "market": market,
                "search_volume": _to_int(cell("search_volume")),
                "competition": _to_int(cell("competition")),
                "cpc": _to_dec(cell("cpc")),
                "relevance": _to_int(cell("relevance")),
                "remark": str(cell("remark") or "").strip()[:255] or None,
            }
        )
    return rows


def _ensure_hp_supplier(db: DbSession, supplier_id: int) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=400, detail="供应商不存在")
    if "hp" not in (supplier.types or "").split(","):
        raise HTTPException(status_code=400, detail="该供应商未标记为货盘供应商，请在供应商档案勾选「货盘」")
    return supplier


def _resolve_category(db: DbSession, supplier_id: int, category_id: int | None) -> int | None:
    if category_id is not None:
        if db.get(ProductHPCategory, category_id) is None:
            raise HTTPException(status_code=400, detail="货盘分类不存在")
        return category_id
    row = (
        db.query(ProductHPCategorySupplier.category_id)
        .filter(ProductHPCategorySupplier.supplier_id == supplier_id)
        .order_by(ProductHPCategorySupplier.id)
        .first()
    )
    return row[0] if row else None


def _existing_keys(db: DbSession, supplier_id: int) -> set[str]:
    rows = (
        db.query(ProductHpKeyword.keyword, ProductHpKeyword.market)
        .filter(ProductHpKeyword.supplier_id == supplier_id)
        .all()
    )
    return {f"{kw}|{market}" for kw, market in rows}


def _build_preview(db: DbSession, supplier_id: int, rows: list[dict]) -> list[dict]:
    existing = _existing_keys(db, supplier_id)
    by_key: dict[str, dict] = {}
    for row in rows:
        row["status"] = "ok"
        key = f"{row['keyword']}|{row['market']}"
        row["key"] = key
        if not row["keyword"]:
            row["status"], row["note"] = "bad", "关键词为空"
        elif key in by_key:
            by_key[key]["status"] = "bad"
            by_key[key]["note"] = "文件内重复，保留最后一条"
            row["note"] = "文件内重复，本行入库"
        elif key in existing:
            row["action"], row["note"] = "update", "库中已有：覆盖更新"
        else:
            row["action"], row["note"] = "add", "库中无：新增"
        by_key[key] = row
    for row in rows:
        row.setdefault("action", "add")
        if row["status"] == "ok" and "note" not in row:
            row["action"], row["note"] = "add", "库中无：新增"
    return rows


def _next_batch_no(db: DbSession, today: date) -> str:
    prefix = f"KW-{today.strftime('%Y%m%d')}-"
    count = (
        db.query(ProductHpKeywordBatch)
        .filter(ProductHpKeywordBatch.batch_no.startswith(prefix))
        .count()
    )
    return f"{prefix}{count + 1:03d}"


def _out(db: DbSession, row: ProductHpKeyword) -> HpKeywordOut:
    out = HpKeywordOut.model_validate(row)
    out.supplier_name = db.get(Supplier, row.supplier_id).name if db.get(Supplier, row.supplier_id) else None
    out.category_name = (
        db.get(ProductHPCategory, row.category_id).name
        if row.category_id and db.get(ProductHPCategory, row.category_id)
        else None
    )
    return out


# ---------- 列表 / 批次 / 模板 ----------
@router.get("", response_model=HpKeywordPage, summary="货盘关键词列表")
def list_keywords(
    db: DbSession,
    _: CurrentUser,
    supplier_id: int | None = None,
    category_id: int | None = None,
    market: str | None = None,
    keyword: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
) -> HpKeywordPage:
    query = (
        db.query(
            ProductHpKeyword,
            Supplier.name.label("supplier_name"),
            ProductHPCategory.name.label("category_name"),
        )
        .outerjoin(Supplier, Supplier.id == ProductHpKeyword.supplier_id)
        .outerjoin(ProductHPCategory, ProductHPCategory.id == ProductHpKeyword.category_id)
    )
    if supplier_id is not None:
        query = query.filter(ProductHpKeyword.supplier_id == supplier_id)
    if category_id is not None:
        query = query.filter(ProductHpKeyword.category_id == category_id)
    if market:
        query = query.filter(ProductHpKeyword.market == market)
    if keyword:
        query = query.filter(ProductHpKeyword.keyword.like(f"%{keyword.strip()}%"))
    total = query.count()
    rows = (
        query.order_by(ProductHpKeyword.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = []
    for row, supplier_name, category_name in rows:
        item = HpKeywordOut.model_validate(row)
        item.supplier_name = supplier_name
        item.category_name = category_name
        items.append(item)
    return HpKeywordPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/batches", response_model=list[HpKeywordBatchOut], summary="导入批次列表")
def list_batches(db: DbSession, _: CurrentUser) -> list[HpKeywordBatchOut]:
    rows = (
        db.query(ProductHpKeywordBatch, Supplier.name)
        .outerjoin(Supplier, Supplier.id == ProductHpKeywordBatch.supplier_id)
        .order_by(ProductHpKeywordBatch.id.desc())
        .limit(100)
        .all()
    )
    result = []
    for row, supplier_name in rows:
        item = HpKeywordBatchOut.model_validate(row)
        item.supplier_name = supplier_name
        result.append(item)
    return result


@router.get("/template", summary="下载货盘关键词导入模板")
def download_template(_: CurrentUser) -> Response:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "关键词"
    sheet.append(HEADERS)
    fill = PatternFill("solid", fgColor="EEF2F7")
    for idx in range(1, len(HEADERS) + 1):
        cell = sheet.cell(row=1, column=idx)
        cell.font = Font(bold=True)
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")
        sheet.column_dimensions[sheet.cell(row=1, column=idx).column_letter].width = 16
    guide = workbook.create_sheet("填写说明")
    guide.append(["列", "说明"])
    for idx, name in enumerate(HEADERS, start=1):
        note = {
            "关键词": "必填；同一供应商+关键词+站点唯一，重复导入覆盖更新",
            "站点": "如 US / UK / DE，留空默认 US",
            "月搜索量": "整数，可留空",
            "竞品数": "整数，可留空",
            "CPC": "小数，可留空",
            "相关性": "1-5 的整数，可留空",
            "备注": "可留空",
        }[name]
        guide.append([name, note])
    buffer = io.BytesIO()
    workbook.save(buffer)
    filename = "货盘关键词导入模板.xlsx"
    return Response(
        content=buffer.getvalue(),
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f"attachment; filename=template.xlsx; filename*=UTF-8''{quote(filename)}"
        },
    )


# ---------- 导入：预览 + 写库 ----------
@router.post("/import/preview", response_model=HpKeywordPreviewOut, summary="解析预览（不写库）")
async def preview_import(
    db: DbSession,
    _: CurrentUser,
    file: UploadFile = File(..., description="关键词文件 .xlsx/.csv"),
    supplier_id: int = Form(...),
    category_id: int | None = Form(default=None),
) -> HpKeywordPreviewOut:
    _ensure_hp_supplier(db, supplier_id)
    _resolve_category(db, supplier_id, category_id)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="文件超过 10MB，请拆分后导入")
    try:
        rows = _parse_file(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not rows:
        raise HTTPException(status_code=400, detail="文件里没有数据行")
    preview = _build_preview(db, supplier_id, rows)
    return HpKeywordPreviewOut(
        file_name=(file.filename or "")[:255] or None,
        total=len(rows),
        rows=[HpKeywordPreviewRow(**row) for row in preview],
    )


@router.post("/import", response_model=HpKeywordImportResult, summary="按勾选入库")
async def import_keywords(
    db: DbSession,
    user: CurrentUser,
    file: UploadFile = File(..., description="关键词文件 .xlsx/.csv"),
    supplier_id: int = Form(...),
    category_id: int | None = Form(default=None),
    selected: str = Form(default="", description="勾选行的 key 列表 JSON，如 [\"kw|US\"]；留空=全部可入库行"),
) -> HpKeywordImportResult:
    _ensure_hp_supplier(db, supplier_id)
    target_category = _resolve_category(db, supplier_id, category_id)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="文件超过 10MB，请拆分后导入")
    try:
        rows = _parse_file(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    preview = _build_preview(db, supplier_id, rows)

    try:
        chosen_keys = set(json.loads(selected)) if selected.strip() else None
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="勾选数据格式错误")
    if chosen_keys is not None:
        preview = [r for r in preview if r["status"] == "ok" and r["key"] in chosen_keys]

    result = HpKeywordImportResult(total=len(rows))
    result.skipped = len(preview) - sum(1 for r in preview if r["status"] == "ok")
    if not preview:
        return result

    batch_no = _next_batch_no(db, date.today())
    batch = ProductHpKeywordBatch(
        batch_no=batch_no,
        supplier_id=supplier_id,
        category_id=target_category,
        market=" / ".join(sorted({r["market"] for r in preview}))[:64],
        file_name=(file.filename or "")[:255] or None,
        total=len(rows),
        operator=user.username,
    )
    db.add(batch)
    db.flush()
    result.batch_no = batch_no

    by_key: dict[str, dict] = {}
    for row in preview:
        if row["status"] == "ok":
            by_key[row["key"]] = row

    existing = {
        f"{row.keyword}|{row.market}": row
        for row in db.query(ProductHpKeyword)
        .filter(ProductHpKeyword.supplier_id == supplier_id)
        .all()
    }
    for key, row in by_key.items():
        target = existing.get(key)
        payload = {
            "category_id": target_category,
            "search_volume": row["search_volume"],
            "competition": row["competition"],
            "cpc": row["cpc"],
            "relevance": row["relevance"],
            "remark": row["remark"],
            "source": KEYWORD_SOURCE_IMPORT,
            "batch_no": batch_no,
        }
        if target is None:
            db.add(
                ProductHpKeyword(
                    supplier_id=supplier_id,
                    keyword=row["keyword"],
                    market=row["market"],
                    **payload,
                )
            )
            result.created += 1
        else:
            for field, value in payload.items():
                setattr(target, field, value)
            result.updated += 1
    result.skipped += len(preview) - len(by_key)
    batch.created = result.created
    batch.updated = result.updated
    batch.skipped = result.skipped
    db.commit()
    return result


# ---------- 单条增删改 ----------
@router.post("", response_model=HpKeywordOut, status_code=status.HTTP_201_CREATED, summary="新增关键词")
def create_keyword(db: DbSession, _: CurrentUser, payload: HpKeywordCreate) -> HpKeywordOut:
    _ensure_hp_supplier(db, payload.supplier_id)
    category_id = _resolve_category(db, payload.supplier_id, payload.category_id)
    market = payload.market.strip().upper()[:16] or "US"
    exists = (
        db.query(ProductHpKeyword)
        .filter(
            ProductHpKeyword.supplier_id == payload.supplier_id,
            ProductHpKeyword.keyword == payload.keyword,
            ProductHpKeyword.market == market,
        )
        .first()
    )
    if exists:
        raise HTTPException(status_code=409, detail="该供应商下已存在同站点同关键词")
    row = ProductHpKeyword(
        supplier_id=payload.supplier_id,
        category_id=category_id,
        keyword=payload.keyword,
        market=market,
        search_volume=payload.search_volume,
        competition=payload.competition,
        cpc=payload.cpc,
        relevance=payload.relevance,
        source=KEYWORD_SOURCE_MANUAL,
        remark=payload.remark,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _out(db, row)


@router.patch("/{keyword_id}", response_model=HpKeywordOut, summary="编辑关键词")
def update_keyword(
    db: DbSession, _: CurrentUser, keyword_id: int, payload: HpKeywordUpdate
) -> HpKeywordOut:
    row = db.get(ProductHpKeyword, keyword_id)
    if row is None:
        raise HTTPException(status_code=404, detail="关键词不存在")
    data = payload.model_dump(exclude_unset=True)
    if data.get("category_id") is not None:
        _resolve_category(db, row.supplier_id, data["category_id"])
    if data.get("market"):
        data["market"] = data["market"].strip().upper()[:16]
    target_keyword = data.get("keyword", row.keyword)
    target_market = data.get("market", row.market)
    dup = (
        db.query(ProductHpKeyword)
        .filter(
            ProductHpKeyword.supplier_id == row.supplier_id,
            ProductHpKeyword.keyword == target_keyword,
            ProductHpKeyword.market == target_market,
            ProductHpKeyword.id != row.id,
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="该供应商下已存在同站点同关键词")
    for field, value in data.items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return _out(db, row)


@router.delete("/{keyword_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除关键词")
def delete_keyword(db: DbSession, _: CurrentUser, keyword_id: int) -> None:
    row = db.get(ProductHpKeyword, keyword_id)
    if row is None:
        raise HTTPException(status_code=404, detail="关键词不存在")
    db.delete(row)
    db.commit()
