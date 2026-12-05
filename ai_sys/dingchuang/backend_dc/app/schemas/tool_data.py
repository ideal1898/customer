"""工具数据导入 schema：卖家精灵商品查询。

数值统一用 float 输出，前端直接格式化展示，避免 Decimal 被序列化成字符串。
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProductEditable(BaseModel):
    """除站点与 ASIN 之外的可写字段（新增与编辑共用）。"""

    seq_no: int | None = None
    image_url: str | None = None
    sku: str | None = None
    detail_params: str | None = None
    brand: str | None = None
    brand_url: str | None = None
    title: str | None = None
    title_translated: str | None = None
    highlights: str | None = None
    highlights_translated: str | None = None
    selling_points: str | None = None
    selling_points_translated: str | None = None
    product_url: str | None = None
    main_image_url: str | None = None
    parent_asin: str | None = None
    category_path: str | None = None
    category_large: str | None = None
    category_large_bsr: int | None = None
    category_large_bsr_growth: int | None = None
    category_large_bsr_growth_rate: float | None = None
    category_small: str | None = None
    category_small_bsr: int | None = None
    monthly_sales: int | None = None
    monthly_sales_growth_rate: float | None = None
    monthly_revenue: float | None = None
    child_sales: int | None = None
    child_revenue: float | None = None
    variant_count: int | None = None
    price: float | None = None
    prime_price: float | None = None
    coupon: str | None = None
    qa_count: int | None = None
    rating_count: int | None = None
    monthly_new_rating_count: int | None = None
    rating: float | None = None
    review_rate: float | None = None
    fba_fee: float | None = None
    gross_margin: float | None = None
    grade: str | None = None
    listed_at: date | None = None
    listed_days: int | None = None
    fulfillment: str | None = None
    delivery_days: str | None = None
    prime_delivery_days: str | None = None
    buyer_shipping_fee: float | None = None
    lqs: int | None = None
    seller_count: int | None = None
    buybox_seller: str | None = None
    buybox_type: str | None = None
    seller_location: str | None = None
    seller_info: str | None = None
    seller_url: str | None = None
    is_best_seller: bool = False
    is_amazon_choice: bool = False
    is_cpf: bool = False
    cpf_info: str | None = None
    is_new_release: bool = False
    has_a_plus: bool = False
    has_video: bool = False
    has_sp_ad: bool = False
    has_brand_story: bool = False
    has_brand_ad: bool = False
    has_deal: bool = False
    ac_keyword: str | None = None
    item_weight: str | None = None
    item_weight_converted: str | None = None
    item_size: str | None = None
    item_size_converted: str | None = None
    package_weight: str | None = None
    package_weight_converted: str | None = None
    package_size: str | None = None
    package_size_converted: str | None = None
    package_size_segment: str | None = None


class ProductOut(ProductEditable):
    model_config = ConfigDict(from_attributes=True)

    id: int
    market: str
    asin: str
    currency: str | None = None
    amazon_url: str | None = None
    # 产品分类（来自子表 sellersprite_asin_categories，不是主表字段）
    category_id: int | None = None
    category_name: str | None = None
    # 亚马逊类目榜单链接（amazon_category_links，按 站点+类目路径 匹配；未配为 None）
    category_small_url: str | None = None
    # 生效值来源：null=卖家精灵快照，manual=手工表兜底（快照为空时取手工值）
    rank_source: str | None = None
    price_source: str | None = None
    revenue_source: str | None = None
    # 手工原值与维护记录（维护弹窗回显用，未经 fallback）
    manual_category_small_bsr: int | None = None
    manual_price: float | None = None
    manual_monthly_revenue: float | None = None
    manual_remark: str | None = None
    manual_operator: str | None = None
    manual_updated_at: datetime | None = None
    created_at: date
    updated_at: datetime


class ManualDataIn(BaseModel):
    """手工维护数据：排名/单价/销售额（datasrc_tool_spr_asin_manual）。

    数值字段传 null 表示清除对应手工值；三个值与备注全空时后端直接删行。
    """

    category_small_bsr: int | None = Field(default=None, description="手工排名（小类BSR）")
    price: float | None = Field(default=None, description="手工单价")
    monthly_revenue: float | None = Field(default=None, description="手工月销售额")
    remark: str | None = Field(default=None, max_length=500, description="备注")


class ProductUpdate(ProductEditable):
    """全部字段可选，只提交改动的字段（exclude_unset）。

    注意：分类不在主表，改分类请用 PATCH /sellersprite-products/{id}/category，
    不走这个通用编辑接口，避免把分类写进某一日的快照行。
    """


class CategorySetPayload(BaseModel):
    """给单个 ASIN 设置分类；category_id 传 null 表示清除分类。"""

    category_id: int | None = Field(default=None, description="新品项目 id，null=清除分类")


class CategoryBatchPayload(BaseModel):
    """批量设置分类：ids 是当前页选中的商品行 id，后端按行反查 market+asin 去重。"""

    ids: list[int] = Field(default_factory=list, description="商品行 id 列表")
    category_id: int | None = Field(default=None, description="新品项目 id，null=清除分类")


class CategorySetResult(BaseModel):
    market: str | None = None
    asin: str | None = None
    category_id: int | None = None
    category_name: str | None = None
    updated: int = 0


class CategoryOption(BaseModel):
    """分类下拉项：id/name 来自新品项目，count 为该分类下已打标的 ASIN 数。

    分类体系与「新品开发 → 新品项目」共用，因此存在父子两级：
    父级只做汇总（count 已含子级），ASIN 只能归到子级。
    """

    id: int
    name: str
    status: str | None = None
    count: int = 0
    parent_id: int | None = Field(default=None, description="父级分类 id，顶级为 null")
    level: int = Field(default=1, description="层级：1 父级 / 2 子级")
    has_children: bool = Field(default=False, description="是否还有子级（有子级时不可作为归属）")


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    page_size: int


class ImportResult(BaseModel):
    total: int = Field(default=0, description="文件中的数据行数")
    created: int = 0
    updated: int = 0
    skipped: int = 0
    batch_date: date | None = Field(default=None, description="本次导入的日期")
    batch_no: str | None = Field(default=None, description="本次导入批次号（日期-站点-序号）")
    market: str | None = Field(default=None, description="本次批次站点（由文件链接判定）")
    category_id: int | None = Field(default=None, description="本次导入归入的分类 id")
    category_name: str | None = Field(default=None, description="本次导入归入的分类名")
    errors: list[str] = Field(default_factory=list, description="跳过原因（最多 20 条）")


class MarketOption(BaseModel):
    """站点侧栏项：count 为该站点下按 ASIN 去重后的商品数。"""

    market: str
    count: int = 0


class CategorySmallOption(BaseModel):
    """小类目侧栏项：name 是小类目名（类目路径末级），count 为该类目下的商品数。"""

    name: str
    count: int = 0


class FilterOptions(BaseModel):
    markets: list[str] = Field(default_factory=list)
    market_options: list[MarketOption] = Field(
        default_factory=list,
        description="站点侧栏：[{market, count}]，count 按 ASIN 去重，只算该站点最新批次",
    )
    latest_count: int = Field(
        default=0, description="各站点最新批次的 ASIN 合计，用于「最新批次」页签角标"
    )
    brands: list[str] = Field(default_factory=list)
    categories_large: list[str] = Field(default_factory=list)
    categories_small: list[str] = Field(default_factory=list)
    categories: list[CategoryOption] = Field(
        default_factory=list,
        description="产品分类下拉（来自新品项目，已排除作废项目）",
    )
    uncategorized_count: int = Field(
        default=0, description="该站点下未分类的 ASIN 数（不分批次，用于提示还剩多少没打标）"
    )
    category_small_options: list[CategorySmallOption] = Field(
        default_factory=list,
        description="小类目侧栏：[{name, count}]，按当前站点/区域/日期页签统计，count 降序",
    )
    uncategorized_small_count: int = Field(
        default=0, description="没有小类目的商品数（类目路径缺失，无法归类）"
    )
    batches: list[dict] = Field(
        default_factory=list, description="导入日期列表：[{batch_date, market, count}]"
    )
    date_options: list[dict] = Field(
        default_factory=list,
        description="最近 7 天的日期页签（倒序）：[{batch_date, count}]",
    )


# --- 评论查询 ---------------------------------------------------------------


class ReviewOut(BaseModel):
    """评论明细输出。图片/视频地址在库里是换行分隔的 TEXT，这里拆成数组给前端。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    market: str
    asin: str
    review_id: str
    review_url: str | None = None
    reviewer_name: str | None = None
    reviewer_profile_url: str | None = None
    reviewer_avatar: str | None = None
    country: str | None = None
    rating: float | None = None
    title: str | None = None
    title_translated: str | None = None
    content: str | None = None
    content_translated: str | None = None
    is_vp: bool = False
    is_vine: bool = False
    variation: str | None = None
    size_name: str | None = None
    colour_name: str | None = None
    helpful_count: int = 0
    image_count: int = 0
    image_urls: list[str] = Field(default_factory=list)
    has_video: bool = False
    video_urls: list[str] = Field(default_factory=list)
    influencer_url: str | None = None
    review_date: date | None = None
    first_batch_id: int | None = None
    last_batch_id: int | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("image_urls", "video_urls", mode="before")
    @classmethod
    def _split_urls(cls, value: object) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, str):
            return [item.strip() for item in value.split("\n") if item.strip()]
        return value  # type: ignore[return-value]


