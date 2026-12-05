"""亚马逊卖家后台页面 HTML 快照。

用途：浏览器插件在卖家后台一键提取整页 HTML 回传，供后续分析
（如尺寸段、费用预览等字段在页面里的位置），是解析规则的前置素材。

快照按 (url, content_hash) 去重：同一页面内容不变时重复提取不重复入库。
"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class AmazonPageSnapshot(Base):
    __tablename__ = "amz_page_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    url: Mapped[str] = mapped_column(String(1024), comment="采集页面 URL")
    title: Mapped[str] = mapped_column(String(512), default="", comment="页面标题")
    page_type: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="页面类型（分析后人工标注）"
    )
    content_hash: Mapped[str] = mapped_column(String(128), index=True, comment="HTML 内容哈希（去重用）")
    html: Mapped[str] = mapped_column(MEDIUMTEXT, comment="整页 HTML 原文")
    content_size: Mapped[int] = mapped_column(Integer, default=0, comment="HTML 字符数")
    source: Mapped[str] = mapped_column(String(32), default="zniao-plugin", comment="来源")
    collected_by: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="采集人/环境名")
    collected_by_user_id: Mapped[int | None] = mapped_column(
        nullable=True, comment="提交用户 id（走账号 token 时记录）"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
