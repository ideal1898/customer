from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Platform = Literal["amazon", "tiktok", "walmart"]
ShopStatus = Literal["active", "disabled"]


# --- 卖家记号同步（紫鸟插件上报）-------------------------------------


class MerchantTokenCandidate(BaseModel):
    token: str
    votes: int = 0
    sites: list[str] = Field(default_factory=list)


class MerchantTokenRegionIn(BaseModel):
    site: str = Field(min_length=1, max_length=32, description="大站点名 北美站/欧洲站/中东站")
    region_code: str | None = Field(default=None, max_length=8, description="区域码 NA/EU/ME")
    merchant_token: str | None = Field(default=None, max_length=64, description="卖家号")
    token_consistent: bool = True
    resolution: str = "auto"
    candidates: list[MerchantTokenCandidate] | None = None
    raw_token: str | None = None
    resolved_at: str | None = None


class MerchantTokenSyncIn(BaseModel):
    shop_name: str | None = None
    shop_code: str | None = None
    platform: str | None = None
    source_url: str | None = None
    captured_at: str | None = None
    regions: list[MerchantTokenRegionIn] = Field(default_factory=list)
    skipped_regions: list[dict] = Field(default_factory=list)


# --- 店铺站点 -----------------------------------------------------------


class ShopSiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shop_id: int
    site: str
    country: str | None = None
    currency: str | None = None
    seller_id: str | None = None
    region_code: str | None = None
    merchant_token_synced_at: datetime | None = None
    status: ShopStatus = "active"
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class ShopSiteCreate(BaseModel):
    site: str = Field(min_length=1, max_length=32, description="站点编码，如 US/UK/DE/JP")
    country: str | None = Field(default=None, max_length=64)
    currency: str | None = Field(default=None, max_length=8)
    seller_id: str | None = Field(default=None, max_length=64)
    region_code: str | None = Field(default=None, max_length=8)
    merchant_token_synced_at: datetime | None = Field(default=None)
    status: ShopStatus = "active"
    remark: str | None = Field(default=None, max_length=255)


class ShopSiteUpdate(BaseModel):
    site: str | None = Field(default=None, min_length=1, max_length=32)
    country: str | None = Field(default=None, max_length=64)
    currency: str | None = Field(default=None, max_length=8)
    seller_id: str | None = Field(default=None, max_length=64)
    region_code: str | None = Field(default=None, max_length=8)
    merchant_token_synced_at: datetime | None = Field(default=None)
    status: ShopStatus | None = None
    remark: str | None = Field(default=None, max_length=255)


# --- 店铺 ---------------------------------------------------------------


class ShopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shop_code: str
    shop_name: str
    platform: Platform
    company_id: int | None = None
    company_name: str | None = None
    company: str | None = None  # 历史自由文本，兼容旧数据
    seller_id: str | None = None
    address: str | None = Field(default=None, max_length=255)
    credit_card: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    card_holder: str | None = Field(default=None, max_length=64)
    owner_id: int | None = None
    account_type: str = "主店铺"
    status: ShopStatus = "active"
    remark: str | None = None
    created_at: datetime
    updated_at: datetime
    sites: list[ShopSiteOut] = Field(default_factory=list)


class ShopCreate(BaseModel):
    shop_name: str = Field(min_length=1, max_length=64, description="店铺名称")
    shop_code: str | None = Field(default=None, max_length=64, description="业务编码，留空则按平台规则自动生成")
    platform: Platform
    company_id: int | None = Field(default=None, description="公司主体ID（来自 basic_companies.id）")
    company: str | None = Field(default=None, max_length=128, description="兼容旧文本，已有 company_id 时忽略")
    seller_id: str | None = Field(default=None, max_length=128)
    address: str | None = Field(default=None, max_length=255, description="店铺地址")
    credit_card: str | None = Field(default=None, max_length=64, description="信用卡号")
    phone: str | None = Field(default=None, max_length=32, description="手机号")
    card_holder: str | None = Field(default=None, max_length=64, description="持有人")
    owner_id: int | None = None
    account_type: str = Field(default="主店铺", max_length=16, description="账号类型：主店铺/分销店铺/测评店铺")
    status: ShopStatus = "active"
    remark: str | None = Field(default=None, max_length=255)
    sites: list[ShopSiteCreate] = Field(default_factory=list)


# --- 店铺规划：账号类型 / 品牌信息 / 产品分类 --------------------------


class PlanBrandOut(BaseModel):
    """店铺规划表格里的品牌信息（取自 basic_brands 商标库）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    jurisdiction: str | None = None
    registration_no: str | None = None
    nice_classes: str | None = None
    owner_name: str | None = None
    status_text: str | None = None
    status_live: bool | None = None
    expiry_date: date | None = None
    code: str | None = None
    sort: int = 0
    status: str = "active"


class PlanCategoryOut(BaseModel):
    """店铺规划表格里的产品分类（取自新品项目 pro_dev_projects 分类树）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    parent_id: int | None = None
    parent_name: str | None = None
    level: int = 1
    sub_type: str | None = None
    sort: int = 0
    status: str = "researching"
    remark: str | None = None


class PlanItemIn(BaseModel):
    id: int = Field(gt=0, description="品牌或分类 ID")


class ShopPlanOut(BaseModel):
    account_type: str = "主店铺"
    brands: list[PlanBrandOut] = Field(default_factory=list)
    categories: list[PlanCategoryOut] = Field(default_factory=list)


class PlanPairIn(BaseModel):
    """新增一条规划明细：品牌 + 父级产品分类。"""

    brand_id: int = Field(gt=0, description="品牌ID")
    category_id: int = Field(gt=0, description="父级产品分类ID（level=1）")


class PlanItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    brand: PlanBrandOut
    category: PlanCategoryOut


class ShopPlanItemsOut(BaseModel):
    account_type: str = "主店铺"
    items: list[PlanItemOut] = Field(default_factory=list)


# ---- 侧边栏三级导航树：产品分类 → 品牌 → 账号类型 ----
class NavAccountType(BaseModel):
    name: str
    count: int = 0
    shop_ids: list[int] = Field(default_factory=list)


class NavBrand(BaseModel):
    id: int
    name: str
    count: int = 0
    shop_ids: list[int] = Field(default_factory=list)
    account_types: list[NavAccountType] = Field(default_factory=list)


class NavCategory(BaseModel):
    id: int
    name: str
    count: int = 0
    shop_ids: list[int] = Field(default_factory=list)
    brands: list[NavBrand] = Field(default_factory=list)


class NavTreeOut(BaseModel):
    all_shop_ids: list[int] = Field(default_factory=list)
    categories: list[NavCategory] = Field(default_factory=list)


class ShopUpdate(BaseModel):
    # 注意：shop_code 只读，不开放修改（业务 ID 生成后保持稳定）
    shop_name: str | None = Field(default=None, min_length=1, max_length=64)
    platform: Platform | None = None
    company_id: int | None = Field(default=None, description="公司主体ID（来自 basic_companies.id）")
    company: str | None = Field(default=None, max_length=128, description="兼容旧文本，已有 company_id 时忽略")
    seller_id: str | None = Field(default=None, max_length=128)
    address: str | None = Field(default=None, max_length=255)
    credit_card: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    card_holder: str | None = Field(default=None, max_length=64)
    owner_id: int | None = None
    account_type: str | None = Field(default=None, max_length=16, description="账号类型：主店铺/分销店铺/测评店铺")
    status: ShopStatus | None = None
    remark: str | None = Field(default=None, max_length=255)
