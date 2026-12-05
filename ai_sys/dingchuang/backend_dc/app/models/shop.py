"""店铺管理模型：店铺主表 + 站点子表。

一级（shops）：一个公司主体在某个平台注册的店铺（账号）。
二级（shop_sites）：同一店铺主体下的具体站点，如亚马逊 美/欧/日 站。
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

# 平台取值
PLATFORM_AMAZON = "amazon"
PLATFORM_TIKTOK = "tiktok"
PLATFORM_WALMART = "walmart"
PLATFORMS = [PLATFORM_AMAZON, PLATFORM_TIKTOK, PLATFORM_WALMART]

# 状态取值
SHOP_STATUS_ACTIVE = "active"
SHOP_STATUS_DISABLED = "disabled"


class Shop(Base):
    """店铺主表：一条记录 = 一个公司主体在某平台的店铺（账号）。"""

    __tablename__ = "basic_shops"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shop_name: Mapped[str] = mapped_column(String(64), unique=True, index=True, comment="店铺名称")
    shop_code: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False, comment="店铺业务编码(主表ID)，按平台规则自动生成"
    )
    platform: Mapped[str] = mapped_column(String(32), index=True, comment="平台 amazon/tiktok/walmart")
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_companies.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
        comment="公司主体ID（关联 basic_companies.id）",
    )
    # 历史自由文本字段：仅用于兼容旧数据展示，新建/编辑一律走 company_id
    company: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="公司主体（历史文本）")
    seller_id: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="平台卖家标识")
    address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="店铺地址")
    credit_card: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="信用卡号")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="手机号")
    card_holder: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="持有人")
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_users.id", ondelete="SET NULL"), nullable=True, comment="负责人"
    )
    account_type: Mapped[str] = mapped_column(
        String(16), default="主店铺", server_default="主店铺", index=True,
        comment="账号类型：主店铺/分销店铺/测评店铺（一个店铺只属于一种）"
    )
    status: Mapped[str] = mapped_column(
        String(16), default=SHOP_STATUS_ACTIVE, comment="状态 active/disabled"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    sites: Mapped[list["ShopSite"]] = relationship(
        back_populates="shop",
        cascade="all, delete-orphan",
        order_by="ShopSite.id",
        lazy="selectin",
    )


class ShopSite(Base):
    """店铺站点子表：挂在店铺主表下的具体站点。"""

    __tablename__ = "basic_shop_sites"
    __table_args__ = (
        UniqueConstraint("shop_id", "site", name="uq_shop_site"),
        Index("idx_site_seller_id", "seller_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        ForeignKey("basic_shops.id", ondelete="CASCADE"), index=True, comment="所属店铺"
    )
    site: Mapped[str] = mapped_column(String(32), comment="站点编码，如 US/UK/DE/JP")
    country: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="国家/地区")
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="币种")
    seller_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="该站点组的卖家号(卖家记号)")
    region_code: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="区域码 NA/EU/ME")
    merchant_token_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="卖家号最近采集时间")
    status: Mapped[str] = mapped_column(
        String(16), default=SHOP_STATUS_ACTIVE, comment="状态 active/disabled"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    shop: Mapped[Shop] = relationship(back_populates="sites")


# 账号类型取值（一个店铺只属于一种）
ACCOUNT_TYPE_MAIN = "主店铺"
ACCOUNT_TYPE_DISTRIBUTION = "分销店铺"
ACCOUNT_TYPE_REVIEW = "测评店铺"
ACCOUNT_TYPES = [ACCOUNT_TYPE_MAIN, ACCOUNT_TYPE_DISTRIBUTION, ACCOUNT_TYPE_REVIEW]


class ShopBrand(Base):
    """店铺-品牌关联：一个店铺可关联多个品牌，品牌来自 basic_brands。"""

    __tablename__ = "basic_shop_brands"
    __table_args__ = (
        UniqueConstraint("shop_id", "brand_id", name="uq_shop_brand"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        ForeignKey("basic_shops.id", ondelete="CASCADE"), index=True, comment="所属店铺"
    )
    brand_id: Mapped[int] = mapped_column(
        ForeignKey("basic_brands.id", ondelete="CASCADE"), index=True, comment="关联品牌"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ShopProductCategory(Base):
    """店铺-产品分类关联：分类取自新品项目(pro_dev_projects)分类树。"""

    __tablename__ = "basic_shop_product_categories"
    __table_args__ = (
        UniqueConstraint("shop_id", "category_id", name="uq_shop_product_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        ForeignKey("basic_shops.id", ondelete="CASCADE"), index=True, comment="所属店铺"
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="CASCADE"), index=True, comment="产品分类ID（新品项目分类树）"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ShopPlanItem(Base):
    """店铺规划明细：一行 = 一个品牌 + 一个父级产品分类。"""

    __tablename__ = "basic_shop_plan_items"
    __table_args__ = (
        UniqueConstraint("shop_id", "brand_id", "category_id", name="uq_shop_plan_item"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        ForeignKey("basic_shops.id", ondelete="CASCADE"), index=True, comment="所属店铺"
    )
    brand_id: Mapped[int] = mapped_column(
        ForeignKey("basic_brands.id", ondelete="CASCADE"), index=True, comment="品牌ID"
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="CASCADE"), index=True, comment="父级产品分类ID（level=1）"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
