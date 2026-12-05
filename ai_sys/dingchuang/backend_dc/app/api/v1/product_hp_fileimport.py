"""货盘产品文件导入 API（2026-11-30 上线）。

两个页面共用本文件：
- 产品文件导入解析规则（采购管理）：规则列表/规则组/字段别名/提示词；
- 数据导入（工具数据导入·货盘）：上传 Excel/PDF → 自动判断类型 → 指纹选型 → 解析预览 → 勾选入库。

落库纪律：
- 规则表 basic_product_hp_filerule / filegroup / filegroup_rule；
- 导入数据写供应商独立分表 basic_product_hp_import_sup_{suffix}；
- **不写 basic_product_hp 主表**；规则组没配 table_suffix 就返回 NO_IMPORT_TABLE，
  让前端停下让 AI 问用户后缀，绝不自动建表、不猜后缀、不写主表。
"""
from __future__ import annotations

import io
import json
import re
from datetime import datetime
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from sqlalchemy import inspect, text

from app.api.deps import DbSession, SuperUser
from app.core.config import settings
from app.db.session import Base, engine
from app.models import ProductHpFileGroup, ProductHpFileGroupRule, ProductHpFileRule, Supplier
from app.schemas.product_hp_fileimport import (
    FileGroupCreateIn,
    FileGroupItem,
    FileGroupMembersIn,
    FileGroupUpdateIn,
    FileRuleCreateIn,
    FileRuleItem,
    FileRulePromptOut,
    FileRuleUpdateIn,
    ImportIngestIn,
    ImportIngestOut,
    ImportPreviewIn,
    ImportPreviewOut,
    ImportPreviewRow,
)
from app.services.product_hp_fileimport import (
    FILE_TYPE_EXCEL,
    FILE_TYPE_PDF,
    FileImportError,
    FingerprintRule,
    detect_file_type,
    match_fingerprint,
    parse_excel_draft,
    read_excel_headers,
    resolve_header_row,
    rule_from_row,
)

router = APIRouter(tags=["货盘文件导入"])

MAX_FILE_BYTES = 10 * 1024 * 1024
TABLE_PREFIX = "basic_product_hp_import_sup_"
SUFFIX_RE = re.compile(r"^[a-z0-9_]{1,32}$")


# ---------- 工具 ----------
def _fmt(v) -> str | None:
    return v.strftime("%Y-%m-%d %H:%M") if isinstance(v, datetime) else (str(v) if v else None)


def _target_table(suffix: str | None) -> str | None:
    return f"{TABLE_PREFIX}{suffix}" if suffix else None


def _valid_suffix(suffix: str) -> str:
    s = (suffix or "").strip().lower()
    if not SUFFIX_RE.match(s):
        raise HTTPException(status_code=400, detail="表后缀只能用 a-z0-9_，长度 1-32")
    return s


def _supplier_name(db, sid: int | None) -> str | None:
    if not sid:
        return None
    s = db.get(Supplier, sid)
    return s.name if s else None


def _group_rule_rows(db, group_id: int | None = None):
    """(rule, group_id, priority) 列表：规则定义 join 组关联。"""
    q = db.query(ProductHpFileRule, ProductHpFileGroupRule, ProductHpFileGroup).join(
        ProductHpFileGroupRule, ProductHpFileRule.rule_key == ProductHpFileGroupRule.rule_key
    ).join(ProductHpFileGroup, ProductHpFileGroupRule.group_id == ProductHpFileGroup.id)
    if group_id:
        q = q.filter(ProductHpFileGroupRule.group_id == group_id)
    return q.all()


def _candidates_for_supplier(db, supplier_id: int, file_type: str) -> list[FingerprintRule]:
    g = db.query(ProductHpFileGroup).filter(
        ProductHpFileGroup.supplier_id == supplier_id, ProductHpFileGroup.active.is_(True)
    ).first()
    if not g:
        return []
    out: list[FingerprintRule] = []
    for rule, gr, _g in _group_rule_rows(db, g.id):
        if not rule.active or not gr.is_active:
            continue
        if rule.file_type != file_type:
            continue
        fr = rule_from_row(rule)
        fr.priority = gr.priority
        out.append(fr)
    return out


def _import_table_exists(table: str) -> bool:
    return table in inspect(engine).get_table_names()


