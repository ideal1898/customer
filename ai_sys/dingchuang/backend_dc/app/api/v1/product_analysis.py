"""产品分析 API：硅胶盘容量统计 + 亚马逊站点清单。

口径说明：
- /airfryer-capacity 直接读视图 view_product_airfryer_afliners_spec_count
  （站点 × 空气炸锅容量(升) → ASIN 数；capacity_l 是文本列，'未标注' 表示
   规格表没有容量值）。capacity_l 排序按数值 CAST（'未标注' 排最后）。
  另外两个 LEFT JOIN 聚合子查询带销售额/费用统计（键均为 market+capacity_l，
  capacity 口径与统计视图一致 ROUND(airfryer_qt,2) 文本）：
  sales_total / sales_sample = 卖家精灵今日快照月销售额合计与样本数
    （datasrc_tool_spr_asin.monthly_revenue，站点本地币种——表格每行一个站点，
     行内币种一致；缺值 ASIN 不计入，不影响 asin_count）
  sales_qty_total = 同一口径的月销量合计（datasrc_tool_spr_asin.monthly_sales）
  avg_referral / avg_fulfillment / avg_storage / fee_sample = FBA 费用采集的
    佣金/配送费/仓储费均值与样本数（只取淡季 nonPeak 1-9 月口径；
    无费用数据的站点/容量格返回 NULL，前端显示 '—'）
- /markets 读维表 amz_basic_market_region，带三个覆盖统计：
  asin_count           = 目录快照 view_datasrc_tool_spr_asin_today 的去重 ASIN 数
  fee_asin_count       = FBA 报价表 amz_sc_fba_asin_fee 的去重 ASIN 数
                         （该表站点字段名是 site，与维表 market 对应）
  unlabeled_asin_count = 硅胶盘视图里容量未标注（airfryer_qt IS NULL）的去重 ASIN 数
- /airfryer-liner 空气炸锅内胆统计：站点 × 内胆容量(qt) × 单/双胆 → ASIN 数 + 销售额/费用。
  内胆展开口径：单胆 ASIN（规格表 airfryer_qt2 为空）按 airfryer_qt 出 1 行；
  双胆 ASIN（airfryer_qt2 有值）两个内胆各出 1 行（硅胶盘需分别适配），
  胆数只由规格表 amz_asin_spec.airfryer_qt2 决定（容量分析视图无 qt2 列）。
  聚合键均为 market+capacity_l+basket_type（capacity 口径与容量统计一致
  ROUND(airfryer_qt,2) 文本）。双胆 ASIN 会在两个容量行重复出现，
  跨行加总 ASIN 数/销售额/销量时需按 ASIN 去重。
  数据源：专用视图 view_product_airfryer_afliners_cat7_cost_asin_category
  （与 view_product_airfryer_afliners_cost_asin_category 同构，仅
  WHERE category_id = 7 即「硅胶盘-空气炸锅」；原视图固定 category_id=2 双耳结构，
  不适用于内胆分析）
- /asins ASIN 清单（服务端分页）：主表直接查卖家精灵快照 datasrc_tool_spr_asin
  （WHERE 里内嵌 NOT EXISTS 取每个 (market, asin) 的最新快照，与目录视图同语义），
  LEFT JOIN 硅胶盘视图取容量标注情况（'—'=非硅胶盘目录 ASIN，'未标注'=缺容量值），
  并直接带出弹窗展示字段：图片/标题/品牌/价格/月销量/评分/评分数/小类BSR；
  快照行 id 一并返回（弹窗内「设置产品分类」接口 PATCH /sellersprite-products/{id}/category 要用）；
  可按 capacity 过滤（与统计视图 capacity_l 同口径：ROUND(airfryer_qt,2) 的文本，
  '未标注' = airfryer_qt IS NULL）——容量分析表点 ASIN 数弹窗用；
  另可按 basket 过滤胆数（single=单胆 qt2 为空 / dual=双胆 qt2 有值，
  内胆分析表用；dual 的 capacity 过滤兼容 qt1/qt2 两个内胆）；
  再可按 category 过滤（如 '硅胶盘-空气炸锅'，内胆分析弹窗用），
  此时 s 子查询改读该分类对应的专用视图（见 _CATEGORY_VIEWS）
- /airfryer-capacity 与 /airfryer-liner 均支持 sort_by + sort_order 服务端排序：
  字段 key 走白名单映射（见 _CAP_SORT_FIELDS / _LINER_SORT_FIELDS），
  NULL/'未标注' 恒沉底；不传则沿用上面的默认顺序。
"""

