from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class FxRate(Base):
    """每日汇率快照：1 单位外币折多少人民币 / 美元。

    约定：
    - 一天一条（unique 币种+日期），重复同步为幂等更新；
    - is_manual 为 True 的记录不会被自动同步覆盖，供财务锁汇/对账使用。
    """

    __tablename__ = "finance_fx_rates"
    __table_args__ = (
        UniqueConstraint("currency", "rate_date", name="uq_fx_rate_currency_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    currency: Mapped[str] = mapped_column(String(8), index=True, comment="币种代码，如 USD/EUR")
    rate_date: Mapped[date] = mapped_column(Date, index=True, comment="汇率日期")
    rate_to_cny: Mapped[Decimal] = mapped_column(
        Numeric(18, 8), comment="1 单位该币种折人民币"
    )
    rate_to_usd: Mapped[Decimal] = mapped_column(
        Numeric(18, 8), comment="1 单位该币种折美元"
    )
    source: Mapped[str] = mapped_column(String(32), default="open.er-api.com", comment="数据来源")
    is_manual: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="手工修正，自动同步不覆盖"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class FxSyncLog(Base):
    """汇率同步日志：每次自动/手动同步记一条，页面展示最近同步状态。"""

    __tablename__ = "finance_fx_sync_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    rate_date: Mapped[date] = mapped_column(Date, index=True, comment="同步目标日期")
    status: Mapped[str] = mapped_column(
        String(16), default="success", comment="success/partial/failed"
    )
    source: Mapped[str] = mapped_column(String(32), default="-", comment="数据来源")
    currency_count: Mapped[int] = mapped_column(default=0, comment="写入币种数")
    message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="明细说明")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