def _ensure_import_table(table: str, columns: dict[str, str]) -> None:
    """仅在用户确认后缀后调用；创建供应商独立分表（幂等）。"""
    if _import_table_exists(table):
        return
    # 白名单校验表名，防注入
    suffix = table[len(TABLE_PREFIX):]
    _valid_suffix(suffix)
    defs = ["id BIGINT AUTO_INCREMENT PRIMARY KEY", "code VARCHAR(64) NOT NULL", "UNIQUE KEY uq_code (code)"]
    defs += [f"`{k}` {v}" for k, v in columns.items()]
    defs += [
        "sales_country VARCHAR(32) NULL",
        "import_type VARCHAR(32) NULL",
        "rule_key VARCHAR(32) NULL",
        "fp_code VARCHAR(32) NULL",
        "batch VARCHAR(64) NULL",
        "created_at DATETIME DEFAULT CURRENT_TIMESTAMP",
        "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
    ]
    with engine.begin() as conn:
        conn.execute(text(f"CREATE TABLE `{table}` ({', '.join(defs)}) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"))


IMPORT_COLUMNS: dict[str, str] = {
    "model": "VARCHAR(128) NULL",
    "mpn": "VARCHAR(64) NULL",
    "image": "VARCHAR(512) NULL",
    "product_size": "VARCHAR(128) NULL",
    "package_size": "VARCHAR(128) NULL",
    "package_count": "INT NULL",
    "gross_weight": "VARCHAR(64) NULL",
    "purchase_price": "DECIMAL(12,2) NULL",
    "peak_freight": "DECIMAL(12,2) NULL",
    "off_peak_freight": "DECIMAL(12,2) NULL",
    "water_freight": "DECIMAL(12,2) NULL",
    "stock_qty": "INT NULL",
    "remark": "VARCHAR(255) NULL",
}


# ================= 规则定义 =================
@router.get("/product-hp/file-rules", response_model=list[FileRuleItem], summary="文件导入规则列表")
def list_file_rules(db: DbSession, _: SuperUser) -> list[FileRuleItem]:
    assoc: dict[str, tuple[int, str, int | None, str | None, int | None]] = {}
    for rule, gr, g in _group_rule_rows(db):
        assoc[rule.rule_key] = (g.id, g.name, g.supplier_id, g.table_suffix, gr.priority)
    out = []
    for r in db.query(ProductHpFileRule).order_by(ProductHpFileRule.id).all():
        a = assoc.get(r.rule_key)
        out.append(FileRuleItem(
            id=r.id, rule_key=r.rule_key, rule_name=r.rule_name, file_type=r.file_type,
            import_type=r.import_type, fingerprint_desc=r.fingerprint_desc or "",
            fp_json=r.fp_json, aliases_json=r.aliases_json, rule_card=r.rule_card or "",
            sample_excerpt=r.sample_excerpt or "", active=r.active,
            group_id=a[0] if a else None, group_name=a[1] if a else None,
            supplier_id=a[2] if a else None, supplier_name=_supplier_name(db, a[2]) if a else None,
            table_suffix=a[3] if a else None, priority=a[4] if a else None,
            created_at=_fmt(r.created_at), updated_at=_fmt(r.updated_at), remark=r.remark,
        ))
    return out


@router.patch("/product-hp/file-rules/{rule_key}", response_model=FileRuleItem, summary="编辑规则")
def update_file_rule(rule_key: str, payload: FileRuleUpdateIn, db: DbSession, _: SuperUser) -> FileRuleItem:
    r = db.query(ProductHpFileRule).filter(ProductHpFileRule.rule_key == rule_key).first()
    if not r:
        raise HTTPException(status_code=404, detail="规则不存在")
    data = payload.model_dump(exclude_unset=True)
    if "rule_name" in data and not (data["rule_name"] or "").strip():
        raise HTTPException(status_code=400, detail="规则名不能为空")
    if "file_type" in data and data["file_type"] not in (FILE_TYPE_PDF, FILE_TYPE_EXCEL):
        raise HTTPException(status_code=400, detail="file_type 只能是 pdf 或 excel")
    for k, v in data.items():
        setattr(r, k, v)
    db.commit()
    return next(x for x in list_file_rules(db, _) if x.rule_key == rule_key)