from fastapi import APIRouter, Query
from sqlalchemy import text

from app.api.deps import CurrentUser, DbSession

router = APIRouter(prefix="/product-analysis", tags=["产品分析"])

# 站点组展示顺序（与 amz_basic_market_region 维表初始数据一致）
_REGION_ORDER = ("北美站", "欧洲站", "中东站", "日本站", "澳洲站", "印度站", "新加坡站")

# 内胆分析的数据源分类（容量分析仍走
# view_product_airfryer_afliners_cost_asin_category，那个视图是 category_id=2 双耳结构）
_LINER_CATEGORY = "硅胶盘-空气炸锅"

# 分类 → 专用成本视图映射（与 view_product_airfryer_afliners_cost_asin_category
# 同构，仅 WHERE category_id 不同；新分类的数据源一律「额外建专用视图」
# 而不是在接口 SQL 里动态按 category_name 过滤底层视图）。
# view_product_airfryer_afliners_cat7_cost_asin_category = 硅胶盘-空气炸锅（category_id=7）
_CATEGORY_VIEWS = {
    _LINER_CATEGORY: "view_product_airfryer_afliners_cat7_cost_asin_category",
}

# 内胆分析的数据源视图（内胆分析所有聚合都从这里取，容量/费用口径与双耳结构视图一致）
_LINER_VIEW = _CATEGORY_VIEWS[_LINER_CATEGORY]

# /asins 的分类 (market, asin, 容量) 去重子查询：分类目录视图每 ASIN 有淡旺季两行，
# 先去重再 JOIN，唯一键 uq_spr_asin_category 保证 1:1 不放大行数。
# category 在 _CATEGORY_VIEWS 里时读对应专用视图；未登记的分类返回空集；
# 不传 category = 默认硅胶盘目录视图（双耳结构）。
# 再 LEFT JOIN 规格表 amz_asin_spec 取 airfryer_qt2（第二内胆容量，视图无此列；
# 按 站点+ASIN 唯一，不会放大行数）——胆数过滤用，别名 sp
def _spec_join(category: str | None) -> str:
    view = _CATEGORY_VIEWS.get(category or "", "")
    if view:
        from_clause = f"FROM {view}"
    elif category:
        # 未登记的分类：安全返回空集，不读底层视图
        from_clause = "FROM DUAL WHERE 1 = 0"
    else:
        from_clause = "FROM view_product_airfryer_afliners_cost_asin_category"
    return f"""
        LEFT JOIN (
            SELECT DISTINCT market, asin, airfryer_qt
            {from_clause}
        ) s ON s.market = d.market AND s.asin = d.asin
        LEFT JOIN amz_asin_spec sp ON sp.market = d.market AND sp.asin = d.asin"""

# 旧常量名保留为双耳结构版（无分类过滤），避免其他引用点遗漏
_SPEC_JOIN = _spec_join(None)

# 容量统计口径文本（与 view_product_airfryer_afliners_spec_count 的 capacity_l 一致）
_CAP_TEXT = "IFNULL(CAST(ROUND(airfryer_qt, 2) AS CHAR), '未标注')"

# 销售额聚合：硅胶盘 (market, capacity_l) → 今日快照月销售额合计 + 样本数。
# 快照视图每 (market, asin) 唯一（已验证无重复），按 created_at 回表取 monthly_revenue
_SALES_JOIN = """
        LEFT JOIN (
            SELECT c.market,
                   IFNULL(CAST(ROUND(c.airfryer_qt, 2) AS CHAR), '未标注') AS capacity_l,
                   SUM(a.monthly_revenue) AS sales_total,
                   COUNT(a.monthly_revenue) AS sales_sample,
                   SUM(a.monthly_sales) AS sales_qty_total,
                   COUNT(a.monthly_sales) AS sales_qty_sample
            FROM (
                SELECT DISTINCT market, asin, airfryer_qt
                FROM view_product_airfryer_afliners_cost_asin_category
            ) c
            JOIN view_datasrc_tool_spr_asin_today d
              ON d.market = c.market AND d.asin = c.asin
            JOIN datasrc_tool_spr_asin a
              ON a.market = d.market AND a.asin = d.asin AND a.created_at = d.created_at
            GROUP BY c.market, capacity_l
        ) sales ON sales.market = base.market AND sales.capacity_l = base.capacity_l
"""

