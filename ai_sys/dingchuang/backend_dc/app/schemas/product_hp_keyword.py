"""货盘关键词 API 数据结构。"""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.product_hp_keyword import KEYWORD_SOURCES


class HpKeywordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    supplier_name: str | None = None
    category_id: int | None = None
    category_name: str | None = None
    keyword: str
    market: str
    search_volume: int | None = None
    competition: int | None = None
    cpc: Decimal | None = None
    relevance: int | None = None
    source: str
    batch_no: str | None = None
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class HpKeywordPage(BaseModel):
    items: list[HpKeywordOut]
    total: int
    page: int
    page_size: int


class HpKeywordCreate(BaseModel):
    supplier_id: int
    category_id: int | None = None
    keyword: str = Field(min_length=1, max_length=160)
    market: str = Field(default="US", max_length=16)
    search_volume: int | None = Field(default=None, ge=0)
    competition: int | None = Field(default=None, ge=0)
    cpc: Decimal | None = Field(default=None, ge=0)
    relevance: int | None = Field(default=None, ge=1, le=5)
    remark: str | None = Field(default=None, max_length=255)


class HpKeywordUpdate(BaseModel):
    category_id: int | None = None
    keyword: str | None = Field(default=None, min_length=1, max_length=160)
    market: str | None = Field(default=None, max_length=16)
    search_volume: int | None = Field(default=None, ge=0)
    competition: int | None = Field(default=None, ge=0)
    cpc: Decimal | None = Field(default=None, ge=0)
    relevance: int | None = Field(default=None, ge=1, le=5)
    remark: str | None = Field(default=None, max_length=255)


class HpKeywordBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_no: str
    supplier_id: int
    supplier_name: str | None = None
    category_id: int | None = None
    market: str | None = None
    file_name: str | None = None
    total: int
    created: int
    updated: int
    skipped: int
    operator: str | None = None
    created_at: datetime


class HpKeywordPreviewRow(BaseModel):
    idx: int
    key: str
    keyword: str
    market: str
    search_volume: int | None = None
    competition: int | None = None
    cpc: Decimal | None = None
    relevance: int | None = None
    status: str  # ok / bad
    action: str  # add / update
    note: str


class HpKeywordPreviewOut(BaseModel):
    file_name: str | None = None
    total: int
    rows: list[HpKeywordPreviewRow]
    errors: list[str] = Field(default_factory=list)


class HpKeywordImportResult(BaseModel):
    batch_no: str | None = None
    total: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] = Field(default_factory=list)


__all__ = [
    "KEYWORD_SOURCES",
    "HpKeywordOut",
    "HpKeywordPage",
    "HpKeywordCreate",
    "HpKeywordUpdate",
    "HpKeywordBatchOut",
    "HpKeywordPreviewRow",
    "HpKeywordPreviewOut",
    "HpKeywordImportResult",
]
