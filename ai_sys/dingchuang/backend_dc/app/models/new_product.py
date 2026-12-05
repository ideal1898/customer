"""新品开发模型：新品项目 + 新品关键词 + 国内产品库 + 评论分析 + 销量分析。

设计要点：
- 新品项目是调研主线，关键词 / 国内货源 / 竞品评论都通过 project_id 挂靠；
  project_id 允许为空，先收集再归档，不强制绑定；
- 国内产品库面向 1688 / 淘宝等国内货源，重点是单产品尺寸（长宽高 cm，可算体积重）、
  采购价、供应商与商品链接；
- 评论分析按「单条评论 + 痛点标签」存，聚合统计在接口侧算，不做 NLP。
- 销量分析存亚马逊维度的大类/小类排名与卖家精灵月销，Url 由站点+ASIN 拼出。
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# --- 新品项目状态 ---
PROJECT_STATUS_DRAFT = "draft"
PROJECT_STATUS_RESEARCHING = "researching"
PROJECT_STATUS_APPROVED = "approved"
PROJECT_STATUS_LAUNCHED = "launched"
PROJECT_STATUS_DROPPED = "dropped"
PROJECT_STATUSES = [
    PROJECT_STATUS_DRAFT,
    PROJECT_STATUS_RESEARCHING,
    PROJECT_STATUS_APPROVED,
    PROJECT_STATUS_LAUNCHED,
    PROJECT_STATUS_DROPPED,
]

# --- 项目层级 ---
# 两级结构：父级是品类口径（如「硅胶盘」），子级是细分形态（如「硅胶盘-双耳结构」）。
# 调研数据挂子级，父级只做并集去重的汇总视图，不单独存明细。
PROJECT_LEVEL_ROOT = 1
PROJECT_LEVEL_CHILD = 2

# --- 子级类型 ---
# 同一父级下的子级应当属于同一个维度，否则父级汇总时同一款产品会被重复计入。
SUB_TYPE_FORM = "form"    # 结构形态：双耳结构 / 圆底无耳 / 带盖款
SUB_TYPE_SCENE = "scene"  # 应用场景：空气炸锅 / 烤箱 / 微波炉
SUB_TYPE_SPEC = "spec"    # 规格尺寸：6 寸 / 8 寸 / 4-8QT
SUB_TYPES = [SUB_TYPE_FORM, SUB_TYPE_SCENE, SUB_TYPE_SPEC]
SUB_TYPE_LABELS = {
    SUB_TYPE_FORM: "结构形态",
    SUB_TYPE_SCENE: "应用场景",
    SUB_TYPE_SPEC: "规格尺寸",
}

# --- 国内产品库状态 ---
DOMESTIC_STATUS_CANDIDATE = "candidate"
DOMESTIC_STATUS_SAMPLING = "sampling"
DOMESTIC_STATUS_SELECTED = "selected"
DOMESTIC_STATUS_DROPPED = "dropped"
DOMESTIC_STATUSES = [
    DOMESTIC_STATUS_CANDIDATE,
    DOMESTIC_STATUS_SAMPLING,
    DOMESTIC_STATUS_SELECTED,
    DOMESTIC_STATUS_DROPPED,
]

# --- 评论情感 ---
SENTIMENT_POSITIVE = "positive"
SENTIMENT_NEUTRAL = "neutral"
SENTIMENT_NEGATIVE = "negative"
SENTIMENTS = [SENTIMENT_POSITIVE, SENTIMENT_NEUTRAL, SENTIMENT_NEGATIVE]

# --- 评论痛点标签 ---
PAIN_TAGS = [
    "quality",       # 质量
    "size",          # 尺寸不符
    "packaging",     # 包装
    "logistics",     # 物流
    "description",   # 描述不符
    "price",         # 价格
    "service",       # 客服
    "other",         # 其他
]

# --- 关键词来源 ---
KEYWORD_SOURCE_ABA = "aba"
KEYWORD_SOURCE_MANUAL = "manual"
KEYWORD_SOURCE_TOOL = "tool"
KEYWORD_SOURCES = [KEYWORD_SOURCE_ABA, KEYWORD_SOURCE_MANUAL, KEYWORD_SOURCE_TOOL]


class NewProductProject(Base):
    """新品项目：一条记录就是一个新品开发立项。

    两级结构：
    - parent_id 为空 → 父级项目，作为品类口径，只做汇总不存调研明细；
    - parent_id 不为空 → 子级项目，关键词 / 货源 / 评论 / 销量都挂在这一层。

    限制最多两级：子级不允许再挂子级，避免层级过深导致数据口径失控。
    """

    __tablename__ = "pro_dev_projects"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), index=True, comment="新品名称")
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
        comment="父级项目，NULL 表示顶级",
    )
    level: Mapped[int] = mapped_column(
        SmallInteger, default=PROJECT_LEVEL_ROOT, index=True, comment="层级：1 父级 / 2 子级"
    )
    sub_type: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="子级类型 form/scene/spec，父级为空"
    )
    sort: Mapped[int] = mapped_column(Integer, default=0, comment="同级排序，小的在前")
    status: Mapped[str] = mapped_column(
        String(16), default=PROJECT_STATUS_DRAFT, index=True, comment="状态"
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class NewProductProjectImage(Base):
    """新品项目图片：仅子级项目可上传，文件落磁盘，鉴权接口预览/下载。"""

    __tablename__ = "pro_dev_project_images"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="CASCADE"),
        index=True,
        comment="所属新品项目",
    )
    file_name: Mapped[str] = mapped_column(String(255), comment="原始文件名")
    stored_path: Mapped[str] = mapped_column(String(512), comment="磁盘相对路径")
    file_size: Mapped[int] = mapped_column(Integer, default=0, comment="文件字节数")
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="MIME 类型")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, comment="展示顺序，小的在前")
    is_cover: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否封面")
    uploaded_by: Mapped[int | None] = mapped_column(nullable=True, comment="上传人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class NewProductKeyword(Base):
    """新品关键词：面向亚马逊站点的关键词调研数据。"""

    __tablename__ = "pro_dev_keywords"
    __table_args__ = (
        UniqueConstraint("project_id", "keyword", "market", name="uq_np_keyword"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="所属新品项目",
    )
    keyword: Mapped[str] = mapped_column(String(160), index=True, comment="关键词")
    market: Mapped[str] = mapped_column(String(16), default="US", comment="站点")
    search_volume: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="月搜索量"
    )
    competition: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="竞品数量"
    )
    cpc: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True, comment="广告单次点击成本"
    )
    conversion_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2), nullable=True, comment="转化率 %"
    )
    relevance: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True, comment="相关性 1-5"
    )
    source: Mapped[str] = mapped_column(
        String(16), default=KEYWORD_SOURCE_MANUAL, comment="来源 aba/manual/tool"
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class DomesticProduct(Base):
    """国内产品库：1688 / 淘宝等国内货源，供新品选品比价用。

    单产品尺寸（cm）分长宽高存，方便算体积重；weight_g 为单件重量（克）。
    """

    __tablename__ = "domestic_products"
    __table_args__ = (
        # 同一条线上链接只允许挂在一个货源上，避免重复选品；
        # source_item_id 为空（淘宝/拼多多暂不解析）时不参与唯一性，MySQL 允许多 NULL
        UniqueConstraint("source_platform", "source_item_id", name="uq_domestic_source_item"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="所属新品项目",
    )
    name: Mapped[str] = mapped_column(String(160), index=True, comment="产品名称")
    spec: Mapped[str | None] = mapped_column(String(120), nullable=True, comment="规格/型号")
    length_cm: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True, comment="单产品长 cm"
    )
    width_cm: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True, comment="单产品宽 cm"
    )
    height_cm: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True, comment="单产品高 cm"
    )
    weight_g: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="单件重量 g"
    )
    price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="采购价 元"
    )
    moq: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="起订量")
    supplier_name: Mapped[str | None] = mapped_column(
        String(160), nullable=True, index=True, comment="供应商名称"
    )
    supplier_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="商品链接/网站"
    )
    source_platform: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="货源平台 1688/jd（淘宝等暂不解析）"
    )
    source_item_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="平台唯一值：offerId / skuId"
    )
    supplier_contact: Mapped[str | None] = mapped_column(
        String(120), nullable=True, comment="供应商联系方式"
    )
    image_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="产品图片地址"
    )
    status: Mapped[str] = mapped_column(
        String(16), default=DOMESTIC_STATUS_CANDIDATE, index=True, comment="状态"
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class NewProductReview(Base):
    """评论分析：竞品 ASIN 下的一条买家评论，带痛点标签。"""

    __tablename__ = "pro_dev_reviews"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="所属新品项目",
    )
    asin: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True, comment="ASIN")
    market: Mapped[str] = mapped_column(String(16), default="US", comment="站点")
    rating: Mapped[int] = mapped_column(SmallInteger, default=5, comment="评分 1-5")
    title: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="评论标题")
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="评论内容")
    review_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="评论日期")
    verified: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否已验证购买")
    helpful_votes: Mapped[int] = mapped_column(Integer, default=0, comment="有用票数")
    sentiment: Mapped[str] = mapped_column(
        String(16), default=SENTIMENT_NEUTRAL, index=True, comment="情感倾向"
    )
    pain_tag: Mapped[str | None] = mapped_column(
        String(16), nullable=True, index=True, comment="痛点标签"
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ProductSalesAnalysis(Base):
    """销量分析：竞品 ASIN 的大类/小类排名与卖家精灵销量快照。"""

    __tablename__ = "pro_dev_sales"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="所属新品项目",
    )
    asin: Mapped[str] = mapped_column(String(20), index=True, comment="ASIN")
    market: Mapped[str] = mapped_column(String(16), default="US", comment="站点")
    category_large_name: Mapped[str | None] = mapped_column(
        String(120), nullable=True, comment="大类名称"
    )
    category_large_rank: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="大类排名"
    )
    category_small_name: Mapped[str | None] = mapped_column(
        String(120), nullable=True, comment="小类名称"
    )
    category_small_rank: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="小类排名"
    )
    seller_sprite_sales: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="卖家精灵月销量"
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class CompetitorSpec(Base):
    """品类ASIN库自维护规格：单产品长宽高 / 单产品重量 / 套装件数。

    品类ASIN库本身是 sellersprite_products 的每日快照视图，快照每天导入一批新行，
    手工测量的规格写进快照会被下一批冲掉，因此独立存这张子表：
    按「站点 + ASIN」唯一，与快照解耦，导入多少批都不受影响。
    """

    __tablename__ = "amz_asin_spec"
    __table_args__ = (
        UniqueConstraint("market", "asin", name="uq_competitor_spec"),
        {
            "comment": (
                "品类ASIN库：自维护规格（单产品长宽高cm/单产品重量g/套装件数），"
                "按 站点+ASIN 唯一"
            )
        },
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(String(16), nullable=False, index=True, comment="站点")
    asin: Mapped[str] = mapped_column(String(20), nullable=False, index=True, comment="ASIN")
    length_cm: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True, comment="单产品长 cm"
    )
    width_cm: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True, comment="单产品宽 cm"
    )
    height_cm: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True, comment="单产品高 cm"
    )
    weight_g: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="单产品重量 g"
    )
    qty_per_set: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="套装件数（一套几个）"
    )
    airfryer_qt: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2), nullable=True, comment="炸锅内胆容量1 qt（按分类从标题提取或手工填写）"
    )
    airfryer_qt2: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2), nullable=True, comment="炸锅内胆容量2 qt（手工填写，单位与容量1统一按 qt 存）"
    )
    capacity_raw: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="容量提取原文，如 for 4 to 8 QT"
    )
    capacity_source: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="容量来源：regex 自动提取 / manual 手工"
    )
    capacity_unit: Mapped[str | None] = mapped_column(
        String(4), nullable=True, comment="容量原意单位：qt / l / ml（数值统一按 qt 存）"
    )
    source: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="来源：zniao-plugin 插件采集 / 空=手工"
    )
    collected_by: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="采集人 / 紫鸟环境标识"
    )
    page_title: Mapped[str | None] = mapped_column(
        String(300), nullable=True, comment="商品页标题（插件上报，快照外行的展示依据）"
    )
    color: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="颜色（插件面板维护）"
    )
    price: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="单价（数值，随最新采集覆盖）"
    )
    price_raw: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="单价原文（含货币符号，如 $30.28）"
    )
    currency: Mapped[str | None] = mapped_column(
        String(8), nullable=True, comment="币种代码（USD/GBP/EUR…，与 price 配套）"
    )
    rating: Mapped[Decimal | None] = mapped_column(
        Numeric(2, 1), nullable=True, comment="评分（0-5，随最新采集覆盖）"
    )
    review_count: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="评论数（随最新采集覆盖）"
    )
    dimensions: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="产品尺寸原文（如 22.9 x 22.9 x 0.2 centimetres）"
    )
    shape: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="形状（如 Square）"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    updated_by_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="最后维护人"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class CompetitorPick(Base):
    """竞品名单：从品类ASIN库勾选加入的重点监控 ASIN。

    与 CompetitorSpec 一样按「站点 + ASIN」唯一，和每日快照解耦：
    名单只记勾选关系，ASIN 的销售数据始终从最新快照 join 出来。
    """

    __tablename__ = "amz_asin_follow"
    __table_args__ = (
        UniqueConstraint("market", "asin", name="uq_competitor_pick"),
        {
            "comment": (
                "竞品库：从品类ASIN库勾选的重点监控名单，"
                "按 站点+ASIN 唯一，幂等加入"
            )
        },
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(String(16), nullable=False, index=True, comment="站点")
    asin: Mapped[str] = mapped_column(String(20), nullable=False, index=True, comment="ASIN")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="加入人"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
