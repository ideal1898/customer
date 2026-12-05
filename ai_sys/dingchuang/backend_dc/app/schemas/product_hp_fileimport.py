"""货盘文件导入规则与数据导入 Pydantic 模式（2026-11-30）。"""
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


# ---------- 规则定义 ----------
class FileRuleItem(BaseModel):
    id: int
    rule_key: str
    rule_name: str
    file_type: str
    import_type: str | None = None
    fingerprint_desc: str = ""
    fp_json: str | None = None
    aliases_json: str | None = None
    rule_card: str = ""
    sample_excerpt: str = ""
    active: bool = True
    group_id: int | None = None
    group_name: str | None = None
    supplier_id: int | None = None
    supplier_name: str | None = None
    priority: int | None = None
    table_suffix: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    remark: str | None = None


class FileRuleUpdateIn(BaseModel):
    rule_name: str | None = None
    file_type: str | None = None
    import_type: str | None = None
    fingerprint_desc: str | None = None
    rule_card: str | None = None
    active: bool | None = None
    remark: str | None = None


class FileRuleCreateIn(BaseModel):
    rule_key: str = Field(..., max_length=32)
    rule_name: str = Field(..., max_length=64)
    file_type: str = "excel"
    import_type: str | None = None
    fingerprint_desc: str | None = None
    fp_json: str | None = None
    aliases_json: str | None = None
    rule_card: str | None = None
    sample_excerpt: str | None = None
    remark: str | None = None


class FileRulePromptOut(BaseModel):
    prompt: str


# ---------- 规则组 ----------
class FileGroupItem(BaseModel):
    id: int
    group_key: str
    name: str
    supplier_id: int
    supplier_name: str | None = None
    table_suffix: str | None = None
    target_table: str | None = None
    active: bool = True
    rules: list[dict] = Field(default_factory=list)
    remark: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class FileGroupCreateIn(BaseModel):
    name: str = Field(..., max_length=64)
    supplier_id: int
    table_suffix: str | None = None
    remark: str | None = None


class FileGroupUpdateIn(BaseModel):
    name: str | None = None
    supplier_id: int | None = None
    table_suffix: str | None = None
    active: bool | None = None
    remark: str | None = None


class FileGroupMembersIn(BaseModel):
    members: list[dict] = Field(..., description="[{rule_key, priority, is_active}]，全量替换")


# ---------- 数据导入 ----------
class ImportPreviewIn(BaseModel):
    supplier_id: int
    file_name: str
    file_type: str | None = None  # 不传则由后端自动判断
    chosen: dict[str, str] | None = None  # {标准字段: 表头名} 本次兼容改选
    rule_key: str | None = None  # 人工指定规则（仅本次）


class ImportPreviewRow(BaseModel):
    code: str
    model: str | None = None
    data: dict = Field(default_factory=dict)
    exists: bool = False


class ImportPreviewOut(BaseModel):
    file_type: str
    detected_by: str
    group_id: int | None = None
    group_name: str | None = None
    rule_key: str | None = None
    rule_name: str | None = None
    fp_code: str
    fp_checked: list[dict] = Field(default_factory=list)
    headers: list[str] = Field(default_factory=list)
    mapped_fields: list[str] = Field(default_factory=list)
    ignored_fields: list[str] = Field(default_factory=list)
    rows: list[ImportPreviewRow] = Field(default_factory=list)
    total: int = 0
    target_table: str | None = None
    need_table_confirm: bool = False
    message: str = ""


class ImportIngestRow(BaseModel):
    code: str
    model: str | None = None
    data: dict = Field(default_factory=dict)


class ImportIngestIn(BaseModel):
    supplier_id: int
    file_type: str
    sales_country: str | None = None
    import_type: str | None = None
    rule_key: str | None = None
    table_suffix: str | None = None  # AI 问用户后回填的后缀
    rows: list[ImportIngestRow]


class ImportIngestOut(BaseModel):
    total: int = 0
    created: int = 0
    updated: int = 0
    target_table: str = ""
    need_table_confirm: bool = False
    message: str = ""
