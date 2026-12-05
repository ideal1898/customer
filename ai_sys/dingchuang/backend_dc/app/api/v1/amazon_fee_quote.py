"""亚马逊物流（FBA）费用试算 API。

- POST /amazon-fee-quotes：插件提交一次试算（插件账号 token 鉴权）
  只收 isafn=true 的费用项，按唯一键幂等入库；金额变化自动记轨迹。
- GET 列表/详情、关联本地产品：普通登录态。
"""

from datetime import date, datetime, time

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUser, DbSession, IngestUser
from app.models.amazon_fee_quote import AmazonFeeQuote, AmazonListing
from app.models.amazon_fee_task import AmazonFeeTask
from app.models.product import Product
from app.schemas.amazon_fee_quote import (
    FeeQuoteIn,
    FeeQuoteIngestResult,
    FeeQuoteOut,
    FeeQuotePage,
    FeeQuoteSiteStat,
)
from app.services.amz_fee import upsert_quote

router = APIRouter(prefix="/amazon-fee-quotes", tags=["亚马逊费用试算"])

STATUS_MESSAGES = {
    "created": "已保存",
    "updated": "已更新（金额有变化，已记录变更轨迹）",
    "unchanged": "已存在且金额无变化",
}


class LinkProductIn(BaseModel):
    product_id: int


@router.post(
    "",
    response_model=FeeQuoteIngestResult,
    summary="插件提交一次 FBA 费用试算（幂等）",
)
def submit_quote(payload: FeeQuoteIn, db: DbSession, actor: IngestUser):
    try:
        result, quote = upsert_quote(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return FeeQuoteIngestResult(
        status=result,
        message=STATUS_MESSAGES.get(result, ""),
        quote=FeeQuoteOut.model_validate(quote),
    )


def _attach_today_state(db, items: list[FeeQuoteOut]) -> None:
    """给列表补「今天采过几次 / 是否已排队」，前端据此决定按钮形态。

    次数只统计 status=done，失败不计；失败的任务当天可以再补一次。
    """
    if not items:
        return
    sites = {item.site for item in items}
    since = datetime.combine(date.today(), time.min)

    counts = {
        (site, asin): int(number)
        for site, asin, number in db.query(
            AmazonFeeTask.site, AmazonFeeTask.asin, func.count(AmazonFeeTask.id)
        )
        .filter(
            AmazonFeeTask.site.in_(sites),
            AmazonFeeTask.status == "done",
            AmazonFeeTask.finished_at >= since,
        )
        .group_by(AmazonFeeTask.site, AmazonFeeTask.asin)
        .all()
    }
    pending = {
        (site, asin)
        for site, asin in db.query(AmazonFeeTask.site, AmazonFeeTask.asin).filter(
            AmazonFeeTask.site.in_(sites),
            AmazonFeeTask.status.in_(("pending", "running")),
        )
    }
    for item in items:
        key = (item.site, item.asin)
        item.today_capture_count = counts.get(key, 0)
        item.pending = key in pending


@router.get("", response_model=FeeQuotePage, summary="费用试算列表（分页）")
def list_quotes(
    db: DbSession,
    user: CurrentUser,
    site: str | None = Query(default=None),
    keyword: str | None = Query(default=None, description="ASIN / MSKU / FNSKU / 标题模糊搜索"),
    season_code: str | None = Query(default=None),
    fulfillment_type: str | None = Query(default=None, description="FBA / FBM"),
    date_from: datetime | None = Query(default=None, description="抓取时间起（含）"),
    date_to: datetime | None = Query(default=None, description="抓取时间止（含）"),
    captured_today: bool | None = Query(
        default=None, description="true=只看今天采过的；false=只看今天还没采的"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
):
    q = db.query(AmazonFeeQuote).outerjoin(
        AmazonListing, AmazonListing.id == AmazonFeeQuote.listing_id
    )
    if site:
        q = q.filter(AmazonFeeQuote.site == site.strip().upper())
    if season_code:
        q = q.filter(AmazonFeeQuote.season_code == season_code.strip())
    if fulfillment_type:
        q = q.filter(AmazonFeeQuote.fulfillment_type == fulfillment_type.strip().upper())
    if keyword and keyword.strip():
        kw = keyword.strip()
        q = q.filter(
            or_(
                AmazonFeeQuote.asin.like(f"%{kw.upper()}%"),
                AmazonListing.msku.like(f"%{kw}%"),
                AmazonListing.fnsku.like(f"%{kw.upper()}%"),
                AmazonListing.title.like(f"%{kw}%"),
            )
        )
    if date_from:
        q = q.filter(AmazonFeeQuote.last_captured_at >= date_from)
    if date_to:
        q = q.filter(AmazonFeeQuote.last_captured_at <= date_to)
    if captured_today is not None:
        today_start = datetime.combine(date.today(), time.min)
        if captured_today:
            q = q.filter(AmazonFeeQuote.last_captured_at >= today_start)
        else:
            q = q.filter(
                or_(
                    AmazonFeeQuote.last_captured_at.is_(None),
                    AmazonFeeQuote.last_captured_at < today_start,
                )
            )

    total = q.count()
    rows = (
        q.options(joinedload(AmazonFeeQuote.listing), joinedload(AmazonFeeQuote.fbm_offer))
        .order_by(AmazonFeeQuote.last_captured_at.desc(), AmazonFeeQuote.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [FeeQuoteOut.model_validate(row) for row in rows]
    _attach_today_state(db, items)
    return FeeQuotePage(total=total, items=items)


@router.get("/sites", response_model=list[FeeQuoteSiteStat], summary="有试算记录的站点")
def list_sites(db: DbSession, user: CurrentUser):
    rows = (
        db.query(AmazonFeeQuote.site, func.count(AmazonFeeQuote.id))
        .group_by(AmazonFeeQuote.site)
        .order_by(AmazonFeeQuote.site)
        .all()
    )
    return [FeeQuoteSiteStat(site=site, count=count) for site, count in rows]


@router.get("/{quote_id}", response_model=FeeQuoteOut, summary="费用试算详情")
def get_quote(quote_id: int, db: DbSession, user: CurrentUser):
    row = db.get(AmazonFeeQuote, quote_id)
    if not row:
        raise HTTPException(status_code=404, detail="试算记录不存在")
    return row


@router.post(
    "/{quote_id}/link-product",
    response_model=FeeQuoteOut,
    summary="把试算关联到本地产品",
)
def link_product(quote_id: int, payload: LinkProductIn, db: DbSession, user: CurrentUser):
    row = db.get(AmazonFeeQuote, quote_id)
    if not row:
        raise HTTPException(status_code=404, detail="试算记录不存在")
    product = db.get(Product, payload.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="产品不存在")
    row.product_id = payload.product_id
    if row.listing:
        row.listing.product_id = payload.product_id
    db.commit()
    db.refresh(row)
    return row
