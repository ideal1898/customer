"""采购管理模块 Pydantic Schema。"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


# ---------- 供应商 ----------
class SupplierIn(BaseModel):
    code: str | None = Field(default=None, max_length=32, description="留空则保存时自动生成 SUP+5位流水")
    name: str = Field(max_length=128)
    types: str = Field(default="general", max_length=64, description="general,mold,sample,hp 逗号分隔")
    contact_person: str | None = None
    phone: str | None = None
    tax_no: str | None = None
    address: str | None = None
    settle_type: str | None = None
    payment_days: int | None = None
    remark: str | None = None
    is_active: bool = True


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=128)
    types: str | None = Field(default=None, max_length=64, description="general,mold,sample,hp 逗号分隔")
    contact_person: str | None = None
    phone: str | None = None
    tax_no: str | None = None
    address: str | None = None
    settle_type: str | None = None
    payment_days: int | None = None
    remark: str | None = None
    is_active: bool | None = None


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    types: str
    contact_person: str | None = None
    phone: str | None = None
    tax_no: str | None = None
    address: str | None = None
    settle_type: str | None = None
    payment_days: int | None = None
    remark: str | None = None
    is_active: bool
    created_at: datetime


# ---------- 价目表 ----------
class PriceListIn(BaseModel):
    supplier_id: int
    material_code: str = Field(max_length=64)
    material_name: str = Field(max_length=128)
    unit: str | None = None
    tax_rate: Decimal = Decimal("13.00")
    current_price: Decimal
    effective_from: date | None = None
    effective_to: date | None = None
    remark: str | None = None


class PriceListUpdate(BaseModel):
    material_name: str | None = Field(default=None, max_length=128)
    unit: str | None = None
    tax_rate: Decimal | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    remark: str | None = None
    is_active: bool | None = None


class PriceListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    material_code: str
    material_name: str
    unit: str | None = None
    tax_rate: Decimal
    current_price: Decimal
    effective_from: date | None = None
    effective_to: date | None = None
    remark: str | None = None
    is_active: bool
    created_at: datetime


class PriceChangeIn(BaseModel):
    new_price: Decimal
    reason: str | None = Field(default=None, max_length=255)


class PriceChangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    price_list_id: int
    old_price: Decimal
    new_price: Decimal
    reason: str | None = None
    changed_by: int | None = None
    changed_at: datetime


# ---------- 普通采购订单 ----------
class PurchaseOrderItemIn(BaseModel):
    material_code: str = Field(max_length=64)
    material_name: str = Field(max_length=128)
    product_category_id: int | None = None  # 后端强制以表头为准，忽略行级传入
    product_category_name: str | None = None
    unit: str | None = None
    quantity: Decimal = Decimal("1")
    unit_price: Decimal
    tax_rate: Decimal = Decimal("13.00")
    price_list_id: int | None = None
    amount: Decimal = Decimal("0")


class PurchaseOrderIn(BaseModel):
    supplier_id: int
    product_category_id: int | None = None
    product_category_name: str | None = None
    order_date: date
    delivery_date: date | None = None
    remark: str | None = None
    items: list[PurchaseOrderItemIn] = Field(min_length=1)


class PurchaseOrderUpdate(BaseModel):
    product_category_id: int | None = None
    product_category_name: str | None = None
    delivery_date: date | None = None
    remark: str | None = None
    items: list[PurchaseOrderItemIn] | None = None


class PurchaseOrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    material_code: str
    material_name: str
    product_category_id: int | None = None
    product_category_name: str | None = None
    unit: str | None = None
    quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal
    price_list_id: int | None = None
    amount: Decimal
    received_qty: Decimal


class PurchaseOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_no: str
    supplier_id: int
    product_category_id: int | None = None
    product_category_name: str | None = None
    order_date: date
    delivery_date: date | None = None
    total_amount: Decimal
    status: str
    remark: str | None = None
    created_by: int | None = None
    audit_user_id: int | None = None
    audit_time: datetime | None = None
    created_at: datetime
    items: list[PurchaseOrderItemOut] = Field(default_factory=list)


# ---------- 模具采购订单 ----------
class MoldPaymentNodeIn(BaseModel):
    stage_no: int = 1
    ratio: Decimal = Decimal("0")
    amount: Decimal = Decimal("0")
    trigger_desc: str | None = None
    is_paid: bool = False


class MoldOrderItemIn(BaseModel):
    mold_code: str = Field(max_length=64)
    mold_name: str = Field(max_length=128)
    cavity_count: int | None = None
    mold_material: str | None = None
    life_cycles: int | None = None
    price: Decimal = Decimal("0")


class MoldOrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_category_id: int | None = None
    product_category_name: str | None = None
    mold_code: str
    mold_name: str
    cavity_count: int | None = None
    mold_material: str | None = None
    life_cycles: int | None = None
    price: Decimal


class MoldOrderIn(BaseModel):
    supplier_id: int
    product_category_id: int | None = None
    product_category_name: str | None = None
    mold_code: str = Field(max_length=64)
    mold_name: str = Field(max_length=128)
    cavity_count: int | None = None
    mold_material: str | None = None
    life_cycles: int | None = None
    total_price: Decimal = Decimal("0")
    acceptance_criteria: str | None = None
    order_date: date
    expected_delivery: date | None = None
    remark: str | None = None
    items: list[MoldOrderItemIn] = Field(default_factory=list)
    payment_nodes: list[MoldPaymentNodeIn] = Field(default_factory=list)


class MoldOrderUpdate(BaseModel):
    product_category_id: int | None = None
    product_category_name: str | None = None
    mold_name: str | None = Field(default=None, max_length=128)
    cavity_count: int | None = None
    mold_material: str | None = None
    life_cycles: int | None = None
    total_price: Decimal | None = None
    acceptance_criteria: str | None = None
    expected_delivery: date | None = None
    remark: str | None = None
    items: list[MoldOrderItemIn] | None = None
    payment_nodes: list[MoldPaymentNodeIn] | None = None


class MoldPaymentNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stage_no: int
    ratio: Decimal
    amount: Decimal
    trigger_desc: str | None = None
    is_paid: bool
    paid_at: datetime | None = None


class MoldOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_no: str
    supplier_id: int
    product_category_id: int | None = None
    product_category_name: str | None = None
    mold_code: str
    mold_name: str
    cavity_count: int | None = None
    mold_material: str | None = None
    life_cycles: int | None = None
    total_price: Decimal
    acceptance_criteria: str | None = None
    order_date: date
    expected_delivery: date | None = None
    status: str
    remark: str | None = None
    created_at: datetime
    items: list[MoldOrderItemOut] = Field(default_factory=list)
    payment_nodes: list[MoldPaymentNodeOut] = Field(default_factory=list)


# ---------- 样品采购 ----------
class SampleOrderItemIn(BaseModel):
    sample_name: str = Field(max_length=128)
    quantity: Decimal = Decimal("1")
    unit: str | None = None
    unit_price: Decimal = Decimal("0")


class SampleOrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_category_id: int | None = None
    product_category_name: str | None = None
    sample_name: str
    quantity: Decimal
    unit: str | None = None
    unit_price: Decimal
    amount: Decimal


class SampleOrderIn(BaseModel):
    supplier_id: int
    product_category_id: int | None = None
    product_category_name: str | None = None
    sample_name: str = Field(max_length=128)
    quantity: Decimal = Decimal("1")
    unit: str | None = None
    unit_price: Decimal = Decimal("0")
    fee_bearer: str = "ours"
    purpose: str = "approval"
    order_date: date
    remark: str | None = None
    items: list[SampleOrderItemIn] = Field(default_factory=list)


class SampleOrderUpdate(BaseModel):
    product_category_id: int | None = None
    product_category_name: str | None = None
    sample_name: str | None = Field(default=None, max_length=128)
    quantity: Decimal | None = None
    unit: str | None = None
    unit_price: Decimal | None = None
    fee_bearer: str | None = None
    purpose: str | None = None
    order_date: date | None = None
    remark: str | None = None
    items: list[SampleOrderItemIn] | None = None


class SampleOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sample_no: str
    supplier_id: int
    product_category_id: int | None = None
    product_category_name: str | None = None
    sample_name: str
    quantity: Decimal
    unit: str | None = None
    unit_price: Decimal
    amount: Decimal
    fee_bearer: str
    purpose: str
    status: str
    converted_order_id: int | None = None
    order_date: date
    remark: str | None = None
    created_at: datetime
    items: list[SampleOrderItemOut] = Field(default_factory=list)


# ---------- 通用 ----------
class PageOut(BaseModel):
    total: int
    items: list[BaseModel]
