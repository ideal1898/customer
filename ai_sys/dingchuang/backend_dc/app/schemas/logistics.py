from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


# --- 物流商 -------------------------------------------------------------


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None = None
    provider_type: str
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    address: str | None = None
    settlement_cycle: str | None = None
    currency: str
    is_active: bool
    remark: str | None = None
    channel_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProviderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str | None = Field(default=None, max_length=32)
    provider_type: str = Field(default="快递", max_length=32)
    contact_name: str | None = Field(default=None, max_length=64)
    contact_phone: str | None = Field(default=None, max_length=64)
    contact_email: str | None = Field(default=None, max_length=128)
    address: str | None = Field(default=None, max_length=255)
    settlement_cycle: str | None = Field(default=None, max_length=64)
    currency: str = Field(default="CNY", max_length=8)
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class ProviderUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    code: str | None = Field(default=None, max_length=32)
    provider_type: str | None = Field(default=None, max_length=32)
    contact_name: str | None = Field(default=None, max_length=64)
    contact_phone: str | None = Field(default=None, max_length=64)
    contact_email: str | None = Field(default=None, max_length=128)
    address: str | None = Field(default=None, max_length=255)
    settlement_cycle: str | None = Field(default=None, max_length=64)
    currency: str | None = Field(default=None, max_length=8)
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)


# --- 物流渠道 -----------------------------------------------------------


class ChannelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None = None
    provider_id: int
    provider_name: str | None = None
    transport_mode: str
    charge_mode: str
    volume_divisor: int | None = None
    aging_days: int | None = None
    destination: str | None = None
    track_url: str | None = None
    is_active: bool
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class ChannelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str | None = Field(default=None, max_length=32)
    provider_id: int
    transport_mode: str = Field(default="空运", max_length=32)
    charge_mode: str = Field(default="weight", max_length=16)
    volume_divisor: int | None = Field(default=None, ge=0)
    aging_days: int | None = Field(default=None, ge=0)
    destination: str | None = Field(default=None, max_length=128)
    track_url: str | None = Field(default=None, max_length=255)
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class ChannelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    code: str | None = Field(default=None, max_length=32)
    provider_id: int | None = None
    transport_mode: str | None = Field(default=None, max_length=32)
    charge_mode: str | None = Field(default=None, max_length=16)
    volume_divisor: int | None = Field(default=None, ge=0)
    aging_days: int | None = Field(default=None, ge=0)
    destination: str | None = Field(default=None, max_length=128)
    track_url: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)


# --- 物流单 -------------------------------------------------------------


class ShipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shipment_no: str
    tracking_no: str | None = None
    ref_no: str | None = None
    provider_id: int | None = None
    provider_name: str | None = None
    channel_id: int | None = None
    channel_name: str | None = None
    destination_country: str | None = None
    receiver_name: str | None = None
    receiver_phone: str | None = None
    receiver_address: str | None = None
    weight: Decimal | None = None
    volume: Decimal | None = None
    freight_amount: Decimal
    currency: str
    status: int
    status_name: str | None = None
    ship_time: datetime | None = None
    eta_date: date | None = None
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class ShipmentPage(BaseModel):
    total: int
    items: list[ShipmentOut]


class ShipmentCreate(BaseModel):
    tracking_no: str | None = Field(default=None, max_length=64)
    ref_no: str | None = Field(default=None, max_length=64)
    provider_id: int | None = None
    channel_id: int | None = None
    destination_country: str | None = Field(default=None, max_length=64)
    receiver_name: str | None = Field(default=None, max_length=64)
    receiver_phone: str | None = Field(default=None, max_length=64)
    receiver_address: str | None = None
    weight: Decimal | None = Field(default=None, ge=0)
    volume: Decimal | None = Field(default=None, ge=0)
    freight_amount: Decimal = Field(default=Decimal("0"), ge=0)
    currency: str = Field(default="CNY", max_length=8)
    status: int = Field(default=1, ge=0, le=5)
    ship_time: datetime | None = None
    eta_date: date | None = None
    remark: str | None = Field(default=None, max_length=255)


class ShipmentUpdate(BaseModel):
    tracking_no: str | None = Field(default=None, max_length=64)
    ref_no: str | None = Field(default=None, max_length=64)
    provider_id: int | None = None
    channel_id: int | None = None
    destination_country: str | None = Field(default=None, max_length=64)
    receiver_name: str | None = Field(default=None, max_length=64)
    receiver_phone: str | None = Field(default=None, max_length=64)
    receiver_address: str | None = None
    weight: Decimal | None = Field(default=None, ge=0)
    volume: Decimal | None = Field(default=None, ge=0)
    freight_amount: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=8)
    status: int | None = Field(default=None, ge=0, le=5)
    ship_time: datetime | None = None
    eta_date: date | None = None
    remark: str | None = Field(default=None, max_length=255)


# --- 运费模板 -----------------------------------------------------------


class FreightRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    sort: int
    min_value: Decimal
    max_value: Decimal | None = None
    first_value: Decimal
    first_price: Decimal
    step_value: Decimal
    step_price: Decimal
    registration_fee: Decimal
    min_charge: Decimal
    remark: str | None = None


class FreightRuleIn(BaseModel):
    sort: int = 0
    min_value: Decimal = Field(default=Decimal("0"), ge=0)
    max_value: Decimal | None = Field(default=None, ge=0)
    first_value: Decimal = Field(default=Decimal("1"), ge=0)
    first_price: Decimal = Field(default=Decimal("0"), ge=0)
    step_value: Decimal = Field(default=Decimal("1"), ge=0)
    step_price: Decimal = Field(default=Decimal("0"), ge=0)
    registration_fee: Decimal = Field(default=Decimal("0"), ge=0)
    min_charge: Decimal = Field(default=Decimal("0"), ge=0)
    remark: str | None = Field(default=None, max_length=255)


class FreightTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    provider_id: int | None = None
    provider_name: str | None = None
    channel_id: int | None = None
    channel_name: str | None = None
    charge_mode: str
    charge_unit: str
    currency: str
    is_active: bool
    remark: str | None = None
    rules: list[FreightRuleOut] = []
    created_at: datetime
    updated_at: datetime


class FreightTemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    provider_id: int | None = None
    channel_id: int | None = None
    charge_mode: str = Field(default="weight", max_length=16)
    charge_unit: str = Field(default="kg", max_length=8)
    currency: str = Field(default="CNY", max_length=8)
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)
    rules: list[FreightRuleIn] = []


class FreightTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    provider_id: int | None = None
    channel_id: int | None = None
    charge_mode: str | None = Field(default=None, max_length=16)
    charge_unit: str | None = Field(default=None, max_length=8)
    currency: str | None = Field(default=None, max_length=8)
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)
    rules: list[FreightRuleIn] | None = None


class FreightQuoteOut(BaseModel):
    template_id: int
    template_name: str
    charge_value: Decimal = Field(description="参与计费的数值：重量/体积重/件数")
    matched_rule_id: int | None = None
    first_price: Decimal = Decimal("0")
    step_count: int = 0
    step_amount: Decimal = Decimal("0")
    registration_fee: Decimal = Decimal("0")
    min_charge: Decimal = Decimal("0")
    freight: Decimal = Field(description="最终运费")
    currency: str
    detail: str = Field(description="计算说明，便于人工核对")
