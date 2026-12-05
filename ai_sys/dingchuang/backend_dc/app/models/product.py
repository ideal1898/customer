"""产品管理模型：产品主表（普通/组合）+ 组合明细。

设计要点：
- 产品分类不再单独建表，直接复用「新品开发 → 新品项目」（pro_dev_projects）：
  一个新品项目就是一个产品分类，产品管理侧的增删改统一在新品项目里维护；
- 普通产品与组合产品共用一张 products 主表，靠 product_type 区分；
- 组合产品是独立库存主体（stock_qty 自己持有），独立定价（price_mode）；
- 组合明细 product_bundle_items 仅组合产品有记录，成本按明细自动汇总；
- BOM 组装/拆解暂不实现，后续库存模块需要时再扩展。
"""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.new_product import NewProductProject

if TYPE_CHECKING:
    from app.models.product_source import ProductSource

# 产品类型
PRODUCT_TYPE_NORMAL = "normal"
PRODUCT_TYPE_COMBO = "combo"
PRODUCT_TYPES = [PRODUCT_TYPE_NORMAL, PRODUCT_TYPE_COMBO]

# 组合品定价方式：manual=手动定价，auto=按明细售价加总
PRICE_MODE_MANUAL = "manual"
PRICE_MODE_AUTO = "auto"
PRICE_MODES = [PRICE_MODE_MANUAL, PRICE_MODE_AUTO]

# 状态
PRODUCT_STATUS_ACTIVE = "active"
PRODUCT_STATUS_DISABLED = "disabled"
PRODUCT_STATUSES = [PRODUCT_STATUS_ACTIVE, PRODUCT_STATUS_DISABLED]


class Product(Base):
    """产品主表：普通产品与组合产品共用。

    - 普通产品：price/cost 手工维护；
    - 组合产品：price 按 price_mode 决定（手动或按明细售价加总），
      cost 一律按明细自动汇总，不手工填，保证毛利算得准。
    """

    __tablename__ = "basic_products"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="产品编码")
    name: Mapped[str] = mapped_column(String(128), index=True, comment="产品名称")
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="所属分类（即新品项目）",
    )
    unit: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="单位")
    product_type: Mapped[str] = mapped_column(
        String(16), default=PRODUCT_TYPE_NORMAL, index=True, comment="类型 normal/combo"
    )
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"), comment="售价")
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"), comment="成本")
    price_mode: Mapped[str] = mapped_column(
        String(16), default=PRICE_MODE_MANUAL, comment="组合品定价方式 manual/auto"
    )
    # 组合产品是独立库存主体，与普通产品一样持有自己的现存量
    stock_qty: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="现有库存"
    )
    safe_stock_qty: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="安全库存"
    )
    status: Mapped[str] = mapped_column(
        String(16), default=PRODUCT_STATUS_ACTIVE, comment="状态 active/disabled"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    category: Mapped["NewProductProject | None"] = relationship(lazy="joined")
    bundle_items: Mapped[list["ProductBundleItem"]] = relationship(
        back_populates="combo",
        foreign_keys="ProductBundleItem.combo_id",
        cascade="all, delete-orphan",
        order_by="ProductBundleItem.id",
        lazy="selectin",
    )
    # 线上来源链接：一个产品可挂多条（1688 同款多供应商）
    sources: Mapped[list["ProductSource"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductSource.id",
        lazy="selectin",
    )


class ProductBundleItem(Base):
    """组合明细：组合产品 → 子产品（仅普通产品可作子品，禁止组合嵌套）。"""

    __tablename__ = "basic_product_bundle_items"
    __table_args__ = (UniqueConstraint("combo_id", "item_id", name="uq_bundle_item"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    combo_id: Mapped[int] = mapped_column(
        ForeignKey("basic_products.id", ondelete="CASCADE"), index=True, comment="组合产品"
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("basic_products.id", ondelete="CASCADE"), index=True, comment="子产品"
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("1"), comment="数量")

    combo: Mapped[Product] = relationship(back_populates="bundle_items", foreign_keys=[combo_id])
    item: Mapped[Product] = relationship(foreign_keys=[item_id], lazy="joined")
