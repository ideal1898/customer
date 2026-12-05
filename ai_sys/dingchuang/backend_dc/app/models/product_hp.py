"""货盘产品模型：独立主表 basic_product_hp。

设计要点：
- 与「产品管理」的 basic_products 完全隔离，货盘产品单独一张表、单独一套 CRUD；
- 主体字段参照产品主表（编码/名称/分类/单位/采购价/尾程物流/库存/安全库存/状态/备注）；
- 分类使用独立的 basic_product_hp_category，与产品管理（复用新品项目）彻底分开；
- 额外补充货盘/装柜常用信息：每托件数、每托箱数、托盘规格、毛重；
- 只建这一张表，不引入组合明细、线上来源链接等需要附表的复杂功能。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.product_hp_category import ProductHPCategory
from app.models.product_hp_group import ProductHPGroup
from app.models.product_hp_package import ProductHPPackage
from app.models.product_hp_series import ProductHPSeries

PRODUCT_HP_STATUS_ACTIVE = "active"
PRODUCT_HP_STATUS_DISABLED = "disabled"
PRODUCT_HP_STATUSES = [PRODUCT_HP_STATUS_ACTIVE, PRODUCT_HP_STATUS_DISABLED]


class ProductHP(Base):
    """货盘产品主表。"""

    __tablename__ = "basic_product_hp"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="货盘产品编码")
    name: Mapped[str] = mapped_column(String(128), index=True, comment="货盘产品名称")
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_product_hp_category.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="产品类别（货盘产品专用 category 表）",
    )
    series_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_product_hp_series.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="产品系列（档案表）",
    )
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_product_hp_group.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="产品分组（档案表）",
    )
    package_count: Mapped[int] = mapped_column(
        Integer, default=1, comment="包裹数量，默认 1"
    )
    unit: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="单位")
    stock_qty: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="现有库存"
    )
    safe_stock_qty: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="安全库存"
    )
    pcs_per_pallet: Mapped[int] = mapped_column(Integer, default=0, comment="每托件数")
    carton_qty: Mapped[int] = mapped_column(Integer, default=0, comment="每托箱数")
    pallet_spec: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="托盘规格，如 120x100x150 cm"
    )
    gross_weight: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="毛重(kg)（旧字段，兼容保留）"
    )
    # ---- PDF 批量导入字段（双单位并存，读不到留空）----
    series: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="系列（路径型号，可人工改）"
    )
    purchase_price: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="采购价（USD，路径解析或人工录入）"
    )
    freight: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="尾程物流费（USD，路径解析或人工录入）"
    )
    peak_freight: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="旺季尾程物流价（10月-3月，USD）"
    )
    off_peak_freight: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="淡季尾程物流价（4月-9月，USD）"
    )
    water_freight: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="跑水物流价（USD）"
    )
    currency: Mapped[str | None] = mapped_column(
        String(8), nullable=True, default="USD", comment="结算币种，默认 USD"
    )
    sales_country: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="销售国家（PDF 导入时人工指定）"
    )
    # 产品尺寸：长宽高各自 cm/inch
    product_size_length_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    product_size_length_inch: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    product_size_width_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    product_size_width_inch: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    product_size_height_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    product_size_height_inch: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    # 包装尺寸：长宽高各自 cm/inch
    package_size_length_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_length_inch: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_width_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_width_inch: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_height_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_height_inch: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    # 净重 / 毛重 / 承重：各自 kg/lbs
    net_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    net_weight_lbs: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    gross_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    gross_weight_lbs: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    load_capacity_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    load_capacity_lbs: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), default=PRODUCT_HP_STATUS_ACTIVE, comment="状态 active/disabled"
    )
    is_series_default: Mapped[bool] = mapped_column(
        Integer, default=0, comment="是否为所属产品系列的默认成本产品(每个系列限一个)"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    category: Mapped["ProductHPCategory | None"] = relationship(lazy="joined")
    series_info: Mapped["ProductHPSeries | None"] = relationship(
        "ProductHPSeries", foreign_keys=[series_id], lazy="joined"
    )
    group_info: Mapped["ProductHPGroup | None"] = relationship(
        "ProductHPGroup", foreign_keys=[group_id], lazy="joined"
    )
    packages: Mapped[list["ProductHPPackage"]] = relationship(
        "ProductHPPackage",
        foreign_keys="ProductHPPackage.product_id",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="ProductHPPackage.package_no",
    )
