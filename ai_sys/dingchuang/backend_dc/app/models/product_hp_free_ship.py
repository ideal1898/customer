"""竞品免运费配置表：basic_product_hp_free_ship。

一行 = 一个竞品 ASIN 在一个站点的免运费/运费，按 (asin, site) 唯一。
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProductHpFreeShip(Base):
    """竞品 ASIN 免运费配置。"""

    __tablename__ = "basic_product_hp_free_ship"
    __table_args__ = (
        UniqueConstraint("asin", "site", name="uq_hp_free_ship_asin_site"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    asin: Mapped[str] = mapped_column(String(24), index=True, comment="竞品 ASIN")
    site: Mapped[str] = mapped_column(
        String(8), default="US", index=True, comment="站点 US/UK/DE/JP/CA/AU"
    )
    free_ship: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否免运费")
    freight: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True, comment="不免运费时的运费 USD"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