# 费用聚合：淡季 nonPeak 口径，硅胶盘 (market, capacity_l) → 佣金/配送费/仓储费均值 + 样本数
_FEE_JOIN = """
        LEFT JOIN (
            SELECT market,
                   {cap} AS capacity_l,
                   AVG(sc_fee_referral) AS avg_referral,
                   AVG(sc_fee_fulfillment) AS avg_fulfillment,
                   AVG(sc_fee_storage) AS avg_storage,
                   COUNT(sc_fee_referral) AS fee_sample
            FROM view_product_airfryer_afliners_cost_asin_category
            WHERE season_code = 'nonPeak'
            GROUP BY market, capacity_l
        ) fee ON fee.market = base.market AND fee.capacity_l = base.capacity_l
""".format(cap=_CAP_TEXT)

# 最新快照条件（与 view_datasrc_tool_spr_asin_today 同语义，直接内嵌在主查询里，
# 一次查询同时拿到最新快照的全部展示字段，避免视图列不全再 JOIN 一次）
_LATEST_COND = """
        NOT EXISTS (
            SELECT 1 FROM datasrc_tool_spr_asin d2
            WHERE d2.market = d.market AND d2.asin = d.asin
              AND d2.created_at > d.created_at
        )"""


def _fetch_rows(db: DbSession, sql: str, params: dict) -> list[dict]:
    result = db.execute(text(sql), params)
    return [dict(row._mapping) for row in result]


# ---------------------------------------------------------------------------
# 表格列排序：前端列设置传字段 key + asc/desc，表达式全部在此硬编码白名单，
# 杜绝 SQL 注入（前端无法传任意列名/方向）。
# kind 决定"无值沉底"策略，保证升序降序都不会把 NULL/'未标注' 顶到前面：
#   num    → (expr IS NULL) ASC, expr {方向}
#   cap    → ('未标注') ASC, CAST(expr AS DECIMAL) {方向}（容量文本按数值排）
#   basket → FIELD(expr, '单胆', '双胆') {方向}
#   text   → expr {方向}
# 命中白名单时，主排序键在前，原默认顺序作为稳定的次级排序（同值行不跳动）。
# ---------------------------------------------------------------------------
_CAP_SORT_FIELDS: dict[str, tuple[str, str]] = {
    "site": ("base.market", "text"),
    "capacity": ("base.capacity_l", "cap"),
    "asin_count": ("base.asin_count", "num"),
    "sales_total": ("sales.sales_total", "num"),
    "sales_qty_total": ("sales.sales_qty_total", "num"),
    "avg_referral": ("fee.avg_referral", "num"),
    "avg_fulfillment": ("fee.avg_fulfillment", "num"),
    "avg_storage": ("fee.avg_storage", "num"),
    "samples": ("sales.sales_sample", "num"),
}

_LINER_SORT_FIELDS: dict[str, tuple[str, str]] = {
    "site": ("c.market", "text"),
    "capacity": ("c.capacity_l", "cap"),
    "basket": ("c.basket_type", "basket"),
    "asin_count": ("c.asin_count", "num"),
    "sales_total": ("s.sales_total", "num"),
    "sales_qty_total": ("s.sales_qty_total", "num"),
    "avg_referral": ("f.avg_referral", "num"),
    "avg_fulfillment": ("f.avg_fulfillment", "num"),
    "avg_storage": ("f.avg_storage", "num"),
    "samples": ("s.sales_sample", "num"),
}


def _order_by_clause(
    sort_by: str | None,
    sort_order: str | None,
    fields: dict[str, tuple[str, str]],
    default_sql: str,
) -> str:
    """生成 ORDER BY 内容（不含 ORDER BY 关键字）。

    未命中白名单 / 未传 → 原样返回 default_sql，行为与改动前完全一致；
    命中 → 主排序键（无值沉底 + 升降序）+ 原默认顺序做稳定次级排序。
    """
    hit = fields.get(sort_by or "")
    if not hit:
        return default_sql
    expr, kind = hit
    direction = "DESC" if sort_order == "desc" else "ASC"
    if kind == "cap":
        primary = f"({expr} = '未标注') ASC, CAST({expr} AS DECIMAL(10, 2)) {direction}"
    elif kind == "num":
        primary = f"({expr} IS NULL) ASC, {expr} {direction}"
    elif kind == "basket":
        primary = f"FIELD({expr}, '单胆', '双胆') {direction}"
    else:
        primary = f"{expr} {direction}"
    return f"{primary}, {default_sql}"


