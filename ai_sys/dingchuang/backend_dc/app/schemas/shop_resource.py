"""店铺关联资源 schema：信用卡 / 手机号（关联表 + 主表信息合并输出）。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AccountNature = Literal["personal", "company"]


# ---- 信用卡 -------------------------------------------------------------


class ShopCreditCardOut(BaseModel):
    """店铺下的一张信用卡：关联表信息 + 主表字段。"""

    model_config = ConfigDict(from_attributes=True)

    link_id: int          # 关联表 ID
    card_id: int          # 信用卡主表 ID
    card_name: str
    card_no: str | None = None
    bank_name: str | None = None
    owner_entity: str | None = None
    account_nature: AccountNature | None = None
    is_active: bool = True
    remark: str | None = None          # 主表备注
    link_remark: str | None = None     # 店铺维度备注
    created_at: datetime


class ShopCreditCardCreate(BaseModel):
    card_id: int = Field(gt=0, description="关联信用卡主表 ID")
    remark: str | None = Field(default=None, max_length=255)


class ShopCreditCardUpdate(BaseModel):
    remark: str | None = Field(default=None, max_length=255)


# ---- 手机号 -------------------------------------------------------------


class ShopPhoneOut(BaseModel):
    """店铺下的一个手机号：关联表信息 + 主表字段。"""

    model_config = ConfigDict(from_attributes=True)

    link_id: int          # 关联表 ID
    telnum_id: int        # 手机号主表 ID
    tel_no: str
    team_remark: str | None = None
    number_type: str | None = None
    status: str | None = None
    activate_status: str | None = None
    days_left: int | None = None
    expire_date: str | None = None
    auto_renew: bool = False
    package_name: str | None = None
    source: str | None = None
    collected_by: str | None = None
    remark: str | None = None          # 主表备注
    link_remark: str | None = None     # 店铺维度备注
    created_at: datetime


class ShopPhoneCreate(BaseModel):
    telnum_id: int = Field(gt=0, description="关联手机号主表 ID")
    remark: str | None = Field(default=None, max_length=255)


class ShopPhoneUpdate(BaseModel):
    remark: str | None = Field(default=None, max_length=255)
