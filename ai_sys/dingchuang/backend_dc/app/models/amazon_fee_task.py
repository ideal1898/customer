"""亚马逊 FBA 费用采集任务队列。

ERP 与浏览器插件不能互相调用，只能靠这张表当「信箱」：

    品类ASIN库勾选 → 入队(pending) → 插件领取(running) → 回写(done/failed)

- 同一个 (site, asin) 已有 pending / running 时不再重复入队；
  done / failed 的允许再来一次，因为价格会变，需要重新采集。
- running 会写 lease_at，超过 LEASE_MINUTES 没回写视为插件崩了，
  下次 claim 自动退回 pending，避免队列卡死。
"""

from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

TASK_STATUSES: tuple[str, ...] = ("pending", "running", "done", "failed", "canceled")

TASK_STATUS_LABELS: dict[str, str] = {
    "pending": "待采集",
    "running": "采集中",
    "done": "已采集",
    "failed": "失败",
    "canceled": "已取消",
}

# 插件领取后多久没回写就判定为掉线，可被重新领取
LEASE_MINUTES = 30


class AmazonFeeTask(Base):
    """一条待采集的 (站点, ASIN)。"""

    __tablename__ = "amz_sc_fba_tasks"
    __table_args__ = (
        Index("ix_amz_fee_task_site_status", "site", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    site: Mapped[str] = mapped_column(String(16), nullable=False, comment="站点代码，如 BR/US")
    asin: Mapped[str] = mapped_column(String(20), nullable=False, index=True, comment="ASIN")

    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending", index=True,
        comment="pending/running/done/failed/canceled",
    )
    batch_id: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="一次勾选生成一个批次号"
    )
    quote_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="成功后的 amz_fee_quotes.id"
    )
    fail_reason: Mapped[str | None] = mapped_column(
        String(200), nullable=True, comment="失败原因，直接给用户看"
    )
    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="已尝试次数"
    )
    lease_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="插件领取时间，用于超时回收"
    )

    source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="competitor-library",
        comment="入队来源：competitor-library / manual / retry",
    )
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="操作人")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), comment="入队时间"
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="采集完成/失败时间"
    )
