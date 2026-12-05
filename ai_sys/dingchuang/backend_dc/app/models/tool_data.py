"""工具数据导入模型：卖家精灵商品查询数据 + ASIN 产品分类。

字段与卖家精灵 BSR 导出（74 列）一一对应。
业务唯一键为 (created_at, market, asin)：created_at 记录导入日期（只到天），
同一天内同站点同 ASIN 只保留一条并覆盖更新；不同日期互不覆盖，形成每日快照。

分类单独放子表 sellersprite_asin_categories：
- 主表是每日快照，同一 ASIN 每天一行；分类是 ASIN 级资产，不能跟着快照走，
  否则每次导入都要重打、改一次分类要全量更新历史快照；
- 子表按 (market, asin) 唯一，一个 ASIN 只归属一个分类，跨批次跨日期生效，
  删历史快照不影响分类；
- 分类即「新品开发 → 新品项目」（pro_dev_projects），
  与产品管理 products.category_id 复用同一套分类体系。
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
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# --- ASIN 分类来源 ---
CATEGORY_SOURCE_MANUAL = "manual"
CATEGORY_SOURCE_BATCH = "batch"
CATEGORY_SOURCES = [CATEGORY_SOURCE_MANUAL, CATEGORY_SOURCE_BATCH]


class SellerspriteImportBatch(Base):
    """卖家精灵导入批次：一次上传 = 一个批次，批次只归属一个站点。

    批次只作标识用途，方便回溯「这批数据来自哪个文件、哪个站点、谁什么时候导的」。
    产品主表唯一键仍是（创建日期 + 站点 + ASIN）：同一天同站点同 ASIN 重复导入时
    覆盖该行并把 batch_id 更新为最新批次，不会因为批次不同产生重复行。
    """

    __tablename__ = "datasrc_tool_spr_products_batches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    batch_no: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True, comment="批次号（日期-站点-序号）"
    )
    market: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True, comment="批次站点（由文件链接判定）"
    )
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="原始文件名")
    total: Mapped[int] = mapped_column(Integer, default=0, comment="文件数据行数")
    created: Mapped[int] = mapped_column(Integer, default=0, comment="新增条数")
    updated: Mapped[int] = mapped_column(Integer, default=0, comment="覆盖条数")
    skipped: Mapped[int] = mapped_column(Integer, default=0, comment="跳过条数")
    operator: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="导入人（登录名）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="导入时间"
    )


class SellerspriteProduct(Base):
    """卖家精灵商品数据（按创建日期 + 站点 + ASIN 唯一）。"""

    __tablename__ = "datasrc_tool_spr_asin"
    __table_args__ = (
        UniqueConstraint(
            "created_at", "market", "asin", name="uq_sellersprite_batch_market_asin"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("datasrc_tool_spr_products_batches.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="导入批次",
    )
    market: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True, comment="站点"
    )
    asin: Mapped[str] = mapped_column(String(20), nullable=False, index=True, comment="ASIN")
    seq_no: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="导出序号")
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="图片")
    sku: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="SKU")
    detail_params: Mapped[str | None] = mapped_column(Text, nullable=True, comment="详细参数")
    brand: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True, comment="品牌"
    )
    brand_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="品牌链接")
    title: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="商品标题")
    title_translated: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="标题（翻译）"
    )
    highlights: Mapped[str | None] = mapped_column(Text, nullable=True, comment="亮点")
    highlights_translated: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="亮点（翻译）"
    )
    selling_points: Mapped[str | None] = mapped_column(Text, nullable=True, comment="产品卖点")
    selling_points_translated: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="产品卖点（翻译）"
    )
    product_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="商品详情页链接"
    )
    amazon_url: Mapped[str | None] = mapped_column(
        String(300), nullable=True, comment="商品链接（按站点+ASIN自动拼接）"
    )
    currency: Mapped[str | None] = mapped_column(
        String(8), nullable=True, comment="币种（按站点推导）"
    )
    main_image_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="商品主图"
    )
    parent_asin: Mapped[str | None] = mapped_column(String(20), nullable=True, comment="父ASIN")
    category_path: Mapped[str | None] = mapped_column(
        String(300), nullable=True, comment="类目路径"
    )
    category_large: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True, comment="大类目"
    )
    category_large_bsr: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="大类BSR"
    )
    category_large_bsr_growth: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="大类BSR增长数"
    )
    category_large_bsr_growth_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4), nullable=True, comment="大类BSR增长率"
    )
    category_small: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True, comment="小类目"
    )
    category_small_bsr: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="小类BSR"
    )
    monthly_sales: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="月销量")
    monthly_sales_growth_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4), nullable=True, comment="月销量增长率"
    )
    monthly_revenue: Mapped[Decimal | None] = mapped_column(
        Numeric(16, 2), nullable=True, comment="月销售额"
    )
    child_sales: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="子体销量")
    child_revenue: Mapped[Decimal | None] = mapped_column(
        Numeric(16, 2), nullable=True, comment="子体销售额"
    )
    variant_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="变体数")
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True, comment="价格")
    prime_price: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True, comment="Prime价格"
    )
    coupon: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="Coupon")
    qa_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="Q&A数")
    rating_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="评分数")
    monthly_new_rating_count: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="月新增评分数"
    )
    rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True, comment="评分")
    review_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True, comment="留评率"
    )
    fba_fee: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True, comment="FBA费用")
    gross_margin: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True, comment="毛利率"
    )
    grade: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="评级")
    listed_at: Mapped[date | None] = mapped_column(Date, nullable=True, comment="上架时间")
    listed_days: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="上架天数")
    fulfillment: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="配送方式")
    delivery_days: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="配送时长"
    )
    prime_delivery_days: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="Prime配送时长"
    )
    buyer_shipping_fee: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True, comment="买家运费"
    )
    lqs: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="LQS")
    seller_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="卖家数")
    buybox_seller: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="Buybox卖家"
    )
    buybox_type: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="BuyBox类型"
    )
    seller_location: Mapped[str | None] = mapped_column(
        String(120), nullable=True, comment="卖家所属地"
    )
    seller_info: Mapped[str | None] = mapped_column(Text, nullable=True, comment="卖家信息")
    seller_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="卖家首页")
    is_best_seller: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="Best Seller标识"
    )
    is_amazon_choice: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="Amazon's Choice"
    )
    is_cpf: Mapped[bool] = mapped_column(Boolean, default=False, comment="CPF绿标")
    cpf_info: Mapped[str | None] = mapped_column(Text, nullable=True, comment="CPF绿标信息")
    is_new_release: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="New Release标识"
    )
    has_a_plus: Mapped[bool] = mapped_column(Boolean, default=False, comment="A+页面")
    has_video: Mapped[bool] = mapped_column(Boolean, default=False, comment="视频介绍")
    has_sp_ad: Mapped[bool] = mapped_column(Boolean, default=False, comment="SP广告")
    has_brand_story: Mapped[bool] = mapped_column(Boolean, default=False, comment="品牌故事")
    has_brand_ad: Mapped[bool] = mapped_column(Boolean, default=False, comment="品牌广告")
    has_deal: Mapped[bool] = mapped_column(Boolean, default=False, comment="秒杀")
    ac_keyword: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="AC关键词")
    item_weight: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="商品重量")
    item_weight_converted: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="商品重量（单位换算）"
    )
    item_size: Mapped[str | None] = mapped_column(String(120), nullable=True, comment="商品尺寸")
    item_size_converted: Mapped[str | None] = mapped_column(
        String(120), nullable=True, comment="商品尺寸（单位换算）"
    )
    package_weight: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="包装重量"
    )
    package_weight_converted: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="包装重量（单位换算）"
    )
    package_size: Mapped[str | None] = mapped_column(String(120), nullable=True, comment="包装尺寸")
    package_size_converted: Mapped[str | None] = mapped_column(
        String(120), nullable=True, comment="包装尺寸（单位换算）"
    )
    package_size_segment: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="包装尺寸分段"
    )
    created_at: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        default=date.today,
        server_default=func.current_date(),
        comment="创建日期（导入日期，只到天，同一天导入会覆盖）",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )


class SellerspriteAsinCategory(Base):
    """卖家精灵 ASIN 产品分类：按「站点 + ASIN」唯一的分类归属。

    只存有分类的行：清除分类时直接删除该行，查询侧 left join 不到即为「未分类」。
    category_id 外键指向新品项目，项目被删时置空（与 products.category_id 一致）。
    """

    __tablename__ = "amz_asin_category"
    __table_args__ = (
        UniqueConstraint("market", "asin", name="uq_spr_asin_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(String(16), nullable=False, comment="站点")
    asin: Mapped[str] = mapped_column(String(20), nullable=False, comment="ASIN")
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="产品分类（即新品项目）",
    )
    source: Mapped[str] = mapped_column(
        String(16), default=CATEGORY_SOURCE_MANUAL, comment="来源 manual/batch"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class SellerspriteManualData(Base):
    """手工维护的 ASIN 数据：排名 / 单价 / 销售额，按（站点 + ASIN）唯一。

    卖家精灵是每日快照，导出文件可能整批缺这三项；手工数据是 ASIN 级长期资产，
    不跟快照走（与分类子表同一设计）：一条手工值对该 ASIN 的所有日期快照生效。
    展示口径：卖家精灵有值优先，快照为空才落到本表；
    「无排名/无单价/无销售额」页签 = 快照与手工表两头都为空。
    """

    __tablename__ = "datasrc_tool_spr_asin_manual"
    __table_args__ = (
        UniqueConstraint("market", "asin", name="uq_spr_manual_market_asin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(String(16), nullable=False, comment="站点")
    asin: Mapped[str] = mapped_column(String(20), nullable=False, comment="ASIN")
    category_small_bsr: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="手工排名（小类BSR）"
    )
    price: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True, comment="手工单价"
    )
    monthly_revenue: Mapped[Decimal | None] = mapped_column(
        Numeric(16, 2), nullable=True, comment="手工月销售额"
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    operator: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="维护人（登录名）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )


class SellerspriteReviewBatch(Base):
    """评论导入批次：一次上传 = 一个批次，可跨多个站点、多个 ASIN。

    与商品批次 spr_import_batches 分表：那张表的 market 是单站点语义（NOT NULL），
    评论文件天然是变体家族的多站点合并导出，塞进去会让 market 字段失去意义，
    且改动会牵连已上线在跑的商品导入链路。
    """

    __tablename__ = "datasrc_tool_spr_reviews_batches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    batch_no: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True, comment="批次号（RV-日期-当日序号）"
    )
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="原始文件名")
    total: Mapped[int] = mapped_column(Integer, default=0, comment="文件数据行数")
    created: Mapped[int] = mapped_column(Integer, default=0, comment="新增条数")
    updated: Mapped[int] = mapped_column(Integer, default=0, comment="更新条数")
    skipped: Mapped[int] = mapped_column(Integer, default=0, comment="跳过条数")
    asin_count: Mapped[int] = mapped_column(Integer, default=0, comment="涉及 ASIN 数")
    market_count: Mapped[int] = mapped_column(Integer, default=0, comment="涉及站点数")
    operator: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="导入人（登录名）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="导入时间"
    )


class SellerspriteReview(Base):
    """亚马逊评论明细：唯一键 (market, review_id)。

    与商品表（created_at + market + asin 的每日快照）不同，评论是累积资产：
    - review_id 从评论链接 path 提取，同一条评论重复导入只更新可变字段，不新增行；
      照抄快照模型会让同一批评论在库里存 N 份，且无法回答「这条评论何时开始有的」；
    - market 逐行由评论链接域名判定，一个文件可写入多个站点（变体家族导出）；
    - asin 只认文件里的 ASIN 列：评论链接 query 里的 ?ASIN= 在变体场景下常常指向
      父体/主推子体，实测 209 条带该参数的链接里 82 条与 ASIN 列不一致，不可采信；
    - 不加指向 sellersprite_products 的外键：允许只导评论不导商品，两者按
      (market, asin) 逻辑关联。
    """

    __tablename__ = "datasrc_tool_spr_reviews"
    __table_args__ = (
        UniqueConstraint("market", "review_id", name="uq_spr_review"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True, comment="站点（评论链接域名判定）"
    )
    asin: Mapped[str] = mapped_column(String(20), nullable=False, index=True, comment="ASIN")
    review_id: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="评论唯一ID（链接path提取，统一大写）"
    )
    review_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="评论链接"
    )
    reviewer_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="评论人"
    )
    reviewer_profile_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="评论人主页"
    )
    reviewer_avatar: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="头像地址"
    )
    country: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="所属国家（评论人所在地，不等于站点）"
    )
    rating: Mapped[Decimal | None] = mapped_column(
        Numeric(2, 1), nullable=True, comment="星级 1-5"
    )
    title: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="标题")
    title_translated: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="标题（翻译）"
    )
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="内容原文")
    content_translated: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="内容（翻译）"
    )
    is_vp: Mapped[bool] = mapped_column(Boolean, default=False, comment="VP评论")
    is_vine: Mapped[bool] = mapped_column(Boolean, default=False, comment="Vine Voice评论")
    variation: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="型号原文"
    )
    size_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="尺寸规格（从型号解析）"
    )
    colour_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="颜色规格（从型号解析）"
    )
    helpful_count: Mapped[int] = mapped_column(Integer, default=0, comment="赞同数")
    image_count: Mapped[int] = mapped_column(Integer, default=0, comment="图片数量")
    image_urls: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="图片地址（多张换行分隔）"
    )
    has_video: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否有视频")
    video_urls: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="视频地址（多个换行分隔）"
    )
    influencer_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="红人计划链接"
    )
    review_date: Mapped[date | None] = mapped_column(
        Date, nullable=True, index=True, comment="评论时间"
    )
    first_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("datasrc_tool_spr_reviews_batches.id", ondelete="SET NULL"),
        nullable=True,
        comment="首次入库批次",
    )
    last_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("datasrc_tool_spr_reviews_batches.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="最近一次更新批次",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="首次入库时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
