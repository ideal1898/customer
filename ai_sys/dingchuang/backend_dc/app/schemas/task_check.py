"""每日导入统计：任务清单 7 天回看板的响应结构。"""

from datetime import date
from typing import Literal

from pydantic import BaseModel


class DailyCheckCell(BaseModel):
    date: date
    status: Literal["done", "todo"]
    menu_name: str | None = None
    row_count: int = 0
    evidence: str | None = None


class DailyCheckTask(BaseModel):
    id: int
    title: str
    project_name: str | None = None
    market: str | None = None
    requester_name: str | None = None
    assignee_name: str | None = None
    days: list[DailyCheckCell]


class DailyCheckBoard(BaseModel):
    dates: list[date]
    tasks: list[DailyCheckTask]
