"""货盘关键词：按货盘供应商归属的关键词调研数据 + 导入批次。

- 一行 = 一个「供应商 × 关键词 × 站点」，重复导入覆盖更新；
- category_id 取货盘分类（basic_product_hp_category），用于左侧「供应商 / 分类」分组筛选；
- 批次数只作回溯，不参与业务唯一键。
"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

KEYWORD_SOURCE_IMPORT = "import"
KEYWORD_SOURCE_MANUAL = "manual"
KEYWORD_SOURCES = [KEYWORD_SOURCE_IMPORT, KEYWORD_SOURCE_MANUAL]


class ProductHpKeyword(Base):
    """货盘关键词主表。"""

    __tablename__ = "basic_product_hp_keyword"
    __table_args__ = (
        UniqueConstraint(
            "supplier_id", "keyword", "market", name="uq_hp_keyword_supplier_market"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("basic_suppliers.id", ondelete="CASCADE"), index=True, comment="归属货盘供应商"
    )
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("basic_product_hp_category.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="货盘分类（供应商交叉表口径）",
    )
    keyword: Mapped[str] = mapped_column(String(160), index=True, comment="关键词")
    market: Mapped[str] = mapped_column(
        String(16), default="US", index=True, comment="站点"
    )
    search_volume: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="月搜索量")
    competition: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="竞品数")
    cpc: Mapped[Numeric | None] = mapped_column(Numeric(8, 2), nullable=True, comment="单次点击成本")
    relevance: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="相关性 1-5")
    source: Mapped[str] = mapped_column(
        String(16), default=KEYWORD_SOURCE_IMPORT, comment="来源 import/manual"
    )
    batch_no: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True, comment="导入批次")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ProductHpKeywordBatch(Base):
    """货盘关键词导入批次：一次上传 = 一个批次，整批归属一个供应商。"""

    __tablename__ = "basic_product_hp_keyword_batch"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    batch_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="批次号")
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("basic_suppliers.id", ondelete="CASCADE"), index=True, comment="归属供应商"
    )
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="归属分类")
    market: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="批次站点")
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="原始文件名")
    total: Mapped[int] = mapped_column(Integer, default=0, comment="文件行数")
    created: Mapped[int] = mapped_column(Integer, default=0, comment="新增")
    updated: Mapped[int] = mapped_column(Integer, default=0, comment="更新")
    skipped: Mapped[int] = mapped_column(Integer, default=0, comment="跳过（异常/重复）")
    operator: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="导入人")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
