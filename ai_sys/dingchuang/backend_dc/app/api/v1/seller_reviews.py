"""工具数据导入 API：卖家精灵 → 评论查询。

与商品导入的关键差异（改动前务必读一遍）：

- 唯一键是 (market, review_id)。review_id 从评论链接 path 提取并统一大写；
  重复导入只更新可变字段，不新增行——评论是累积资产，不是每日快照。
  同一文件导第二次必须得到 created=0、updated=总数。
- 站点逐行由评论链接域名判定，一个文件可写入多个站点（变体家族合并导出），
  不套用商品侧「多站点直接拒收」的规则。
- asin 只认文件里的 ASIN 列。评论链接 query 里的 ?ASIN= 在变体场景下常指向父体，
  实测 209 条带该参数的链接里 82 条与 ASIN 列不一致，不可采信。
- 未取到 review_id 的行用内容指纹兜底（fp: 前缀）。该计数一旦上升，
  说明卖家精灵换了链接格式，应当更新正则而不是长期依赖指纹。
- 统计口径统一是「已入库评论」，不等于商品真实评论总数：
  卖家精灵按星级分档导出（每档上限约 100 条），真实总量看商品的 rating_count。
"""

from datetime import date, datetime
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import func, or_
from sqlalchemy.orm import Query as SaQuery

from app.api.deps import CurrentUser, DbSession
from app.core.markets import markets_for_region, region_label
from app.models import SellerspriteReview, SellerspriteReviewBatch
from app.schemas.tool_data import (
    MarketOption,
    RatingBucket,
    ReviewAsinOption,
    ReviewFilterOptions,
    ReviewImportResult,
    ReviewOut,
    ReviewPage,
    ReviewStats,
)
from app.services.sellersprite import build_review_export, parse_review_upload

router = APIRouter(prefix="/sellersprite-reviews", tags=["工具数据导入"])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

SORTABLE = {
    "review_date": SellerspriteReview.review_date,
    "helpful_count": SellerspriteReview.helpful_count,
    "rating": SellerspriteReview.rating,
    "created_at": SellerspriteReview.created_at,
    "updated_at": SellerspriteReview.updated_at,
}

MAX_PAGE_SIZE = 200
EXPORT_LIMIT = 50000
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def _filtered(
    db: DbSession,
    *,
    market: str | None = None,
    region: str | None = None,
    asin: str | None = None,
    keyword: str | None = None,
    ratings: list[int] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    only_vp: bool = False,
    only_image: bool = False,
    only_video: bool = False,
    only_negative: bool = False,
) -> SaQuery:
    """列表 / 统计 / 导出共用的筛选构造，保证三处口径完全一致。"""
    query = db.query(SellerspriteReview)
    if market:
        query = query.filter(SellerspriteReview.market == market)
    else:
        codes = markets_for_region(region)
        if codes:
            query = query.filter(SellerspriteReview.market.in_(codes))
    if asin:
        query = query.filter(SellerspriteReview.asin == asin.strip().upper())
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                SellerspriteReview.title.like(like),
                SellerspriteReview.title_translated.like(like),
                SellerspriteReview.content.like(like),
                SellerspriteReview.content_translated.like(like),
                SellerspriteReview.reviewer_name.like(like),
            )
        )
    if ratings:
        query = query.filter(SellerspriteReview.rating.in_(ratings))
    if only_negative:
        query = query.filter(SellerspriteReview.rating <= 2)
    if date_from:
        query = query.filter(SellerspriteReview.review_date >= date_from)
    if date_to:
        query = query.filter(SellerspriteReview.review_date <= date_to)
    if only_vp:
        query = query.filter(SellerspriteReview.is_vp.is_(True))
    if only_image:
        query = query.filter(SellerspriteReview.image_count > 0)
    if only_video:
        query = query.filter(SellerspriteReview.has_video.is_(True))
    return query


