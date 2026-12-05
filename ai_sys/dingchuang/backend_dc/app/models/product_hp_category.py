"""货盘产品分类：独立表 basic_product_hp_category。

与「产品管理」的分类（复用新品项目 pro_dev_projects）彻底分开：
货盘产品只在自己的分类表里维护，互不影响。
"""

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

PRODUCT_HP_CATEGORY_STATUS_ACTIVE = "active"
PRODUCT_HP_CATEGORY_STATUS_DISABLED = "disabled"
PRODUCT_HP_CATEGORY_STATUSES = [
    PRODUCT_HP_CATEGORY_STATUS_ACTIVE,
    PRODUCT_HP_CATEGORY_STATUS_DISABLED,
]


class ProductHPCategory(Base):
    """一行 = 一个货盘产品分类。"""

    __tablename__ = "basic_product_hp_category"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, comment="分类名称（货盘产品专用）"
    )
    sort: Mapped[int] = mapped_column(default=0, comment="排序，越小越靠前")
    status: Mapped[str] = mapped_column(
        String(16), default=PRODUCT_HP_CATEGORY_STATUS_ACTIVE, comment="状态 active/disabled"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
