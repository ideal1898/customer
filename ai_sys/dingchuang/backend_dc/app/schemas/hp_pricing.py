"""货盘销售定价 Pydantic 模式。"""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.product_hp import ProductHpOut


class SalePriceIn(BaseModel):
    hp_id: int = Field(gt=0, description="货盘产品 id")
    site: str = Field(default="US", max_length=8, description="站点")
    platform_price: Decimal | None = Field(default=None, ge=0, description="平台销售价 USD")
    free_ship: bool = Field(default=False, description="是否免运费")
    freight: Decimal | None = Field(default=None, ge=0, description="不免运费时的运费 USD")
    ad_rate: Decimal | None = Field(default=None, ge=0, le=100, description="广告费比率 %")
    return_rate: Decimal | None = Field(default=None, ge=0, le=100, description="退货比例 %")


class FreeShipIn(BaseModel):
    asin: str = Field(min_length=1, max_length=24, description="竞品 ASIN")
    site: str = Field(default="US", max_length=8, description="站点")
    free_ship: bool = Field(default=False, description="是否免运费")
    freight: Decimal | None = Field(default=None, ge=0, description="不免运费时的运费 USD")


class JoinAsinIn(BaseModel):
    asin: str = Field(min_length=1, max_length=24, description="竞品 ASIN")
    market: str = Field(default="US", max_length=8, description="站点")
    category_name: str | None = Field(default=None, max_length=128, description="加入时的产品分类快照")


class JoinedAsinOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    asin: str
    market: str
    category_name: str | None = None


class SaveOut(BaseModel):
    ok: bool = True


class CompetitorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    asin: str
    cat: str | None = None
    brand: str | None = None
    price: Decimal | None = None
    sales: int | None = None
    rating: Decimal | None = None
    reviews: int | None = None
    small: str | None = None
    # 亚马逊类目（大类/小类名称与排名，来自竞品 ASIN）
    category_large: str | None = None
    category_large_bsr: int | None = None
    category_small: str | None = None
    category_small_bsr: int | None = None
    market: str | None = None
    # 免运费配置（来自 basic_product_hp_free_ship）
    free_ship: bool = False
    freight: Decimal | None = None
    # 计算结果（后端算好，口径与 demo 一致）
    base: Decimal | None = None
    cost_peak: Decimal | None = None
    cost_off: Decimal | None = None
    cost_water: Decimal | None = None
    commission: Decimal | None = None
    profit_peak: Decimal | None = None
    profit_off: Decimal | None = None
    profit_water: Decimal | None = None
    rate_peak: Decimal | None = None
    rate_off: Decimal | None = None
    rate_water: Decimal | None = None
    # 新手口径（佣金全额返现，实付佣金 0）：利润 = 基数 − 成本
    newbie_profit_peak: Decimal | None = None
    newbie_profit_off: Decimal | None = None
    newbie_profit_water: Decimal | None = None
    newbie_rate_peak: Decimal | None = None
    newbie_rate_off: Decimal | None = None
    newbie_rate_water: Decimal | None = None


class PricingRowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product: ProductHpOut
    series_name: str | None = Field(default=None, description="产品系列名（匹配键，如 P31）")
    series_image_id: int | None = Field(default=None, description="产品系列封面图ID（产品分类维护，走鉴权下载接口）")
    cat_name: str | None = Field(default=None, description="产品类别名")
    site: str = "US"
    platform_price: Decimal | None = None
    free_ship: bool = False
    freight: Decimal | None = None
    ad_rate: Decimal | None = None
    return_rate: Decimal | None = None
    # 计算结果
    base: Decimal | None = None
    commission: Decimal | None = None
    cost_peak: Decimal | None = None
    cost_off: Decimal | None = None
    cost_water: Decimal | None = None
    profit_peak: Decimal | None = None
    profit_off: Decimal | None = None
    profit_water: Decimal | None = None
    rate_peak: Decimal | None = None
    rate_off: Decimal | None = None
    rate_water: Decimal | None = None
    # 新手口径（佣金全额返现，实付佣金 0）：利润 = 基数 − 成本
    newbie_profit_peak: Decimal | None = None
    newbie_profit_off: Decimal | None = None
    newbie_profit_water: Decimal | None = None
    newbie_rate_peak: Decimal | None = None
    newbie_rate_off: Decimal | None = None
    newbie_rate_water: Decimal | None = None
    competitors: list[CompetitorOut] = Field(default_factory=list)
