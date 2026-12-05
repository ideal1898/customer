from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Region = Literal["mainland", "hongkong"]
EntityStatus = Literal["active", "disabled"]


class CompanyPdfExtraFields(BaseModel):
    """香港公司注册资料 PDF 导入的补充信息（13 项 + 原件指纹，全部可选）。

    用 str 而非 date/Decimal：PDF 抽取结果是原文字符串，手工补录也最宽容，
    避免格式差异导致 Pydantic 422 让整单导入失败。
    max_length 与 models/company.py 的列宽保持一致，防止 MySQL 1406 报错。
    """

    br_certificate_no: str | None = Field(default=None, max_length=64)
    br_valid_from: str | None = Field(default=None, max_length=16)
    br_valid_until: str | None = Field(default=None, max_length=16)
    br_fee_hkd: str | None = Field(default=None, max_length=32)
    share_count: str | None = Field(default=None, max_length=32)
    paid_up_capital: str | None = Field(default=None, max_length=32)
    company_secretary: str | None = Field(default=None, max_length=128)
    secretary_br_no: str | None = Field(default=None, max_length=64)
    tcsp_licence_no: str | None = Field(default=None, max_length=64)
    legal_status: str | None = Field(default=None, max_length=32)
    nnc1_sign_date: str | None = Field(default=None, max_length=16)
    contact_email: str | None = Field(default=None, max_length=128)
    contact_phone: str | None = Field(default=None, max_length=32)
    source_doc_sha256: str | None = Field(default=None, max_length=64)


class CompanyOut(CompanyPdfExtraFields):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_name: str
    short_name: str | None = None
    company_name_en: str | None = None
    region: Region
    entity_type: str | None = None
    credit_code: str | None = None
    registered_address: str | None = None
    legal_rep: str | None = None
    established_date: date | None = None
    registered_capital: Decimal | None = None
    currency: str | None = None
    business_scope: str | None = None
    tax_type: str | None = None
    bank_name: str | None = None
    status: EntityStatus = "active"
    remark: str | None = None
    source_doc_imported_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CompanyCreate(CompanyPdfExtraFields):
    company_name: str = Field(min_length=1, max_length=128, description="公司名称（中文）")
    short_name: str | None = Field(default=None, max_length=64, description="公司简称")
    company_name_en: str | None = Field(default=None, max_length=128)
    region: Region = Field(description="注册地区 mainland/hongkong")
    entity_type: str | None = Field(default=None, max_length=64)
    credit_code: str | None = Field(default=None, max_length=64)
    registered_address: str | None = Field(default=None, max_length=255)
    legal_rep: str | None = Field(default=None, max_length=64)
    established_date: date | None = None
    registered_capital: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=8)
    business_scope: str | None = Field(default=None, max_length=500)
    tax_type: str | None = Field(default=None, max_length=32)
    bank_name: str | None = Field(default=None, max_length=128)
    status: EntityStatus = "active"
    remark: str | None = Field(default=None, max_length=255)


class CompanyUpdate(CompanyPdfExtraFields):
    company_name: str | None = Field(default=None, min_length=1, max_length=128)
    short_name: str | None = Field(default=None, max_length=64)
    company_name_en: str | None = Field(default=None, max_length=128)
    region: Region | None = None
    entity_type: str | None = Field(default=None, max_length=64)
    credit_code: str | None = Field(default=None, max_length=64)
    registered_address: str | None = Field(default=None, max_length=255)
    legal_rep: str | None = Field(default=None, max_length=64)
    established_date: date | None = None
    registered_capital: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=8)
    business_scope: str | None = Field(default=None, max_length=500)
    tax_type: str | None = Field(default=None, max_length=32)
    bank_name: str | None = Field(default=None, max_length=128)
    status: EntityStatus | None = None
    remark: str | None = Field(default=None, max_length=255)


class CompanyUpsertOut(CompanyOut):
    """upsert 结果：附带本次是新建还是更新，便于前端给出明确提示。"""

    action: Literal["created", "updated"]
