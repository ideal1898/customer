"""货盘产品分组 × 供应商 交叉表 basic_product_hp_group_supplier。

只存关系：(supplier_id, group_id) 唯一，级联删除。
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProductHPGroupSupplier(Base):
    """一行 = 一个「供应商可用该货盘产品分组」的关联。"""

    __tablename__ = "basic_product_hp_group_supplier"
    __table_args__ = (
        UniqueConstraint("supplier_id", "group_id", name="uq_hp_group_supplier"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("basic_suppliers.id", ondelete="CASCADE"), index=True, comment="供应商"
    )
    group_id: Mapped[int] = mapped_column(
        ForeignKey("basic_product_hp_group.id", ondelete="CASCADE"),
        index=True,
        comment="货盘产品分组",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
