"""货盘产品分组档案：独立表 basic_product_hp_group。

三套维度（类别 / 系列 / 分组）之一：分组用于列表侧栏按供应商归类展示。
"""

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

PRODUCT_HP_GROUP_STATUS_ACTIVE = "active"
PRODUCT_HP_GROUP_STATUS_DISABLED = "disabled"
PRODUCT_HP_GROUP_STATUSES = [
    PRODUCT_HP_GROUP_STATUS_ACTIVE,
    PRODUCT_HP_GROUP_STATUS_DISABLED,
]


class ProductHPGroup(Base):
    """一行 = 一个货盘产品分组。"""

    __tablename__ = "basic_product_hp_group"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, comment="分组名称（货盘产品专用）"
    )
    sort: Mapped[int] = mapped_column(default=0, comment="排序，越小越靠前")
    status: Mapped[str] = mapped_column(
        String(16), default=PRODUCT_HP_GROUP_STATUS_ACTIVE, comment="状态 active/disabled"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
