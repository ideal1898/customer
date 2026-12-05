"""商标上报 schema：预览(dry-run)与确认(commit)共用同一批行；另含手工 CRUD。"""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.brand import JURISDICTIONS


class TrademarkRowIn(BaseModel):
    """插件上报的单条商标（可采集字段，全部可选；name/application_no 由 service 校验）。"""
    jurisdiction: str = Field(default="US", description="法域代码")
    office: str | None = Field(default=None, max_length=32)
    name: str = Field(default="", max_length=64, description="商标名称（图形商标由人工录入）")
    application_no: str | None = Field(default=None, max_length=64, description="申请号（唯一键组成，必填）")
    registration_no: str | None = Field(default=None, max_length=64)
    wordmark: str | None = Field(default=None, max_length=255)
    mark_type: str | None = Field(default=None, max_length=64)
    mark_literal: str | None = Field(default=None, max_length=255)
    vienna_code: str | None = Field(default=None, max_length=64)
    basis: str | None = Field(default=None, max_length=64)
    application_reference: str | None = Field(default=None, max_length=64)
    nice_classes: str | None = Field(default=None, max_length=128)
    goods_services: str | None = Field(default=None)
    status_text: str | None = Field(default=None, max_length=64)
    status_live: bool | None = Field(default=None)
    status_date: date | None = Field(default=None)
    case_status: str | None = Field(default=None, max_length=500)
    tm5_status: str | None = Field(default=None, max_length=128)
    owner_name: str | None = Field(default=None, max_length=255)
    owner_name_raw: str | None = Field(default=None, max_length=255)
    owner_id: str | None = Field(default=None, max_length=64)
    owner_country: str | None = Field(default=None, max_length=8)
    owner_address: str | None = Field(default=None, max_length=500)
    owner_entity_type: str | None = Field(default=None, max_length=128)
    owners_json: str | None = Field(default=None)
    agent_name: str | None = Field(default=None, max_length=255)
    agent_id: str | None = Field(default=None, max_length=64)
    agent_address: str | None = Field(default=None, max_length=500)
    agent_email: str | None = Field(default=None, max_length=128)
    filing_date: date | None = Field(default=None)
    registration_date: date | None = Field(default=None)
    publication_date: date | None = Field(default=None)
    expiry_date: date | None = Field(default=None)
    logo_url: str | None = Field(default=None, max_length=255)


class TrademarkSyncIn(BaseModel):
    source: str = "zniao-plugin"
    source_url: str | None = None
    collected_at: datetime | None = None
    rows: list[TrademarkRowIn] = Field(default_factory=list)


class TrademarkPreviewOut(BaseModel):
    ok: bool = True
    preview: bool = True
    total: int
    unique_count: int
    duplicate_count: int
    invalid_count: int
    rows: list[dict]


class TrademarkSyncOut(BaseModel):
    ok: bool = True
    preview: bool = False
    created: int
    updated: int
    total: int


class TrademarkOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    jurisdiction: str
    office: str | None = None
    name: str
    application_no: str | None = None
    registration_no: str | None = None
    wordmark: str | None = None
    mark_type: str | None = None
    nice_classes: str | None = None
    goods_services: str | None = None
    status_text: str | None = None
    status_live: bool | None = None
    owner_name: str | None = None
    owner_name_raw: str | None = None
    owner_id: str | None = None
    owner_country: str | None = None
    owner_address: str | None = None
    owner_entity_type: str | None = None
    agent_name: str | None = None
    agent_id: str | None = None
    agent_address: str | None = None
    agent_email: str | None = None
    filing_date: date | None = None
    registration_date: date | None = None
    publication_date: date | None = None
    expiry_date: date | None = None
    days_left: int | None = None
    source: str | None = None
    source_url: str | None = None
    collected_at: datetime | None = None
    synced_at: datetime | None = None
    code: str | None = None
    logo_url: str | None = None
    sort: int = 0
    status: str = "active"
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class TrademarkCreate(BaseModel):
    jurisdiction: str = Field(default="US", description="法域代码")
    name: str = Field(min_length=1, max_length=64, description="商标名称")
    application_no: str | None = Field(default=None, max_length=64, description="申请号")
    registration_no: str | None = Field(default=None, max_length=64)
    wordmark: str | None = Field(default=None, max_length=255)
    mark_type: str | None = Field(default=None, max_length=64)
    nice_classes: str | None = Field(default=None, max_length=128)
    goods_services: str | None = Field(default=None)
    status_text: str | None = Field(default=None, max_length=64)
    owner_name: str | None = Field(default=None, max_length=255)
    owner_name_raw: str | None = Field(default=None, max_length=255)
    owner_country: str | None = Field(default=None, max_length=8)
    owner_address: str | None = Field(default=None, max_length=500)
    owner_entity_type: str | None = Field(default=None, max_length=128)
    agent_name: str | None = Field(default=None, max_length=255)
    filing_date: date | None = Field(default=None)
    registration_date: date | None = Field(default=None)
    publication_date: date | None = Field(default=None)
    expiry_date: date | None = Field(default=None)
    logo_url: str | None = Field(default=None, max_length=255)
    code: str | None = Field(default=None, max_length=32)
    sort: int = 0
    status: str = "active"
    remark: str | None = Field(default=None, max_length=255)


class TrademarkUpdate(BaseModel):
    jurisdiction: str | None = Field(default=None, max_length=8)
    name: str | None = Field(default=None, min_length=1, max_length=64)
    application_no: str | None = Field(default=None, max_length=64)
    registration_no: str | None = Field(default=None, max_length=64)
    wordmark: str | None = Field(default=None, max_length=255)
    mark_type: str | None = Field(default=None, max_length=64)
    nice_classes: str | None = Field(default=None, max_length=128)
    goods_services: str | None = Field(default=None)
    status_text: str | None = Field(default=None, max_length=64)
    owner_name: str | None = Field(default=None, max_length=255)
    owner_name_raw: str | None = Field(default=None, max_length=255)
    owner_country: str | None = Field(default=None, max_length=8)
    owner_address: str | None = Field(default=None, max_length=500)
    owner_entity_type: str | None = Field(default=None, max_length=128)
    agent_name: str | None = Field(default=None, max_length=255)
    filing_date: date | None = Field(default=None)
    registration_date: date | None = Field(default=None)
    publication_date: date | None = Field(default=None)
    expiry_date: date | None = Field(default=None)
    logo_url: str | None = Field(default=None, max_length=255)
    code: str | None = Field(default=None, max_length=32)
    sort: int | None = None
    status: str | None = Field(default=None, max_length=16)
    remark: str | None = Field(default=None, max_length=255)
