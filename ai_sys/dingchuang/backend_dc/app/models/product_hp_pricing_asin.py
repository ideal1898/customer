"""货盘销售定价-已加入竞品记录表：basic_product_hp_pricing_asin。

一行 = 一个竞品 ASIN 在一个站点被「加入定价」，按 (asin, market) 唯一。
货盘销售定价页的竞品明细只显示本表中存在的 ASIN（按 产品分类 = 产品系列 匹配）。
"""

from datetime import datetime

from sqlalchemy import DateTime, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProductHpPricingAsin(Base):
    """已加入货盘销售定价的竞品 ASIN。"""

    __tablename__ = "basic_product_hp_pricing_asin"
    __table_args__ = (
        UniqueConstraint("asin", "market", name="uq_hp_pricing_asin_market"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    asin: Mapped[str] = mapped_column(String(24), index=True, comment="竞品 ASIN")
    market: Mapped[str] = mapped_column(
        String(8), default="US", index=True, comment="站点 US/UK/DE/JP/CA/AU"
    )
    category_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="加入时的产品分类快照"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="加入时间"
    )
