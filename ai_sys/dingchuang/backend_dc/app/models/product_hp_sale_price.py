"""货盘销售定价表：basic_product_hp_sale_price。

一行 = 一个货盘产品在一个站点的定价配置（售价/免运费/运费），按 (hp_id, site) 唯一。
佣金/利润/利润率不落库，由 API 实时计算，口径见 api/v1/product_hp_pricing.py。
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

DEFAULT_SITE = "US"
SITES = ("US", "UK", "DE", "JP", "CA", "AU")


class ProductHpSalePrice(Base):
    """货盘产品销售定价。"""

    __tablename__ = "basic_product_hp_sale_price"
    __table_args__ = (
        UniqueConstraint("hp_id", "site", name="uq_hp_sale_price_hp_site"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hp_id: Mapped[int] = mapped_column(Integer, index=True, comment="货盘产品 id")
    site: Mapped[str] = mapped_column(
        String(8), default=DEFAULT_SITE, index=True, comment="站点 US/UK/DE/JP/CA/AU"
    )
    platform_price: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True, comment="平台销售价 USD"
    )
    free_ship: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否免运费")
    freight: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True, comment="不免运费时的买家运费 USD"
    )
    ad_rate: Mapped[float | None] = mapped_column(
        Numeric(5, 2), nullable=True, comment="广告费比率 %（可维护，暂不参与利润计算）"
    )
    return_rate: Mapped[float | None] = mapped_column(
        Numeric(5, 2), nullable=True, comment="退货比例 %（可维护，暂不参与利润计算）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