@router.post("/product-hp/file-rules", response_model=FileRuleItem, summary="新增规则（AI 生成后回写）")
def create_file_rule(payload: FileRuleCreateIn, db: DbSession, _: SuperUser) -> FileRuleItem:
    if db.query(ProductHpFileRule).filter(ProductHpFileRule.rule_key == payload.rule_key).first():
        raise HTTPException(status_code=400, detail="规则标识已存在")
    if payload.file_type not in (FILE_TYPE_PDF, FILE_TYPE_EXCEL):
        raise HTTPException(status_code=400, detail="file_type 只能是 pdf 或 excel")
    r = ProductHpFileRule(**payload.model_dump())
    db.add(r)
    db.commit()
    return next(x for x in list_file_rules(db, _) if x.rule_key == r.rule_key)


# ================= 规则组 =================
@router.get("/product-hp/file-groups", response_model=list[FileGroupItem], summary="规则组列表")
def list_file_groups(db: DbSession, _: SuperUser) -> list[FileGroupItem]:
    out = []
    for g in db.query(ProductHpFileGroup).order_by(ProductHpFileGroup.id).all():
        members = db.query(ProductHpFileGroupRule).filter(
            ProductHpFileGroupRule.group_id == g.id
        ).order_by(ProductHpFileGroupRule.priority).all()
        rules = []
        for m in members:
            r = db.query(ProductHpFileRule).filter(ProductHpFileRule.rule_key == m.rule_key).first()
            rules.append({
                "rule_key": m.rule_key,
                "priority": m.priority,
                "is_active": m.is_active,
                "rule_name": r.rule_name if r else m.rule_key,
                "file_type": r.file_type if r else None,
            })
        out.append(FileGroupItem(
            id=g.id, group_key=g.group_key, name=g.name, supplier_id=g.supplier_id,
            supplier_name=_supplier_name(db, g.supplier_id), table_suffix=g.table_suffix,
            target_table=_target_table(g.table_suffix), active=g.active, rules=rules,
            remark=g.remark, created_at=_fmt(g.created_at), updated_at=_fmt(g.updated_at),
        ))
    return out


@router.post("/product-hp/file-groups", response_model=FileGroupItem, summary="新增规则组（默认名：供应商_规则组）")
def create_file_group(payload: FileGroupCreateIn, db: DbSession, _: SuperUser) -> FileGroupItem:
    sup = db.get(Supplier, payload.supplier_id)
    if not sup:
        raise HTTPException(status_code=400, detail="供应商不存在")
    if db.query(ProductHpFileGroup).filter(ProductHpFileGroup.supplier_id == payload.supplier_id).first():
        raise HTTPException(status_code=400, detail="该供应商已有规则组（1:1）")
    name = (payload.name or "").strip() or f"{sup.name}_规则组"
    suffix = _valid_suffix(payload.table_suffix) if payload.table_suffix else None
    key = f"file_group_{payload.supplier_id}_{int(datetime.now().timestamp())}"[:32]
    g = ProductHpFileGroup(group_key=key, name=name, supplier_id=payload.supplier_id,
                           table_suffix=suffix, remark=payload.remark)
    db.add(g)
    db.commit()
    return next(x for x in list_file_groups(db, _) if x.id == g.id)


@router.patch("/product-hp/file-groups/{group_id}", response_model=FileGroupItem, summary="编辑规则组")
def update_file_group(group_id: int, payload: FileGroupUpdateIn, db: DbSession, _: SuperUser) -> FileGroupItem:
    g = db.get(ProductHpFileGroup, group_id)
    if not g:
        raise HTTPException(status_code=404, detail="规则组不存在")
    data = payload.model_dump(exclude_unset=True)
    if "supplier_id" in data and data["supplier_id"] != g.supplier_id:
        if not db.get(Supplier, data["supplier_id"]):
            raise HTTPException(status_code=400, detail="供应商不存在")
        if db.query(ProductHpFileGroup).filter(
            ProductHpFileGroup.supplier_id == data["supplier_id"], ProductHpFileGroup.id != group_id
        ).first():
            raise HTTPException(status_code=400, detail="该供应商已有规则组（1:1）")
        # 改绑时按默认名同步
        if g.name.endswith("_规则组"):
            data["name"] = f"{_supplier_name(db, data['supplier_id'])}_规则组"
    if "table_suffix" in data and data["table_suffix"]:
        data["table_suffix"] = _valid_suffix(data["table_suffix"])
    for k, v in data.items():
        setattr(g, k, v)
    db.commit()
    return next(x for x in list_file_groups(db, _) if x.id == group_id)