@router.get("/airfryer-capacity", summary="硅胶盘容量统计：站点×容量(升)→ASIN数+销售额/FBA费用")
def airfryer_capacity(
    db: DbSession,
    _: CurrentUser,
    region: str | None = Query(default=None, description="站点组名称，如 北美站；空=全部"),
    market: str | None = Query(default=None, description="站点代码，如 US；空=全部"),
    sort_by: str | None = Query(
        default=None,
        description="排序列 key（site/capacity/asin_count/sales_total/sales_qty_total/avg_referral/avg_fulfillment/avg_storage/samples）；空=默认顺序",
    ),
    sort_order: str | None = Query(default=None, description="排序方向 asc/desc；空=asc"),
) -> dict:
    order = ", ".join(f"'{name}'" for name in _REGION_ORDER)
    default_order = (
        f"FIELD(base.region_name, {order}), "
        "(base.capacity_l = '未标注'), "
        "CAST(base.capacity_l AS DECIMAL(10, 2)), base.market"
    )
    order_by = _order_by_clause(sort_by, sort_order, _CAP_SORT_FIELDS, default_order)
    rows = _fetch_rows(
        db,
        f"""
        SELECT base.market, base.country_cn, base.region_name, base.capacity_l,
               base.asin_count,
               sales.sales_total, sales.sales_sample,
               sales.sales_qty_total, sales.sales_qty_sample,
               fee.avg_referral, fee.avg_fulfillment, fee.avg_storage, fee.fee_sample
        FROM view_product_airfryer_afliners_spec_count base
        {_SALES_JOIN}
        {_FEE_JOIN}
        WHERE (:region IS NULL OR base.region_name = :region)
          AND (:market IS NULL OR base.market = :market)
        ORDER BY {order_by}
        """,
        {"region": region, "market": market},
    )
    return {"rows": rows}


