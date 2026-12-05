from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# 池内事项状态：pending 待生成请款申请单 / generated 已生成 / cancelled 已作废
POOL_STATUSES: list[str] = ["pending", "generated", "cancelled"]

POOL_STATUS_LABELS: dict[str, str] = {
    "pending": "待生成",
    "generated": "已生成请款申请单",
    "cancelled": "已作废",
}

# 款项性质：普通付款 / 保证金押金（预付性质，付款后需核销）
SETTLE_TYPES: list[str] = ["normal", "deposit"]

SETTLE_TYPE_LABELS: dict[str, str] = {
    "normal": "普通付款",
    "deposit": "保证金/押金",
}

# 款项分类（请款池左侧分类栏，参照领星）
POOL_CATEGORIES: list[tuple[str, str]] = [
    ("purchase", "采购款"),
    ("first_leg", "头程款"),
    ("overseas_warehouse", "海外仓款"),
    ("operation", "运营款"),
    ("rent", "租金请款申请单"),
]

POOL_CATEGORY_LABELS: dict[str, str] = dict(POOL_CATEGORIES)


class PaymentPoolItem(Base):
    """请款池待付事项。

    流程约定：部门把付款需求先登记进池子（可批量），出纳/财务勾选后「生成请款申请单」，
    生成后进入请款申请单流程（审批 → 付款），池内事项同步置 generated 并回写请款申请单号，
    保证一条需求只生成一张单，不会重复付款。
    """

    __tablename__ = "finance_payment_pool_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="池内事项编号，系统生成"
    )

    title: Mapped[str] = mapped_column(String(255), comment="事项名称/用途")
    category: Mapped[str] = mapped_column(
        String(32),
        default="purchase",
        index=True,
        comment="款项分类 purchase/first_leg/overseas_warehouse/operation",
    )
    apply_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="申请日期（决定池单号年月）")
    product_cat: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="产品分类（父级），辅助核算维度")
    source_type: Mapped[str] = mapped_column(String(16), default="request", comment="分录单据类型，固定 request")
    entity: Mapped[str] = mapped_column(String(16), default="mainland", comment="付款主体 mainland/hk，决定会计准则")
    account_type: Mapped[str] = mapped_column(String(24), default="bank", comment="账号类型 bank/wechat/alipay/jd/taobao/xianyu")
    rcv_account: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收款账号")
    rcv_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="收款姓名")
    rcv_bank: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="开户行/渠道")
    rcv_remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="收款备注（转账附言）")
    pay_account_id: Mapped[int | None] = mapped_column(nullable=True, comment="我司付款账户ID")
    fee: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="手续费（香港万里汇）")
    voucher_id: Mapped[int | None] = mapped_column(nullable=True, comment="审批通过后生成的凭证ID")
    department: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="申请部门")
    applicant_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="申请人（手工填写）"
    )

    expense_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_expense_types.id"), nullable=True, index=True, comment="费用类型"
    )
    expense_type_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="费用类型名称快照"
    )
    subject_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_accounting_subjects.id"), nullable=True, index=True, comment="会计科目"
    )
    subject_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="科目编码快照")
    subject_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="科目名称快照")

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="预估金额（原币）")
    currency: Mapped[str] = mapped_column(String(3), default="CNY", comment="币种，默认 CNY")
    exchange_rate: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), default=Decimal("1"), comment="汇率，CNY 恒为 1"
    )
    amount_cny: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="折人民币金额"
    )

    payee: Mapped[str] = mapped_column(String(128), comment="收款方")
    payee_account_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收款账号")
    payee_bank: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="收款开户行")
    expect_pay_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="期望付款日")

    settle_type: Mapped[str] = mapped_column(
        String(16), default="normal", comment="normal 普通付款 / deposit 保证金押金"
    )
    status: Mapped[str] = mapped_column(
        String(16), default="pending", index=True, comment="pending/generated/cancelled"
    )

    request_id: Mapped[int | None] = mapped_column(nullable=True, index=True, comment="生成的请款申请单ID")
    request_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="生成的请款申请单号")
    generated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="生成时间")

    payment_note: Mapped[str | None] = mapped_column(Text, nullable=True, comment="请款说明，生成请款申请单时带入并推企微审批")
    is_paid: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否已付款，默认否")

    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(nullable=True, comment="创建人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
