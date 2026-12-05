from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TaskStatus = Literal["todo", "done", "cancelled"]
TaskType = Literal["新品开发", "财务", "每日统计"]
TaskPriority = Literal["high", "medium", "low"]
TaskSource = Literal["manual", "wechat", "android", "pwa"]


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str | None = None
    task_type: TaskType
    requester_name: str | None = None
    assignee_id: int
    assignee_name: str | None = None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None = None
    source: TaskSource
    source_ref: str | None = None
    attachments: str | None = None
    is_daily_check: bool = False
    check_key: str | None = None
    check_project_id: int | None = None
    created_by: int | None = None
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255, description="任务标题")
    content: str | None = Field(default=None, description="详细描述")
    task_type: TaskType = Field(default="新品开发", description="类型")
    requester_name: str | None = Field(default=None, max_length=64, description="需求人")
    assignee_id: int = Field(description="执行人用户 ID（必选）")
    priority: TaskPriority = Field(default="medium", description="优先级")
    due_date: date | None = Field(default=None, description="截止日期")
    source: TaskSource = Field(default="manual", description="来源")
    source_ref: str | None = Field(default=None, description="来源原文或链接")
    is_daily_check: bool = Field(default=False, description="是否每日统计任务")
    check_key: str | None = Field(default=None, max_length=64, description="核对键（视图 dim_key）")
    check_project_id: int | None = Field(default=None, description="核对项目 ID")


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = None
    task_type: TaskType | None = None
    requester_name: str | None = Field(default=None, max_length=64)
    assignee_id: int | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None
    is_daily_check: bool | None = None
    check_key: str | None = None
    check_project_id: int | None = None


class TaskMeta(BaseModel):
    """页面下拉所需的元数据。"""

    types: list[str]
    statuses: list[dict]
    priorities: list[dict]
    sources: list[str]
