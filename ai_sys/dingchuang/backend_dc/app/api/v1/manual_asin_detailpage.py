"""人工采集 API：ASIN 详情页（插件上报 / 手工上传 HTML 解析）。

- POST /manual-asin-detailpages/parse：接收 HTML 文本/文件，只解析预览不入库，前端核对后再入库。
- POST /manual-asin-detailpages/ingest：上报结构化字段，按 (market, asin) 覆盖更新。
  走 IngestUser 鉴权（登录 token 优先，X-Api-Key 兜底），与 FBA/页面快照采集一致。
- POST /manual-asin-detailpages/upload：上传 HTML 文件，解析后直接入库（便捷路径）。
- GET  /manual-asin-detailpages：列表分页。
- GET/PUT/DELETE /manual-asin-detailpages/{id}：详情/编辑/删除。
"""

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, IngestUser
from app.models.manual_asin_detailpage import SOURCE_MANUAL, ManualAsinDetailPage
from app.schemas.manual_asin_detailpage import (
    DetailPageIn,
    DetailPageOut,
    DetailPagePage,
    IngestResult,
    ParseResult,
)
from app.services.manual_asin_detailpage import parse_detail_html, parse_html_bytes

router = APIRouter(prefix="/manual-asin-detailpages", tags=["人工采集-ASIN详情页"])
MAX_HTML_CHARS = 8_000_000

# 精简字段：解析结果只把这些交给前端/入库
KEPT_FIELDS = [
    "market", "asin", "url", "brand",
    "category_large", "category_large_bsr", "category_small", "category_small_bsr",
]


def _payload_from_fields(fields: dict) -> DetailPageIn:
    kept = {k: fields.get(k) for k in KEPT_FIELDS}
    kept = {k: v for k, v in kept.items() if v is not None}
    return DetailPageIn(**kept)


def _apply(row: ManualAsinDetailPage, payload: DetailPageIn, who: str | None) -> None:
    for field in (
        "market", "asin", "url", "brand", "category_large", "category_small",
        "source", "source_file", "collected_by",
    ):
        setattr(row, field, getattr(payload, field))
    row.category_large_bsr = payload.category_large_bsr
    row.category_small_bsr = payload.category_small_bsr
    row.source = payload.source or SOURCE_MANUAL
    row.collected_by = payload.collected_by or who


@router.post("/parse", response_model=ParseResult, summary="解析HTML预览（不入库）")
def parse_html(
    _: CurrentUser,
    text: str | None = Form(default=None, description="HTML 文本"),
    url: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
) -> ParseResult:
    if file is not None:
        data = file.file.read(MAX_HTML_CHARS + 1)
        if len(data) > MAX_HTML_CHARS:
            raise HTTPException(status_code=413, detail="HTML 文件过大")
        fields = parse_html_bytes(data, url=url)
    elif text:
        if len(text) > MAX_HTML_CHARS:
            raise HTTPException(status_code=413, detail="HTML 文本过大")
        fields = parse_detail_html(text, url=url)
    else:
        raise HTTPException(status_code=400, detail="需要提供 HTML 文本或文件")
    fields = {k: fields.get(k) for k in KEPT_FIELDS}
    return ParseResult(fields=fields, market=fields.get("market"), asin=fields.get("asin"))


@router.post("/ingest", response_model=IngestResult, summary="上报采集结果（按站点+ASIN覆盖）")
def ingest(payload: DetailPageIn, db: DbSession, actor: IngestUser) -> IngestResult:
    who = (actor.full_name or actor.username) if actor else payload.collected_by
    row = db.scalar(
        select(ManualAsinDetailPage).where(
            ManualAsinDetailPage.market == payload.market,
            ManualAsinDetailPage.asin == payload.asin,
        )
    )
    created = row is None
    if created:
        row = ManualAsinDetailPage(market=payload.market, asin=payload.asin)
        db.add(row)
    _apply(row, payload, who)
    db.commit()
    db.refresh(row)
    return IngestResult(
        status="created" if created else "updated",
        message="已新增" if created else "已覆盖更新",
        record=DetailPageOut.model_validate(row),
    )


@router.post("/upload", response_model=IngestResult, summary="上传HTML解析并直接入库")
def upload_and_ingest(
    file: UploadFile = File(...),
    db: DbSession = None,
    actor: IngestUser = None,
    url: str | None = Form(default=None),
    market: str | None = Form(default=None, description="可选，覆盖解析出的站点"),
    asin: str | None = Form(default=None, description="可选，覆盖解析出的 ASIN"),
) -> IngestResult:
    data = file.file.read(MAX_HTML_CHARS + 1)
    if len(data) > MAX_HTML_CHARS:
        raise HTTPException(status_code=413, detail="HTML 文件过大")
    fields = parse_html_bytes(data, url=url, asin=asin)
    m = market or fields.get("market")
    a = asin or fields.get("asin")
    if not m or not a:
        raise HTTPException(
            status_code=400,
            detail=f"无法从 HTML 识别站点或 ASIN（market={m}, asin={a}），请手工指定",
        )
    payload = _payload_from_fields(fields)
    payload.market, payload.asin = m, a
    payload.source = SOURCE_MANUAL
    payload.source_file = file.filename
    return ingest(payload, db, actor)


@router.get("", response_model=DetailPagePage, summary="列表（分页/筛选）")
def list_records(
    db: DbSession,
    _: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    market: str | None = None,
    asin: str | None = None,
    keyword: str | None = None,
) -> DetailPagePage:
    conditions = []
    if market:
        conditions.append(ManualAsinDetailPage.market == market)
    if asin:
        conditions.append(ManualAsinDetailPage.asin == asin)
    if keyword:
        kw = f"%{keyword}%"
        conditions.append(
            (ManualAsinDetailPage.brand.ilike(kw))
            | (ManualAsinDetailPage.asin.ilike(kw))
            | (ManualAsinDetailPage.category_large.ilike(kw))
            | (ManualAsinDetailPage.category_small.ilike(kw))
        )
    stmt = select(ManualAsinDetailPage)
    cnt = select(func.count()).select_from(ManualAsinDetailPage)
    if conditions:
        stmt = stmt.where(*conditions)
        cnt = cnt.where(*conditions)
    total = db.scalar(cnt)
    rows = db.scalars(
        stmt.order_by(ManualAsinDetailPage.updated_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return DetailPagePage(
        items=[DetailPageOut.model_validate(r) for r in rows],
        total=total or 0, page=page, page_size=page_size,
    )


@router.get("/{record_id}", response_model=DetailPageOut, summary="单条详情")
def get_record(record_id: int, db: DbSession, _: CurrentUser) -> DetailPageOut:
    row = db.get(ManualAsinDetailPage, record_id)
    if not row:
        raise HTTPException(status_code=404, detail="记录不存在")
    return DetailPageOut.model_validate(row)


@router.put("/{record_id}", response_model=DetailPageOut, summary="编辑字段")
def update_record(record_id: int, payload: DetailPageIn, db: DbSession, _: CurrentUser) -> DetailPageOut:
    row = db.get(ManualAsinDetailPage, record_id)
    if not row:
        raise HTTPException(status_code=404, detail="记录不存在")
    _apply(row, payload, None)
    db.commit()
    db.refresh(row)
    return DetailPageOut.model_validate(row)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除")
def delete_record(record_id: int, db: DbSession, _: CurrentUser) -> None:
    row = db.get(ManualAsinDetailPage, record_id)
    if not row:
        raise HTTPException(status_code=404, detail="记录不存在")
    db.delete(row)
    db.commit()
