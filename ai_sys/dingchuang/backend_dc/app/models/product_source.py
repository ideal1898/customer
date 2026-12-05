"""产品来源链接模型：线上商品链接与产品的对应关系。

设计要点：
- 唯一值（平台 + 商品 ID）只标识「这个链接」，不标识「这款货」：
  1688 上一款货常有多个供应商，各有各的 offerId，因此来源挂在关联表上，
  一个产品可以挂多条来源，唯一约束只保证同一条链接不被重复录入；
- item_id 允许为空：淘宝 / 天猫 / 拼多多暂不自动解析，解析失败的记录存原始链接，
  item_id 留 NULL。MySQL 唯一索引允许多个 NULL 共存，失败记录之间不会互相冲突；
- 目前只做链接解析与查重，不抓取标题 / 价格；以后作为可选扩展。
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

# 平台标识：入库后不再改，前端展示用 PLATFORM_LABELS
PLATFORM_1688 = "1688"
PLATFORM_TAOBAO = "taobao"
PLATFORM_TMALL = "tmall"
PLATFORM_JD = "jd"
PLATFORM_PDD = "pdd"
PLATFORM_UNKNOWN = "unknown"

PLATFORMS = [
    PLATFORM_1688,
    PLATFORM_TAOBAO,
    PLATFORM_TMALL,
    PLATFORM_JD,
    PLATFORM_PDD,
    PLATFORM_UNKNOWN,
]

PLATFORM_LABELS: dict[str, str] = {
    PLATFORM_1688: "1688",
    PLATFORM_TAOBAO: "淘宝",
    PLATFORM_TMALL: "天猫",
    PLATFORM_JD: "京东",
    PLATFORM_PDD: "拼多多",
    PLATFORM_UNKNOWN: "其他",
}

# 各平台唯一值的业务叫法，前端展示解析结果时用
PLATFORM_ID_LABELS: dict[str, str] = {
    PLATFORM_1688: "offerId",
    PLATFORM_TAOBAO: "商品 ID",
    PLATFORM_TMALL: "商品 ID",
    PLATFORM_JD: "skuId",
    PLATFORM_PDD: "goods_id",
    PLATFORM_UNKNOWN: "商品 ID",
}


class ProductSource(Base):
    """产品来源链接：一个产品可挂多条（同款多供应商），一条链接只能属于一个产品。"""

    __tablename__ = "basic_product_sources"
    __table_args__ = (
        UniqueConstraint("platform", "item_id", name="uq_product_source_item"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("basic_products.id", ondelete="CASCADE"), index=True, comment="所属产品"
    )
    platform: Mapped[str] = mapped_column(
        String(16), index=True, comment="平台 1688/jd/taobao/tmall/pdd/unknown"
    )
    item_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        comment="平台内唯一值：offerId / skuId；解析失败留空",
    )
    url: Mapped[str] = mapped_column(String(500), comment="商品链接（解析成功时为规范化链接）")
    raw_input: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="用户原始粘贴内容（可能是整段分享文案）"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    product: Mapped["Product"] = relationship(back_populates="sources")  # noqa: F821
