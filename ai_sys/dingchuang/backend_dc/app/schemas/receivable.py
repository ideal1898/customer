from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CURRENCY_DEFAULT = "CNY"


# --- 应收台账 -----------------------------------------------------------


class ReceivableOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receivable_no: str
    customer_name: str
    source_type: str | None = None
    source_no: str | None = None
    biz_date: date | None = None

    amount: Decimal
    currency: str = CURRENCY_DEFAULT
    exchange_rate: Decimal = Decimal("1")
    amount_cny: Decimal = Decimal("0")
    received_cny: Decimal = Decimal("0")
    balance_cny: Decimal = Decimal("0")

    due_date: date | None = None
    status: str = "open"
    status_label: str | None = None
    remark: str | None = None
    created_at: datetime | None = None


class ReceivableCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=128, description="客户名称")
    source_type: str | None = Field(default=None, max_length=32)
    source_no: str | None = Field(default=None, max_length=64)
    biz_date: date | None = None

    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="应收金额（原币）")
    currency: str = Field(default=CURRENCY_DEFAULT, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=6)

    due_date: date | None = None
    remark: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _check(self) -> "ReceivableCreate":
        code = (self.currency or CURRENCY_DEFAULT).upper()
        if code != CURRENCY_DEFAULT and self.exchange_rate is None:
            raise ValueError("非人民币币种必须填写汇率")
        return self


class ReceivableUpdate(BaseModel):
    customer_name: str | None = Field(default=None, min_length=1, max_length=128)
    source_type: str | None = Field(default=None, max_length=32)
    source_no: str | None = Field(default=None, max_length=64)
    biz_date: date | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=6)
    due_date: date | None = None
    remark: str | None = Field(default=None, max_length=255)


# --- 收款单 -------------------------------------------------------------


class SettlementIn(BaseModel):
    receivable_id: int
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="核销金额（按应收单币种）")
    remark: str | None = Field(default=None, max_length=255)


class SettlementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receivable_id: int
    receivable_no: str | None = None
    amount: Decimal
    amount_cny: Decimal
    remark: str | None = None


class ReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_no: str
    receipt_date: date
    customer_name: str
    biz_type: str = "receivable"
    biz_type_label: str | None = None

    amount: Decimal
    currency: str = CURRENCY_DEFAULT
    exchange_rate: Decimal = Decimal("1")
    amount_cny: Decimal = Decimal("0")
    settled_cny: Decimal = Decimal("0")
    unsettled_cny: Decimal = Decimal("0")

    account_id: int | None = None
    account_name: str | None = None
    pay_method: str | None = None

    status: str = "confirmed"
    status_label: str | None = None
    wf_instance_id: int | None = None
    current_node_name: str | None = None
    reject_reason: str | None = None
    transaction_id: int | None = None
    remark: str | None = None
    created_at: datetime | None = None
    settlements: list[SettlementOut] = Field(default_factory=list)


class ReceiptCreate(BaseModel):
    receipt_date: date | None = Field(default=None, description="收款日期，缺省今天")
    customer_name: str = Field(min_length=1, max_length=128)
    biz_type: str = Field(default="receivable", description="receivable 应收核销 / other 其他收款")

    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="收款金额（原币）")
    currency: str = Field(default=CURRENCY_DEFAULT, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=6)

    account_id: int | None = Field(default=None, description="收款账户，缺省则不生成资金流水")
    pay_method: str | None = Field(default=None, max_length=32)
    remark: str | None = Field(default=None, max_length=255)

    settlements: list[SettlementIn] = Field(default_factory=list, description="核销明细")

    @model_validator(mode="after")
    def _check(self) -> "ReceiptCreate":
        code = (self.currency or CURRENCY_DEFAULT).upper()
        if code != CURRENCY_DEFAULT and self.exchange_rate is None:
            raise ValueError("非人民币币种必须填写汇率")
        if self.biz_type not in ("receivable", "other"):
            raise ValueError("业务类型只能是 receivable 或 other")
        return self


class ReceiptUpdate(BaseModel):
    receipt_date: date | None = None
    customer_name: str | None = Field(default=None, min_length=1, max_length=128)
    biz_type: str | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=6)
    account_id: int | None = None
    pay_method: str | None = Field(default=None, max_length=32)
    remark: str | None = Field(default=None, max_length=255)
    settlements: list[SettlementIn] | None = Field(
        default=None, description="传入则整单重算核销明细；不传保持原样"
    )


class ReceivableSummaryOut(BaseModel):
    count: int
    total_cny: Decimal
    received_cny: Decimal
    balance_cny: Decimal
    overdue_count: int