class ReviewPage(BaseModel):
    items: list[ReviewOut]
    total: int
    page: int
    page_size: int


class RatingBucket(BaseModel):
    """星级分布桶：1~5 星各多少条。"""

    rating: int
    count: int = 0


class ReviewStats(BaseModel):
    """当前筛选条件下的汇总，用于列表页顶部统计卡。

    口径提示：total 是「已入库评论」条数，不等于商品真实评论总数——
    卖家精灵按星级分档导出（每档上限约 100 条），真实总量看商品表的 rating_count。
    """

    total: int = 0
    avg_rating: float | None = None
    negative: int = Field(default=0, description="1-2 星条数")
    negative_rate: float = Field(default=0.0, description="差评率 = negative / total")
    with_image: int = 0
    with_video: int = 0
    vp: int = 0
    vine: int = 0
    asin_count: int = 0
    market_count: int = 0
    ratings: list[RatingBucket] = Field(default_factory=list)


class ReviewAsinOption(BaseModel):
    asin: str
    count: int = 0


class ReviewFilterOptions(BaseModel):
    markets: list[str] = Field(default_factory=list)
    market_options: list[MarketOption] = Field(
        default_factory=list, description="站点侧栏：[{market, count}]"
    )
    asins: list[ReviewAsinOption] = Field(
        default_factory=list, description="ASIN 候选项（按条数倒序，最多 500 个）"
    )
    ratings: list[RatingBucket] = Field(default_factory=list)
    total: int = Field(default=0, description="当前库内评论总数")


class ReviewImportResult(BaseModel):
    """评论导入结果。

    created/updated 的口径是评论条数：同一文件导第二次应得到 created=0、updated=总数，
    这是验证唯一键 (market, review_id) 与 upsert 是否正确的核心指标。
    """

    total: int = Field(default=0, description="文件中的数据行数")
    created: int = 0
    updated: int = 0
    skipped: int = 0
    batch_no: str | None = Field(default=None, description="批次号（RV-日期-序号）")
    asin_count: int = Field(default=0, description="涉及 ASIN 数")
    market_count: int = Field(default=0, description="涉及站点数")
    errors: list[str] = Field(default_factory=list, description="跳过/兜底说明（最多 20 条）")
