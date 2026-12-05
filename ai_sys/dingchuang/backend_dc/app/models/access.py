"""字段权限与数据权限模型。

字段权限（FieldPolicy）：控制角色能否看到某个业务字段，可选 可看 / 不可看 / 仅本人可见。
数据权限（DataPolicy）：控制角色能看到的业务数据范围，可选 全部可见 / 权限人可见（按部门+用户授权）。
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# 字段可见性取值
FIELD_SCOPE_VISIBLE = "visible"  # 可看
FIELD_SCOPE_HIDDEN = "hidden"  # 不可看
FIELD_SCOPE_OWN = "own"  # 仅本人可见

# 数据可见性取值
DATA_SCOPE_ALL = "all"  # 全部可见
DATA_SCOPE_ASSIGNED = "assigned"  # 权限人可见


class FieldDefinition(Base):
    """字段字典：可被角色控制的业务字段清单"""

    __tablename__ = "sys_field_definitions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(128), unique=True, index=True, comment="字段编码")
    name: Mapped[str] = mapped_column(String(64), comment="字段名称")
    module_code: Mapped[str | None] = mapped_column(String(64), index=True, comment="所属模块")
    module_name: Mapped[str | None] = mapped_column(String(64), comment="所属模块名称")
    sort: Mapped[int] = mapped_column(Integer, default=0, comment="排序")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class RoleFieldPolicy(Base):
    """角色 × 字段 的可见性策略"""

    __tablename__ = "sys_role_field_policies"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    role_id: Mapped[int] = mapped_column(
        ForeignKey("sys_roles.id", ondelete="CASCADE"), index=True, primary_key=True
    )
    field_id: Mapped[int] = mapped_column(
        ForeignKey("sys_field_definitions.id", ondelete="CASCADE"), index=True, primary_key=True
    )
    scope: Mapped[str] = mapped_column(
        String(16), default=FIELD_SCOPE_VISIBLE, comment="visible/hidden/own"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class DataScopeDefinition(Base):
    """数据权限维度：SKU数据权限 / 单据数据权限 / Listing数据权限 等"""

    __tablename__ = "sys_data_scope_definitions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, comment="维度编码")
    name: Mapped[str] = mapped_column(String(64), comment="维度名称")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sort: Mapped[int] = mapped_column(Integer, default=0, comment="排序")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class RoleDataPolicy(Base):
    """角色 × 数据维度的整体可见性 + 授权对象"""

    __tablename__ = "sys_role_data_policies"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    role_id: Mapped[int] = mapped_column(
        ForeignKey("sys_roles.id", ondelete="CASCADE"), index=True, primary_key=True
    )
    scope_id: Mapped[int] = mapped_column(
        ForeignKey("sys_data_scope_definitions.id", ondelete="CASCADE"), index=True, primary_key=True
    )
    scope: Mapped[str] = mapped_column(
        String(16), default=DATA_SCOPE_ALL, comment="all/assigned"
    )
    user_ids: Mapped[str | None] = mapped_column(Text, nullable=True, comment="授权用户ID，逗号分隔")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
