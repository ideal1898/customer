"""产品管理 Pydantic 模式。"""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.product_source import ProductSourceOut

ProductType = Literal["normal", "combo"]
PriceMode = Literal["manual", "auto"]
ProductStatus = Literal["active", "disabled"]


# --- 产品分类（复用新品项目，只读） ---------------------------------------


class CategoryOut(BaseModel):
    """产品分类 = 新品项目，直接映射 pro_dev_projects 的字段。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: str
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


# --- 组合明细 -----------------------------------------------------------


class BundleItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    combo_id: int
    item_id: int
    quantity: Decimal
    # 子产品摘要，前端展示用
    item_code: str | None = None
    item_name: str | None = None
    item_unit: str | None = None
    item_price: Decimal | None = None
    item_cost: Decimal | None = None


class BundleItemPayload(BaseModel):
    item_id: int = Field(description="子产品 ID（必须是普通产品）")
    quantity: Decimal = Field(gt=0, description="数量")


# --- 产品 ---------------------------------------------------------------


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    category_id: int | None = None
    category_name: str | None = None
    unit: str | None = None
    product_type: ProductType
    price: Decimal
    cost: Decimal
    price_mode: PriceMode
    stock_qty: Decimal
    safe_stock_qty: Decimal
    status: ProductStatus
    remark: str | None = None
    created_at: datetime
    updated_at: datetime
    bundle_items: list[BundleItemOut] = Field(default_factory=list)
    # 线上来源链接：1688 / 京东可解析出唯一值，其余平台暂存原始链接
    sources: list[ProductSourceOut] = Field(default_factory=list)


class ProductCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32, description="产品编码")
    name: str = Field(min_length=1, max_length=128, description="产品名称")
    category_id: int | None = None
    unit: str | None = Field(default=None, max_length=16)
    product_type: ProductType = "normal"
    price: Decimal = Field(default=Decimal("0"), ge=0)
    # normal 类型成本手工填；combo 类型后端自动算，忽略传入值
    cost: Decimal = Field(default=Decimal("0"), ge=0)
    price_mode: PriceMode = "manual"
    stock_qty: Decimal = Field(default=Decimal("0"), ge=0)
    safe_stock_qty: Decimal = Field(default=Decimal("0"), ge=0)
    status: ProductStatus = "active"
    remark: str | None = Field(default=None, max_length=255)
    bundle_items: list[BundleItemPayload] = Field(default_factory=list)


class ProductUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=128)
    category_id: int | None = None
    unit: str | None = Field(default=None, max_length=16)
    price: Decimal | None = Field(default=None, ge=0)
    price_mode: PriceMode | None = None
    stock_qty: Decimal | None = Field(default=None, ge=0)
    safe_stock_qty: Decimal | None = Field(default=None, ge=0)
    status: ProductStatus | None = None
    remark: str | None = Field(default=None, max_length=255)
    bundle_items: list[BundleItemPayload] | None = Field(
        default=None, description="传入则整体替换组合明细"
    )


# --- 品牌管理 -----------------------------------------------------------


class BrandOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None = None
    logo_url: str | None = None
    sort: int
    status: ProductStatus
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class BrandCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64, description="品牌名称")
    code: str | None = Field(default=None, max_length=32, description="品牌编码")
    logo_url: str | None = Field(default=None, max_length=255, description="品牌图片地址")
    sort: int = 0
    status: ProductStatus = "active"
    remark: str | None = Field(default=None, max_length=255)


class BrandUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    code: str | None = Field(default=None, max_length=32)
    logo_url: str | None = Field(default=None, max_length=255)
    sort: int | None = None
    status: ProductStatus | None = None
    remark: str | None = Field(default=None, max_length=255)
