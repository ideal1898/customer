from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DocType = Literal[
    "receipt",
    "inspection",
    "inbound",
    "outbound",
    "transfer",
    "stocktake",
    "sales_return",
    "removal",
    "overseas_stocking",
]
DocStatus = Literal["draft", "approved", "cancelled"]


class DocItemIn(BaseModel):
    product_id: int
    batch_no: str = Field(default="", max_length=32)
    production_date: date | None = None
    quantity: Decimal = Field(default=Decimal("0"))
    book_quantity: Decimal | None = None
    actual_quantity: Decimal | None = None
    qualified_quantity: Decimal | None = None
    unqualified_quantity: Decimal | None = None
    remark: str | None = Field(default=None, max_length=255)


class DocItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    line_no: int
    product_id: int
    batch_no: str
    production_date: date | None = None
    quantity: Decimal
    book_quantity: Decimal | None = None
    actual_quantity: Decimal | None = None
    qualified_quantity: Decimal | None = None
    unqualified_quantity: Decimal | None = None
    remark: str | None = None
    product_code: str | None = None
    product_name: str | None = None
    unit: str | None = None


class DocIn(BaseModel):
    doc_type: DocType
    warehouse_id: int
    target_warehouse_id: int | None = None
    biz_date: date | None = None
    source_doc_type: str | None = Field(default=None, max_length=24)
    source_doc_id: int | None = None
    source_doc_no: str | None = Field(default=None, max_length=32)
    remark: str | None = None
    items: list[DocItemIn] = Field(min_length=1)


class DocUpdate(BaseModel):
    warehouse_id: int | None = None
    target_warehouse_id: int | None = None
    biz_date: date | None = None
    remark: str | None = None
    items: list[DocItemIn] | None = None


class DocOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doc_no: str
    doc_type: DocType
    status: DocStatus
    warehouse_id: int
    warehouse_name: str | None = None
    target_warehouse_id: int | None = None
    target_warehouse_name: str | None = None
    source_doc_type: str | None = None
    source_doc_id: int | None = None
    source_doc_no: str | None = None
    biz_date: date
    total_quantity: Decimal
    remark: str | None = None
    created_by: int | None = None
    creator_name: str | None = None
    approved_by: int | None = None
    approver_name: str | None = None
    approved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    items: list[DocItemOut] = []


# --- 选项接口 ------------------------------------------------------------


class PoOptionItem(BaseModel):
    material_code: str
    material_name: str
    unit: str | None = None
    quantity: Decimal
    received_qty: Decimal
    product_id: int | None = None


class PoOption(BaseModel):
    id: int
    order_no: str
    supplier_name: str | None = None
    status: str
    order_date: date | None = None
    items: list[PoOptionItem] = []