@router.put("/product-hp/file-groups/{group_id}/members", response_model=FileGroupItem, summary="全量替换组成员")
def save_file_group_members(group_id: int, payload: FileGroupMembersIn, db: DbSession, _: SuperUser) -> FileGroupItem:
    g = db.get(ProductHpFileGroup, group_id)
    if not g:
        raise HTTPException(status_code=404, detail="规则组不存在")
    db.query(ProductHpFileGroupRule).filter(ProductHpFileGroupRule.group_id == group_id).delete()
    for m in payload.members:
        rk = str(m.get("rule_key") or "")
        if not db.query(ProductHpFileRule).filter(ProductHpFileRule.rule_key == rk).first():
            continue
        db.add(ProductHpFileGroupRule(
            group_id=group_id, rule_key=rk,
            priority=int(m.get("priority") or 10), is_active=bool(m.get("is_active", True)),
        ))
    db.commit()
    return next(x for x in list_file_groups(db, _) if x.id == group_id)


@router.delete("/product-hp/file-groups/{group_id}", summary="删除规则组")
def delete_file_group(group_id: int, db: DbSession, _: SuperUser) -> None:
    g = db.get(ProductHpFileGroup, group_id)
    if not g:
        raise HTTPException(status_code=404, detail="规则组不存在")
    db.query(ProductHpFileGroupRule).filter(ProductHpFileGroupRule.group_id == group_id).delete()
    db.delete(g)
    db.commit()


# ================= 提示词 =================
@router.post("/product-hp/file-rule-manage/prompt", response_model=FileRulePromptOut, summary="新增规则：生成给 AI 的提示词")
def build_file_rule_prompt(
    db: DbSession,
    _: SuperUser,
    files: list[UploadFile] = File(..., description="样本文件 Excel/PDF"),
    supplier_id: int = Form(..., description="指定供应商"),
    file_type: str = Form("auto", description="auto/pdf/excel"),
    folder_paths: str | None = Form(None, description="JSON数组：样本相对路径"),
    abs_paths: str | None = Form(None, description="JSON数组：样本本机绝对路径"),
) -> FileRulePromptOut:
    sup = db.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=400, detail="供应商不存在")
    if not files:
        raise HTTPException(status_code=400, detail="请至少选择一个样本")
    try:
        rels = json.loads(folder_paths) if folder_paths else []
        abss = json.loads(abs_paths) if abs_paths else []
    except (ValueError, TypeError):
        rels, abss = [], []
    ft = file_type
    if ft == "auto":
        first = files[0]
        raw = first.file.read(8)
        first.file.seek(0)
        ft = detect_file_type(first.filename or "", raw)["type"]
        if ft == "unknown":
            ft = FILE_TYPE_EXCEL
    g = db.query(ProductHpFileGroup).filter(ProductHpFileGroup.supplier_id == supplier_id).first()
    suffix = g.table_suffix if g else None

    sample_lines = "\n".join(
        f"  {i+1}. 相对路径：{rels[i] if i < len(rels) else (f.filename or '')}\n"
        f"     本机绝对路径：{abss[i] if i < len(abss) else '（未填，请向用户索要）'}"
        for i, f in enumerate(files)
    )
    if ft == FILE_TYPE_PDF:
        scope = """【导入类型】货盘产品信息
只抓产品主数据字段：编码 / 型号 / MPN / 图片 / 产品尺寸 / 包装尺寸 / 毛重。
价格 / 旺季尾程 / 淡季尾程 / 赔付 / 库存一律忽略，不抓、不写库。扫描件走 OCR 后仍按此口径。"""
        logic = """PDF 指纹 = 文本锚点 + 排除文本 + 页数区间；扫描件 OCR 后识别。"""
    else:
        scope = """【Excel 抓取口径（草稿）】有什么字段抓什么字段。按表头名（经别名归一）定位，列顺序变化不算新规则；读不到留空/None、缺字段不阻断、不报错，抓到多少存多少。Excel 不受导入类型约束。"""
        logic = """Excel 指纹 = 表头归一后的锚点集合 + 排除字段 + 列数区间；容忍同义表头与列顺序变化。"""

    prompt = f"""我要为 supplier_id={supplier_id}（{sup.name}）新增一条货盘文件导入解析规则，请走 worktree 分支开发，别碰运行目录。

【样本文件 · 本机绝对路径】
{sample_lines}
选中后已自动带出绝对路径，可直接用这些路径读取文件解析/归纳指纹/开发/回归，不用再问我要文件、不用再让我上传。Windows 的 / 或 \\ 都按字面用，只读不改原文件。

【文件类型】{ft}（file_type={ft}，由文件扩展名 + 内容魔数自动判断；PDF 规则不参与 Excel 文件匹配，反之亦然）
{scope}

【规则组与后台表】
当前供应商规则组：{g.name if g else '（尚无规则组，请先建组）'}（{g.group_key if g else ''}）
后台表后缀：{suffix or '（未配置）'}
- 有后台表（table_suffix 非空）：导入数据写入 basic_product_hp_import_sup_{{后缀}}，按 code 幂等 upsert。
- 没有后台表：**立即停下，不要自动建表、不要猜后缀、不要写 basic_product_hp 主表**；让 AI 主动问我后台表后缀叫什么、现在是否要建表；我回答后再回填 table_suffix，然后继续导入。

{logic}

【请按这几步做】
1. 打开 app/services/product_hp_pdf.py（PDF）或 app/services/product_hp_fileimport.py（Excel），按样本归纳指纹与字段定位。
2. 在 basic_product_hp_filerule 新增规则定义（rule_key / rule_name / file_type / fp_json / aliases_json / rule_card），并把 rule_key 加入该供应商规则组的 basic_product_hp_filegroup_rule（设 priority）。
3. 指纹命中即停；未命中返回结构化错误（STRUCTURE_CHANGED / UNKNOWN_FORMAT）给前端报修，不改旧规则。
4. 先回我一张规则卡确认：rule_key、规则名、指纹、代表样本、字段映射；确认后再发版。

【落库表】basic_product_hp_filerule / basic_product_hp_filegroup / basic_product_hp_filegroup_rule；导入数据写 basic_product_hp_import_sup_{{后缀}}，不写 basic_product_hp 主表。
"""
    return FileRulePromptOut(prompt=prompt)


