"""货盘产品文件导入解析规则：规则定义 / 规则组 / 组-规则关联。

2026-11-30 上线：把原「产品PDF解析规则」「产品Excel解析规则」合并为一套，
按 file_type(pdf/excel) 分流；规则组与供应商 1:1，并携带导入后台表后缀。
规则本体（指纹/字段定位/清洗）由 AI 按样本生成、维护在解析代码里，
本组表只存规则卡、指纹描述、别名与组绑定参数，供人工回查与导入选型。

表名：
- basic_product_hp_filerule          规则定义（含 file_type）
- basic_product_hp_filegroup         规则组（supplier_id 唯一 + table_suffix）
- basic_product_hp_filegroup_rule    组 → 规则（priority）
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

FILE_TYPE_PDF = "pdf"
FILE_TYPE_EXCEL = "excel"
FILE_TYPES = [FILE_TYPE_PDF, FILE_TYPE_EXCEL]


class ProductHpFileRule(Base):
    """规则定义：一条规则一行，file_type 区分 PDF / Excel。"""

    __tablename__ = "basic_product_hp_filerule"
    __table_args__ = (
        UniqueConstraint("rule_key", name="uq_hp_filerule_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    rule_key: Mapped[str] = mapped_column(String(32), index=True, comment="规则标识，指向解析器")
    rule_name: Mapped[str] = mapped_column(String(64), comment="规则显示名")
    file_type: Mapped[str] = mapped_column(
        String(8), default=FILE_TYPE_EXCEL, index=True, comment="文件类型 pdf/excel，解析程序自动判断后按此分流"
    )
    import_type: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="导入类型（人工备注/筛选，不参与解析）；PDF 默认货盘产品信息"
    )
    fingerprint_desc: Mapped[str | None] = mapped_column(Text, nullable=True, comment="格式指纹描述")
    fp_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="格式指纹 JSON（Excel: 锚点列/列数区间）")
    aliases_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="字段别名库 JSON（表头名→标准字段）")
    rule_card: Mapped[str | None] = mapped_column(Text, nullable=True, comment="AI 规则卡全文")
    sample_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True, comment="代表样本节选")
    active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ProductHpFileGroup(Base):
    """规则组：与供应商 1:1，携带导入后台表后缀。"""

    __tablename__ = "basic_product_hp_filegroup"
    __table_args__ = (
        UniqueConstraint("supplier_id", name="uq_hp_filegroup_supplier"),
        UniqueConstraint("group_key", name="uq_hp_filegroup_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    group_key: Mapped[str] = mapped_column(String(32), index=True, comment="规则组标识")
    name: Mapped[str] = mapped_column(String(64), comment="规则组名称，默认「供应商名称_规则组」")
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("basic_suppliers.id", ondelete="CASCADE"), index=True, comment="绑定供应商（1:1）"
    )
    table_suffix: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="导入后台表后缀，基本表 basic_product_hp_import_sup_{suffix}；空=未配置，导入停下"
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ProductHpFileGroupRule(Base):
    """组 → 规则的关联，priority 小的先试指纹。"""

    __tablename__ = "basic_product_hp_filegroup_rule"
    __table_args__ = (
        UniqueConstraint("group_id", "rule_key", name="uq_hp_filegroup_rule"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    group_id: Mapped[int] = mapped_column(
        ForeignKey("basic_product_hp_filegroup.id", ondelete="CASCADE"), index=True, comment="规则组"
    )
    rule_key: Mapped[str] = mapped_column(String(32), index=True, comment="规则标识")
    priority: Mapped[int] = mapped_column(Integer, default=10, comment="指纹尝试顺序，小的先试")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用该关联")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
