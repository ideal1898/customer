"""亚马逊页面 HTML 快照 Schema。"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

MAX_HTML_CHARS = 9_000_000


class PageSnapshotIn(BaseModel):
    url: str = Field(max_length=1024)
    title: str = Field(default="", max_length=512)
    html: str = Field(min_length=1)
    collected_by: str = Field(default="", max_length=64)
    page_type: str | None = Field(default=None, max_length=32)

    @field_validator("url", "title", "collected_by")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class PageSnapshotOut(BaseModel):
    id: int
    url: str
    title: str
    page_type: str | None = None
    content_hash: str
    content_size: int
    source: str
    collected_by: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PageSnapshotIngestResult(BaseModel):
    status: str  # saved / duplicate / rejected
    message: str = ""
    snapshot: PageSnapshotOut | None = None
