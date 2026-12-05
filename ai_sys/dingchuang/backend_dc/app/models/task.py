"""任务清单：轻量待办，可由人工在页面新建，后续也供微信/安卓快速建单写入。

一条记录 = 一个任务。刻意不接入审批流（workflow），保持随手记的轻量。
字段来源 source 预留给外部通道：manual / wechat / android / pwa。
"""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# 状态取值
STATUS_TODO = "todo"
STATUS_DONE = "done"
STATUS_CANCELLED = "cancelled"
STATUSES: tuple[str, ...] = (STATUS_TODO, STATUS_DONE, STATUS_CANCELLED)
STATUS_LABELS: dict[str, str] = {
    STATUS_TODO: "待办",
    STATUS_DONE: "已完成",
    STATUS_CANCELLED: "已取消",
}

# 类型取值
TYPES: tuple[str, ...] = ("新品开发", "财务", "每日统计")

# 优先级取值
PRIORITY_HIGH = "high"
PRIORITY_MEDIUM = "medium"
PRIORITY_LOW = "low"
PRIORITIES: tuple[str, ...] = (PRIORITY_HIGH, PRIORITY_MEDIUM, PRIORITY_LOW)
PRIORITY_LABELS: dict[str, str] = {
    PRIORITY_HIGH: "高",
    PRIORITY_MEDIUM: "中",
    PRIORITY_LOW: "低",
}

# 来源取值
SOURCE_MANUAL = "manual"
SOURCES: tuple[str, ...] = (SOURCE_MANUAL, "wechat", "android", "pwa")


class Task(Base):
    """一条任务。"""

    __tablename__ = "work_tasks"
    __table_args__ = (
        Index("ix_work_tasks_status", "status"),
        Index("ix_work_tasks_assignee", "assignee_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), comment="任务标题")
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="详细描述")
    task_type: Mapped[str] = mapped_column(
        String(32), default=TYPES[0], index=True, comment="类型：新品开发/财务"
    )
    requester_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="需求人（可选择用户或手工填写）"
    )
    assignee_id: Mapped[int] = mapped_column(Integer, comment="执行人用户 ID")
    assignee_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="执行人姓名（冗余，便于展示）"
    )
    status: Mapped[str] = mapped_column(
        String(16), default=STATUS_TODO, comment="状态 todo/done/cancelled"
    )
    priority: Mapped[str] = mapped_column(
        String(16), default=PRIORITY_MEDIUM, comment="优先级 high/medium/low"
    )
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="截止日期")
    source: Mapped[str] = mapped_column(
        String(16), default=SOURCE_MANUAL, comment="来源 manual/wechat/android/pwa"
    )
    source_ref: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="来源原文或链接（外部通道预留）"
    )
    attachments: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="附件 JSON（外部通道预留）"
    )
    is_daily_check: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否每日统计任务（状态由核对视图判定）"
    )
    check_key: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="核对键（视图 dim_key，如站点 US）"
    )
    check_project_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="核对项目 ID（关联 pro_dev_projects.id）"
    )
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="创建人用户 ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
