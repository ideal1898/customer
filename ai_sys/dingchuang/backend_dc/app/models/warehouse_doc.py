"""仓库单据统一模型。

9 类单据共用一套主表 + 明细表，通过 doc_type 区分：
- receipt            收货单（可关联采购订单，审核后不直接影响库存）
- inspection         质检单（关联收货单，审核后合格数自动生成入库单）
- inbound            入库单（审核即加库存）
- outbound           出库单（审核即减库存，支持指定批次或 FIFO）
- transfer           调拨单（调出仓减、调入仓加）
- stocktake          盘点单（审核按实盘数调整）
- sales_return       销售退货单（审核即加库存）
- removal            移除入库单（FBA/海外仓移除回本地仓，审核即加库存）
- overseas_stocking  海外仓备货单（本地仓出、目标海外仓进）

状态：draft 草稿 / approved 已审核 / cancelled 已作废。
只有 approved 动作写 inventory_movements 并同步 inventories 余额；
作废已审核单据会按原流水反向冲销。
"""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.product import Product
    from app.models.warehouse import Warehouse

# 单据类型 → (中文名, 单号前缀)
DOC_TYPE_META: dict[str, tuple[str, str]] = {
    "receipt": ("收货单", "SH"),
    "inspection": ("质检单", "ZJ"),
    "inbound": ("入库单", "RK"),
    "outbound": ("出库单", "CK"),
    "transfer": ("调拨单", "DB"),
    "stocktake": ("盘点单", "PD"),
    "sales_return": ("销售退货单", "TH"),
    "removal": ("移除入库单", "YC"),
    "overseas_stocking": ("海外仓备货单", "BH"),
}

DOC_TYPE_LABELS = {k: v[0] for k, v in DOC_TYPE_META.items()}

# 需要目标仓的单据
DOC_TYPES_WITH_TARGET = {"transfer", "overseas_stocking"}

# 明细需要"实盘数"的单据
DOC_TYPES_WITH_ACTUAL = {"stocktake"}

# 明细需要"合格/不合格数"的单据
DOC_TYPES_WITH_QUALITY = {"inspection"}

DOC_STATUS_DRAFT = "draft"
DOC_STATUS_APPROVED = "approved"
DOC_STATUS_CANCELLED = "cancelled"
DOC_STATUS_LABELS = {"draft": "草稿", "approved": "已审核", "cancelled": "已作废"}


class WarehouseDocument(Base):
    """仓库单据主表（所有单据类型共用）。"""

    __tablename__ = "warehouse_documents"
    __table_args__ = (
        Index("idx_wdoc_type_status", "doc_type", "status"),
        Index("idx_wdoc_biz_date", "biz_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    doc_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="单据号")
    doc_type: Mapped[str] = mapped_column(String(24), index=True, comment="单据类型")
    status: Mapped[str] = mapped_column(
        String(16), default=DOC_STATUS_DRAFT, index=True, comment="状态 draft/approved/cancelled"
    )
    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey("basic_warehouses.id"), index=True, comment="主仓库"
    )
    target_warehouse_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_warehouses.id"), nullable=True, index=True, comment="目标仓库（调拨/备货）"
    )
    source_doc_type: Mapped[str | None] = mapped_column(
        String(24), nullable=True, comment="来源单据类型 purchase_order/receipt/inspection"
    )
    source_doc_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="来源单据ID")
    source_doc_no: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="来源单据号"
    )
    biz_date: Mapped[date] = mapped_column(Date, comment="业务日期")
    total_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="合计数量"
    )
    remark: Mapped[str | None] = mapped_column(Text, nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="制单人ID")
    creator_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="制单人姓名")
    approved_by: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="审核人ID")
    approver_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="审核人姓名")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="审核时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    warehouse: Mapped["Warehouse"] = relationship(
        foreign_keys=[warehouse_id], lazy="joined"
    )
    target_warehouse: Mapped["Warehouse | None"] = relationship(
        foreign_keys=[target_warehouse_id], lazy="joined"
    )
    items: Mapped[list["WarehouseDocumentItem"]] = relationship(
        back_populates="doc", cascade="all, delete-orphan", lazy="selectin", order_by="WarehouseDocumentItem.line_no"
    )


class WarehouseDocumentItem(Base):
    """仓库单据明细（所有单据类型共用）。

    字段按单据类型使用：
    - 通用：quantity 单据数量
    - 盘点：book_quantity 账面数、actual_quantity 实盘数
    - 质检：qualified_quantity 合格数、unqualified_quantity 不合格数
    """

    __tablename__ = "InvTrans_Invdoc"
    __table_args__ = (Index("idx_wdoc_item_doc", "doc_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    doc_id: Mapped[int] = mapped_column(
        ForeignKey("warehouse_documents.id", ondelete="CASCADE"), index=True, comment="单据ID"
    )
    line_no: Mapped[int] = mapped_column(Integer, default=1, comment="行号")
    product_id: Mapped[int] = mapped_column(
        ForeignKey("basic_products.id"), index=True, comment="产品"
    )
    batch_no: Mapped[str] = mapped_column(String(32), default="", comment="批次号，空串=无批次")
    production_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="生产日期")
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0"), comment="单据数量"
    )
    book_quantity: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 3), nullable=True, comment="盘点账面数"
    )
    actual_quantity: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 3), nullable=True, comment="盘点实盘数"
    )
    qualified_quantity: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 3), nullable=True, comment="质检合格数"
    )
    unqualified_quantity: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 3), nullable=True, comment="质检不合格数"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")

    doc: Mapped[WarehouseDocument] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship(lazy="joined")
