"""货盘产品系列 / 分组档案 Pydantic 模式（结构对称，共用一组模型）。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProductHpDimStatus = Literal["active", "disabled"]


class ProductHpDimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sort: int
    status: ProductHpDimStatus
    remark: str | None = None
    supplier_ids: list[int] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ProductHpDimCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    sort: int = 0
    status: ProductHpDimStatus = "active"
    remark: str | None = Field(default=None, max_length=255)
    supplier_ids: list[int] = Field(default_factory=list)


class ProductHpDimUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    sort: int | None = None
    status: ProductHpDimStatus | None = None
    remark: str | None = Field(default=None, max_length=255)
    supplier_ids: list[int] | None = None