@router.get(
    "/airfryer-liner",
    summary="空气炸锅内胆统计：站点×内胆容量(qt)×单/双胆→ASIN数+销售额/FBA费用",
)
def airfryer_liner(
    db: DbSession,
    _: CurrentUser,
    region: str | None = Query(default=None, description="站点组名称，如 北美站；空=全部"),
    market: str | None = Query(default=None, description="站点代码，如 US；空=全部"),
    sort_by: str | None = Query(
        default=None,
        description="排序列 key（site/capacity/basket/asin_count/sales_total/sales_qty_total/avg_referral/avg_fulfillment/avg_storage/samples）；空=默认顺序",
    ),
    sort_order: str | None = Query(default=None, description="排序方向 asc/desc；空=asc"),
) -> dict:
    order = ", ".join(f"'{name}'" for name in _REGION_ORDER)
    default_order = (
        f"FIELD(c.region_name, {order}), "
        "c.market, "
        "(c.capacity_l = '未标注'), "
        "CAST(c.capacity_l AS DECIMAL(10, 2)), "
        "FIELD(c.basket_type, '单胆', '双胆')"
    )
    order_by = _order_by_clause(sort_by, sort_order, _LINER_SORT_FIELDS, default_order)
    rows = _fetch_rows(
        db,
        f"""
        WITH base_spec AS (
            -- 每个 (market, asin) 一行：分类「硅胶盘-空气炸锅」容量1 + 规格表容量2
            SELECT v.market, v.asin, v.airfryer_qt, sp.airfryer_qt2
            FROM (
                SELECT DISTINCT market, asin, airfryer_qt
                FROM {_LINER_VIEW}
            ) v
            LEFT JOIN amz_asin_spec sp ON sp.market = v.market AND sp.asin = v.asin
        ),
        liner AS (
            -- 内胆展开：单胆 1 行；双胆两个内胆各 1 行（qt1=qt2 时靠外层 DISTINCT 去重）
            SELECT market, asin, airfryer_qt AS cap_qt, '单胆' AS basket_type
            FROM base_spec WHERE airfryer_qt2 IS NULL
            UNION ALL
            SELECT market, asin, airfryer_qt, '双胆'
            FROM base_spec WHERE airfryer_qt2 IS NOT NULL
            UNION ALL
            SELECT market, asin, airfryer_qt2, '双胆'
            FROM base_spec WHERE airfryer_qt2 IS NOT NULL
        ),
        cnt AS (
            SELECT l.market, r.region_name, r.country_cn,
                   IFNULL(CAST(ROUND(l.cap_qt, 2) AS CHAR), '未标注') AS capacity_l,
                   l.basket_type,
                   COUNT(DISTINCT l.asin) AS asin_count
            FROM liner l
            JOIN amz_basic_market_region r ON r.market = l.market
            GROUP BY l.market, r.region_name, r.country_cn, capacity_l, l.basket_type
        ),
        sales AS (
            SELECT s.market, s.capacity_l, s.basket_type,
                   SUM(a.monthly_revenue) AS sales_total,
                   COUNT(a.monthly_revenue) AS sales_sample,
                   SUM(a.monthly_sales) AS sales_qty_total,
                   COUNT(a.monthly_sales) AS sales_qty_sample
            FROM (
                SELECT DISTINCT l.market, l.asin,
                       IFNULL(CAST(ROUND(l.cap_qt, 2) AS CHAR), '未标注') AS capacity_l,
                       l.basket_type
                FROM liner l
            ) s
            JOIN view_datasrc_tool_spr_asin_today d
              ON d.market = s.market AND d.asin = s.asin
            JOIN datasrc_tool_spr_asin a
              ON a.market = d.market AND a.asin = d.asin AND a.created_at = d.created_at
            GROUP BY s.market, s.capacity_l, s.basket_type
        ),
        fee AS (
            SELECT market, capacity_l, basket_type,
                   AVG(sc_fee_referral) AS avg_referral,
                   AVG(sc_fee_fulfillment) AS avg_fulfillment,
                   AVG(sc_fee_storage) AS avg_storage,
                   COUNT(sc_fee_referral) AS fee_sample
            FROM (
                SELECT DISTINCT l.market, l.asin,
                       IFNULL(CAST(ROUND(l.cap_qt, 2) AS CHAR), '未标注') AS capacity_l,
                       l.basket_type,
                       f.sc_fee_referral, f.sc_fee_fulfillment, f.sc_fee_storage
                FROM liner l
                JOIN {_LINER_VIEW} f
                  ON f.market = l.market AND f.asin = l.asin AND f.season_code = 'nonPeak'
            ) x
            GROUP BY market, capacity_l, basket_type
        )
        SELECT c.market, c.country_cn, c.region_name, c.capacity_l, c.basket_type,
               c.asin_count,
               s.sales_total, s.sales_sample, s.sales_qty_total, s.sales_qty_sample,
               f.avg_referral, f.avg_fulfillment, f.avg_storage, f.fee_sample
        FROM cnt c
        LEFT JOIN sales s
          ON s.market = c.market AND s.capacity_l = c.capacity_l
         AND s.basket_type = c.basket_type
        LEFT JOIN fee f
          ON f.market = c.market AND f.capacity_l = c.capacity_l
         AND f.basket_type = c.basket_type
        WHERE (:region IS NULL OR c.region_name = :region)
          AND (:market IS NULL OR c.market = :market)
        ORDER BY {order_by}
        """,
        {"region": region, "market": market},
    )
    return {"rows": rows}


@router.get("/markets", summary="站点清单：区域分组 + ASIN/FBA报价覆盖数")
def market_regions(
    db: DbSession,
    _: CurrentUser,
    include_inactive: bool = Query(default=False, description="是否包含停用站点"),
) -> dict:
    order = ", ".join(f"'{name}'" for name in _REGION_ORDER)
    rows = _fetch_rows(
        db,
        f"""
        SELECT r.market, r.region_name, r.country_cn, r.currency, r.sort,
               COALESCE(s.asin_count, 0) AS asin_count,
               COALESCE(f.fee_asin_count, 0) AS fee_asin_count,
               COALESCE(u.unlabeled_asin_count, 0) AS unlabeled_asin_count
        FROM amz_basic_market_region r
        LEFT JOIN (
            SELECT market, COUNT(DISTINCT asin) AS asin_count
            FROM view_datasrc_tool_spr_asin_today
            GROUP BY market
        ) s ON s.market = r.market
        LEFT JOIN (
            SELECT site, COUNT(DISTINCT asin) AS fee_asin_count
            FROM amz_sc_fba_asin_fee
            GROUP BY site
        ) f ON f.site = r.market
        LEFT JOIN (
            SELECT market, COUNT(DISTINCT asin) AS unlabeled_asin_count
            FROM view_product_airfryer_afliners_cost_asin_category
            WHERE airfryer_qt IS NULL
            GROUP BY market
        ) u ON u.market = r.market
        WHERE (:include_inactive = 0 OR r.is_active = 1)
        ORDER BY FIELD(r.region_name, {order}), r.sort, r.market
        """,
        {"include_inactive": 1 if include_inactive else 0},
    )
    return {"rows": rows}


