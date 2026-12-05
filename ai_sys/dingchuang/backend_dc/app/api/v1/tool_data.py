"""工具数据导入 API：卖家精灵 → 商品查询。

约定：
- 业务唯一键是 (created_at, market, asin)：created_at 为导入日期（只到天），
  三个维度都重复才覆盖更新；不同日期互不影响，保留每日快照；
- 站点只由文件里的亚马逊链接域名判定（商品详情页 → 品牌链接 → 卖家首页），
  一个文件里出现多个站点直接拒收，并提示各站点涉及的 ASIN；不接受人工指定站点；
- 每次导入生成一个批次号（日期-站点-当日序号），批次归属单一站点，只作标识，
  不参与唯一键；
- 币种与商品链接由站点推导后写入，文件里不需要这两列；
- 列表接口做服务端分页，字段多、数据会持续累积。

产品分类：
- 分类存在子表 sellersprite_asin_categories，(market, asin) 唯一，一个 ASIN 一个分类；
- 列表用 LEFT JOIN 把分类带出来（子表唯一键保证 1:1，不放大行数）；
- 分类即新品项目，作废（dropped）的项目不出现在下拉里；
- 改分类走 /{id}/category 与 /categories/batch，不混进主表通用编辑。

手工数据：
- 手工表 datasrc_tool_spr_asin_manual 按 (market, asin) 唯一，存排名/单价/销售额兑底值；
- 展示口径：快照有值优先，为空才取手工值；「无排名/无单价/无销售额」页签 = 两头都空；
- 维护走 /{id}/manual（PUT 保存 / DELETE 清除），全部留空时直接删行。
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import and_, exists, func, or_, select, text

from app.api.deps import CurrentUser, DbSession
from app.api.v1.amazon_project_node import pick_category_link, project_link_map
from app.core.markets import markets_for_region, region_label
from app.models import (
    NewProductProject,
    SellerspriteAsinCategory,
    SellerspriteImportBatch,
    SellerspriteManualData,
    SellerspriteProduct,
)
from app.models.new_product import PROJECT_STATUS_DROPPED
from app.models.tool_data import CATEGORY_SOURCE_BATCH, CATEGORY_SOURCE_MANUAL
from app.schemas.tool_data import (
    CategoryBatchPayload,
    CategoryOption,
    CategorySetPayload,
    CategorySetResult,
    CategorySmallOption,
    FilterOptions,
    ImportResult,
    MarketOption,
    ProductOut,
    ProductPage,
    ProductUpdate,
    ManualDataIn,
)
from app.services.sellersprite import (
    build_export,
    build_product_url,
    build_template,
    group_asins_by_market,
    market_currency,
    parse_upload,
    resolve_record_market,
)

router = APIRouter(prefix="/sellersprite-products", tags=["工具数据导入"])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# 主表 → 分类子表的关联条件（站点 + ASIN）
CATEGORY_JOIN = and_(
    SellerspriteAsinCategory.market == SellerspriteProduct.market,
    SellerspriteAsinCategory.asin == SellerspriteProduct.asin,
)

# 主表 → 手工数据表的关联条件（站点 + ASIN）
MANUAL_JOIN = and_(
    SellerspriteManualData.market == SellerspriteProduct.market,
    SellerspriteManualData.asin == SellerspriteProduct.asin,
)

# 缺数据页签：页签名 →（快照列， 手工列）。两头都为空才算「无」
MISSING_COLUMNS = {
    "rank": (
        SellerspriteProduct.category_small_bsr,
        SellerspriteManualData.category_small_bsr,
    ),
    "price": (SellerspriteProduct.price, SellerspriteManualData.price),
    "revenue": (
        SellerspriteProduct.monthly_revenue,
        SellerspriteManualData.monthly_revenue,
    ),
}

# 排序列的手工兑底：排序按「快照优先、手工补位」后的生效值
MANUAL_FALLBACK_SORT = {
    "category_small_bsr": SellerspriteManualData.category_small_bsr,
    "price": SellerspriteManualData.price,
    "monthly_revenue": SellerspriteManualData.monthly_revenue,
}

DATA_SOURCE_MANUAL = "manual"

SORTABLE = {
    "updated_at": SellerspriteProduct.updated_at,
    "created_at": SellerspriteProduct.created_at,
    "price": SellerspriteProduct.price,
    "child_sales": SellerspriteProduct.child_sales,
    "monthly_sales": SellerspriteProduct.monthly_sales,
    "monthly_revenue": SellerspriteProduct.monthly_revenue,
    "rating": SellerspriteProduct.rating,
    "rating_count": SellerspriteProduct.rating_count,
    "comment_count": SellerspriteProduct.rating_count,
    "category_large_bsr": SellerspriteProduct.category_large_bsr,
    "category_small_bsr": SellerspriteProduct.category_small_bsr,
    "listed_at": SellerspriteProduct.listed_at,
    "seller_count": SellerspriteProduct.seller_count,
    "asin": SellerspriteProduct.asin,
    "category_name": NewProductProject.name,
}


def _sort_clause(column, order: str) -> list:
    """排序规则：空值永远排最后，再按 id 兜底保证分页稳定。"""
    direction = column.asc() if order == "asc" else column.desc()
    return [column.is_(None), direction, SellerspriteProduct.id.asc()]


def _category_scope_ids(db: DbSession, category_id: int) -> list[int]:
    """选中一个分类时要查的范围：它自己 + 它的直接子级。

    分类与「新品项目」共用一套体系、最多两级，所以选父级等于「连同子级一起看」。
    父级本身不挂 ASIN，把子级带进来才不会查出一片空白。
    """
    child_ids = [
        row[0]
        for row in db.query(NewProductProject.id)
        .filter(NewProductProject.parent_id == category_id)
        .all()
    ]
    return [category_id, *child_ids]


def _in_category(category_ids: list[int]):
    """该行是否属于指定分类（用 EXISTS，避免 join 影响计数）。

    correlate 只放主表：外层列表查询本身就 join 了子表，
    不显式指定的话子表会被自动关联掉，导致子查询没有 FROM。
    """
    sub = (
        select(SellerspriteAsinCategory.id)
        .where(
            and_(
                SellerspriteAsinCategory.market == SellerspriteProduct.market,
                SellerspriteAsinCategory.asin == SellerspriteProduct.asin,
                SellerspriteAsinCategory.category_id.in_(category_ids),
            )
        )
        .correlate(SellerspriteProduct)
    )
    return exists(sub)


def _is_uncategorized():
    """该行是否还没有分类。"""
    sub = (
        select(SellerspriteAsinCategory.id)
        .where(
            and_(
                SellerspriteAsinCategory.market == SellerspriteProduct.market,
                SellerspriteAsinCategory.asin == SellerspriteProduct.asin,
                SellerspriteAsinCategory.category_id.isnot(None),
            )
        )
        .correlate(SellerspriteProduct)
    )
    return ~exists(sub)


def _filter_site(query, column, market: str | None, region: str | None):
    """站点 / 区域筛选：传了 market 就是单站点，否则按区域展开成 IN。

    区域只是筛选维度（不落库），未知区域直接 400，避免静默返回全量。
    """
    if market:
        return query.filter(column == market)
    if region:
        codes = markets_for_region(region)
        if not codes:
            raise HTTPException(status_code=400, detail=f"未知站点区域：{region}")
        return query.filter(column.in_(codes))
    return query


def _latest_batch_subquery():
    """每个站点最近一次导入的日期（商品查询「最新批次」口径）。"""
    return (
        select(
            SellerspriteProduct.market.label("market"),
            func.max(SellerspriteProduct.created_at).label("batch_date"),
        )
        .group_by(SellerspriteProduct.market)
        .subquery()
    )


def _time_scope(query, batch_date: date | None):
    """统一时间口径：指定日期就取当天快照，未指定（「最新批次」页签）就每站点各取最近一次导入。

    列表、站点计数、分类计数、未分类计数全部走这里，
    保证侧栏数字与列表 total 永远是同一个口径。
    """
    if batch_date is not None:
        return query.filter(SellerspriteProduct.created_at == batch_date)
    latest = _latest_batch_subquery()
    return query.join(
        latest, latest.c.market == SellerspriteProduct.market
    ).filter(SellerspriteProduct.created_at == latest.c.batch_date)


def _apply_filters(
    query,
    market: str | None,
    keyword: str | None,
    brand: str | None,
    category_large: str | None,
    category_small: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    batch_date: date | None = None,
    category_ids: list[int] | None = None,
    uncategorized: bool = False,
    region: str | None = None,
    uncategorized_small: bool = False,
    missing: str | None = None,
):
    query = _filter_site(query, SellerspriteProduct.market, market, region)
    query = _time_scope(query, batch_date)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                SellerspriteProduct.asin.like(like),
                SellerspriteProduct.title.like(like),
                SellerspriteProduct.brand.like(like),
                SellerspriteProduct.sku.like(like),
            )
        )
    if brand:
        query = query.filter(SellerspriteProduct.brand == brand)
    if category_large:
        query = query.filter(SellerspriteProduct.category_large == category_large)
    if category_small:
        query = query.filter(SellerspriteProduct.category_small == category_small)
    if uncategorized_small:
        # 小类目缺失（类目路径为空）的商品：与「未分类」（新品项目分类）不是同一件事
        query = query.filter(
            or_(
                SellerspriteProduct.category_small.is_(None),
                SellerspriteProduct.category_small == "",
            )
        )
    if category_ids:
        query = query.filter(_in_category(category_ids))
    if uncategorized:
        query = query.filter(_is_uncategorized())
    if min_price is not None:
        query = query.filter(SellerspriteProduct.price >= min_price)
    if max_price is not None:
        query = query.filter(SellerspriteProduct.price <= max_price)
    if missing:
        pair = MISSING_COLUMNS.get(missing)
        if pair is None:
            raise HTTPException(status_code=400, detail=f"未知缺数据筛选：{missing}")
        spr_col, manual_col = pair
        # 快照与手工表两头都为空才算「无」：维护过的不再留在缺数据页签里
        query = query.filter(spr_col.is_(None), manual_col.is_(None))
    return query


def _category_map(
    db: DbSession, pairs: list[tuple[str, str]]
) -> dict[tuple[str, str], str]:
    """批量取 (站点, ASIN) → 分类名，用于导出等不需要分页的场景。"""
    if not pairs:
        return {}
    result: dict[tuple[str, str], str] = {}
    asins = list({asin for _, asin in pairs})
    for start in range(0, len(asins), 500):
        chunk = asins[start : start + 500]
        rows = (
            db.query(
                SellerspriteAsinCategory.market,
                SellerspriteAsinCategory.asin,
                NewProductProject.name,
            )
            .join(
                NewProductProject,
                NewProductProject.id == SellerspriteAsinCategory.category_id,
            )
            .filter(SellerspriteAsinCategory.asin.in_(chunk))
            .all()
        )
        for market, asin, name in rows:
            result[(market, asin)] = name
    return result


def _sort_with_fallback(order_by: str | None, default: str):
    """取排序列；排名/单价/销售额按「快照优先、手工补位」后的生效值排序。"""
    column = SORTABLE.get(order_by or default, SORTABLE[default])
    fallback = MANUAL_FALLBACK_SORT.get(order_by or default)
    return func.coalesce(column, fallback) if fallback is not None else column


@router.get("", response_model=ProductPage, summary="商品查询列表")
def list_products(
    db: DbSession,
    user: CurrentUser,
    market: str | None = None,
    region: str | None = Query(default=None, description="站点区域，如 NA / EU（站点优先于区域）"),
    keyword: str | None = None,
    brand: str | None = None,
    category_large: str | None = None,
    category_small: str | None = None,
    category_id: int | None = Query(default=None, description="产品分类（新品项目 id）"),
    uncategorized: bool = Query(default=False, description="只看未分类"),
    uncategorized_small: bool = Query(default=False, description="只看没有小类目的商品"),
    missing: str | None = Query(
        default=None,
        description="缺数据页签：rank=无排名 / price=无单价 / revenue=无销售额（快照与手工表都空才算）",
    ),
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    batch_date: date | None = None,
    order_by: str = "category_small_bsr",
    order: str = "asc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
) -> ProductPage:
    # 分类/手工两张子表唯一键都是 (market, asin)，1:1，LEFT JOIN 不会放大行数
    query = _apply_filters(
        db.query(
            SellerspriteProduct,
            SellerspriteAsinCategory.category_id,
            NewProductProject.name.label("category_name"),
            SellerspriteManualData,
        )
        .outerjoin(SellerspriteAsinCategory, CATEGORY_JOIN)
        .outerjoin(
            NewProductProject,
            NewProductProject.id == SellerspriteAsinCategory.category_id,
        )
        .outerjoin(SellerspriteManualData, MANUAL_JOIN),
        market,
        keyword,
        brand,
        category_large,
        category_small,
        min_price,
        max_price,
        batch_date,
        category_ids=(
            _category_scope_ids(db, category_id) if category_id is not None else None
        ),
        uncategorized=uncategorized,
        region=region,
        uncategorized_small=uncategorized_small,
        missing=missing,
    )
    total = (
        query.with_entities(func.count(SellerspriteProduct.id)).order_by(None).scalar()
        or 0
    )

    column = _sort_with_fallback(order_by, "category_small_bsr")
    rows = (
        query.order_by(*_sort_clause(column, order))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    # 新口径：项目 × 站点的榜单链接（amz_bsr_link）
    project_links = project_link_map(
        db, [(cat_id, product.market) for product, cat_id, _, _ in rows]
    )
    items: list[ProductOut] = []
    for product, cat_id, cat_name, manual in rows:
        item = ProductOut.model_validate(product)
        item.category_id = cat_id
        item.category_name = cat_name
        # 一个项目在一个站点可能挂多个类目：按 ASIN 自己的类目路径挑一条
        item.category_small_url = pick_category_link(
            project_links.get((cat_id, product.market)), product.category_path
        )
        _apply_manual_fallback(item, manual)
        items.append(item)

    return ProductPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/filter-options", response_model=FilterOptions, summary="筛选候选值")
def filter_options(
    db: DbSession,
    user: CurrentUser,
    market: str | None = None,
    region: str | None = None,
    batch_date: date | None = Query(
        default=None,
        description="日期页签：传了就按该天统计，不传按各站点最新批次（与列表口径一致）",
    ),
) -> FilterOptions:
    def distinct(field):
        query = db.query(field).filter(field.isnot(None), field != "")
        return [
            row[0]
            for row in _filter_site(query, SellerspriteProduct.market, market, region)
            .distinct()
            .order_by(field)
            .limit(500)
            .all()
        ]

    # 站点侧栏：跟着日期页签走，未指定日期时才回落到「每站点最新批次」
    market_rows = (
        _time_scope(
            db.query(
                SellerspriteProduct.market,
                func.count(func.distinct(SellerspriteProduct.asin)),
            ),
            batch_date,
        )
        .group_by(SellerspriteProduct.market)
        .order_by(SellerspriteProduct.market)
        .all()
    )
    market_options = [MarketOption(market=row[0], count=int(row[1])) for row in market_rows]

    # 小类目侧栏：与列表同口径（日期页签 + 站点/区域），按条数降序；
    # 类目名为空的那一堆单独算「未归类」，给一个入口
    small_query = _time_scope(
        db.query(
            SellerspriteProduct.category_small,
            func.count(SellerspriteProduct.id),
        ),
        batch_date,
    )
    small_query = _filter_site(small_query, SellerspriteProduct.market, market, region)
    small_rows = (
        small_query.group_by(SellerspriteProduct.category_small)
        .order_by(func.count(SellerspriteProduct.id).desc())
        .all()
    )
    category_small_options = [
        CategorySmallOption(name=row[0], count=int(row[1])) for row in small_rows if row[0]
    ]
    uncategorized_small_count = sum(int(row[1]) for row in small_rows if not row[0])
    markets = [item.market for item in market_options]
    latest_count = sum(item.count for item in market_options)

    batch_query = db.query(
        SellerspriteProduct.created_at,
        SellerspriteProduct.market,
        func.count(SellerspriteProduct.id),
    )
    batch_query = _filter_site(batch_query, SellerspriteProduct.market, market, region)
    batch_rows = (
        batch_query.group_by(SellerspriteProduct.created_at, SellerspriteProduct.market)
        .order_by(SellerspriteProduct.created_at.desc())
        .limit(200)
        .all()
    )

    # 最近 7 天的日期页签（含今天，倒序），计数随站点筛选变化
    today = date.today()
    start_day = today - timedelta(days=6)
    day_query = db.query(
        SellerspriteProduct.created_at,
        func.count(SellerspriteProduct.id),
    ).filter(SellerspriteProduct.created_at >= start_day)
    day_query = _filter_site(day_query, SellerspriteProduct.market, market, region)
    day_counts = {row[0]: int(row[1]) for row in day_query.group_by(SellerspriteProduct.created_at).all()}
    date_options = [
        {
            "batch_date": (start_day + timedelta(days=offset)).isoformat(),
            "count": day_counts.get(start_day + timedelta(days=offset), 0),
        }
        for offset in range(6, -1, -1)
    ]

    # 产品分类下拉：分类树结构走视图 view_page_asin_catinv_category
    #   （视图内已按 dropped 过滤；动态 count 仍由下方接口按当前筛选实时算，
    #    视图只提供静态树结构，与规格视图同属一组命名对象）。
    # Row 支持属性访问（row.id / row.parent_id），下方构建逻辑无需改动。
    project_rows = db.execute(
        text(
            "SELECT id, name, parent_id, level, sub_type, sort, status, has_children "
            "FROM view_page_asin_catinv_category ORDER BY id"
        )
    ).all()

    # 产品分类计数：分类子表只有「当前归属」没有历史，所以用「该时间维度下的 ASIN」
    # 去关联当前分类，语义是「那天导入的 ASIN 现在归在哪个分类」。
    # 计数用主表行数：同一天同站点同 ASIN 只有一行，等于「站点+ASIN」组合数，
    # 不能只按 asin 去重，否则同 ASIN 在两个站点会少算一条。
    cat_count_query = _time_scope(
        db.query(
            SellerspriteAsinCategory.category_id,
            func.count(SellerspriteProduct.id),
        )
        .join(SellerspriteProduct, CATEGORY_JOIN)
        .filter(SellerspriteAsinCategory.category_id.isnot(None)),
        batch_date,
    )
    cat_count_query = _filter_site(
        cat_count_query, SellerspriteProduct.market, market, region
    )
    cat_counts = {
        int(row[0]): int(row[1])
        for row in cat_count_query.group_by(SellerspriteAsinCategory.category_id).all()
    }
    # 父级计数含子级：父级自己不挂 ASIN，页面上要能看出「这个品类一共多少条」
    children_map: dict[int, list[int]] = {}
    for row in project_rows:
        if row.parent_id:
            children_map.setdefault(row.parent_id, []).append(row.id)
    categories: list[CategoryOption] = [
        CategoryOption(
            id=row.id,
            name=row.name,
            status=row.status,
            count=cat_counts.get(row.id, 0)
            + sum(cat_counts.get(cid, 0) for cid in children_map.get(row.id, [])),
            parent_id=row.parent_id,
            level=row.level or 1,
            has_children=bool(children_map.get(row.id)),
        )
        for row in project_rows
    ]

    # 未分类 ASIN 数：与列表同一时间口径，去重 (market, asin) 后减去子表已打标的
    pair_query = _time_scope(
        db.query(SellerspriteProduct.market, SellerspriteProduct.asin).distinct(),
        batch_date,
    )
    pair_query = _filter_site(pair_query, SellerspriteProduct.market, market, region)
    pairs = pair_query.subquery()
    mapped = (
        db.query(SellerspriteAsinCategory.market, SellerspriteAsinCategory.asin)
        .filter(SellerspriteAsinCategory.category_id.isnot(None))
        .subquery()
    )
    uncategorized_count = (
        db.query(func.count())
        .select_from(
            pairs.outerjoin(
                mapped,
                and_(
                    pairs.c.market == mapped.c.market,
                    pairs.c.asin == mapped.c.asin,
                ),
            )
        )
        .filter(mapped.c.asin.is_(None))
        .scalar()
        or 0
    )

    return FilterOptions(
        date_options=date_options,
        markets=markets,
        market_options=market_options,
        latest_count=latest_count,
        brands=distinct(SellerspriteProduct.brand),
        categories_large=distinct(SellerspriteProduct.category_large),
        categories_small=distinct(SellerspriteProduct.category_small),
        category_small_options=category_small_options,
        uncategorized_small_count=int(uncategorized_small_count),
        categories=categories,
        uncategorized_count=int(uncategorized_count),
        batches=[
            {
                "batch_date": row[0].isoformat(),
                "market": row[1],
                "count": int(row[2]),
            }
            for row in batch_rows
        ],
    )


@router.get("/template", summary="下载导入模板")
def download_template(user: CurrentUser) -> Response:
    content = build_template()
    filename = "卖家精灵商品导入模板.xlsx"
    return Response(
        content=content,
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f"attachment; filename=template.xlsx; filename*=UTF-8''{quote(filename)}"
        },
    )


@router.get("/export", summary="导出当前筛选结果")
def export_products(
    db: DbSession,
    user: CurrentUser,
    market: str | None = None,
    region: str | None = Query(default=None, description="站点区域，如 NA / EU（站点优先于区域）"),
    keyword: str | None = None,
    brand: str | None = None,
    category_large: str | None = None,
    category_small: str | None = None,
    category_id: int | None = Query(default=None, description="产品分类（新品项目 id）"),
    uncategorized: bool = Query(default=False, description="只看未分类"),
    uncategorized_small: bool = Query(default=False, description="只看没有小类目的商品"),
    missing: str | None = Query(
        default=None,
        description="缺数据页签：rank=无排名 / price=无单价 / revenue=无销售额",
    ),
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    batch_date: date | None = None,
    order_by: str = "category_small_bsr",
    order: str = "asc",
) -> Response:
    base = _apply_filters(
        db.query(SellerspriteProduct).outerjoin(SellerspriteManualData, MANUAL_JOIN),
        market,
        keyword,
        brand,
        category_large,
        category_small,
        min_price,
        max_price,
        batch_date,
        category_ids=(
            _category_scope_ids(db, category_id) if category_id is not None else None
        ),
        uncategorized=uncategorized,
        region=region,
        uncategorized_small=uncategorized_small,
        missing=missing,
    )
    column = _sort_with_fallback(order_by, "category_small_bsr")
    if order_by == "category_name":
        # 只有按分类排序时才需要 join，避免无谓开销
        query = base.outerjoin(SellerspriteAsinCategory, CATEGORY_JOIN).outerjoin(
            NewProductProject,
            NewProductProject.id == SellerspriteAsinCategory.category_id,
        )
        rows = query.order_by(*_sort_clause(column, order)).limit(20000).all()
        rows = [row[0] for row in rows]
    else:
        rows = base.order_by(*_sort_clause(column, order)).limit(20000).all()

    cat_map = _category_map(db, [(row.market, row.asin) for row in rows])
    # 导出与页面同口径：快照为空的字段用手工值兑底（只改内存副本，不落库）
    _apply_manual_to_products(db, rows)
    content = build_export(rows, cat_map)
    scope = market or region_label(region) or "全部站点"
    filename = f"卖家精灵商品_{scope}_{datetime.now():%Y%m%d%H%M}.xlsx"
    return Response(
        content=content,
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f"attachment; filename=export.xlsx; filename*=UTF-8''{quote(filename)}"
        },
    )


def _next_batch_no(db: DbSession, batch_date: date, market: str) -> str:
    """批次号：日期-站点-当日序号，同一天同站点的批次依次递增（如 20261106-UK-02）。"""
    used = (
        db.query(func.count(SellerspriteImportBatch.id))
        .filter(
            func.date(SellerspriteImportBatch.created_at) == batch_date,
            SellerspriteImportBatch.market == market,
        )
        .scalar()
        or 0
    )
    return f"{batch_date:%Y%m%d}-{market}-{used + 1:02d}"


def _first_category(value: object) -> object:
    """卖家精灵会把多个类目塞进同一单元格（换行分隔），只取第一个。

    类目列同时用于精确筛选和筛选项去重，存多行值既污染筛选又容易超过列长。
    """
    if not isinstance(value, str):
        return value
    parts = [part.strip() for part in value.replace("\r", "\n").split("\n") if part.strip()]
    return parts[0] if parts else None


def _fit_column(value: object, column) -> object:
    """按数据库列长截断字符串，避免卖家精灵超长文本触发 MySQL 1406。"""
    if not isinstance(value, str):
        return value
    length = getattr(column.type, "length", None)
    if length is None or len(value) <= length:
        return value
    return value[:length]


@router.post("/import", response_model=ImportResult, summary="导入卖家精灵导出文件")
async def import_products(
    db: DbSession,
    user: CurrentUser,
    file: UploadFile = File(..., description="卖家精灵导出文件 (.xlsx/.csv)"),
    category_id: int | None = Form(
        default=None, description="导入后把本批 ASIN 归入该分类（可选，须为子分类）"
    ),
) -> ImportResult:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="文件超过 20MB，请拆分后导入")

    # 先校验分类，避免文件解析完才发现分类不可用
    target_category = (
        _ensure_project(db, category_id) if category_id is not None else None
    )

    try:
        records, errors = parse_upload(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not records and not errors:
        raise HTTPException(status_code=400, detail="文件里没有数据行")

    result = ImportResult(total=len(records), skipped=len(errors), errors=errors[:20])
    if not records:
        return result

    # 站点只由文件里的亚马逊链接决定：逐行按域名判定（详情页 → 品牌页 → 卖家首页）。
    # 不接受人工指定站点，避免「选了英国、链接却是墨西哥」这类越站数据入库。
    grouped = group_asins_by_market(records)
    if not grouped:
        raise HTTPException(
            status_code=400,
            detail="无法从文件识别站点：数据行里没有可用的亚马逊商品链接"
            "（商品详情页链接 / 品牌链接 / 卖家首页），请检查导出文件",
        )
    if len(grouped) > 1:
        detail = "；".join(
            f"{code} 站 {len(asins)} 条（如 {', '.join(asins[:5])}）"
            for code, asins in sorted(grouped.items())
        )
        raise HTTPException(
            status_code=400,
            detail=f"文件里包含多个站点的数据，请按站点拆分后分别导入：{detail}",
        )

    market_code = next(iter(grouped))
    # 个别行三条链接都为空：本批站点唯一，按同批站点归属，避免丢数据
    without_link = [record for record in records if not resolve_record_market(record)]
    if without_link:
        result.errors.append(
            f"{len(without_link)} 行没有可识别的亚马逊链接，已按同批站点 {market_code} 归属"
        )
        result.errors = result.errors[:20]

    # 本次导入的日期：整批共用一个（只到天），
    # 唯一键是 (created_at, market, asin)，三者都相同才覆盖（同一天重复导入即覆盖）。
    batch_date = date.today()
    result.batch_date = batch_date

    # 批次只作标识：记录这批数据来自哪个文件、哪个站点、谁导入的
    batch = SellerspriteImportBatch(
        batch_no=_next_batch_no(db, batch_date, market_code),
        market=market_code,
        file_name=(file.filename or "")[:255] or None,
        total=len(records),
        operator=user.username,
    )
    db.add(batch)
    db.flush()
    result.batch_no = batch.batch_no
    result.market = market_code

    # 同一文件里重复 ASIN 只保留最后一条（同批次内覆盖）
    deduped: dict[str, dict] = {}
    for record in records:
        deduped[record["asin"]] = record

    asins = list(deduped.keys())
    existing: dict[str, SellerspriteProduct] = {}
    for start in range(0, len(asins), 500):
        chunk = asins[start : start + 500]
        rows = (
            db.query(SellerspriteProduct)
            .filter(
                SellerspriteProduct.market == market_code,
                SellerspriteProduct.created_at == batch_date,
                SellerspriteProduct.asin.in_(chunk),
            )
            .all()
        )
        existing.update({row.asin: row for row in rows})

    columns = {
        column.name: column
        for column in SellerspriteProduct.__table__.columns
        if column.name not in {"id", "batch_id", "market", "asin", "created_at", "updated_at"}
    }

    # 币种与商品链接由站点推导，覆盖写入（文件里没有这两列）
    currency = market_currency(market_code)

    for asin, record in deduped.items():
        payload = {}
        for key, value in record.items():
            if key not in columns:
                continue
            if key in {"category_large", "category_small"}:
                value = _first_category(value)
            payload[key] = _fit_column(value, columns[key])
        payload["currency"] = currency
        payload["amazon_url"] = build_product_url(market_code, asin)
        payload["batch_id"] = batch.id
        target = existing.get(asin)
        if target is None:
            db.add(
                SellerspriteProduct(
                    market=market_code, asin=asin, created_at=batch_date, **payload
                )
            )
            result.created += 1
        else:
            for key, value in payload.items():
                setattr(target, key, value)
            result.updated += 1

    result.skipped += len(deduped) - (result.created + result.updated)
    batch.created = result.created
    batch.updated = result.updated
    batch.skipped = result.skipped

    # 导入即归类：把本批全部 ASIN 写到指定分类上（同 ASIN 已有分类则覆盖）。
    # 分类存 (market, asin) 子表，不写主表，所以同一 ASIN 的历史快照一起生效。
    if target_category is not None:
        for asin in deduped:
            _upsert_category(
                db, market_code, asin, target_category.id, CATEGORY_SOURCE_BATCH
            )
        result.category_id = target_category.id
        result.category_name = target_category.name

    db.commit()
    return result


# --- 产品分类 -----------------------------------------------------------


def _category_name(db: DbSession, category_id: int | None) -> str | None:
    if category_id is None:
        return None
    project = db.get(NewProductProject, category_id)
    return project.name if project else None


def _ensure_project(
    db: DbSession, category_id: int, *, allow_parent: bool = False
) -> NewProductProject:
    project = db.get(NewProductProject, category_id)
    if project is None:
        raise HTTPException(
            status_code=404, detail="产品分类不存在，请先到「新品开发 → 新品项目」创建"
        )
    if project.status == PROJECT_STATUS_DROPPED:
        raise HTTPException(status_code=400, detail="该新品项目已作废，不能作为分类")
    if not allow_parent:
        # 父级只做汇总，商品归到父级会让子级统计永远为 0，也无法判断细分构成
        has_child = (
            db.query(NewProductProject.id)
            .filter(NewProductProject.parent_id == project.id)
            .first()
            is not None
        )
        if has_child:
            raise HTTPException(
                status_code=400,
                detail=f"「{project.name}」下还有子分类，商品只能归到子分类（如「{project.name}-双耳结构」）",
            )
    return project


def _upsert_category(
    db: DbSession,
    market: str,
    asin: str,
    category_id: int | None,
    source: str,
) -> None:
    """按 (market, asin) 写分类；category_id 为 None 时删除该行（查询侧即「未分类」）。"""
    row = (
        db.query(SellerspriteAsinCategory)
        .filter(
            SellerspriteAsinCategory.market == market,
            SellerspriteAsinCategory.asin == asin,
        )
        .one_or_none()
    )
    if category_id is None:
        if row is not None:
            db.delete(row)
        return
    if row is None:
        db.add(
            SellerspriteAsinCategory(
                market=market, asin=asin, category_id=category_id, source=source
            )
        )
    else:
        row.category_id = category_id
        row.source = source


@router.post("/categories/batch", response_model=CategorySetResult, summary="批量设置分类")
def batch_set_category(
    payload: CategoryBatchPayload, db: DbSession, user: CurrentUser
) -> CategorySetResult:
    """勾选多行一次归类：已分类的行直接覆盖，category_id 传 null 表示清除。

    同一 ASIN 的多天快照可能同时被选中，按 (market, asin) 去重后只写一次。
    """
    if payload.category_id is not None:
        _ensure_project(db, payload.category_id)
    if not payload.ids:
        raise HTTPException(status_code=400, detail="请先勾选商品")
    pairs = (
        db.query(SellerspriteProduct.market, SellerspriteProduct.asin)
        .filter(SellerspriteProduct.id.in_(payload.ids))
        .distinct()
        .all()
    )
    if not pairs:
        raise HTTPException(status_code=404, detail="勾选的商品不存在")
    for market, asin in pairs:
        _upsert_category(db, market, asin, payload.category_id, CATEGORY_SOURCE_BATCH)
    db.commit()
    return CategorySetResult(
        category_id=payload.category_id,
        category_name=_category_name(db, payload.category_id),
        updated=len(pairs),
    )


@router.patch(
    "/{item_id}/category", response_model=CategorySetResult, summary="设置商品分类"
)
def set_product_category(
    item_id: int, payload: CategorySetPayload, db: DbSession, user: CurrentUser
) -> CategorySetResult:
    """单个打标：分类存子表，按该行的 market+asin 写入，该 ASIN 所有快照同步生效。"""
    item = db.get(SellerspriteProduct, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    if payload.category_id is not None:
        _ensure_project(db, payload.category_id)
    _upsert_category(
        db, item.market, item.asin, payload.category_id, CATEGORY_SOURCE_MANUAL
    )
    db.commit()
    return CategorySetResult(
        market=item.market,
        asin=item.asin,
        category_id=payload.category_id,
        category_name=_category_name(db, payload.category_id),
        updated=1,
    )


def _product_out(db: DbSession, item: SellerspriteProduct) -> ProductOut:
    """出参统一在这里补分类与手工兑底，避免详情/编辑两个接口各写一遍。"""
    out = ProductOut.model_validate(item)
    row = (
        db.query(SellerspriteAsinCategory)
        .filter(
            SellerspriteAsinCategory.market == item.market,
            SellerspriteAsinCategory.asin == item.asin,
        )
        .one_or_none()
    )
    if row is not None:
        out.category_id = row.category_id
        out.category_name = _category_name(db, row.category_id)
    manual = (
        db.query(SellerspriteManualData)
        .filter(
            SellerspriteManualData.market == item.market,
            SellerspriteManualData.asin == item.asin,
        )
        .one_or_none()
    )
    _apply_manual_fallback(out, manual)
    return out


def _manual_map(
    db: DbSession, pairs: list[tuple[str, str]]
) -> dict[tuple[str, str], SellerspriteManualData]:
    """批量取 (站点, ASIN) → 手工数据行，用于导出等不需要 join 出参的场景。"""
    if not pairs:
        return {}
    result: dict[tuple[str, str], SellerspriteManualData] = {}
    asins = list({asin for _, asin in pairs})
    for start in range(0, len(asins), 500):
        chunk = asins[start : start + 500]
        rows = (
            db.query(SellerspriteManualData)
            .filter(SellerspriteManualData.asin.in_(chunk))
            .all()
        )
        for row in rows:
            result[(row.market, row.asin)] = row
    return result


def _apply_manual_to_products(
    db: DbSession, products: list[SellerspriteProduct]
) -> None:
    """导出兑底：快照为空的字段用手工值补上，只改内存副本（expunge 后），不落库。"""
    if not products:
        return
    manual_map = _manual_map(db, [(p.market, p.asin) for p in products])
    for product in products:
        manual = manual_map.get((product.market, product.asin))
        if manual is None:
            continue
        db.expunge(product)
        if product.category_small_bsr is None and manual.category_small_bsr is not None:
            product.category_small_bsr = manual.category_small_bsr
        if product.price is None and manual.price is not None:
            product.price = manual.price
        if product.monthly_revenue is None and manual.monthly_revenue is not None:
            product.monthly_revenue = manual.monthly_revenue


def _apply_manual_fallback(out: ProductOut, manual: SellerspriteManualData | None) -> None:
    """出参兑底：卖家精灵有值优先，快照为空才取手工值；并回显手工原值供弹窗使用。"""
    if manual is None:
        return
    out.manual_category_small_bsr = manual.category_small_bsr
    out.manual_price = float(manual.price) if manual.price is not None else None
    out.manual_monthly_revenue = (
        float(manual.monthly_revenue) if manual.monthly_revenue is not None else None
    )
    out.manual_remark = manual.remark
    out.manual_operator = manual.operator
    out.manual_updated_at = manual.updated_at
    if out.category_small_bsr is None and manual.category_small_bsr is not None:
        out.category_small_bsr = manual.category_small_bsr
        out.rank_source = DATA_SOURCE_MANUAL
    if out.price is None and manual.price is not None:
        out.price = float(manual.price)
        out.price_source = DATA_SOURCE_MANUAL
    if out.monthly_revenue is None and manual.monthly_revenue is not None:
        out.monthly_revenue = float(manual.monthly_revenue)
        out.revenue_source = DATA_SOURCE_MANUAL


# --- 手工数据（排名/单价/销售额兑底） -------------------------------------


@router.put(
    "/{item_id}/manual", response_model=ProductOut, summary="维护手工数据（排名/单价/销售额）"
)
def upsert_manual_data(
    item_id: int, payload: ManualDataIn, db: DbSession, user: CurrentUser
) -> ProductOut:
    """按该行的 market+asin 写入，该 ASIN 所有快照同步生效。

    数值字段传 null 即清除对应手工值；三个值与备注全空时直接删行，
    让「无排名/无单价/无销售额」页签能正确把该 ASIN 算回缺数据。
    """
    item = db.get(SellerspriteProduct, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    row = (
        db.query(SellerspriteManualData)
        .filter(
            SellerspriteManualData.market == item.market,
            SellerspriteManualData.asin == item.asin,
        )
        .one_or_none()
    )
    remark = (payload.remark or "").strip() or None
    empty = (
        payload.category_small_bsr is None
        and payload.price is None
        and payload.monthly_revenue is None
        and remark is None
    )
    if row is not None and empty:
        db.delete(row)
        db.commit()
        return _product_out(db, item)
    if row is None:
        row = SellerspriteManualData(market=item.market, asin=item.asin)
        db.add(row)
    row.category_small_bsr = payload.category_small_bsr
    row.price = payload.price
    row.monthly_revenue = payload.monthly_revenue
    row.remark = remark
    row.operator = user.username
    db.commit()
    db.refresh(row)
    return _product_out(db, item)


@router.delete(
    "/{item_id}/manual",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="清除手工数据",
)
def delete_manual_data(item_id: int, db: DbSession, user: CurrentUser) -> None:
    item = db.get(SellerspriteProduct, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    row = (
        db.query(SellerspriteManualData)
        .filter(
            SellerspriteManualData.market == item.market,
            SellerspriteManualData.asin == item.asin,
        )
        .one_or_none()
    )
    if row is not None:
        db.delete(row)
        db.commit()


@router.get("/{item_id}", response_model=ProductOut, summary="商品详情")
def get_product(item_id: int, db: DbSession, user: CurrentUser) -> ProductOut:
    item = db.get(SellerspriteProduct, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    return _product_out(db, item)


@router.patch("/{item_id}", response_model=ProductOut, summary="编辑商品")
def update_product(
    item_id: int, payload: ProductUpdate, db: DbSession, user: CurrentUser
) -> ProductOut:
    item = db.get(SellerspriteProduct, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return _product_out(db, item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除商品")
def delete_product(item_id: int, db: DbSession, user: CurrentUser) -> None:
    item = db.get(SellerspriteProduct, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    db.delete(item)
    db.commit()
