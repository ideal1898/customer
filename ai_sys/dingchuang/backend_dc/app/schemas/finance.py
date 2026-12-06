"""财务 schema：信用卡信息（从起源 ERP 完整复刻）。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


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
