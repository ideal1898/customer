"""货盘供应商 PDF 解析规则绑定表 basic_product_hp_sup_pdfrule。

仅针对货盘产品 PDF 导入：
- 一行 = 一个供应商绑定一条解析规则；同一规则多家供应商共用时各存一行；
- supplier_id + rule_key 唯一，重复绑定直接拒绝（保存接口先删后插实现覆盖）；
- rule_key 指向代码里的解析器（COMMON_SPECS），规则本体（正则/换算）仍在代码，
  表里只存绑定参数（path_template / priority / is_active）与规则卡存档；
- 规则卡字段供人工回查与「复制格式样本」用，不参与解析执行。
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProductHpPdfRuleDef(Base):
    """规则定义：一条规则一行，与供应商占用无关。

    规则名/规则卡/指纹/样本/创建更新时间都属于规则本身，即使未被任何供应商绑定也应可编辑。
    占用关系（supplier_id）单独存 basic_product_hp_sup_pdfrule，两表通过 rule_key 关联。
    """

    __tablename__ = "basic_product_hp_pdfrule"
    __table_args__ = (
        UniqueConstraint("rule_key", name="uq_hp_pdfrule_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    rule_key: Mapped[str] = mapped_column(String(32), index=True, comment="规则标识，指向代码解析器")
    rule_name: Mapped[str] = mapped_column(String(64), comment="规则显示名")
    fingerprint_desc: Mapped[str | None] = mapped_column(Text, nullable=True, comment="格式特征描述")
    rule_card: Mapped[str | None] = mapped_column(Text, nullable=True, comment="AI 规则卡全文")
    sample_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True, comment="代表样本节选")
    formats_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="覆盖格式清单 JSON")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ProductHpPdfRule(Base):
    """一行 = 一个供应商绑定一条 PDF 解析规则。"""

    __tablename__ = "basic_product_hp_sup_pdfrule"
    __table_args__ = (
        UniqueConstraint("supplier_id", "rule_key", name="uq_hp_sup_pdfrule_sup_rule"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("basic_suppliers.id", ondelete="CASCADE"), index=True, comment="供应商（绑定主体）"
    )
    rule_key: Mapped[str] = mapped_column(String(32), index=True, comment="规则标识，指向代码解析器")
    rule_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="规则显示名（从规则库带出）")
    path_template: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="路径规则模板：提取 series / 采购价 / 运费 / code"
    )
    priority: Mapped[int] = mapped_column(Integer, default=0, comment="指纹尝试顺序，小的先试")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用该规则")
    fingerprint_desc: Mapped[str | None] = mapped_column(Text, nullable=True, comment="格式特征描述（规则卡）")
    rule_card: Mapped[str | None] = mapped_column(Text, nullable=True, comment="AI 规则卡全文（存档）")
    sample_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True, comment="代表样本 PDF 原文节选")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
