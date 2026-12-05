"""人工采集 ASIN 详情页 schema（精简版）。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DetailPageIn(BaseModel):
    """采集入库 payload：插件上报与手工上传解析后共用。market/asin 必填（唯一键）。"""

    market: str = Field(min_length=1, max_length=16, description="站点 US/UK/DE/...")
    asin: str = Field(min_length=1, max_length=20, description="ASIN")
    url: str | None = Field(default=None, max_length=1024)
    brand: str | None = None
    category_large: str | None = None
    category_large_bsr: int | None = None
    category_small: str | None = None
    category_small_bsr: int | None = None
    source: str | None = None
    source_file: str | None = None
    collected_by: str | None = None


class DetailPageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    market: str
    asin: str
    url: str | None = None
    brand: str | None = None
    category_large: str | None = None
    category_large_bsr: int | None = None
    category_small: str | None = None
    category_small_bsr: int | None = None
    source: str | None = None
    source_file: str | None = None
    collected_by: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class DetailPagePage(BaseModel):
    items: list[DetailPageOut]
    total: int
    page: int
    page_size: int


class ParseResult(BaseModel):
    """仅解析 HTML 的预览结果（未入库）。"""

    fields: dict
    market: str | None = None
    asin: str | None = None


class IngestResult(BaseModel):
    status: str  # created / updated
    message: str
    record: DetailPageOut
