"""易得客云号模型：basic_telnum。

一个云号（号码）= 一行，业务唯一键 tel_no。
字段精简口径（用户 2026-11-24 定稿）：只存号码、团队备注、类型、状态、激活、天数、到期、自动续费、套餐；
不关联店铺、不存国家、不存可访问成员/操作列。
采集由紫鸟插件就地解析后上报，采集→预览→人工确认才入库（幂等 upsert）。
"""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

TELNUM_STATUS_NORMAL = "normal"
TELNUM_STATUS_UNSUB_PENDING = "unsub_pending"
TELNUM_STATUS_UNKNOWN = "unknown"


class Telnum(Base):
    """易得客云号：一行 = 一个云号号码。"""

    __tablename__ = "basic_telnum"
    __table_args__ = (
        Index("idx_telnum_team_remark", "team_remark"),
        Index("idx_telnum_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tel_no: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True, index=True, comment="云号号码（业务唯一键）"
    )
    team_remark: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="团队备注")
    number_type: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="云号类型")
    status: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="云号状态(页面原文)")
    activate_status: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="激活状态")
    days_left: Mapped[int | None] = mapped_column(nullable=True, comment="可用天数")
    expire_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="到期日期")
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=False, comment="自动续费")
    package_name: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="套餐名")
    source: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="数据来源(zniao-plugin)")
    collected_by: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="采集人")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
