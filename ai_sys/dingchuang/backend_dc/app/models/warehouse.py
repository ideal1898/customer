"""仓库管理模块模型。

模块结构：
- 仓库档案（warehouses）：自建仓 / 海外仓 / FBA仓 / 虚拟仓 / 供应商仓库
- 库存余额（inventories）：仓库 × 产品 × 批次，batch_no 为空串表示无批次
- 库存流水（inventory_movements）：所有单据审核后统一写这里，保证库存可追溯

单据（收货/质检/出入库/调拨/盘点等）在后续迭代中逐步接入，
统一约定：只有单据审核动作才写 inventory_movements 并同步 inventories 余额。
"""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.product import Product
    from app.models.purchase import Supplier

# 仓库类型（供应商仓 / 第三方仓 / 平台仓 / 自建仓）
WAREHOUSE_TYPE_SUPPLIER = "supplier"  # 供应商仓（供应商代管，需绑定供应商）
WAREHOUSE_TYPE_THIRD_PARTY = "third_party"  # 第三方仓（第三方仓储服务商）
WAREHOUSE_TYPE_PLATFORM = "platform"  # 平台仓（FBA / WFS 等平台仓）
WAREHOUSE_TYPE_SELF = "self"  # 自建仓
WAREHOUSE_TYPES = (
    WAREHOUSE_TYPE_SUPPLIER,
    WAREHOUSE_TYPE_THIRD_PARTY,
    WAREHOUSE_TYPE_PLATFORM,
    WAREHOUSE_TYPE_SELF,
)

# 平台仓所属平台
WAREHOUSE_PLATFORMS = ("amazon", "walmart", "tiktok", "ebay", "shein", "other")

# 流水类型
MOVEMENT_PURCHASE_IN = "purchase_in"  # 采购收货入库
MOVEMENT_SALE_OUT = "sale_out"  # 销售出库
MOVEMENT_RETURN_IN = "return_in"  # 销售退货入库
MOVEMENT_REMOVAL_IN = "removal_in"  # FBA移除入库
MOVEMENT_STOCKING_OUT = "stocking_out"  # 海外仓备货出库
MOVEMENT_STOCKING_IN = "stocking_in"  # 海外仓备货入库
MOVEMENT_TRANSFER_OUT = "transfer_out"  # 调拨出库
MOVEMENT_TRANSFER_IN = "transfer_in"  # 调拨入库
MOVEMENT_ADJUST = "adjust"  # 盘点调整
MOVEMENT_OTHER_IN = "other_in"  # 其他入库
MOVEMENT_OTHER_OUT = "other_out"  # 其他出库


class Warehouse(Base):
    """仓库档案。

    type 区分仓库用途：supplier=供应商仓 / third_party=第三方仓 / platform=平台仓 / self=自建仓。
    - supplier 必须关联 supplier_id（供应商）
    - third_party 必须关联 supplier_id（服务商）
    - platform 必须填写 platform（所属平台，如 amazon / walmart）
    """

    __tablename__ = "basic_warehouses"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="仓库编码")
    name: Mapped[str] = mapped_column(String(128), index=True, comment="仓库名称")
    type: Mapped[str] = mapped_column(String(16), default=WAREHOUSE_TYPE_SELF, index=True, comment="仓库类型")
    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_suppliers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="供应商仓的供应商 / 第三方仓的服务商（对应类型时必填）",
    )
    platform: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="平台仓所属平台（type=platform 时必填）"
    )
    country: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="国家/地区")
    address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="仓库地址")
    manager: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="负责人")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系电话")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    supplier: Mapped["Supplier | None"] = relationship(lazy="joined")

    @property
    def supplier_name(self) -> str | None:
        return self.supplier.name if self.supplier else None


class Inventory(Base):
    """库存余额：一行 = 仓库 × 产品 × 批次。

    batch_no 为空串表示无批次管理的库存（默认批次）；
    需要批次管理的入库单据产生批次号后，按批次单独成行。
    """

    __tablename__ = "InvTrans_qty_whsku_batch_total"
    __table_args__ = (
        UniqueConstraint("warehouse_id", "product_id", "batch_no", name="uq_inv_wh_product_batch"),
        Index("idx_inv_wh_product", "warehouse_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey("basic_warehouses.id", ondelete="CASCADE"), index=True, comment="仓库"
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("basic_products.id", ondelete="CASCADE"), index=True, comment="产品"
    )
    batch_no: Mapped[str] = mapped_column(String(32), default="", comment="批次号，空串=无批次")
    production_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="生产日期")
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="现存量"
    )
    locked_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="占用量（待出库等）"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    warehouse: Mapped["Warehouse"] = relationship(lazy="joined")
    product: Mapped["Product"] = relationship(lazy="joined")


class InventoryMovement(Base):
    """库存流水：只增不改，所有单据审核后写这里。

    quantity 一律为正数，方向由 movement_type 表达（*_in / *_out / adjust）。
    before/after 记录变动前后该行库存余量，便于对账追溯。
    """

    __tablename__ = "InvTrans_qty_whsku_batch_detail"
    __table_args__ = (
        Index("idx_mov_wh_product", "warehouse_id", "product_id"),
        Index("idx_mov_ref", "ref_doc_type", "ref_doc_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey("basic_warehouses.id", ondelete="CASCADE"), index=True, comment="仓库"
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("basic_products.id", ondelete="CASCADE"), index=True, comment="产品"
    )
    batch_no: Mapped[str] = mapped_column(String(32), default="", comment="批次号，空串=无批次")
    movement_type: Mapped[str] = mapped_column(String(24), index=True, comment="流水类型")
    direction: Mapped[str] = mapped_column(String(8), comment="方向 in/out/adjust")
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), comment="变动数量（正数）")
    before_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="变动前余量"
    )
    after_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="变动后余量"
    )
    ref_doc_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单据类型")
    ref_doc_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="来源单据ID")
    ref_doc_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="来源单据号")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("sys_users.id", ondelete="SET NULL"), nullable=True, comment="操作人"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    warehouse: Mapped["Warehouse"] = relationship(lazy="joined")
    product: Mapped["Product"] = relationship(lazy="joined")
