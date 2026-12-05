from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class AccountingSubject(Base):
    """会计科目：树形字典，只有末级科目可用于记账。"""

    __tablename__ = "finance_accounting_subjects"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="科目编码")
    name: Mapped[str] = mapped_column(String(64), comment="科目名称")
    category: Mapped[str] = mapped_column(String(16), index=True, comment="类别：asset/liability/equity/cost/profit")
    direction: Mapped[str] = mapped_column(String(8), default="debit", comment="余额方向：debit=借 credit=贷")
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_accounting_subjects.id"), nullable=True, index=True, comment="上级科目"
    )
    is_leaf: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否末级科目")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AuxiliaryDimension(Base):
    """辅助核算维度：客户/供应商/部门/店铺/项目等，档案复用各业务模块数据。"""

    __tablename__ = "auxiliary_dimensions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="维度编码")
    name: Mapped[str] = mapped_column(String(64), comment="维度名称")
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", comment="展示顺序，越小越靠前"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class SubjectAuxiliary(Base):
    """科目 × 辅助核算维度：该科目记账时需要填写的辅助项。"""

    __tablename__ = "subject_auxiliaries"

    subject_id: Mapped[int] = mapped_column(
        ForeignKey("finance_accounting_subjects.id", ondelete="CASCADE"), primary_key=True
    )
    dimension_id: Mapped[int] = mapped_column(
        ForeignKey("auxiliary_dimensions.id", ondelete="CASCADE"), primary_key=True
    )


class AuxiliaryArchive(Base):
    """辅助核算通用档案：无独立业务档案表的维度（如客户）在此维护。"""

    __tablename__ = "auxiliary_archives"
    __table_args__ = (
        UniqueConstraint("dimension_code", "ref_code", name="uq_aux_archive_dim_code"),
        Index("ix_aux_archive_dim", "dimension_code", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    dimension_code: Mapped[str] = mapped_column(
        String(32), index=True, comment="维度编码，对应 auxiliary_dimensions.code"
    )
    ref_code: Mapped[str] = mapped_column(String(64), comment="档案编码")
    ref_name: Mapped[str] = mapped_column(String(128), comment="档案名称")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
