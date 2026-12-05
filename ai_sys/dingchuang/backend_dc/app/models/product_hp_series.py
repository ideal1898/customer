"""货盘产品系列档案：独立表 basic_product_hp_series。

与产品类别（basic_product_hp_category）、产品分组（basic_product_hp_group）并列的三套维度之一。
MySQL 大小写敏感（lower_case_table_names=0），表名统一小写 series。
"""

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

PRODUCT_HP_SERIES_STATUS_ACTIVE = "active"
PRODUCT_HP_SERIES_STATUS_DISABLED = "disabled"
PRODUCT_HP_SERIES_STATUSES = [
    PRODUCT_HP_SERIES_STATUS_ACTIVE,
    PRODUCT_HP_SERIES_STATUS_DISABLED,
]


class ProductHPSeries(Base):
    """一行 = 一个货盘产品系列。"""

    __tablename__ = "basic_product_hp_series"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, comment="系列名称（货盘产品专用）"
    )
    sort: Mapped[int] = mapped_column(default=0, comment="排序，越小越靠前")
    status: Mapped[str] = mapped_column(
        String(16), default=PRODUCT_HP_SERIES_STATUS_ACTIVE, comment="状态 active/disabled"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
