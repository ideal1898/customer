from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class FxRateOut(BaseModel):
    id: int
    currency: str
    rate_date: date
    rate_to_cny: float
    rate_to_usd: float
    source: str
    is_manual: bool
    remark: str | None = None
    markets: list[str] = Field(default_factory=list)


class FxRateUpdate(BaseModel):
    rate_to_cny: Decimal = Field(gt=0)
    rate_to_usd: Decimal | None = Field(default=None, gt=0)
    remark: str | None = Field(default=None, max_length=255)


class FxRateListOut(BaseModel):
    rate_date: date | None = None
    base: str = "USD"
    rows: list[FxRateOut] = Field(default_factory=list)
    last_sync: dict | None = None


class FxSyncResult(BaseModel):
    status: str
    rate_date: str
    count: int = 0
    kept_manual: int = 0
    missing: list[str] = Field(default_factory=list)
    source: str | None = None
    message: str | None = None
