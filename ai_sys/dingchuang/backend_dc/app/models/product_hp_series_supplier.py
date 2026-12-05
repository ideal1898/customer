"""货盘产品系列 × 供应商 交叉表 basic_product_hp_series_supplier。

只存关系：(supplier_id, series_id) 唯一，级联删除。
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProductHPSeriesSupplier(Base):
    """一行 = 一个「供应商可用该货盘产品系列」的关联。"""

    __tablename__ = "basic_product_hp_series_supplier"
    __table_args__ = (
        UniqueConstraint("supplier_id", "series_id", name="uq_hp_series_supplier"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("basic_suppliers.id", ondelete="CASCADE"), index=True, comment="供应商"
    )
    series_id: Mapped[int] = mapped_column(
        ForeignKey("basic_product_hp_series.id", ondelete="CASCADE"),
        index=True,
        comment="货盘产品系列",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
