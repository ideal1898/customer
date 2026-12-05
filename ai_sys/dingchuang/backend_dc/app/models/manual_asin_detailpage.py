"""人工采集：ASIN 详情页数据（紫鸟插件上报 / 手工上传 HTML 解析）。

表 datasrc_manual_asin_detailpage，按 (market, asin) 唯一、重复采集覆盖更新——
详情页是 ASIN 级资产，不像卖家精灵每日快照需要留历史，重采只更新最新值。

字段口径沿用卖家精灵主表 datasrc_tool_spr_asin 的命名。当前只保留必需字段：
market / asin / url / brand / 大类 / 小类 / 大类BSR / 小类BSR。
以后要加字段走 init_db.py 的 ADDED_COLUMNS 幂等补列，不影响存量数据。

唯一键 (market, asin)：插件在商品页采集时由 URL 域名判站点、页面读 ASIN。
"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

SOURCE_PLUGIN = "zniao-plugin"
SOURCE_MANUAL = "manual-upload"
SOURCES = [SOURCE_PLUGIN, SOURCE_MANUAL]


class ManualAsinDetailPage(Base):
    """人工采集的 ASIN 详情页快照：同站点同 ASIN 覆盖更新。"""

    __tablename__ = "datasrc_manual_asin_detailpage"
    __table_args__ = (
        UniqueConstraint("market", "asin", name="uq_manual_asin_detailpage"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True, comment="站点（由详情页URL域名判定）"
    )
    asin: Mapped[str] = mapped_column(String(20), nullable=False, index=True, comment="ASIN")
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True, comment="详情页链接")
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True, comment="品牌")

    category_large: Mapped[str | None] = mapped_column(String(120), nullable=True, comment="大类目")
    category_small: Mapped[str | None] = mapped_column(String(120), nullable=True, comment="小类目")
    category_large_bsr: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="大类BSR排名")
    category_small_bsr: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="小类BSR排名")

    source: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SOURCE_MANUAL, comment="来源 zniao-plugin / manual-upload"
    )
    source_file: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="原始HTML文件名")
    collected_by: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="采集人/环境名")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="首次采集时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="最近更新时间"
    )
