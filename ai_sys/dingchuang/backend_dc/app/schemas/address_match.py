"""地址自动匹配的请求 / 响应模型。

预览（preview）只读，绝不写库；确认（commit）才批量写入使用记录。
"""

from pydantic import BaseModel, Field

from app.services.address_match import DEFAULT_THRESHOLD

TRIGGERS = ("manual", "company_save", "address_change", "cron")
TRIGGER_LABELS = {
    "manual": "手动批量补跑",
    "company_save": "保存公司主体后",
    "address_change": "基础地址变更反向补配",
    "cron": "定时后台扫描",
}


class AddressMatchPreviewIn(BaseModel):
    company_ids: list[int] | None = Field(
        default=None,
        description="不传则扫描所有尚无地址使用记录、且已填注册地址的公司",
    )
    threshold: float = Field(
        default=DEFAULT_THRESHOLD, ge=0.50, le=0.95, description="高置信阈值"
    )
    trigger: str = Field(default="manual", description="触发来源，仅用于展示/审计")
    include_existing: bool = Field(
        default=False, description="company_ids 未指定时，是否也返回已有使用记录的公司供复核"
    )


class AddressOptionOut(BaseModel):
    address_id: int
    address_short: str
    country: str
    score: float


class AddressMatchSuggestionOut(BaseModel):
    company_id: int
    company_name: str
    region: str
    registered_address: str
    address_id: int | None = None
    address_short: str | None = None
    score: float
    seq: str
    detail_cn: str
    detail_en: str
    decision: str = Field(description="high / review / none")
    decision_label: str
    has_usage: bool
    warning: str | None = None
    options: list[AddressOptionOut] = []


class AddressMatchPreviewOut(BaseModel):
    trigger: str
    trigger_label: str
    threshold: float
    total: int
    suggestions: list[AddressMatchSuggestionOut]


class AddressMatchCommitItem(BaseModel):
    company_id: int = Field(gt=0)
    address_id: int = Field(gt=0)
    seq: str | None = Field(default=None, max_length=32)


class AddressMatchCommitIn(BaseModel):
    items: list[AddressMatchCommitItem] = Field(min_length=1, max_length=200)
    trigger: str = Field(default="manual", description="触发来源，仅用于展示/审计")


class AddressMatchCommitOut(BaseModel):
    created: int
    skipped: int
    usage_ids: list[int]
    skipped_company_ids: list[int]
