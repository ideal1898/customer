from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Country = Literal["mainland", "hongkong"]
UsageStatus = Literal["active", "invalid"]


def _join_detail(a1: str | None, seq: str | None, a2: str | None) -> str:
    """地址详细信息 = 地址1 + 空格 + 序号 + 地址2。"""
    return (f"{a1 or ''} {seq or ''}{a2 or ''}").strip()


class BasicAddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    address_short: str
    agent: str | None = None
    service_provider_id: int | None = None
    service_provider_name: str | None = None
    country: Country
    city: str | None = None
    district: str | None = None
    address1: str | None = None
    address2: str | None = None
    address1_en: str | None = None
    address2_en: str | None = None
    created_at: datetime
    updated_at: datetime


class BasicAddressCreate(BaseModel):
    address_short: str = Field(min_length=1, max_length=128, description="地址简称")
    agent: str | None = Field(default=None, max_length=128)
    service_provider_id: int | None = Field(default=None, gt=0, description="服务商 ID")
    country: Country = Field(description="国家 mainland/hongkong")
    city: str | None = Field(default=None, max_length=64)
    district: str | None = Field(default=None, max_length=64)
    address1: str | None = Field(default=None, max_length=255)
    address2: str | None = Field(default=None, max_length=255)
    address1_en: str | None = Field(default=None, max_length=255)
    address2_en: str | None = Field(default=None, max_length=255)


class BasicAddressUpdate(BaseModel):
    address_short: str | None = Field(default=None, min_length=1, max_length=128)
    agent: str | None = Field(default=None, max_length=128)
    service_provider_id: int | None = Field(default=None, gt=0, description="服务商 ID")
    country: Country | None = None
    city: str | None = Field(default=None, max_length=64)
    district: str | None = Field(default=None, max_length=64)
    address1: str | None = Field(default=None, max_length=255)
    address2: str | None = Field(default=None, max_length=255)
    address1_en: str | None = Field(default=None, max_length=255)
    address2_en: str | None = Field(default=None, max_length=255)


class AddressUsageOut(BaseModel):
    """使用记录读模型：两个 ID + 序号 + 关联带出的展示字段 + 拼接的详细信息。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    address_id: int
    seq: str | None = None
    is_default: bool = False
    status: UsageStatus = "active"
    company_name: str | None = None
    address_short: str | None = None
    detail_cn: str = ""
    detail_en: str = ""
    created_at: datetime
    updated_at: datetime


class AddressUsageCreate(BaseModel):
    company_id: int = Field(gt=0, description="公司主体 ID")
    address_id: int = Field(gt=0, description="基础地址 ID")
    seq: str | None = Field(default=None, max_length=32)
    is_default: bool = Field(default=False, description="设为默认地址（同公司唯一）")
    status: UsageStatus = Field(default="active", description="生效状态 active/invalid")


class AddressUsageUpdate(BaseModel):
    company_id: int | None = Field(default=None, gt=0)
    address_id: int | None = Field(default=None, gt=0)
    seq: str | None = Field(default=None, max_length=32)
    is_default: bool | None = Field(default=None, description="设为默认地址（同公司唯一）")
    status: UsageStatus | None = Field(default=None, description="生效状态 active/invalid")


def usage_out(usage, company, address) -> AddressUsageOut:
    """把 ORM 三件套拼成读模型：详细信息按序号规则实时生成。"""
    return AddressUsageOut(
        id=usage.id,
        company_id=usage.company_id,
        address_id=usage.address_id,
        seq=usage.seq,
        is_default=getattr(usage, "is_default", False),
        status=getattr(usage, "status", "active"),
        company_name=company.company_name if company else None,
        address_short=address.address_short if address else None,
        detail_cn=(
            _join_detail(address.address1, usage.seq, address.address2) if address else ""
        ),
        detail_en=(
            _join_detail(address.address1_en, usage.seq, address.address2_en)
            if address
            else ""
        ),
        created_at=usage.created_at,
        updated_at=usage.updated_at,
    )
