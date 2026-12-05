from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# --- 会计科目 -----------------------------------------------------------


class AccountingSubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    category: str
    direction: str
    parent_id: int | None = None
    is_leaf: bool
    is_active: bool
    remark: str | None = None
    auxiliary_codes: list[str] = []
    created_at: datetime
    updated_at: datetime


class AccountingSubjectCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=64)
    category: str = Field(min_length=1, max_length=16)
    direction: str = Field(default="debit", max_length=8)
    parent_id: int | None = None
    auxiliary_codes: list[str] = Field(default_factory=list)
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class AccountingSubjectUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=64)
    category: str | None = Field(default=None, max_length=16)
    direction: str | None = Field(default=None, max_length=8)
    parent_id: int | None = None
    auxiliary_codes: list[str] | None = None
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)


# --- 辅助核算维度 -------------------------------------------------------


class AuxiliaryDimensionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    sort_order: int = 0
    is_active: bool
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class AuxiliaryDimensionCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=64)
    sort_order: int = 0
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class AuxiliaryDimensionUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=64)
    sort_order: int | None = None
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)
