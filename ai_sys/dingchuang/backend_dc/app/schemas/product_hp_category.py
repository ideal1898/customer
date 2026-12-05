"""货盘产品分类 Pydantic 模式。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProductHpCategoryStatus = Literal["active", "disabled"]


class ProductHpCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sort: int
    status: ProductHpCategoryStatus
    remark: str | None = None
    # 关联的供应商（来自 basic_product_hp_catgory_supplier 交叉表）
    supplier_ids: list[int] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ProductHpCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64, description="分类名称")
    sort: int = 0
    status: ProductHpCategoryStatus = "active"
    remark: str | None = Field(default=None, max_length=255)
    supplier_ids: list[int] = Field(default_factory=list, description="关联供应商 ID 列表")


class ProductHpCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    sort: int | None = None
    status: ProductHpCategoryStatus | None = None
    remark: str | None = Field(default=None, max_length=255)
    supplier_ids: list[int] | None = Field(
        default=None, description="传入则整体替换关联的供应商"
    )
