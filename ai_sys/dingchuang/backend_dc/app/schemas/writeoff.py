"""核销明细与资金流水接口的数据模型。"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

# ---------------- 核销明细 ----------------


class WriteoffDetailCreate(BaseModel):
    req_id: int = Field(gt=0, description="请款申请单ID")
    src_type: str = Field(description="pool / oa / voucher")
    src_id: int = Field(gt=0, description="来源单据ID")
    amount: Decimal = Field(gt=0, description="核销金额（折人民币）")
    source: str = Field(default="关联自动", description="关联自动 / 人工指定")
    basis: str | None = Field(default=None, description="核销依据")
    remark: str | None = Field(default=None, description="备注")


class ManualWriteoffItem(BaseModel):
    req_id: int = Field(gt=0)
    src_type: str
    src_id: int = Field(gt=0)
    amount: Decimal = Field(gt=0)


class ManualWriteoffPayload(BaseModel):
    items: list[ManualWriteoffItem] = Field(min_length=1, description="一对多/多对一通过多条明细实现")
    source: str = Field(default="人工指定")
    basis: str | None = Field(default=None)
    remark: str | None = Field(default=None)


class WriteoffDetailOut(BaseModel):
    id: int
    writeoff_no: str
    req_id: int
    req_no: str
    src_type: str
    src_id: int
    src_no: str
    amount: Decimal
    source: str
    basis: str | None = None
    status: str
    reversal_of: int | None = None
    remark: str | None = None
    created_by_name: str | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class ReverseWriteoffPayload(BaseModel):
    remark: str | None = Field(default=None, description="反核销原因")


class AutoWriteoffResult(BaseModel):
    matched: int = Field(default=0, description="自动命中核销条数")
    amount: Decimal = Field(default=Decimal("0"), description="自动核销金额合计")
    hit_reqs: list[int] = Field(default_factory=list, description="命中核销的请款申请单ID")
    messages: list[str] = Field(default_factory=list, description="过程说明")


# ---------------- 资金流水 ----------------


class CashFlowPaymentPayload(BaseModel):
    req_ids: list[int] = Field(min_length=1, description="要付款的请款申请单ID（支持多笔拆分）")
    amount: Decimal = Field(gt=0, description="本笔付款总额（折人民币）")
    summary: str | None = Field(default=None, description="摘要，缺省取请款申请单用途")


class CashFlowManualPayload(BaseModel):
    direction: str = Field(description="in 收入 / out 支出")
    amount: Decimal = Field(gt=0, description="金额（恒为正）")
    summary: str = Field(min_length=1, description="摘要")
    trans_date: date | None = Field(default=None, description="交易日期，缺省今天")
    req_id: int | None = Field(default=None, description="可选：关联请款申请单ID")
    account_id: int | None = Field(default=None, description="可选：资金账号ID")


class CashFlowOut(BaseModel):
    id: int
    flow_no: str
    direction: str
    account: str
    req_id: int | None = None
    req_no: str | None = None
    amount: Decimal
    summary: str
    trans_date: date
    status: str
    reversal_of: int | None = None
    source: str
    created_by_name: str | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class CashFlowReversePayload(BaseModel):
    remark: str | None = Field(default=None, description="红冲原因")


class CashFlowSummary(BaseModel):
    account: str
    opening_balance: Decimal
    balance: Decimal
    total_in: Decimal
    total_out: Decimal
    flow_count: int
    paid_requests: int = Field(default=0, description="已付清请款申请单笔数")


class WriteoffPair(BaseModel):
    """自动核销配对结果（前端双栏展示用）。"""

    req_id: int
    req_no: str
    src_type: str
    src_id: int
    src_no: str
    req_amount: Decimal
    src_amount: Decimal
    matched_amount: Decimal
    basis: str


class WriteoffOverview(BaseModel):
    tab: str
    requests: list[dict]
    sources: list[dict]
    details: list[WriteoffDetailOut]
    stats: dict


# --- 资金流水单条编辑 ---------------------------------------------------

class CashFlowUpdatePayload(BaseModel):
    direction: str = Field(description="in 收入 / out 支出")
    amount: Decimal = Field(gt=0, description="金额（恒为正）")
    summary: str = Field(min_length=1, description="摘要")
    trans_date: date = Field(description="交易日期")
    account_id: int | None = Field(default=None, description="资金账号ID，可不指定")


# --- 资金流水批量功能 ---------------------------------------------------

class CashFlowBatchUpdatePayload(BaseModel):
    ids: list[int] = Field(min_length=1, description="流水ID列表")
    trans_date: date | None = Field(default=None, description="批量改交易日期")
    account_id: int | None = Field(default=None, description="批量指定资金账号ID")


class CashFlowToPoolItem(BaseModel):
    flow_id: int = Field(description="流水ID")
    subject_code: str | None = Field(default=None, description="会计科目编码")
    subject_name: str | None = Field(default=None, description="会计科目名称")
    category: str = Field(default="purchase", description="款项分类")
    product_cat: str | None = Field(default=None, description="产品分类")
    pay_account_id: int | None = Field(default=None, description="资金账号ID")


class CashFlowToPoolPayload(BaseModel):
    items: list[CashFlowToPoolItem] = Field(min_length=1, description="要生成池项的流水明细")
    apply_date: date | None = Field(default=None, description="申请日期，缺省今天")


class PoolItemResult(BaseModel):
    flow_id: int
    item_no: str | None = None
    ok: bool
    message: str = ""


class CashFlowToPoolResult(BaseModel):
    created: list[PoolItemResult] = []
    skipped: list[PoolItemResult] = []
