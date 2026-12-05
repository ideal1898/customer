"""亚马逊 FBA 费用采集任务 Schema。"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.amazon_fee_quote import FeeQuoteIn


class TaskKeyIn(BaseModel):
    site: str = Field(min_length=1, max_length=16)
    asin: str = Field(min_length=1, max_length=20)

    @field_validator("site")
    @classmethod
    def upper_site(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("asin")
    @classmethod
    def upper_asin(cls, v: str) -> str:
        return v.strip().upper()


class TaskBatchIn(BaseModel):
    items: list[TaskKeyIn] = Field(min_length=1, max_length=500)
    source: str = Field(default="competitor-library", max_length=32)


class TaskRecollectIn(BaseModel):
    """已采集费用页的强制再采：只有一个入口，不带 source（后端固定 force）。"""

    items: list[TaskKeyIn] = Field(min_length=1, max_length=200)


class TaskBatchSkipped(BaseModel):
    site: str
    asin: str
    reason: str


class TaskBatchResult(BaseModel):
    batch_id: str
    created: int
    skipped: list[TaskBatchSkipped] = []
    message: str = ""


class TaskClaimIn(BaseModel):
    site: str | None = Field(default=None, max_length=16)
    limit: int = Field(default=10, ge=1, le=100)

    @field_validator("site")
    @classmethod
    def upper_site(cls, v: str | None) -> str | None:
        return v.strip().upper() if v else None


class TaskResultIn(BaseModel):
    """插件回写。

    - 一个 ASIN 要采两档（淡季 nonPeak + 旺季 peak），两档一起放 quotes
    - quote 保留单档写法，兼容老版本插件
    - partial=True 表示「任务整体失败，但手上这几档数据是好的，先入库」
    """

    ok: bool
    error: str | None = Field(default=None, max_length=200)
    quote: FeeQuoteIn | None = None
    quotes: list[FeeQuoteIn] | None = None
    partial: bool = False


class TaskOut(BaseModel):
    id: int
    site: str
    asin: str
    status: str
    batch_id: str | None = None
    quote_id: int | None = None
    fail_reason: str | None = None
    attempts: int = 0
    source: str = ""
    created_by: str | None = None
    created_at: datetime
    finished_at: datetime | None = None

    model_config = {"from_attributes": True}


class TaskPage(BaseModel):
    total: int
    items: list[TaskOut]


class TaskSiteStat(BaseModel):
    site: str
    pending: int = 0
    running: int = 0
    failed: int = 0
    done: int = 0
    canceled: int = 0


class TaskSummary(BaseModel):
    pending: int = 0
    running: int = 0
    done: int = 0
    failed: int = 0
    canceled: int = 0
    sites: list[TaskSiteStat] = []


class TaskRetryIn(BaseModel):
    task_ids: list[int] = []
    batch_id: str | None = None
    all_failed: bool = False


class TaskRetryResult(BaseModel):
    reset: int
    message: str = ""


class TaskReleaseIn(BaseModel):
    task_ids: list[int] = []
    site: str | None = None


class TaskReleaseResult(BaseModel):
    released: int
