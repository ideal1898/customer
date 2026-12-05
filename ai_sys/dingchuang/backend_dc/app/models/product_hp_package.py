"""货盘产品包裹明细表 basic_product_hp_package。

一个产品 → N 个包裹，每个包裹独立一套包装尺寸（cm/inch）+ 净重/毛重（kg/lbs）。
唯一键 (product_id, package_no)，外键级联删除。旧 package_size_* 6 列保留为「包裹1镜像」。
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProductHPPackage(Base):
    """一行 = 一个包裹的尺寸与重量。"""

    __tablename__ = "basic_product_hp_package"
    __table_args__ = (
        UniqueConstraint("product_id", "package_no", name="uq_hp_package_product_no"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("basic_product_hp.id", ondelete="CASCADE"), index=True, comment="货盘产品"
    )
    package_no: Mapped[int] = mapped_column(Integer, comment="包裹编号 1..N")
    package_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="包裹名称（人工录入）"
    )

    package_size_length_cm: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_length_inch: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_width_cm: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_width_inch: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_height_cm: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    package_size_height_inch: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)

    net_weight_kg: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    net_weight_lbs: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    gross_weight_kg: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    gross_weight_lbs: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
