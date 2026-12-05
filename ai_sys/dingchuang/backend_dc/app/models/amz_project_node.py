"""亚马逊类目榜单链接：按「末级项目 × 站点」维护。

设计口径（与旧的 amazon_category_link 区分）：

- 旧表 amz_browse_node 的主键是 (market, category_path)，类目路径是卖家精灵
  文件里的原始字符串——跨站点语言不同、一个项目在一个站点会散成多条、
  还会混进 JSON 脏数据，人工根本维护不下去（线上实测 0 条链接）。
- 本表改用「项目」作主线：唯一键 (project_id, market, list_type)，
  一个末级项目在一个站点只维护一条链接。
- category_path 降级为参考字段：由该项目该站点下 ASIN 的路径按数量取众数，
  写入时冗余一份，方便核对与给自动匹配用，不参与唯一键。
- 插件（BSR 类目采集面板）直接写本表：url / node_id / category_name 由页面读取，
  category_path 优先用页面读到的路径（读不全时留空并记 path_source=name-only），
  没读到才回落到 ASIN 众数。
- list_type 预留榜单类型：bsr=Best Sellers，new=新品榜，当前只用 bsr。
- 表名 2026-11-15 由 amz_project_node 改为 amz_bsr_link（业务口径：项目 BSR 榜单链接）。
  旧表名由 init_db.migrate_table_names() 自动改名，数据不丢。
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# 榜单类型
NODE_LIST_TYPE_BSR = "bsr"
NODE_LIST_TYPE_NEW = "new"
NODE_LIST_TYPES: tuple[str, ...] = (NODE_LIST_TYPE_BSR, NODE_LIST_TYPE_NEW)
NODE_LIST_TYPE_LABELS: dict[str, str] = {
    NODE_LIST_TYPE_BSR: "BSR 榜单",
    NODE_LIST_TYPE_NEW: "新品榜",
}


class AmazonProjectNode(Base):
    """末级项目 + 站点 → 亚马逊类目榜单链接。"""

    __tablename__ = "amz_bsr_link"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "market", "node_id", "list_type", name="uq_amz_bsr_link"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("pro_dev_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="末级项目（新品项目）",
    )
    market: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True, comment="站点"
    )
    category_path: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        comment="参考类目路径（项目下 ASIN 的众数路径；插件采集时优先落页面读到的路径）",
    )
    category_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="末级类目名（插件采集时写入，缺省时由路径末级推）",
    )
    path_source: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        comment="路径来源：tree 页面类目树 / heading 标题行 / title 页面标题 / slug 链接 / "
        "name-only 只记末级 / manual 人工",
    )
    path_lang: Mapped[str | None] = mapped_column(
        String(8),
        nullable=True,
        comment="路径语言，如 en/de/ja",
    )
    url: Mapped[str] = mapped_column(
        String(500), nullable=False, comment="亚马逊类目榜单链接"
    )
    is_precise: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
        comment="精准类目：1=是（产品真正所属的末级类目），0=否（近似/兜底类目）",
    )
    node_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="亚马逊节点 id（一个类目的身份：同一项目同一站点的多个类目靠它区分）",
    )
    list_type: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
        default=NODE_LIST_TYPE_BSR,
        comment="榜单类型：bsr 榜单 / new 新品榜",
    )
    updated_by: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="最后维护人"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        comment="更新时间",
    )