@router.post("/import", response_model=ReviewImportResult, summary="导入卖家精灵评论导出文件")
async def import_reviews(
    db: DbSession,
    user: CurrentUser,
    file: UploadFile = File(..., description="卖家精灵评论导出文件 (.xlsx/.xlsm/.csv)"),
) -> ReviewImportResult:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="文件超过 20MB，请按站点拆分后导入")

    try:
        records, errors = parse_review_upload(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not records and not errors:
        raise HTTPException(status_code=400, detail="文件里没有数据行")

    result = ReviewImportResult(total=len(records), skipped=len(errors), errors=errors[:20])
    if not records:
        return result

    # 站点逐行判定：一个评论文件天然含多个站点，不能像商品那样拒收。
    markets = {record["market"] for record in records if record.get("market")}
    if not markets:
        raise HTTPException(
            status_code=400,
            detail="无法从文件识别站点：数据行里没有可用的亚马逊评论链接",
        )

    blind = [record for record in records if not record.get("market")]
    if blind and len(markets) == 1:
        # 本批站点唯一，个别行链接为空时按同批站点归属，避免丢数据
        only = next(iter(markets))
        for record in blind:
            record["market"] = only
        result.errors.append(f"{len(blind)} 行链接无法识别站点，已按本批唯一站点 {only} 归属")
        result.errors = result.errors[:20]
    elif blind:
        # 多站点 + 该行无链接：没有依据归属，跳过并说明
        result.skipped += len(blind)
        result.errors.append(
            f"{len(blind)} 行链接无法识别站点，且文件包含多个站点无法推断，已跳过"
        )
        result.errors = result.errors[:20]
        records = [record for record in records if record.get("market")]

    # 同批内 (站点, 评论ID) 重复时保留最后一条
    deduped: dict[tuple[str, str], dict] = {}
    for record in records:
        deduped[(record["market"], record["review_id"])] = record

    batch_date = date.today()
    batch = SellerspriteReviewBatch(
        batch_no=_next_review_batch_no(db, batch_date),
        file_name=(file.filename or "")[:255] or None,
        total=len(records),
        operator=user.username,
    )
    db.add(batch)
    db.flush()

    result.batch_no = batch.batch_no
    result.asin_count = len({record["asin"] for record in records})
    result.market_count = len({record["market"] for record in records})

    # 按站点分组批量查已存在的评论（复合唯一键，按站点分桶避免跨站 tuple IN）
    ids_by_market: dict[str, list[str]] = {}
    for market, review_id in deduped:
        ids_by_market.setdefault(market, []).append(review_id)

    existing: dict[tuple[str, str], SellerspriteReview] = {}
    for market, review_ids in ids_by_market.items():
        for start in range(0, len(review_ids), 500):
            chunk = review_ids[start : start + 500]
            rows = (
                db.query(SellerspriteReview)
                .filter(
                    SellerspriteReview.market == market,
                    SellerspriteReview.review_id.in_(chunk),
                )
                .all()
            )
            for row in rows:
                existing[(row.market, row.review_id)] = row

    # first_batch_id 只在新建时写；last_batch_id 每次导入都刷新
    fields = {
        column.name
        for column in SellerspriteReview.__table__.columns
        if column.name
        not in {"id", "market", "review_id", "created_at", "updated_at", "first_batch_id"}
    }
    # 非空列不接受 None：解析层已把计数列归一为 0，这里再挡一层，
    # 否则重复导入走 UPDATE 时没有模型 default 兜底，会直接 500。
    not_null_columns = {
        column.name
        for column in SellerspriteReview.__table__.columns
        if not column.nullable and not column.primary_key
    }

    for (market, review_id), record in deduped.items():
        payload = {
            key: value
            for key, value in record.items()
            if key in fields and not (value is None and key in not_null_columns)
        }
        payload["last_batch_id"] = batch.id
        target = existing.get((market, review_id))
        if target is None:
            db.add(
                SellerspriteReview(
                    market=market,
                    review_id=review_id,
                    first_batch_id=batch.id,
                    **payload,
                )
            )
            result.created += 1
        else:
            for key, value in payload.items():
                setattr(target, key, value)
            result.updated += 1

    batch.created = result.created
    batch.updated = result.updated
    batch.skipped = result.skipped
    batch.asin_count = result.asin_count
    batch.market_count = result.market_count
    db.commit()
    return result


def _next_review_batch_no(db: DbSession, batch_date: date) -> str:
    """批次号 RV-YYYYMMDD-序号，同一天内自增。"""
    prefix = f"RV-{batch_date:%Y%m%d}-"
    count = (
        db.query(func.count(SellerspriteReviewBatch.id))
        .filter(SellerspriteReviewBatch.batch_no.like(f"{prefix}%"))
        .scalar()
        or 0
    )
    while True:
        candidate = f"{prefix}{count + 1:03d}"
        hit = (
            db.query(SellerspriteReviewBatch.id)
            .filter(SellerspriteReviewBatch.batch_no == candidate)
            .first()
        )
        if hit is None:
            return candidate
        count += 1


@router.get("", response_model=ReviewPage, summary="评论列表")
def list_reviews(
    db: DbSession,
    user: CurrentUser,
    market: str | None = None,
    region: str | None = None,
    asin: str | None = None,
    keyword: str | None = None,
    rating: list[int] | None = Query(default=None, description="星级多选：rating=1&rating=2"),
    date_from: date | None = None,
    date_to: date | None = None,
    only_vp: bool = False,
    only_image: bool = False,
    only_video: bool = False,
    only_negative: bool = False,
    order_by: str = "review_date",
    order: str = "desc",
    page: int = 1,
    page_size: int = 50,
) -> ReviewPage:
    query = _filtered(
        db,
        market=market,
        region=region,
        asin=asin,
        keyword=keyword,
        ratings=rating,
        date_from=date_from,
        date_to=date_to,
        only_vp=only_vp,
        only_image=only_image,
        only_video=only_video,
        only_negative=only_negative,
    )

    total = query.count()
    column = SORTABLE.get(order_by, SellerspriteReview.review_date)
    clause = column.desc() if order.lower() != "asc" else column.asc()
    page = max(1, page)
    page_size = min(max(1, page_size), MAX_PAGE_SIZE)

    items = (
        query.order_by(clause, SellerspriteReview.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return ReviewPage(
        items=[ReviewOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=ReviewStats, summary="评论汇总")
def review_stats(
    db: DbSession,
    user: CurrentUser,
    market: str | None = None,
    region: str | None = None,
    asin: str | None = None,
    keyword: str | None = None,
    rating: list[int] | None = Query(default=None),
    date_from: date | None = None,
    date_to: date | None = None,
    only_vp: bool = False,
    only_image: bool = False,
    only_video: bool = False,
    only_negative: bool = False,
) -> ReviewStats:
    query = _filtered(
        db,
        market=market,
        region=region,
        asin=asin,
        keyword=keyword,
        ratings=rating,
        date_from=date_from,
        date_to=date_to,
        only_vp=only_vp,
        only_image=only_image,
        only_video=only_video,
        only_negative=only_negative,
    )

    total = query.count()
    if not total:
        return ReviewStats(total=0, ratings=[])

    avg = query.with_entities(func.avg(SellerspriteReview.rating)).scalar()
    buckets = dict(
        query.with_entities(SellerspriteReview.rating, func.count(SellerspriteReview.id))
        .group_by(SellerspriteReview.rating)
        .all()
    )
    negative = query.filter(SellerspriteReview.rating <= 2).count()

    return ReviewStats(
        total=total,
        avg_rating=round(float(avg), 2) if avg is not None else None,
        negative=negative,
        negative_rate=round(negative / total, 4) if total else 0.0,
        with_image=query.filter(SellerspriteReview.image_count > 0).count(),
        with_video=query.filter(SellerspriteReview.has_video.is_(True)).count(),
        vp=query.filter(SellerspriteReview.is_vp.is_(True)).count(),
        vine=query.filter(SellerspriteReview.is_vine.is_(True)).count(),
        asin_count=query.with_entities(
            func.count(func.distinct(SellerspriteReview.asin))
        ).scalar()
        or 0,
        market_count=query.with_entities(
            func.count(func.distinct(SellerspriteReview.market))
        ).scalar()
        or 0,
        ratings=[
            RatingBucket(rating=star, count=int(buckets.get(star) or 0))
            for star in (5, 4, 3, 2, 1)
        ],
    )


@router.get("/filter-options", response_model=ReviewFilterOptions, summary="筛选候选值")
def review_filter_options(db: DbSession, user: CurrentUser) -> ReviewFilterOptions:
    market_rows = (
        db.query(SellerspriteReview.market, func.count(SellerspriteReview.id))
        .group_by(SellerspriteReview.market)
        .order_by(func.count(SellerspriteReview.id).desc())
        .all()
    )
    asin_rows = (
        db.query(SellerspriteReview.asin, func.count(SellerspriteReview.id))
        .group_by(SellerspriteReview.asin)
        .order_by(func.count(SellerspriteReview.id).desc())
        .limit(500)
        .all()
    )
    bucket_rows = dict(
        db.query(SellerspriteReview.rating, func.count(SellerspriteReview.id))
        .group_by(SellerspriteReview.rating)
        .all()
    )
    total = db.query(func.count(SellerspriteReview.id)).scalar() or 0

    return ReviewFilterOptions(
        markets=[row[0] for row in market_rows],
        market_options=[
            MarketOption(market=row[0], count=int(row[1])) for row in market_rows
        ],
        asins=[
            ReviewAsinOption(asin=row[0], count=int(row[1])) for row in asin_rows
        ],
        ratings=[
            RatingBucket(rating=star, count=int(bucket_rows.get(star) or 0))
            for star in (5, 4, 3, 2, 1)
        ],
        total=total,
    )


@router.get("/export", summary="导出当前筛选结果")
def export_reviews(
    db: DbSession,
    user: CurrentUser,
    market: str | None = None,
    region: str | None = None,
    asin: str | None = None,
    keyword: str | None = None,
    rating: list[int] | None = Query(default=None),
    date_from: date | None = None,
    date_to: date | None = None,
    only_vp: bool = False,
    only_image: bool = False,
    only_video: bool = False,
    only_negative: bool = False,
) -> Response:
    query = _filtered(
        db,
        market=market,
        region=region,
        asin=asin,
        keyword=keyword,
        ratings=rating,
        date_from=date_from,
        date_to=date_to,
        only_vp=only_vp,
        only_image=only_image,
        only_video=only_video,
        only_negative=only_negative,
    )
    rows = (
        query.order_by(SellerspriteReview.review_date.desc())
        .limit(EXPORT_LIMIT)
        .all()
    )
    data = build_review_export(rows)

    scope = market or region_label(region) or "全部站点"
    filename = f"卖家精灵评论_{scope}_{datetime.now():%Y%m%d%H%M}.xlsx"
    return Response(
        content=data,
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"
        },
    )


@router.get("/{item_id}", response_model=ReviewOut, summary="评论详情")
def get_review(item_id: int, db: DbSession, user: CurrentUser) -> ReviewOut:
    item = db.get(SellerspriteReview, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="评论不存在")
    return ReviewOut.model_validate(item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除评论")
def delete_review(item_id: int, db: DbSession, user: CurrentUser) -> None:
    item = db.get(SellerspriteReview, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="评论不存在")
    db.delete(item)
    db.commit()
