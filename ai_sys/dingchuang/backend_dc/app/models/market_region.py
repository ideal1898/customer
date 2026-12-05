"""亚马逊站点组维表模型：amz_basic_market_region（一行一个站点）。

库表由 SQL 脚本（sql/amz_basic_market_region.sql）建好并灌入初始数据，
模型只做 ORM 映射；init_db 的 create_all 见表已存在不会重复建。
将来新开站点（如 BE/EG/IE）直接 INSERT 维表一行即可，
app/core/markets.py 每次读表（TTL 缓存），无需改代码。
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class MarketRegion(Base):
    """站点 → 站点组（区域）映射。market 全库唯一。

    注意：amz_sc_fba_asin_fee / amz_sc_fba_asin_listing / amz_sc_fba_tasks
    用的字段名是 site，join 时与 market 对应。
    """

    __tablename__ = "amz_basic_market_region"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(
        String(16), nullable=False, unique=True, comment="站点代码，关联各表 market 字段"
    )
    region_name: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="站点组（区域）名称", index=True
    )
    country_cn: Mapped[str] = mapped_column(String(64), nullable=False, comment="国家中文名")
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="结算币种")
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="组内排序")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1", comment="1=启用"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
