from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CURRENCY_DEFAULT = "CNY"


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_name: str
    file_size: int = 0
    content_type: str | None = None
    created_at: datetime | None = None


class DepositSettlementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    settle_way: str = "refund"
    settle_way_label: str | None = None
    amount: Decimal
    amount_cny: Decimal
    settled_at: datetime | None = None
    ref_no: str | None = None
    remark: str | None = None


class PaymentRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_no: str
    applicant_id: int
    applicant_name: str = ""
    department: str | None = None
    apply_date: date

    purpose: str
    expense_type_id: int | None = None
    expense_type_name: str | None = None
    subject_id: int | None = None
    subject_code: str | None = None
    subject_name: str | None = None
    auxiliary: str | None = None
    pool_no: str | None = None
    pool_cat: str | None = None
    product_cat: str | None = None
    entity: str = "mainland"
    account_type: str = "bank"
    rcv_account: str | None = None
    rcv_name: str | None = None
    rcv_bank: str | None = None
    rcv_remark: str | None = None
    fee: Decimal = Decimal("0")
    voucher_id: int | None = None

    amount: Decimal
    currency: str = CURRENCY_DEFAULT
    exchange_rate: Decimal = Decimal("1")
    amount_cny: Decimal = Decimal("0")

    payee: str
    payee_account_no: str | None = None
    payee_bank: str | None = None
    expect_pay_date: date | None = None

    status: str = "draft"
    status_label: str | None = None
    submitted_at: datetime | None = None
    wf_instance_id: int | None = None
    current_node_name: str | None = None
    approved_by: int | None = None
    approved_by_name: str | None = None
    approved_at: datetime | None = None
    reject_reason: str | None = None

    pay_account_id: int | None = None
    pay_account_name: str | None = None
    pay_method: str | None = None
    paid_at: datetime | None = None
    paid_by: int | None = None
    transaction_id: int | None = None

    settle_type: str = "normal"
    settle_type_label: str | None = None
    settled_cny: Decimal = Decimal("0")
    settle_balance_cny: Decimal = Decimal("0")

    payment_note: str | None = None
    is_paid: bool = False
    wecom_sp_no: str | None = None
    wecom_sp_status: str | None = None

    remark: str | None = None
    created_at: datetime | None = None
    attachments: list[AttachmentOut] = Field(default_factory=list)
    settlements: list[DepositSettlementOut] = Field(default_factory=list)


class PaymentRequestCreate(BaseModel):
    apply_date: date | None = Field(default=None, description="申请日期，缺省今天")
    department: str | None = Field(default=None, max_length=64)
    purpose: str = Field(min_length=1, max_length=255, description="用途/事由")
    expense_type_id: int | None = None
    subject_id: int | None = None
    auxiliary: str | None = Field(default=None, description="辅助核算，JSON 字符串")
    pool_no: str | None = Field(default=None, max_length=32)
    pool_cat: str | None = Field(default=None, max_length=32)
    product_cat: str | None = Field(default=None, max_length=64)
    entity: str = Field(default="mainland")
    account_type: str = Field(default="bank")
    rcv_account: str | None = Field(default=None, max_length=64)
    rcv_name: str | None = Field(default=None, max_length=128)
    rcv_bank: str | None = Field(default=None, max_length=128)
    rcv_remark: str | None = Field(default=None, max_length=255)
    fee: Decimal | None = Field(default=None, max_digits=14, decimal_places=2)

    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="申请金额（原币）")
    currency: str = Field(default=CURRENCY_DEFAULT, max_length=3, description="币种，默认 CNY")
    exchange_rate: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=6, description="汇率，非 CNY 必填"
    )

    payee: str = Field(min_length=1, max_length=128, description="收款方名称")
    payee_account_no: str | None = Field(default=None, max_length=64)
    payee_bank: str | None = Field(default=None, max_length=128)
    expect_pay_date: date | None = None
    settle_type: str = Field(default="normal", description="normal 普通付款 / deposit 保证金押金")
    payment_note: str | None = Field(default=None, description="请款说明，企微审批必填")
    is_paid: bool = Field(default=False, description="是否已付款，默认否")
    remark: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _check_exchange_rate(self) -> "PaymentRequestCreate":
        code = (self.currency or CURRENCY_DEFAULT).upper()
        if code != CURRENCY_DEFAULT and self.exchange_rate is None:
            raise ValueError("非人民币币种必须填写汇率")
        return self


class PaymentRequestUpdate(BaseModel):
    apply_date: date | None = None
    department: str | None = Field(default=None, max_length=64)
    purpose: str | None = Field(default=None, min_length=1, max_length=255)
    expense_type_id: int | None = None
    subject_id: int | None = None
    auxiliary: str | None = None
    pool_no: str | None = None
    pool_cat: str | None = None
    product_cat: str | None = None
    entity: str | None = None
    account_type: str | None = None
    rcv_account: str | None = None
    rcv_name: str | None = None
    rcv_bank: str | None = None
    rcv_remark: str | None = None
    fee: Decimal | None = None

    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=6)

    payee: str | None = Field(default=None, min_length=1, max_length=128)
    payee_account_no: str | None = Field(default=None, max_length=64)
    payee_bank: str | None = Field(default=None, max_length=128)
    expect_pay_date: date | None = None
    settle_type: str | None = None
    payment_note: str | None = Field(default=None, description="请款说明")
    is_paid: bool | None = Field(default=None, description="是否已付款")
    remark: str | None = Field(default=None, max_length=255)


class DepositSettlementCreate(BaseModel):
    settle_way: str = Field(default="refund", description="refund 退回 / deduct 抵扣 / expense 转费用 / other 其他")
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="核销金额（原币）")
    settled_at: datetime | None = None
    ref_no: str | None = Field(default=None, max_length=64)
    remark: str | None = Field(default=None, max_length=255)


class RejectPayload(BaseModel):
    reason: str = Field(min_length=1, max_length=255, description="驳回原因")


class PayPayload(BaseModel):
    account_id: int = Field(description="付款账户ID（资金账号/现金等）")
    pay_method: str | None = Field(default=None, max_length=32, description="结算方式，如 转账/现金")
    pay_time: datetime | None = Field(default=None, description="付款时间，缺省当前时间")
    remark: str | None = Field(default=None, max_length=255)


class BatchPayPayload(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100, description="要付款的请款申请单ID")
    account_id: int = Field(description="付款账户ID")
    pay_method: str | None = Field(default=None, max_length=32)
    pay_time: datetime | None = None
    remark: str | None = Field(default=None, max_length=255)


class BatchPayResult(BaseModel):
    paid: list[str] = Field(default_factory=list, description="成功付款的单号")
    skipped: list[dict] = Field(default_factory=list, description="跳过项及原因")


class PoolSummaryOut(BaseModel):
    """请款池汇总：按币种分组，附带折算人民币总额。"""

    count: int
    total_cny: Decimal
    by_currency: list[dict]
