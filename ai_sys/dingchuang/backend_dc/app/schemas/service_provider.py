"""服务商档案 Pydantic Schema。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ServiceProviderIn(BaseModel):
    code: str | None = Field(default=None, max_length=32, description="留空则自动生成 SP+5位流水")
    name: str = Field(max_length=128)
    types: str = Field(default="", max_length=256, description="服务类型，中文逗号分隔")
    account: str | None = Field(default=None, max_length=128)
    wechat: str | None = Field(default=None, max_length=64)
    contact_person: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=128)
    tax_no: str | None = Field(default=None, max_length=64)
    address: str | None = Field(default=None, max_length=255)
    settle_type: str | None = Field(default=None, max_length=32)
    payment_days: int | None = Field(default=None, ge=0)
    remark: str | None = Field(default=None, max_length=255)
    is_active: bool = True


class ServiceProviderUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=128)
    types: str | None = Field(default=None, max_length=256)
    account: str | None = Field(default=None, max_length=128)
    wechat: str | None = Field(default=None, max_length=64)
    contact_person: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=128)
    tax_no: str | None = Field(default=None, max_length=64)
    address: str | None = Field(default=None, max_length=255)
    settle_type: str | None = Field(default=None, max_length=32)
    payment_days: int | None = Field(default=None, ge=0)
    remark: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None


class ServiceProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    types: str
    account: str | None = None
    wechat: str | None = None
    contact_person: str | None = None
    phone: str | None = None
    email: str | None = None
    tax_no: str | None = None
    address: str | None = None
    settle_type: str | None = None
    payment_days: int | None = None
    remark: str | None = None
    is_active: bool
    created_at: datetime
