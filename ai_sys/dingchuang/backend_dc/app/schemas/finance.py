from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


# --- 资金账号 ---------------------------------------------------------


class FinanceFundAccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_name: str
    account_type: str
    account_no: str | None = None
    bank_name: str | None = None
    owner_entity: str | None = None
    account_nature: str = "company"
    initial_balance: Decimal
    currency: str
    is_active: bool
    remark: str | None = None
    balance: Decimal = Decimal("0")
    created_at: datetime


class FinanceFundAccountCreate(BaseModel):
    account_name: str = Field(min_length=1, max_length=64)
    account_type: str = Field(default="bank", max_length=32)
    account_no: str | None = Field(default=None, max_length=64)
    bank_name: str | None = Field(default=None, max_length=128)
    owner_entity: str | None = Field(default=None, max_length=128)
    account_nature: str = Field(default="company", max_length=16, description="personal=个人 / company=公司")
    initial_balance: Decimal = Field(default=Decimal("0"), ge=0)
    currency: str = Field(default="CNY", max_length=3)
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class FinanceFundAccountUpdate(BaseModel):
    account_name: str | None = Field(default=None, min_length=1, max_length=64)
    account_type: str | None = Field(default=None, max_length=32)
    account_no: str | None = Field(default=None, max_length=64)
    bank_name: str | None = Field(default=None, max_length=128)
    owner_entity: str | None = Field(default=None, max_length=128)
    account_nature: str | None = Field(default=None, max_length=16, description="personal=个人 / company=公司")
    initial_balance: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)


# --- 收付款异动明细 -----------------------------------------------------


class PaymentTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    transaction_no: str
    direction: int
    biz_type: str
    biz_id: int
    biz_no: str
    counterparty: str
    counterparty_id: int | None = None
    amount: Decimal
    currency: str
    account_id: int | None = None
    pay_method: str | None = None
    trans_time: datetime
    status: int
    operator_id: int
    remark: str | None = None
    extra: dict | None = None
    created_at: datetime


class PaymentTransactionCreate(BaseModel):
    direction: int = Field(ge=1, le=2, description="方向：1=收款 2=付款")
    biz_type: str = Field(min_length=1, max_length=32, description="业务类型，调用方自由传入")
    biz_id: int = Field(description="来源单据ID")
    biz_no: str = Field(min_length=1, max_length=64, description="来源单据编号")
    counterparty: str = Field(default="", max_length=128)
    counterparty_id: int | None = None
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="金额，恒为正数")
    currency: str = Field(default="CNY", max_length=3)
    account_id: int | None = None
    pay_method: str | None = Field(default=None, max_length=32)
    trans_time: datetime | None = Field(default=None, description="业务发生时间，缺省取当前时间")
    remark: str | None = Field(default=None, max_length=255)
    extra: dict | None = Field(default=None, description="扩展字段，各付款流程表单专属信息")
    idempotent_key: str | None = Field(
        default=None,
        max_length=128,
        description="幂等键；不传则按 biz_type:biz_no:direction 生成",
    )


class PaymentTransactionBatchCreate(BaseModel):
    items: list[PaymentTransactionCreate] = Field(min_length=1, max_length=200)


class PaymentTransactionPage(BaseModel):
    total: int
    items: list[PaymentTransactionOut]


class TransactionSummaryOut(BaseModel):
    group_key: str = Field(description="分组值：day=日期，biz_type=业务类型，account=账户ID")
    direction: int
    total_amount: Decimal
    count: int


# --- 信用卡信息 ---------------------------------------------------------


class CreditCardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    card_name: str
    card_no: str | None = None
    bank_name: str | None = None
    owner_entity: str | None = None
    account_nature: str = "company"
    is_active: bool
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class CreditCardCreate(BaseModel):
    card_name: str = Field(min_length=1, max_length=64)
    card_no: str | None = Field(default=None, max_length=64)
    bank_name: str | None = Field(default=None, max_length=128)
    owner_entity: str | None = Field(default=None, max_length=128)
    account_nature: str = Field(default="company", max_length=16, description="personal=个人 / company=公司")
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class CreditCardUpdate(BaseModel):
    card_name: str | None = Field(default=None, min_length=1, max_length=64)
    card_no: str | None = Field(default=None, max_length=64)
    bank_name: str | None = Field(default=None, max_length=128)
    owner_entity: str | None = Field(default=None, max_length=128)
    account_nature: str | None = Field(default=None, max_length=16, description="personal=个人 / company=公司")
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)


# --- 费用类型 -----------------------------------------------------------


class FundAccountTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_active: bool
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class FundAccountTypeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class FundAccountTypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)


class ExpenseTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_active: bool
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class ExpenseTypeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class ExpenseTypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)