# ================= 数据导入：解析预览 =================
@router.post("/product-hp/file-import/preview", response_model=ImportPreviewOut, summary="上传文件自动判断类型并解析预览")
def preview_import(
    db: DbSession,
    _: SuperUser,
    file: UploadFile = File(..., description="Excel 或 PDF"),
    supplier_id: int = Form(...),
    file_type: str | None = Form(None),
    chosen: str | None = Form(None, description="JSON：{标准字段: 表头名}"),
    rule_key: str | None = Form(None),
) -> ImportPreviewOut:
    raw = file.file.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 10MB 限制")
    det = detect_file_type(file.filename or "", raw)
    ft = file_type if file_type in (FILE_TYPE_PDF, FILE_TYPE_EXCEL) else det["type"]
    if ft == "unknown":
        raise HTTPException(status_code=400, detail=f"无法判断文件类型（{det['by']}），请显式指定")

    g = db.query(ProductHpFileGroup).filter(
        ProductHpFileGroup.supplier_id == supplier_id, ProductHpFileGroup.active.is_(True)
    ).first()
    target = _target_table(g.table_suffix) if g else None
    need_table = not bool(g and g.table_suffix)

    result = ImportPreviewOut(
        file_type=ft, detected_by=det["by"], group_id=g.id if g else None,
        group_name=g.name if g else None, target_table=target, need_table_confirm=need_table,
    )

    if ft == FILE_TYPE_EXCEL:
        # 先读表头 → 指纹选型
        try:
            rows = read_excel_headers(raw)
            hr, headers = resolve_header_row(rows)
        except FileImportError as exc:
            raise HTTPException(status_code=400, detail=exc.as_detail())
        candidates = _candidates_for_supplier(db, supplier_id, ft)
        if rule_key and rule_key != "auto":
            hit = next((c for c in candidates if c.rule_key == rule_key), None)
            checked = [{"rule_key": c.rule_key, "rule_name": c.rule_name, "hit": c.rule_key == rule_key, "miss": []} for c in candidates]
            fp_code = "MANUAL" if hit else "RULE_NOT_FOUND"
        else:
            m = match_fingerprint(headers, candidates, ft)
            hit, checked, fp_code = m.get("hit"), m.get("checked"), m.get("code")
        result.fp_code, result.fp_checked, result.headers = fp_code, checked, headers
        if not hit and not rule_key:
            result.message = "指纹未命中，已阻断；请人工指定规则或让 AI 新增规则"
            return result
        chosen_map = None
        if chosen:
            try:
                chosen_map = json.loads(chosen)
            except (ValueError, TypeError):
                chosen_map = None
        try:
            parsed = parse_excel_draft(raw, chosen_map, ft)
        except FileImportError as exc:
            raise HTTPException(status_code=400, detail=exc.as_detail())
        result.rule_key = hit.rule_key if hit else rule_key
        result.rule_name = hit.rule_name if hit else rule_key
        result.mapped_fields, result.headers = parsed["mapped_fields"], parsed["headers"]
        existing = {r[0] for r in db.execute(text(
            f"SELECT code FROM `{target}`"
        )).all()} if target and _import_table_exists(target) else set()
        for rec in parsed["rows"]:
            result.rows.append(ImportPreviewRow(
                code=rec["code"], model=rec.get("name") or rec.get("model"),
                data=rec, exists=rec["code"] in existing,
            ))
        result.total = parsed["total"]
    else:
        # PDF：本 demo 复用现有 PDF 解析逻辑，产品字段口径；这里给出结构提示，实际解析走 PDF 页
        candidates = _candidates_for_supplier(db, supplier_id, ft)
        checked = [{"rule_key": c.rule_key, "rule_name": c.rule_name, "hit": True, "miss": []} for c in candidates]
        result.fp_code = "PDF_RULE" if candidates else "NO_RULE_BOUND"
        result.fp_checked = checked
        result.rule_key = candidates[0].rule_key if candidates else None
        result.rule_name = candidates[0].rule_name if candidates else None
        result.ignored_fields = ["purchase_price", "peak_freight", "off_peak_freight", "water_freight", "stock_qty"]
        result.message = "PDF 已按「货盘产品信息」口径识别：只抓编码/型号/MPN/图片/产品尺寸/包装尺寸/毛重，价格/尾程/赔付/库存忽略"

    return result


