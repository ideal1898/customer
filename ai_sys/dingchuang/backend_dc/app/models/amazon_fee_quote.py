"""亚马逊物流（FBA）费用试算数据模型。

数据来源：卖家后台收益计算器（Revenue Calculator / revcal）页面上
data-fee-explainer-* 属性，只采集 isafn=true 的元素（即亚马逊物流费用），
自发货（MFN，isafn=false）一律丢弃。

三层结构：
- amz_listings        商品身份，唯一键 (site, asin)
- amz_fee_quotes      费用档位，唯一键 (site, asin, season, program, 规格, 价格)
- amz_fee_quote_items 费用明细，唯一键 (quote_id, fee_code)（FBA 专用）
- amz_fbm_offer       FBM 推荐报价详情，唯一键 (quote_id)（FBM 专用）

发货类型 fulfillment_type：非零尺寸=FBA（走 Core 9 项费用明细），
零尺寸=FBM（走推荐报价详情：商品价格/运费/发货地/卖方）。
季节维度由页面淡旺季开关决定，不按日期推算：
nonPeak = 1-9 月，peak = 10-12 月；FBM 单档用 single。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class AmazonListing(Base):
    """亚马逊商品身份：一个站点下的一个 ASIN 只存一条。"""

    __tablename__ = "amz_sc_fba_asin_listing"
    __table_args__ = (UniqueConstraint("site", "asin", name="uq_amz_listing_site_asin"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    site: Mapped[str] = mapped_column(String(16), index=True, comment="站点编码 US/BR/UK/DE")
    asin: Mapped[str] = mapped_column(String(20), comment="ASIN")
    msku: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="卖家 SKU")
    fnsku: Mapped[str | None] = mapped_column(String(20), nullable=True, comment="FNSKU")
    title: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="标题（可后补）")
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="关联的本地产品，未认领时为空",
    )
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    quotes: Mapped[list["AmazonFeeQuote"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan"
    )


class AmazonFeeQuote(Base):
    """一次试算得到的费用档位（淡/旺季 × 规格 × 价格）。"""

    __tablename__ = "amz_sc_fba_asin_fee"
    __table_args__ = (
        UniqueConstraint(
            "site", "asin", "season_code", "program", "dim_key", "item_price",
            name="uq_amz_quote_key",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    listing_id: Mapped[int] = mapped_column(
        ForeignKey("amz_sc_fba_asin_listing.id", ondelete="CASCADE"), index=True
    )
    site: Mapped[str] = mapped_column(String(16), comment="站点编码")
    asin: Mapped[str] = mapped_column(String(20), comment="ASIN")
    season_code: Mapped[str] = mapped_column(
        String(16), default="nonPeak", comment="nonPeak=1-9 月，peak=10-12 月"
    )
    program: Mapped[str] = mapped_column(
        String(16), default="Core", comment="配送计划 Core / FBM（MFN 已排除）"
    )
    fulfillment_type: Mapped[str] = mapped_column(
        String(8), default="FBA", comment="FBA=亚马逊物流 / FBM=自发货"
    )
    item_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="商品售价（决定佣金）"
    )
    currency: Mapped[str] = mapped_column(String(3), default="BRL", comment="币种")
    dim_key: Mapped[str] = mapped_column(
        String(32), index=True, comment="规格指纹（三边降序 + cm/kg 归一后的哈希）"
    )
    # 尺寸重量一律按页面原样存：不排序、不换算单位，dim_unit/weight_unit 即页面单位
    length: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0"), comment="页面 itemlength 原值"
    )
    width: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0"), comment="页面 itemwidth 原值"
    )
    height: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0"), comment="页面 itemheight 原值"
    )
    dim_unit: Mapped[str] = mapped_column(
        String(24), default="", comment="页面 dimensionunit 原单位，如 centimeters / inches"
    )
    weight: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0"), comment="页面 itemweight 原值"
    )
    weight_unit: Mapped[str] = mapped_column(
        String(24), default="", comment="页面 weightunit 原单位，如 kilograms / pounds"
    )
    product_group: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="亚马逊商品分类，如 gl_kitchen"
    )
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="关联的本地产品（可从 listing 继承）",
    )
    source: Mapped[str] = mapped_column(String(32), default="revcal", comment="采集来源")
    first_captured_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_captured_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="最近一次采集时间"
    )
    raw_attrs: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="原始属性快照")

    listing: Mapped["AmazonListing"] = relationship(back_populates="quotes")
    items: Mapped[list["AmazonFeeQuoteItem"]] = relationship(
        back_populates="quote", cascade="all, delete-orphan", lazy="selectin"
    )
    fbm_offer: Mapped["AmazonFbmOffer | None"] = relationship(
        back_populates="quote", cascade="all, delete-orphan", lazy="selectin", uselist=False
    )

    # 列表展示用：MSKU/FNSKU 存在 listing 上，这里透出去给接口直接用
    @property
    def msku(self) -> str | None:
        return self.listing.msku if self.listing else None

    @property
    def fnsku(self) -> str | None:
        return self.listing.fnsku if self.listing else None

    @property
    def title(self) -> str | None:
        return self.listing.title if self.listing else None


class AmazonFeeQuoteItem(Base):
    """费用明细：一条试算下每种费用一行。"""

    __tablename__ = "amz_sc_fba_asin_fee_detail"
    __table_args__ = (
        UniqueConstraint("quote_id", "fee_code", name="uq_amz_quote_fee_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    quote_id: Mapped[int] = mapped_column(
        ForeignKey("amz_sc_fba_asin_fee.id", ondelete="CASCADE"), index=True
    )
    fee_code: Mapped[str] = mapped_column(
        String(24), comment="referral 佣金 / fulfillment 配送费 / storage 仓储费"
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="BRL")
    is_peak: Mapped[bool | None] = mapped_column(
        nullable=True, comment="页面元素自带的 ispeak；佣金无此属性，为 NULL"
    )
    amount_history: Mapped[list | None] = mapped_column(
        JSON, nullable=True, comment="金额变更轨迹 [{at, amount}]，重抓时追加"
    )

    quote: Mapped["AmazonFeeQuote"] = relationship(back_populates="items")


class AmazonFbmOffer(Base):
    """FBM 推荐报价详情：零尺寸自发货商品的展示数据。

    一条 FBM 报价对应一行，通过 quote_id 与主表 1:1 关联；
    字段来自亚马逊后台「推荐报价详情」卡片，仅用于展示，不参与 FBA 费用计算。
    """

    __tablename__ = "amz_sc_fba_asin_fbm_offer"
    __table_args__ = (
        UniqueConstraint("quote_id", name="uq_fbm_offer_quote"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    quote_id: Mapped[int] = mapped_column(
        ForeignKey("amz_sc_fba_asin_fee.id", ondelete="CASCADE"), index=True
    )
    site: Mapped[str] = mapped_column(String(16), comment="站点编码")
    asin: Mapped[str] = mapped_column(String(20), comment="ASIN")
    currency: Mapped[str] = mapped_column(String(3), default="BRL", comment="币种")
    item_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="推荐报价·商品价格"
    )
    shipping_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="推荐报价·运费"
    )
    ship_from: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="发货地"
    )
    seller_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="卖方"
    )
    raw_attrs: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="原始属性快照"
    )
    captured_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="采集时间"
    )

    quote: Mapped["AmazonFeeQuote"] = relationship(back_populates="fbm_offer")
