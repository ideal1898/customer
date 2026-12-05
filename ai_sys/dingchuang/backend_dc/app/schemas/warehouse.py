from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

WarehouseType = Literal["supplier", "third_party", "platform", "self"]
WarehousePlatform = Literal["amazon", "walmart", "tiktok", "ebay", "shein", "other"]


# --- 仓库目录 ------------------------------------------------------------


class WarehouseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    type: WarehouseType
    supplier_id: int | None = None
    supplier_name: str | None = None
    platform: str | None = None
    country: str | None = None
    address: str | None = None
    manager: str | None = None
    phone: str | None = None
    remark: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class WarehouseCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32, description="仓库编码")
    name: str = Field(min_length=1, max_length=128, description="仓库名称")
    type: WarehouseType = "self"
    supplier_id: int | None = Field(default=None, description="供应商/服务商（supplier、third_party 时必填）")
    platform: WarehousePlatform | None = Field(default=None, description="所属平台（type=platform 时必填）")
    country: str | None = Field(default=None, max_length=64)
    address: str | None = Field(default=None, max_length=255)
    manager: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    remark: str | None = Field(default=None, max_length=255)
    is_active: bool = True


class WarehouseUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=128)
    type: WarehouseType | None = None
    supplier_id: int | None = None
    platform: WarehousePlatform | None = None
    country: str | None = Field(default=None, max_length=64)
    address: str | None = Field(default=None, max_length=255)
    manager: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    remark: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None


# --- 库存余额 / 流水 -----------------------------------------------------


class InventoryRowOut(BaseModel):
    """库存余额行输出（联表带仓库名称与产品编码/名称）。"""

    id: int
    warehouse_id: int
    warehouse_name: str | None = None
    product_id: int
    product_code: str | None = None
    product_name: str | None = None
    batch_no: str
    production_date: date | None = None
    quantity: Decimal
    locked_quantity: Decimal
    updated_at: datetime


class MovementRowOut(BaseModel):
    """库存流水行输出（联表带仓库名称与产品编码/名称）。"""

    id: int
    warehouse_id: int
    warehouse_name: str | None = None
    product_id: int
    product_code: str | None = None
    product_name: str | None = None
    batch_no: str
    movement_type: str
    direction: str
    quantity: Decimal
    before_quantity: Decimal
    after_quantity: Decimal
    ref_doc_type: str | None = None
    ref_doc_id: int | None = None
    ref_doc_no: str | None = None
    remark: str | None = None
    created_by: int | None = None
    created_at: datetime


# --- 进销存报表 ----------------------------------------------------------


class StockReportRowOut(BaseModel):
    """进销存报表行：期初 + 入库 - 出库 = 期末。"""

    warehouse_id: int
    warehouse_name: str | None = None
    product_id: int
    product_code: str | None = None
    product_name: str | None = None
    batch_no: str
    opening_qty: Decimal = Decimal("0")
    in_qty: Decimal = Decimal("0")
    out_qty: Decimal = Decimal("0")
    closing_qty: Decimal = Decimal("0")
    current_qty: Decimal = Decimal("0")
    in_detail: dict[str, Decimal] = Field(default_factory=dict)
    out_detail: dict[str, Decimal] = Field(default_factory=dict)


class StockReportSummaryOut(BaseModel):
    opening_qty: Decimal = Decimal("0")
    in_qty: Decimal = Decimal("0")
    out_qty: Decimal = Decimal("0")
    closing_qty: Decimal = Decimal("0")
    current_qty: Decimal = Decimal("0")


class StockReportOut(BaseModel):
    date_from: date | None = None
    date_to: date | None = None
    rows: list[StockReportRowOut] = Field(default_factory=list)
    summary: StockReportSummaryOut = Field(default_factory=StockReportSummaryOut)