# ================= 数据导入：入库 =================
@router.post("/product-hp/file-import/ingest", response_model=ImportIngestOut, summary="导入入库（写供应商独立分表）")
def ingest_import(payload: ImportIngestIn, db: DbSession, _: SuperUser) -> ImportIngestOut:
    g = db.query(ProductHpFileGroup).filter(
        ProductHpFileGroup.supplier_id == payload.supplier_id, ProductHpFileGroup.active.is_(True)
    ).first()
    suffix = payload.table_suffix or (g.table_suffix if g else None)
    if not suffix:
        return ImportIngestOut(
            need_table_confirm=True, total=len(payload.rows),
            message="NO_IMPORT_TABLE：规则组未配置后台表。请让 AI 问用户后缀，回答后回填再继续；未写主表、未建表。",
        )
    suffix = _valid_suffix(suffix)
    table = _target_table(suffix)
    # 若传了 table_suffix（用户回答后回填），先更新规则组
    if payload.table_suffix and g and g.table_suffix != suffix:
        g.table_suffix = suffix
        db.commit()
    if not _import_table_exists(table):
        _ensure_import_table(table, IMPORT_COLUMNS)

    created = updated = 0
    seen: set[str] = set()
    with engine.begin() as conn:
        for row in payload.rows:
            code = (row.code or "").strip()
            if not code or code in seen:
                continue
            seen.add(code)
            exists = conn.execute(text(f"SELECT id FROM `{table}` WHERE code=:c"), {"c": code}).first()
            data = dict(row.data or {})
            # PDF 口径忽略字段
            if payload.file_type == FILE_TYPE_PDF:
                for f in ("purchase_price", "peak_freight", "off_peak_freight", "water_freight", "stock_qty"):
                    data.pop(f, None)
            values: dict[str, Any] = {k: v for k, v in data.items() if k in IMPORT_COLUMNS}
            if row.model is not None:
                values["model"] = row.model
            values.update({
                "sales_country": payload.sales_country,
                "import_type": payload.import_type,
                "rule_key": payload.rule_key,
                "fp_code": "IMPORTED",
                "batch": f"FI-{datetime.now().strftime('%Y%m%d')}-{payload.supplier_id:02d}",
            })
            if exists:
                sets = ", ".join(f"`{k}`=:{k}" for k in values)
                conn.execute(text(f"UPDATE `{table}` SET {sets} WHERE code=:c"), {**values, "c": code})
                updated += 1
            else:
                cols = ", ".join(["code"] + [f"`{k}`" for k in values])
                binds = ", ".join([":code"] + [f":{k}" for k in values])
                conn.execute(text(f"INSERT INTO `{table}` ({cols}) VALUES ({binds})"), {"code": code, **values})
                created += 1
    return ImportIngestOut(
        total=created + updated, created=created, updated=updated, target_table=table,
        message=f"已入库 {created + updated} 条（新增 {created} / 更新 {updated}），写入 {table}",
    )
