"""新品开发 Pydantic 模式：新品项目 / 新品关键词 / 国内产品库 / 评论分析。"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.tool_data import CategorySmallOption, ProductOut

ProjectStatus = Literal["draft", "researching", "approved", "launched", "dropped"]
ProjectSubType = Literal["form", "scene", "spec"]
DomesticStatus = Literal["candidate", "sampling", "selected", "dropped"]
Sentiment = Literal["positive", "neutral", "negative"]
PainTag = Literal[
    "quality", "size", "packaging", "logistics", "description", "price", "service", "other"
]
KeywordSource = Literal["aba", "manual", "tool"]


# --- 新品项目 -----------------------------------------------------------


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    parent_id: int | None = None
    parent_name: str | None = None
    level: int = 1
    sub_type: ProjectSubType | None = None
    sort: int = 0
    status: ProjectStatus
    remark: str | None = None
    created_at: datetime
    updated_at: datetime
    # 由接口按父子关系回填，前端据此决定是否显示展开箭头
    has_children: bool = False
    child_count: int = 0


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128, description="新品名称")
    parent_id: int | None = Field(default=None, description="父级项目 id，为空表示顶级")
    sub_type: ProjectSubType | None = Field(default=None, description="子级类型")
    sort: int = Field(default=0, description="同级排序")
    status: ProjectStatus = "draft"
    remark: str | None = Field(default=None, max_length=500)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    parent_id: int | None = Field(default=None, description="父级项目 id，传 null 表示提升为顶级")
    sub_type: ProjectSubType | None = None
    sort: int | None = None
    status: ProjectStatus | None = None
    remark: str | None = Field(default=None, max_length=500)


class ProjectImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    file_name: str
    stored_path: str
    file_size: int
    content_type: str | None = None
    sort_order: int = 0
    is_cover: bool = False
    uploaded_by: int | None = None
    created_at: datetime


class ProjectImageUpdate(BaseModel):
    is_cover: bool | None = None
    sort_order: int | None = Field(default=None, ge=0)


class ProjectScopeStat(BaseModel):
    """父级汇总口径说明：告诉前端这次返回的是本级还是含子级。"""

    project_id: int
    include_children: bool
    scope_ids: list[int]
    child_count: int


# --- 新品关键词 ---------------------------------------------------------


class KeywordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None = None
    project_name: str | None = None
    keyword: str
    market: str
    search_volume: int | None = None
    competition: int | None = None
    cpc: Decimal | None = None
    conversion_rate: Decimal | None = None
    relevance: int | None = None
    source: KeywordSource
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class KeywordCreate(BaseModel):
    project_id: int | None = None
    keyword: str = Field(min_length=1, max_length=160)
    market: str = Field(default="US", max_length=16)
    search_volume: int | None = Field(default=None, ge=0)
    competition: int | None = Field(default=None, ge=0)
    cpc: Decimal | None = Field(default=None, ge=0)
    conversion_rate: Decimal | None = Field(default=None, ge=0)
    relevance: int | None = Field(default=None, ge=1, le=5)
    source: KeywordSource = "manual"
    remark: str | None = Field(default=None, max_length=500)


class KeywordUpdate(BaseModel):
    project_id: int | None = None
    keyword: str | None = Field(default=None, min_length=1, max_length=160)
    market: str | None = Field(default=None, max_length=16)
    search_volume: int | None = Field(default=None, ge=0)
    competition: int | None = Field(default=None, ge=0)
    cpc: Decimal | None = Field(default=None, ge=0)
    conversion_rate: Decimal | None = Field(default=None, ge=0)
    relevance: int | None = Field(default=None, ge=1, le=5)
    source: KeywordSource | None = None
    remark: str | None = Field(default=None, max_length=500)


# --- 国内产品库 ---------------------------------------------------------


class DomesticProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None = None
    project_name: str | None = None
    name: str
    spec: str | None = None
    length_cm: Decimal | None = None
    width_cm: Decimal | None = None
    height_cm: Decimal | None = None
    weight_g: Decimal | None = None
    size_text: str | None = None
    price: Decimal
    moq: int | None = None
    supplier_name: str | None = None
    supplier_url: str | None = None
    supplier_contact: str | None = None
    image_url: str | None = None
    # 由后端从 supplier_url 解析填充，前端只读
    source_platform: str | None = None
    source_item_id: str | None = None
    platform_label: str | None = None
    status: DomesticStatus
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class DomesticProductCreate(BaseModel):
    project_id: int | None = None
    name: str = Field(min_length=1, max_length=160)
    spec: str | None = Field(default=None, max_length=120)
    length_cm: Decimal | None = Field(default=None, ge=0, description="单产品长 cm")
    width_cm: Decimal | None = Field(default=None, ge=0, description="单产品宽 cm")
    height_cm: Decimal | None = Field(default=None, ge=0, description="单产品高 cm")
    weight_g: Decimal | None = Field(default=None, ge=0, description="单件重量 g")
    price: Decimal = Field(default=Decimal("0"), ge=0)
    moq: int | None = Field(default=None, ge=0)
    supplier_name: str | None = Field(default=None, max_length=160)
    supplier_url: str | None = Field(default=None, max_length=500)
    supplier_contact: str | None = Field(default=None, max_length=120)
    image_url: str | None = Field(default=None, max_length=500)
    status: DomesticStatus = "candidate"
    remark: str | None = Field(default=None, max_length=500)


class DomesticProductUpdate(BaseModel):
    project_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=160)
    spec: str | None = Field(default=None, max_length=120)
    length_cm: Decimal | None = Field(default=None, ge=0, description="单产品长 cm")
    width_cm: Decimal | None = Field(default=None, ge=0, description="单产品宽 cm")
    height_cm: Decimal | None = Field(default=None, ge=0, description="单产品高 cm")
    weight_g: Decimal | None = Field(default=None, ge=0, description="单件重量 g")
    price: Decimal | None = Field(default=None, ge=0)
    moq: int | None = Field(default=None, ge=0)
    supplier_name: str | None = Field(default=None, max_length=160)
    supplier_url: str | None = Field(default=None, max_length=500)
    supplier_contact: str | None = Field(default=None, max_length=120)
    image_url: str | None = Field(default=None, max_length=500)
    status: DomesticStatus | None = None
    remark: str | None = Field(default=None, max_length=500)


# --- 评论分析 -----------------------------------------------------------


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None = None
    project_name: str | None = None
    asin: str | None = None
    market: str
    rating: int
    title: str | None = None
    content: str | None = None
    review_date: date | None = None
    verified: bool
    helpful_votes: int
    sentiment: Sentiment
    pain_tag: PainTag | None = None
    remark: str | None = None
    created_at: datetime


class ReviewCreate(BaseModel):
    project_id: int | None = None
    asin: str | None = Field(default=None, max_length=20)
    market: str = Field(default="US", max_length=16)
    rating: int = Field(default=5, ge=1, le=5)
    title: str | None = Field(default=None, max_length=255)
    content: str | None = None
    review_date: date | None = None
    verified: bool = False
    helpful_votes: int = Field(default=0, ge=0)
    sentiment: Sentiment = "neutral"
    pain_tag: PainTag | None = None
    remark: str | None = Field(default=None, max_length=500)


class ReviewUpdate(BaseModel):
    project_id: int | None = None
    asin: str | None = Field(default=None, max_length=20)
    market: str | None = Field(default=None, max_length=16)
    rating: int | None = Field(default=None, ge=1, le=5)
    title: str | None = Field(default=None, max_length=255)
    content: str | None = None
    review_date: date | None = None
    verified: bool | None = None
    helpful_votes: int | None = Field(default=None, ge=0)
    sentiment: Sentiment | None = None
    pain_tag: PainTag | None = None
    remark: str | None = Field(default=None, max_length=500)


class PainTagStat(BaseModel):
    tag: str
    count: int


class ReviewStats(BaseModel):
    total: int
    avg_rating: float
    positive: int
    neutral: int
    negative: int
    positive_rate: float
    pain_tags: list[PainTagStat] = Field(default_factory=list)


class ProjectReviewSummary(BaseModel):
    """按新品（项目）聚合的评论分析行。"""

    project_id: int | None = None
    project_name: str | None = None
    total: int
    avg_rating: float
    positive: int
    neutral: int
    negative: int
    positive_rate: float
    asin_count: int
    pain_tags: list[PainTagStat] = Field(default_factory=list)
    last_review_date: date | None = None


# --- 销量分析 -----------------------------------------------------------


class SalesAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None = None
    project_name: str | None = None
    asin: str
    market: str
    category_large_name: str | None = None
    category_large_rank: int | None = None
    category_small_name: str | None = None
    category_small_rank: int | None = None
    seller_sprite_sales: int | None = None
    url: str | None = None
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class SalesAnalysisCreate(BaseModel):
    project_id: int | None = None
    asin: str = Field(min_length=10, max_length=20)
    market: str = Field(default="US", max_length=16)
    category_large_name: str | None = Field(default=None, max_length=120)
    category_large_rank: int | None = Field(default=None, ge=0)
    category_small_name: str | None = Field(default=None, max_length=120)
    category_small_rank: int | None = Field(default=None, ge=0)
    seller_sprite_sales: int | None = Field(default=None, ge=0)
    remark: str | None = Field(default=None, max_length=500)


class SalesAnalysisUpdate(BaseModel):
    project_id: int | None = None
    asin: str | None = Field(default=None, min_length=10, max_length=20)
    market: str | None = Field(default=None, max_length=16)
    category_large_name: str | None = Field(default=None, max_length=120)
    category_large_rank: int | None = Field(default=None, ge=0)
    category_small_name: str | None = Field(default=None, max_length=120)
    category_small_rank: int | None = Field(default=None, ge=0)
    seller_sprite_sales: int | None = Field(default=None, ge=0)
    remark: str | None = Field(default=None, max_length=500)


# --- 品类ASIN库 -------------------------------------------------------------


class CompetitorCategoryStat(BaseModel):
    """品类ASIN库侧栏：按产品分类（新品项目）汇总的 ASIN 数。

    分类与「新品项目」共用一套体系，存在父子两级：
    父级 count 已含子级合计，点父级等于看整个子类。
    """

    category_id: int
    category_name: str
    count: int = 0
    parent_id: int | None = Field(default=None, description="父级分类 id，顶级为 null")
    level: int = Field(default=1, description="层级：1 父级 / 2 子级")
    has_children: bool = Field(default=False, description="是否还有子级")


class CompetitorMarketStat(BaseModel):
    """品类ASIN库侧栏：按站点汇总的 ASIN 数。"""

    market: str
    count: int = 0


class CompetitorFeeStatusStat(BaseModel):
    """品类ASIN库 FBA 费用采集状态统计（按 站点+ASIN 去重）。"""

    never: int = Field(default=0, description="从未提交采集：任务表无记录")
    failed: int = Field(default=0, description="采集失败/取消：有任务但无成功记录")
    done_no_fee: int = Field(default=0, description="任务成功但费用表无数据（异常）")
    pending: int = Field(default=0, description="采集中：有 pending 任务、无 done/failed/canceled")
    total: int = Field(default=0, description="未采集合计 = never + failed + done_no_fee + pending")


class CompetitorSummary(BaseModel):
    """品类ASIN库导航统计：总数 + 分类分布 + 站点分布。"""

    total: int = 0
    stale_total: int = Field(
        default=0, description="掉出站点最新批次、展示最后出现数据的 ASIN 数"
    )
    fee_status: CompetitorFeeStatusStat = Field(
        default_factory=CompetitorFeeStatusStat,
        description="FBA 费用采集状态统计，供采集状态页签显示角标",
    )
    categories: list[CompetitorCategoryStat] = Field(default_factory=list)
    markets: list[CompetitorMarketStat] = Field(default_factory=list)
    category_small_options: list[CategorySmallOption] = Field(
        default_factory=list,
        description="小类目筛选项：[{name, count}]，跟随当前站点/区域统计，count 降序",
    )
    uncategorized_small_count: int = Field(
        default=0, description="没有小类目的商品数（类目路径缺失，无法归类）"
    )


# --- ASIN 自维护规格 -----------------------------------------------------
# 单产品长宽高（cm）+ 单产品重量（g）+ 套装件数，按「站点 + ASIN」唯一。
# 派生值（单产品尺寸文本、体积、体积重、整套重量）在接口里算，不落库。


class CompetitorSpecPayload(BaseModel):
    """ASIN 规格提交：PUT 覆盖式保存，字段留空表示清空该项。"""

    length_cm: Decimal | None = Field(default=None, ge=0, le=Decimal("9999"))
    width_cm: Decimal | None = Field(default=None, ge=0, le=Decimal("9999"))
    height_cm: Decimal | None = Field(default=None, ge=0, le=Decimal("9999"))
    weight_g: Decimal | None = Field(default=None, ge=0, le=Decimal("99999999"))
    qty_per_set: int | None = Field(default=None, ge=1, le=9999)
    airfryer_qt: Decimal | None = Field(
        default=None, ge=0, le=Decimal("999"), description="炸锅内胆容量1 qt"
    )
    airfryer_qt2: Decimal | None = Field(
        default=None, ge=0, le=Decimal("999"), description="炸锅内胆容量2 qt（手工填写）"
    )
    capacity_raw: str | None = Field(default=None, max_length=64, description="容量提取原文")
    capacity_source: str | None = Field(default=None, max_length=16, description="regex / manual")
    capacity_unit: str | None = Field(
        default=None, max_length=4, description="容量原意单位：qt / l / ml（数值统一按 qt 存）"
    )
    remark: str | None = Field(default=None, max_length=255)


class CompetitorExtractPayload(BaseModel):
    """按分类批量从标题提取容量。"""

    category_id: int
    overwrite: bool = Field(default=False, description="是否覆盖手工填写的容量（默认不覆盖）")


class CompetitorExtractResult(BaseModel):
    """批量提取结果统计：总数 / 写入 / 跳过（手工值或无规则）/ 未命中。"""

    total: int
    filled: int
    skipped: int
    missed: int
    category_name: str | None = None


class CompetitorSpecOut(BaseModel):
    """ASIN 规格返回：含前端直接可用的派生值。"""

    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    market: str
    asin: str
    length_cm: Decimal | None = None
    width_cm: Decimal | None = None
    height_cm: Decimal | None = None
    weight_g: Decimal | None = None
    qty_per_set: int | None = None
    airfryer_qt: Decimal | None = None
    airfryer_qt2: Decimal | None = None
    capacity_raw: str | None = None
    capacity_source: str | None = None
    capacity_unit: str | None = None
    remark: str | None = None
    updated_by_name: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    # 派生值：不落库，接口按三个尺寸/重量现算
    size_text: str | None = Field(default=None, description="单产品尺寸，如 20×15×8 cm")
    volume_cm3: float | None = Field(default=None, description="单产品体积 cm³")
    volumetric_weight_kg: float | None = Field(
        default=None, description="体积重 kg（长×宽×高÷6000）"
    )
    set_weight_g: float | None = Field(default=None, description="整套重量 g（单重×套装件数）")


class CompetitorProductOut(ProductOut):
    """品类ASIN库列表行：在商品快照字段上补自维护规格。"""

    spec: CompetitorSpecOut | None = None
    # 竞品名单（competitor_picks）：是否已加入竞品库及加入信息
    picked: bool = False
    picked_at: datetime | None = None
    pick_remark: str | None = None
    pick_by_name: str | None = None
    market_batch_date: date | None = Field(
        default=None, description="该站点最近一次导入的批次日期"
    )
    in_latest_batch: bool = Field(
        default=True,
        description="是否属于站点最新批次；False 表示已掉出最新文件，展示的是最后出现那天的数据",
    )

    # ---- FBA 费用（来自存储过程 pro_page_asin_catinv 的派生表，旺淡各一组）----
    # 命名：np_ = 淡季(nonPeak)，pk_ = 旺季(peak)；无费用数据的 ASIN 为 None。
    # 三边按数值降序输出（longest=最长边/second=次长边/shortest=最短边），单位 cm；重量 g；8 类费用单位同 sc_currency。
    has_fee: bool = Field(default=False, description="该 ASIN 是否有 FBA 费用采集数据")
    sc_currency: str | None = Field(default=None, description="费用币种")
    sc_last_captured_at: datetime | None = Field(default=None, description="费用最近采集时间")
    # 淡季组三边(cm，降序)/重量(g)
    np_longest_cm: float | None = None
    np_second_cm: float | None = None
    np_shortest_cm: float | None = None
    np_weight_g: float | None = None
    # 淡季组 8 类费用
    np_fee_referral: float | None = None
    np_fee_fulfillment: float | None = None
    np_fee_storage: float | None = None
    np_fee_digitalservices: float | None = None
    np_fee_fixedclosing: float | None = None
    np_fee_variableclosing: float | None = None
    np_fee_disposal: float | None = None
    np_fee_removal: float | None = None
    # 旺季组三边(cm，降序)/重量(g)
    pk_longest_cm: float | None = None
    pk_second_cm: float | None = None
    pk_shortest_cm: float | None = None
    pk_weight_g: float | None = None
    # 旺季组 8 类费用
    pk_fee_referral: float | None = None
    pk_fee_fulfillment: float | None = None
    pk_fee_storage: float | None = None
    pk_fee_digitalservices: float | None = None
    pk_fee_fixedclosing: float | None = None
    pk_fee_variableclosing: float | None = None
    pk_fee_disposal: float | None = None
    pk_fee_removal: float | None = None


class CompetitorPage(BaseModel):
    """品类ASIN库分页结果。"""

    items: list[CompetitorProductOut]
    total: int
    page: int
    page_size: int


# --- 竞品名单（勾选加入） -------------------------------------------------


class CompetitorPickItem(BaseModel):
    """一条勾选：站点 + ASIN + 备注（备注可空）。"""

    market: str = Field(max_length=16)
    asin: str = Field(min_length=10, max_length=20)
    remark: str | None = Field(default=None, max_length=255)


class CompetitorPickCreate(BaseModel):
    """批量加入竞品库：幂等，已存在的跳过。"""

    items: list[CompetitorPickItem] = Field(min_length=1, max_length=200)


class CompetitorPickRemove(BaseModel):
    """批量移出竞品库。"""

    items: list[CompetitorPickItem] = Field(min_length=1, max_length=200)


class CompetitorPickResult(BaseModel):
    """批量操作结果：changed=实际新增/移除数，skipped=因已存在/不存在而跳过数。"""

    changed: int = 0
    skipped: int = 0


class DomesticPluginIngestItem(BaseModel):
    """插件采集的单条规格：一个规格最终落一条 domestic_products。"""

    spec: str | None = Field(default=None, max_length=120, description="规格标识，如 大号20*20*6.5cm")
    name: str | None = Field(default=None, max_length=160, description="不填则用主名称+规格")
    length_cm: Decimal | None = Field(default=None, ge=0)
    width_cm: Decimal | None = Field(default=None, ge=0)
    height_cm: Decimal | None = Field(default=None, ge=0)
    weight_g: Decimal | None = Field(default=None, ge=0)
    price: Decimal = Field(default=Decimal("0"), ge=0)
    is_primary: bool = Field(default=False, description="主规格：用 offerId 作为来源唯一值")


class DomesticPluginIngestIn(BaseModel):
    """1688 插件批量入库：同一链接的多个规格一次推过来。"""

    offer_id: str = Field(min_length=1, max_length=64, description="1688 offerId")
    supplier_url: str = Field(max_length=500, description="商品链接")
    name: str = Field(min_length=1, max_length=160, description="产品名称（不含规格）")
    supplier_name: str | None = Field(default=None, max_length=160)
    moq: int | None = Field(default=None, ge=0)
    remark: str | None = Field(default=None, max_length=500)
    items: list[DomesticPluginIngestItem] = Field(min_length=1, max_length=50)


class DomesticPluginIngestItemResult(BaseModel):
    """单条规格的落库结果。"""

    id: int
    spec: str | None = None
    source_item_id: str
    action: Literal["created", "updated"]


class DomesticPluginIngestOut(BaseModel):
    """批量推送回执：插件据此提示「新建 N 条 / 更新 M 条」。"""

    created: int = 0
    updated: int = 0
    items: list[DomesticPluginIngestItemResult] = Field(default_factory=list)


# --- 硅胶盘容量采集（紫鸟插件上报 ASIN+站点） -----------------------------


class AsinIngestItem(BaseModel):
    """插件从商品页采到的一条：URL 或 asin+market 二选一，title 仅参考。

    插件面板里填了内胆容量就一起带上（qt/qt2），没填就是纯采集。
    """

    url: str | None = Field(default=None, max_length=500, description="商品页链接")
    asin: str | None = Field(default=None, max_length=20, description="ASIN（插件已解析时直接给）")
    market: str | None = Field(default=None, max_length=16, description="站点代码 US/UK/DE…")
    title: str | None = Field(default=None, max_length=300, description="商品页标题，仅参考")
    qt: float | None = Field(default=None, ge=0, le=9999, description="内胆容量1（按 unit 给单位）")
    qt2: float | None = Field(default=None, ge=0, le=9999, description="内胆容量2（选填）")
    unit: str | None = Field(default=None, max_length=4, description="qt / l / inch，选什么单位就按什么单位存")
    color: str | None = Field(default=None, max_length=32, description="颜色（面板维护，填了就覆盖）")
    price: float | None = Field(default=None, ge=0, le=999999, description="单价数值（填了就覆盖）")
    price_raw: str | None = Field(default=None, max_length=16, description="单价原文（含货币符号）")
    currency: str | None = Field(default=None, max_length=8, description="币种代码（USD/GBP/EUR…，与 price 配套）")
    rating: float | None = Field(default=None, ge=0, le=5, description="评分 0-5（填了就覆盖）")
    review_count: int | None = Field(default=None, ge=0, description="评论数（填了就覆盖）")
    dimensions: str | None = Field(default=None, max_length=64, description="产品尺寸原文（填了就覆盖）")
    shape: str | None = Field(default=None, max_length=32, description="形状（填了就覆盖）")
    category_id: int | None = Field(
        default=None, description="归集到的新品项目 id（写 amz_asin_category）"
    )


class AsinIngestIn(BaseModel):
    items: list[AsinIngestItem] = Field(default_factory=list, max_length=100)
    collected_by: str | None = Field(default=None, max_length=64, description="采集人 / 紫鸟环境名")
    source: str = Field(default="zniao-plugin", max_length=32)


class AsinIngestItemResult(BaseModel):
    asin: str | None = None
    market: str | None = None
    status: str = Field(description="saved 新增 / refreshed 已存在 / invalid 无法解析")
    reason: str | None = None


class AsinSpecLookupOut(BaseModel):
    """插件面板回显用：这个 ASIN 在 ERP 里已有什么规格。"""

    market: str
    asin: str
    exists: bool = Field(description="ERP 里是否已有这条规格行")
    qt: float | None = Field(default=None, description="内胆容量1（按 unit 单位）")
    qt2: float | None = Field(default=None, description="内胆容量2（按 unit 单位）")
    unit: str | None = Field(default=None, description="容量单位：qt / l / inch，缺省 qt")
    color: str | None = Field(default=None, description="颜色（插件面板维护）")
    price: float | None = Field(default=None, description="单价数值")
    price_raw: str | None = Field(default=None, description="单价原文（含货币符号）")
    currency: str | None = Field(default=None, description="币种代码（USD/GBP/EUR…）")
    rating: float | None = Field(default=None, description="评分 0-5")
    review_count: int | None = Field(default=None, description="评论数")
    dimensions: str | None = Field(default=None, description="产品尺寸原文")
    shape: str | None = Field(default=None, description="形状")
    title: str | None = Field(default=None, description="标题（快照标题优先，其次插件采集时记的）")
    category_id: int | None = Field(default=None, description="已归集的新品项目 id")
    category_name: str | None = Field(default=None, description="已归集的新品项目名（两级用 / 拼）")


class PluginProjectOut(BaseModel):
    """插件下拉用：可归集的新品项目（两级平铺，path 已拼好）。"""

    id: int
    name: str
    level: int = Field(description="1 父级 / 2 子级")
    parent_id: int | None = None
    path: str = Field(description="展示用全路径，如 硅胶盘-空气炸锅 / 方形 4QT")


class AsinIngestOut(BaseModel):
    saved: int = 0
    refreshed: int = 0
    invalid: int = 0
    items: list[AsinIngestItemResult] = Field(default_factory=list)


class SpecPendingOut(CompetitorSpecOut):
    """内胆容量待维护行：spec 字段 + 快照标记与标题。"""

    in_snapshot: bool = Field(default=False, description="是否在卖家精灵每日快照里")
    title: str | None = Field(default=None, description="标题：快照内用快照的，快照外用插件上报的")
    collected_by: str | None = None
    collected_at: datetime | None = None


class SpecPendingPage(BaseModel):
    total: int = 0
    items: list[SpecPendingOut] = Field(default_factory=list)
