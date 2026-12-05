"""易得客云号上报 schema：预览(dry-run) 与 确认(commit) 共用同一批行。"""

from datetime import date

from pydantic import BaseModel, Field


class TelnumRowIn(BaseModel):
    tel_no: str = Field(min_length=3, max_length=32, description="云号号码")
    team_remark: str | None = Field(default=None, max_length=128)
    number_type: str | None = Field(default=None, max_length=64)
    status: str | None = Field(default=None, max_length=32)
    activate_status: str | None = Field(default=None, max_length=32)
    days_left: int | None = Field(default=None, ge=0, le=100000)
    expire_date: date | None = Field(default=None)
    auto_renew: bool = False
    package_name: str | None = Field(default=None, max_length=32)


class TelnumSyncIn(BaseModel):
    source: str = "zniao-plugin"
    collected_by: str | None = None
    source_url: str | None = None
    captured_at: str | None = None
    rows: list[TelnumRowIn] = Field(default_factory=list)


class TelnumPreviewOut(BaseModel):
    ok: bool = True
    preview: bool = True
    total: int
    unique_count: int
    duplicate_count: int
    invalid_count: int
    rows: list[dict]


class TelnumSyncOut(BaseModel):
    ok: bool = True
    preview: bool = False
    created: int
    updated: int
    total: int


# ---- 基础资料「手机列表」手工 CRUD ----
from datetime import datetime  # noqa: E402


class TelnumOut(BaseModel):
    id: int
    tel_no: str
    team_remark: str | None = None
    number_type: str | None = None
    status: str | None = None
    activate_status: str | None = None
    days_left: int | None = None
    expire_date: date | None = None
    auto_renew: bool = False
    package_name: str | None = None
    source: str | None = None
    collected_by: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TelnumCreate(BaseModel):
    tel_no: str = Field(min_length=3, max_length=32, description="云号号码（唯一）")
    team_remark: str | None = Field(default=None, max_length=128)
    number_type: str | None = Field(default=None, max_length=64)
    status: str | None = Field(default=None, max_length=32)
    activate_status: str | None = Field(default=None, max_length=32)
    days_left: int | None = Field(default=None, ge=0, le=100000)
    expire_date: date | None = Field(default=None)
    auto_renew: bool = False
    package_name: str | None = Field(default=None, max_length=32)
    collected_by: str | None = Field(default=None, max_length=64)


class TelnumUpdate(BaseModel):
    tel_no: str | None = Field(default=None, min_length=3, max_length=32)
    team_remark: str | None = Field(default=None, max_length=128)
    number_type: str | None = Field(default=None, max_length=64)
    status: str | None = Field(default=None, max_length=32)
    activate_status: str | None = Field(default=None, max_length=32)
    days_left: int | None = Field(default=None, ge=0, le=100000)
    expire_date: date | None = Field(default=None)
    auto_renew: bool | None = None
    package_name: str | None = Field(default=None, max_length=32)
    collected_by: str | None = Field(default=None, max_length=64)
