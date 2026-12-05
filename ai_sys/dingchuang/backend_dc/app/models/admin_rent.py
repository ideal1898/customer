"""行政 - 办公/宿舍租金登记台账。

一张表用 type 区分办公(office)/宿舍(dorm)；加入请款池时在后端带出
负责人、会计科目与收款信息，写入财务请款池 category=rent（租金请款申请单）。
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

RENT_TYPES: list[str] = ["office", "dorm"]
RENT_TYPE_LABELS: dict[str, str] = {"office": "办公租金", "dorm": "宿舍租金"}

# 付款周期：月付按固定日期自动推算；其余手填下次交租日
RENT_CYCLES: list[str] = ["month", "quarter", "half", "year"]
RENT_CYCLE_LABELS: dict[str, str] = {
    "month": "月付",
    "quarter": "季付",
    "half": "半年付",
    "year": "年付",
}

# 默认科目由 type 自动带出（办公=场地租金，宿舍=员工宿舍）
RENT_SUBJECT: dict[str, tuple[str, str]] = {
    "office": ("66020101", "场地租金"),
    "dorm": ("66020105", "员工宿舍"),
}

POOL_STATUS_NONE = "none"
POOL_STATUS_PENDING = "pending"


class AdminRentRecord(Base):
    __tablename__ = "admin_rent_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column(String(16), default="office", index=True, comment="office 办公 / dorm 宿舍")
    name: Mapped[str] = mapped_column(String(128), comment="名称")
    property_name: Mapped[str] = mapped_column(String(128), comment="物业名称")
    owner: Mapped[str] = mapped_column(String(64), comment="负责人")
    payee: Mapped[str] = mapped_column(String(128), comment="收款方（必填）")
    payee_account_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收款账号（选填）")
    payee_bank: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="开户行/渠道（选填）")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="租金")
    cycle: Mapped[str] = mapped_column(String(16), default="month", comment="付款周期 month/quarter/half/year")
    pay_day: Mapped[int | None] = mapped_column(nullable=True, comment="月付固定交租日 1-28")
    next_pay_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="下次交租日（月付自动推算）")
    pay_status: Mapped[str] = mapped_column(String(16), default="pending", comment="交租状态 pending/paid")
    subject_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="默认科目编码快照")
    subject_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="默认科目名称快照")
    pool_item_id: Mapped[int | None] = mapped_column(nullable=True, index=True, comment="对应请款池事项ID")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
