"""采购管理模块模型。

模块结构：
- 供应商（suppliers）
- 采购价目表（price_list）+ 调价记录（price_change_logs）
- 普通采购订单（purchase_orders + purchase_order_items，明细带价格快照与来源价目行ID）
- 模具采购订单（mold_orders + mold_order_items + mold_payment_nodes，价格手填，不走价目表）
- 样品采购（sample_orders + sample_order_items，价格手填，不走价目表）
- 三类单据表头均有产品分类（product_category_id/name，取「新品项目」，表头单选）；
  明细行的产品分类由表头强制带入，不允许单独修改。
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Supplier(Base):
    """供应商档案。

    types 用逗号分隔标记该供应商可承接的业务：general=普通 / mold=模具 / sample=样品 / hp=货盘。
    """

    __tablename__ = "basic_suppliers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="供应商编码")
    name: Mapped[str] = mapped_column(String(128), index=True, comment="供应商名称")
    types: Mapped[str] = mapped_column(String(64), default="general", comment="业务类型: general,mold,sample,hp")
    contact_person: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="联系人")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系电话")
    tax_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="税号")
    address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="地址")
    settle_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="结算方式: 月结/票到/款到")
    payment_days: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="账期天数")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class PriceList(Base):
    """采购价目表：一行 = 供应商 × 物料 的当前生效价。

    调价只允许通过"调价"动作产生 price_change_log 并更新 current_price，原记录不删。
    """

    __tablename__ = "pur_price_list"
    __table_args__ = (
        UniqueConstraint("supplier_id", "material_code", name="uq_price_supplier_material"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("basic_suppliers.id"), index=True, comment="供应商"
    )
    material_code: Mapped[str] = mapped_column(String(64), index=True, comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), comment="物料名称")
    unit: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="单位")
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("13.00"), comment="税率%")
    current_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), comment="当前价")
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True, comment="生效日期")
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True, comment="失效日期")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否生效")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    supplier: Mapped[Supplier] = relationship(lazy="selectin")
    change_logs: Mapped[list["PriceChangeLog"]] = relationship(
        back_populates="price_list", cascade="all, delete-orphan", lazy="selectin"
    )


class PriceChangeLog(Base):
    """调价记录：每次价格变动的留痕，只增不改不删。"""

    __tablename__ = "pur_price_change_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    price_list_id: Mapped[int] = mapped_column(
        ForeignKey("pur_price_list.id", ondelete="CASCADE"), index=True, comment="价目行"
    )
    old_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), comment="调前价格")
    new_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), comment="调后价格")
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="调整原因")
    changed_by: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="调整人用户ID")
    changed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="调整时间")

    price_list: Mapped[PriceList] = relationship(back_populates="change_logs")


class PurchaseOrder(Base):
    """普通采购订单主表。

    状态流转：draft → submitted → approved → partial → completed → closed。
    审批流字段（audit_*）先预留，后续接审批流时启用。
    """

    __tablename__ = "pur_purchase_orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="订单号")
    supplier_id: Mapped[int] = mapped_column(ForeignKey("basic_suppliers.id"), index=True, comment="供应商")
    product_category_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="产品分类ID（新品项目，表头单选）"
    )
    product_category_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="产品分类名称快照（表头）"
    )
    order_date: Mapped[date] = mapped_column(Date, comment="下单日期")
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="交货日期")
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="总金额")
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True, comment="状态")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="制单人用户ID")
    audit_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="审核人用户ID（预留）")
    audit_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="审核时间（预留）")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    supplier: Mapped[Supplier] = relationship(lazy="selectin")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )


class PurchaseOrderItem(Base):
    """普通采购订单明细。

    unit_price 是下单时刻的价格快照，之后永不随价目表联动更新；
    price_list_id 记录价格来源（可空：允许价目表外手工议价）。
    """

    __tablename__ = "pur_purchase_order_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("pur_purchase_orders.id", ondelete="CASCADE"), index=True, comment="订单"
    )
    material_code: Mapped[str] = mapped_column(String(64), comment="物料编码")
    material_name: Mapped[str] = mapped_column(String(128), comment="物料名称")
    product_category_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="产品分类ID（由表头带入，不可单独修改）"
    )
    product_category_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="产品分类名称快照（由表头带入）"
    )
    unit: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="单位")
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("1"), comment="数量")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), comment="单价快照")
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("13.00"), comment="税率%快照")
    price_list_id: Mapped[int | None] = mapped_column(
        ForeignKey("pur_price_list.id"), nullable=True, comment="来源价目行ID"
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="金额")
    received_qty: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"), comment="已入库数量")

    order: Mapped[PurchaseOrder] = relationship(back_populates="items")


class MoldOrder(Base):
    """模具采购订单：价格手工填写，不走价目表。"""

    __tablename__ = "pur_mold_orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="订单号")
    supplier_id: Mapped[int] = mapped_column(ForeignKey("basic_suppliers.id"), index=True, comment="供应商")
    product_category_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="产品分类ID（新品项目，表头单选）"
    )
    product_category_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="产品分类名称快照（表头）"
    )
    mold_code: Mapped[str] = mapped_column(String(64), comment="模具编号")
    mold_name: Mapped[str] = mapped_column(String(128), comment="模具名称")
    cavity_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="腔穴数")
    mold_material: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="模具材质")
    life_cycles: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="设计寿命(模次)")
    total_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="开模总价")
    acceptance_criteria: Mapped[str | None] = mapped_column(Text, nullable=True, comment="验收标准")
    order_date: Mapped[date] = mapped_column(Date, comment="下单日期")
    expected_delivery: Mapped[date | None] = mapped_column(Date, nullable=True, comment="预计交模日期")
    status: Mapped[str] = mapped_column(String(16), default="designing", index=True,
                                        comment="状态: designing/molding/trial/accepted/settled")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="制单人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    supplier: Mapped[Supplier] = relationship(lazy="selectin")
    items: Mapped[list["MoldOrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )
    payment_nodes: Mapped[list["MoldPaymentNode"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )


class MoldOrderItem(Base):
    """模具采购订单明细行：产品分类由表头带入，不可单独修改。"""

    __tablename__ = "pur_mold_order_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("pur_mold_orders.id", ondelete="CASCADE"), index=True, comment="模具订单"
    )
    product_category_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="产品分类ID（由表头带入，不可单独修改）"
    )
    product_category_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="产品分类名称快照（由表头带入）"
    )
    mold_code: Mapped[str] = mapped_column(String(64), comment="模具编号")
    mold_name: Mapped[str] = mapped_column(String(128), comment="模具名称")
    cavity_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="腔穴数")
    mold_material: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="模具材质")
    life_cycles: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="设计寿命(模次)")
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="开模价格")

    order: Mapped[MoldOrder] = relationship(back_populates="items")


class MoldPaymentNode(Base):
    """模具付款节点：分期付款计划。"""

    __tablename__ = "pur_mold_payment_nodes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    mold_order_id: Mapped[int] = mapped_column(
        ForeignKey("pur_mold_orders.id", ondelete="CASCADE"), index=True, comment="模具订单"
    )
    stage_no: Mapped[int] = mapped_column(Integer, default=1, comment="期数")
    ratio: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"), comment="比例%")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="金额")
    trigger_desc: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="触发条件")
    is_paid: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否已付")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="付款时间")

    order: Mapped[MoldOrder] = relationship(back_populates="payment_nodes")


class SampleOrder(Base):
    """样品采购：轻量单据，价格手工填写，不走价目表。"""

    __tablename__ = "pur_sample_orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sample_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="样品单号")
    supplier_id: Mapped[int] = mapped_column(ForeignKey("basic_suppliers.id"), index=True, comment="供应商")
    product_category_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="产品分类ID（新品项目，表头单选）"
    )
    product_category_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="产品分类名称快照（表头）"
    )
    sample_name: Mapped[str] = mapped_column(String(128), comment="样品名称")
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("1"), comment="数量")
    unit: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="单位")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=Decimal("0"), comment="单价")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="金额")
    fee_bearer: Mapped[str] = mapped_column(String(16), default="ours",
                                            comment="费用承担方: ours=我方/supplier=供应商/customer=客户")
    purpose: Mapped[str] = mapped_column(String(16), default="approval",
                                         comment="用途: approval=产品认可/test=测试/customer=客户送样")
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True,
                                        comment="状态: draft/received/accepted/rejected")
    converted_order_id: Mapped[int | None] = mapped_column(
        ForeignKey("pur_purchase_orders.id"), nullable=True, comment="转量产关联的采购订单ID"
    )
    order_date: Mapped[date] = mapped_column(Date, comment="申请日期")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="制单人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    items: Mapped[list["SampleOrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )


class SampleOrderItem(Base):
    """样品采购明细行：产品分类由表头带入，不可单独修改。"""

    __tablename__ = "pur_sample_order_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("pur_sample_orders.id", ondelete="CASCADE"), index=True, comment="样品单"
    )
    product_category_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="产品分类ID（由表头带入，不可单独修改）"
    )
    product_category_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="产品分类名称快照（由表头带入）"
    )
    sample_name: Mapped[str] = mapped_column(String(128), comment="样品名称")
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("1"), comment="数量")
    unit: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="单位")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=Decimal("0"), comment="单价")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="金额")

    order: Mapped[SampleOrder] = relationship(back_populates="items")
