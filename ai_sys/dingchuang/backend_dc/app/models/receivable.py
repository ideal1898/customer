from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

# 应收台账状态
RECEIVABLE_STATUS_LABELS: dict[str, str] = {
    "open": "未收款",
    "partial": "部分收款",
    "settled": "已收清",
    "void": "已作废",
}

# 收款单状态
RECEIPT_STATUS_LABELS: dict[str, str] = {
    "draft": "草稿",
    "pending": "待审批",
    "rejected": "已驳回",
    "confirmed": "已确认",
    "void": "已作废",
}

# 收款单业务类型：关联应收核销 / 其他收款（预收、退款收回等）
RECEIPT_BIZ_TYPES: list[str] = ["receivable", "other"]

RECEIPT_BIZ_LABELS: dict[str, str] = {
    "receivable": "应收核销",
    "other": "其他收款",
}


class FinanceReceivable(Base):
    """应收台账（往来管理）。

    系统里暂没有销售订单表，因此应收以「台账」形式登记：客户、来源单据号、
    原币金额与汇率、到期日。收款单在核销时按本表扣减，received_cny 为累计已收
    （折人民币），不存余额列，余额 = amount_cny - received_cny，避免两处口径不一致。
    """

    __tablename__ = "finance_receivables"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    receivable_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="应收单号，系统生成"
    )

    customer_name: Mapped[str] = mapped_column(String(128), index=True, comment="客户名称（手工填写）")
    source_type: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="来源类型，如 销售订单/平台结算/其他"
    )
    source_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="来源单号")
    biz_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="业务日期")

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="应收金额（原币）")
    currency: Mapped[str] = mapped_column(String(3), default="CNY", comment="币种，默认 CNY")
    exchange_rate: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), default=Decimal("1"), comment="汇率，CNY 恒为 1"
    )
    amount_cny: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="折人民币金额"
    )
    received_cny: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="累计已收（折人民币）"
    )

    due_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="到期日")
    status: Mapped[str] = mapped_column(
        String(16), default="open", index=True, comment="open/partial/settled/void"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(nullable=True, comment="创建人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    @property
    def balance_cny(self) -> Decimal:
        return (Decimal(self.amount_cny or 0) - Decimal(self.received_cny or 0)).quantize(
            Decimal("0.01")
        )


class ReceiptOrder(Base):
    """收款单：客户回款登记，可同时核销多笔应收。

    - amount 为本次实际到账金额（原币），核销明细合计不得超过到账金额；
    - 差额部分视为未核销（预收），保留在单据上便于后续补核销；
    - 确认收款时写一条 finance_payment_transactions（direction=1 收款），账钱一次动作两处留痕。
    """

    __tablename__ = "finance_receipt_orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    receipt_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="收款单号，系统生成"
    )
    receipt_date: Mapped[date] = mapped_column(Date, comment="收款日期")

    customer_name: Mapped[str] = mapped_column(String(128), index=True, comment="客户/付款方")
    biz_type: Mapped[str] = mapped_column(
        String(16), default="receivable", comment="receivable 应收核销 / other 其他收款"
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="收款金额（原币）")
    currency: Mapped[str] = mapped_column(String(3), default="CNY", comment="币种，默认 CNY")
    exchange_rate: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), default=Decimal("1"), comment="汇率，CNY 恒为 1"
    )
    amount_cny: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="折人民币金额"
    )
    settled_cny: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="已核销应收金额（折人民币）"
    )

    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_fund_accounts.id"), nullable=True, index=True, comment="收款账户"
    )
    account_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收款账户名称快照")
    pay_method: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="收款方式")

    status: Mapped[str] = mapped_column(
        String(16),
        default="draft",
        index=True,
        comment="draft/pending/rejected/confirmed/void；只有 confirmed 才计入应收核销与资金流水",
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="提交审批时间")
    wf_instance_id: Mapped[int | None] = mapped_column(
        nullable=True, index=True, comment="当前审批流程实例ID"
    )
    current_node_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="当前审批节点名称快照"
    )
    reject_reason: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="驳回原因"
    )
    transaction_id: Mapped[int | None] = mapped_column(nullable=True, comment="对应资金流水ID")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(nullable=True, comment="创建人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    settlements: Mapped[list["ReceiptSettlement"]] = relationship(
        back_populates="receipt",
        cascade="all, delete-orphan",
        order_by="ReceiptSettlement.id",
        lazy="selectin",
    )


class ReceiptSettlement(Base):
    """收款核销明细：一笔收款单冲抵某一笔应收的金额。"""

    __tablename__ = "finance_receipt_settlements"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    receipt_id: Mapped[int] = mapped_column(
        ForeignKey("finance_receipt_orders.id", ondelete="CASCADE"), index=True, comment="所属收款单"
    )
    receivable_id: Mapped[int] = mapped_column(
        ForeignKey("finance_receivables.id"), index=True, comment="被核销的应收单"
    )
    receivable_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="应收单号快照")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="核销金额（原币）")
    amount_cny: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="核销金额（折人民币）")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    receipt: Mapped[ReceiptOrder] = relationship(back_populates="settlements")
