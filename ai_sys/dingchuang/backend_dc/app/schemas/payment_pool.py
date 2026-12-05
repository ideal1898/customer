from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CURRENCY_DEFAULT = "CNY"

CATEGORY_CODES = ("purchase", "first_leg", "overseas_warehouse", "operation", "rent")


class PoolItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_no: str
    title: str
    category: str = "purchase"
    category_label: str | None = None
    apply_date: date | None = None
    product_cat: str | None = None
    entity: str = "mainland"
    account_type: str = "bank"
    rcv_account: str | None = None
    rcv_name: str | None = None
    rcv_bank: str | None = None
    rcv_remark: str | None = None
    fee: Decimal = Decimal("0")
    voucher_id: int | None = None
    department: str | None = None
    applicant_name: str | None = None

    expense_type_id: int | None = None
    expense_type_name: str | None = None
    subject_id: int | None = None
    subject_code: str | None = None
    subject_name: str | None = None

    amount: Decimal
    currency: str = CURRENCY_DEFAULT
    exchange_rate: Decimal = Decimal("1")
    amount_cny: Decimal = Decimal("0")

    payee: str
    payee_account_no: str | None = None
    payee_bank: str | None = None
    expect_pay_date: date | None = None

    settle_type: str = "normal"
    settle_type_label: str | None = None
    status: str = "pending"
    status_label: str | None = None

    request_id: int | None = None
    request_no: str | None = None
    generated_at: datetime | None = None

    payment_note: str | None = None
    is_paid: bool = False

    remark: str | None = None
    created_at: datetime | None = None


class PoolItemCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255, description="事项名称/用途")
    category: str = Field(default="purchase", description="款项分类，见 CATEGORY_CODES")
    apply_date: date | None = Field(default=None, description="申请日期（决定池单号年月）")
    product_cat: str | None = Field(default=None, max_length=64, description="产品分类（父级）")
    entity: str = Field(default="mainland", description="付款主体 mainland/hk")
    account_type: str = Field(default="bank", description="账号类型")
    rcv_account: str | None = Field(default=None, max_length=64)
    rcv_name: str | None = Field(default=None, max_length=128)
    rcv_bank: str | None = Field(default=None, max_length=128)
    rcv_remark: str | None = Field(default=None, max_length=255)
    fee: Decimal | None = Field(default=None, max_digits=14, decimal_places=2)
    department: str | None = Field(default=None, max_length=64)
    applicant_name: str | None = Field(default=None, max_length=64)

    expense_type_id: int | None = None
    subject_id: int | None = None

    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="预估金额（原币）")
    currency: str = Field(default=CURRENCY_DEFAULT, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=6)

    payee: str = Field(min_length=1, max_length=128, description="收款方")
    payee_account_no: str | None = Field(default=None, max_length=64)
    payee_bank: str | None = Field(default=None, max_length=128)
    expect_pay_date: date | None = None

    settle_type: str = Field(default="normal", description="normal 普通 / deposit 保证金押金")
    payment_note: str | None = Field(default=None, description="请款说明")
    is_paid: bool = Field(default=False, description="是否已付款，默认否")
    remark: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _check(self) -> "PoolItemCreate":
        code = (self.currency or CURRENCY_DEFAULT).upper()
        if code != CURRENCY_DEFAULT and self.exchange_rate is None:
            raise ValueError("非人民币币种必须填写汇率")
        if self.settle_type not in ("normal", "deposit"):
            raise ValueError("款项性质只能是 normal 或 deposit")
        if self.category not in CATEGORY_CODES:
            raise ValueError("款项分类不合法")
        return self


class PoolItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = None
    department: str | None = Field(default=None, max_length=64)
    applicant_name: str | None = Field(default=None, max_length=64)
    expense_type_id: int | None = None
    subject_id: int | None = None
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

    @model_validator(mode="after")
    def _check_category(self) -> "PoolItemUpdate":
        if self.category is not None and self.category not in CATEGORY_CODES:
            raise ValueError("款项分类不合法")
        return self


class GeneratePayload(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100, description="要生成请款申请单的池事项ID")
    submit: bool = Field(default=False, description="生成后直接提交审批")
    department: str | None = Field(default=None, max_length=64, description="统一覆盖部门（可选）")
    remark: str | None = Field(default=None, max_length=255)


class GenerateItemResult(BaseModel):
    pool_id: int
    item_no: str | None = None
    request_id: int | None = None
    request_no: str | None = None
    ok: bool = True
    message: str | None = None


class GenerateResult(BaseModel):
    generated: list[GenerateItemResult] = Field(default_factory=list)
    skipped: list[GenerateItemResult] = Field(default_factory=list)