@router.get("/asins", summary="ASIN 清单（可按站点/容量过滤，服务端分页）")
def product_asins(
    db: DbSession,
    _: CurrentUser,
    market: str = Query(description="站点代码，如 US"),
    unlabeled: bool = Query(default=False, description="只看容量未标注的硅胶盘 ASIN"),
    capacity: str | None = Query(
        default=None,
        description="容量值文本，如 8.52 或 '未标注'；与容量统计视图 capacity_l 同口径",
    ),
    basket: str | None = Query(
        default=None,
        description="胆数过滤：single=单胆(容量2为空) / dual=双胆(容量2有值)；空=不过滤",
    ),
    category: str | None = Query(
        default=None,
        description="分类名过滤（如 '硅胶盘-空气炸锅'）；空=默认硅胶盘目录视图（双耳结构）",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    params: dict = {
        "market": market,
        "limit": page_size,
        "offset": (page - 1) * page_size,
    }
    conds = ["d.market = :market", _LATEST_COND]
    spec_join = _spec_join(category)
    is_dual = basket == "dual"
    is_single = basket == "single"
    if basket not in (None, "single", "dual"):
        conds.append("1 = 0")  # 非法胆数参数直接返回空
    if unlabeled or capacity == "未标注":
        # 硅胶盘目录 ASIN 但缺容量值；dual 时还要有容量2（双胆的未标注行来自容量1为空）
        if is_dual:
            conds.append(
                "s.asin IS NOT NULL AND sp.airfryer_qt2 IS NOT NULL AND s.airfryer_qt IS NULL"
            )
        elif is_single:
            conds.append(
                "s.asin IS NOT NULL AND sp.airfryer_qt2 IS NULL AND s.airfryer_qt IS NULL"
            )
        else:
            conds.append("s.asin IS NOT NULL AND s.airfryer_qt IS NULL")
    elif capacity:
        # 与统计视图 capacity_l 同口径：ROUND(airfryer_qt, 2) 的文本；
        # dual 的容量行可能来自容量1或容量2，两个都匹配
        if is_dual:
            conds.append(
                "sp.airfryer_qt2 IS NOT NULL AND ("
                "(s.airfryer_qt IS NOT NULL AND CAST(ROUND(s.airfryer_qt, 2) AS CHAR) = :capacity)"
                " OR CAST(ROUND(sp.airfryer_qt2, 2) AS CHAR) = :capacity)"
            )
        elif is_single:
            conds.append(
                "sp.airfryer_qt2 IS NULL AND s.airfryer_qt IS NOT NULL "
                "AND CAST(ROUND(s.airfryer_qt, 2) AS CHAR) = :capacity"
            )
        else:
            conds.append(
                "s.airfryer_qt IS NOT NULL AND CAST(ROUND(s.airfryer_qt, 2) AS CHAR) = :capacity"
            )
        params["capacity"] = capacity
    where = "WHERE " + " AND ".join(conds)
    total = db.execute(
        text(
            f"""
            SELECT COUNT(*)
            FROM datasrc_tool_spr_asin d
            {spec_join}
            {where}
            """
        ),
        params,
    ).scalar()
    rows = _fetch_rows(
        db,
        f"""
        SELECT d.id,
               d.market,
               d.asin,
               d.image_url,
               d.amazon_url,
               d.title,
               d.brand,
               d.price,
               d.currency,
               d.monthly_sales,
               d.rating,
               d.rating_count,
               d.category_small_bsr,
               CASE
                 WHEN s.asin IS NULL THEN '—'
                 WHEN s.airfryer_qt IS NULL THEN '未标注'
                 ELSE CAST(ROUND(s.airfryer_qt, 2) AS CHAR)
               END AS capacity_note
        FROM datasrc_tool_spr_asin d
        {spec_join}
        {where}
        ORDER BY d.category_small_bsr IS NULL, d.category_small_bsr, d.asin
        LIMIT :limit OFFSET :offset
        """,
        params,
    )
    return {"rows": rows, "total": int(total or 0), "page": page, "page_size": page_size}
