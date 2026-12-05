"""货盘产品分类 × 供应商 交叉表 basic_product_hp_catgory_supplier。

只存关系，不复制供应商/分类的名称等字段：
- 一个分类可关联多个供应商，一个供应商可有多个货盘产品分类；
- (supplier_id, category_id) 唯一，重复关联直接拒绝；
- 侧边栏按供应商分组展示分类、以及按供应商筛选货盘产品时，都以此表为准。

表名沿用需求里给定的拼写 basic_product_hp_catgory_supplier（catgory 为原始写法）。
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProductHPCategorySupplier(Base):
    """一行 = 一个「供应商可用该货盘产品分类」的关联。"""

    __tablename__ = "basic_product_hp_catgory_supplier"
    __table_args__ = (
        UniqueConstraint("supplier_id", "category_id", name="uq_hp_category_supplier"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("basic_suppliers.id", ondelete="CASCADE"), index=True, comment="供应商"
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("basic_product_hp_category.id", ondelete="CASCADE"),
        index=True,
        comment="货盘产品分类",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
