"""亚马逊 FBA 费用试算 Schema。

只接收亚马逊物流（isafn=true）的费用项；带 is_afn=false 的条目会被后端丢弃，
防止插件侧漏过滤把 MFN 费用混进来。
"""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, computed_field, field_validator, model_validator

# FBA 两档 + FBM 单档
SEASON_CODES = ("nonPeak", "peak", "single")


class FbmOfferIn(BaseModel):
    """FBM 推荐报价详情（商品价格/运费/发货地/卖方），仅展示不参与费用计算。"""

    item_price: Decimal = Field(ge=0, description="推荐报价·商品价格")
    shipping_fee: Decimal = Field(default=Decimal("0"), ge=0, description="推荐报价·运费")
    ship_from: str | None = Field(default=None, max_length=128)
    seller_name: str | None = Field(default=None, max_length=128)


class FeeItemIn(BaseModel):
    fee_code: str = Field(min_length=2, max_length=24)
    amount: Decimal = Field(ge=0)
    is_peak: bool | None = None
    is_afn: bool | None = Field(default=True, description="false 的条目后端会丢弃")

    @field_validator("fee_code")
    @classmethod
    def lower_code(cls, v: str) -> str:
        return v.strip().lower()


class FeeQuoteIn(BaseModel):
    site: str = Field(min_length=1, max_length=16)
    asin: str = Field(min_length=1, max_length=20)
    msku: str | None = Field(default=None, max_length=64)
    fnsku: str | None = Field(default=None, max_length=20)
    season_code: str = Field(default="nonPeak", max_length=16)
    program: str = Field(default="Core", max_length=16)
    fulfillment_type: str = Field(default="FBA", max_length=8, description="FBA / FBM")
    item_price: Decimal = Field(ge=0)
    currency: str = Field(default="BRL", max_length=3)
    length: Decimal = Field(ge=0)
    width: Decimal = Field(ge=0)
    height: Decimal = Field(ge=0)
    dim_unit: str = Field(min_length=1, max_length=24, description="页面原单位，如 centimeters")
    weight: Decimal = Field(ge=0)
    weight_unit: str = Field(min_length=1, max_length=24, description="页面原单位，如 kilograms")
    product_group: str | None = Field(default=None, max_length=64)
    product_id: int | None = None
    source: str = Field(default="revcal", max_length=32)
    raw_attrs: dict | None = None
    items: list[FeeItemIn] = Field(default_factory=list)
    fbm_offer: FbmOfferIn | None = Field(default=None, description="FBM 专用：推荐报价详情")

    @model_validator(mode="after")
    def check_fulfillment(self):
        """FBA 必须有 9 项费用；FBM 必须带推荐报价详情且不强制费用项。"""
        code = (self.fulfillment_type or "FBA").strip().upper()
        if code not in ("FBA", "FBM"):
            raise ValueError("fulfillment_type 只能是 FBA 或 FBM")
        if code == "FBA" and not self.items:
            raise ValueError("FBA 报价必须提供亚马逊物流费用项")
        if code == "FBM" and self.fbm_offer is None:
            raise ValueError("FBM 报价必须提供 fbm_offer（推荐报价详情）")
        return self

    @field_validator("site")
    @classmethod
    def upper_site(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("asin")
    @classmethod
    def upper_asin(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("season_code")
    @classmethod
    def check_season(cls, v: str) -> str:
        code = v.strip()
        if code not in SEASON_CODES:
            raise ValueError(f"season_code 只能是 {SEASON_CODES}")
        return code

    @field_validator("program")
    @classmethod
    def check_program(cls, v: str) -> str:
        code = (v or "Core").strip()
        if code.upper() == "MFN":
            raise ValueError("只接收亚马逊物流（FBA）费用，MFN 请勿提交")
        return code

    @field_validator("fulfillment_type")
    @classmethod
    def upper_fulfillment(cls, v: str) -> str:
        return (v or "FBA").strip().upper()

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str) -> str:
        return (v or "BRL").strip().upper()


class FeeItemOut(BaseModel):
    id: int
    fee_code: str
    amount: Decimal
    currency: str
    is_peak: bool | None = None

    model_config = {"from_attributes": True}


class FbmOfferOut(BaseModel):
    id: int
    site: str
    asin: str
    currency: str
    item_price: Decimal
    shipping_fee: Decimal
    ship_from: str | None = None
    seller_name: str | None = None
    captured_at: datetime

    model_config = {"from_attributes": True}


class FeeQuoteOut(BaseModel):
    id: int
    listing_id: int
    site: str
    asin: str
    msku: str | None = None
    fnsku: str | None = None
    title: str | None = None
    season_code: str
    program: str
    fulfillment_type: str = "FBA"
    item_price: Decimal
    currency: str
    dim_key: str
    length: Decimal
    width: Decimal
    height: Decimal
    dim_unit: str
    weight: Decimal
    weight_unit: str
    product_group: str | None = None
    product_id: int | None = None
    first_captured_at: datetime
    last_captured_at: datetime
    items: list[FeeItemOut] = []
    fbm_offer: FbmOfferOut | None = None
    # 今日采集状态：前端据此决定「加入采集 / 强制再采 / 已采满」按钮形态
    today_capture_count: int = 0
    pending: bool = False

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def total_amount(self) -> Decimal:
        return sum((i.amount for i in self.items), Decimal("0"))


class FeeQuotePage(BaseModel):
    total: int
    items: list[FeeQuoteOut]


class FeeQuoteSiteStat(BaseModel):
    site: str
    count: int


class FeeQuoteIngestResult(BaseModel):
    status: str
    message: str = ""
    quote: FeeQuoteOut | None = None
