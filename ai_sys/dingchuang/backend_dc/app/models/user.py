from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class User(Base):
    __tablename__ = "sys_users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, comment="登录名")
    email: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True, comment="邮箱")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="手机号")
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_departments.id"),
        nullable=True,
        index=True,
        comment="所属部门ID，审批流按部门主管派单",
    )
    full_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="姓名")
    hashed_password: Mapped[str] = mapped_column(String(255), comment="bcrypt 哈希")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否超级管理员")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    roles: Mapped[list["Role"]] = relationship(
        back_populates="users", secondary="sys_user_roles", lazy="selectin"
    )


class Role(Base):
    __tablename__ = "sys_roles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, comment="角色标识")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否内置预设角色")
    sort: Mapped[int] = mapped_column(default=0, comment="排序")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    users: Mapped[list[User]] = relationship(
        back_populates="roles", secondary="sys_user_roles", lazy="selectin"
    )
    permissions: Mapped[list["Permission"]] = relationship(
        back_populates="roles", secondary="sys_role_permissions", lazy="selectin"
    )


class Permission(Base):
    """功能权限条目：模块(module) → 功能(function) → 操作(action) 三层结构。

    code 形如 ``product:list:view``，``role_permissions`` 以本表 id 关联角色，
    即「角色 × 功能 × 操作」三级粒度。
    """

    __tablename__ = "sys_permissions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(128), unique=True, index=True, comment="权限编码")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    module_code: Mapped[str | None] = mapped_column(String(64), index=True, comment="模块编码")
    module_name: Mapped[str | None] = mapped_column(String(64), comment="模块名称")
    function_code: Mapped[str | None] = mapped_column(String(64), index=True, comment="功能编码")
    function_name: Mapped[str | None] = mapped_column(String(64), comment="功能名称")
    action: Mapped[str | None] = mapped_column(String(32), comment="操作: view/add/edit/delete/export")
    action_name: Mapped[str | None] = mapped_column(String(32), comment="操作名称")
    sort: Mapped[int] = mapped_column(default=0, comment="排序")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    roles: Mapped[list[Role]] = relationship(
        back_populates="permissions", secondary="sys_role_permissions", lazy="selectin"
    )


class UserRole(Base):
    __tablename__ = "sys_user_roles"

    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("sys_roles.id", ondelete="CASCADE"), primary_key=True)


class RolePermission(Base):
    __tablename__ = "sys_role_permissions"

    role_id: Mapped[int] = mapped_column(ForeignKey("sys_roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(
        ForeignKey("sys_permissions.id", ondelete="CASCADE"), primary_key=True
    )
