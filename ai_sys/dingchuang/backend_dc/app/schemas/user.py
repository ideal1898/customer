from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    description: str | None = None
    module_code: str | None = None
    module_name: str | None = None
    function_code: str | None = None
    function_name: str | None = None
    action: str | None = None
    action_name: str | None = None
    sort: int = 0


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    is_builtin: bool = False
    sort: int = 0
    permissions: list[PermissionOut] = Field(default_factory=list)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None = None
    phone: str | None = None
    full_name: str | None = None
    department_id: int | None = None
    is_active: bool
    is_superuser: bool
    created_at: datetime
    roles: list[RoleOut] = Field(default_factory=list)


def _blank_to_none(value: object) -> object:
    """空字符串/纯空白统一转 None。

    users.email 有唯一索引：MySQL 允许多个 NULL，但只允许一条空字符串 ''。
    前端表单邮箱留空会提交 ""，若不归一化，第二个空邮箱用户必然触发
    1062 Duplicate entry '' for key 'users.email'。
    """
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


# 可留空且带唯一索引的文本字段统一用它，避免空串占坑
OptionalUniqueText = Annotated[str | None, BeforeValidator(_blank_to_none)]


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    email: OptionalUniqueText = None
    phone: OptionalUniqueText = None
    full_name: str | None = None
    department_id: int | None = None
    is_active: bool = True
    role_ids: list[int] = Field(default_factory=list)


class UserUpdate(BaseModel):
    email: OptionalUniqueText = None
    phone: OptionalUniqueText = None
    full_name: str | None = None
    department_id: int | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)
    role_ids: list[int] | None = None


class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(min_length=1, max_length=128, description="当前密码")
    new_password: str = Field(min_length=6, max_length=128, description="新密码")


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=64, description="角色标识")
    description: str | None = Field(default=None, max_length=255)
    permission_ids: list[int] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=64)
    description: str | None = Field(default=None, max_length=255)
    permission_ids: list[int] | None = None


class RoleDuplicate(BaseModel):
    """复制角色：仅指定新角色标识/描述，权限配置从源角色继承"""
    name: str = Field(min_length=2, max_length=64, description="新角色标识")
    description: str | None = Field(default=None, max_length=255)


# --- 角色用户管理 -------------------------------------------------------


class RoleUserOut(BaseModel):
    """角色下的用户（角色用户 Tab 表格行）"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None
    is_active: bool = True


class RoleUserBind(BaseModel):
    """添加用户到角色"""

    user_ids: list[int] = Field(min_length=1, description="待添加的用户ID")


class RoleUserRemove(BaseModel):
    """批量移除用户"""

    user_ids: list[int] = Field(min_length=1, description="待移除的用户ID")


# --- 功能权限树 ---------------------------------------------------------


class PermissionTreeNode(BaseModel):
    """功能权限树节点：模块 → 功能 → 操作"""

    code: str
    name: str
    type: str  # module / function
    actions: list[PermissionOut] = Field(default_factory=list)
    children: list["PermissionTreeNode"] = Field(default_factory=list)


class RolePermissionUpdate(BaseModel):
    """保存角色的功能权限（权限条目 id 集合）"""

    permission_ids: list[int] = Field(default_factory=list)


# --- 字段权限 -----------------------------------------------------------


class FieldDefinitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    module_code: str | None = None
    module_name: str | None = None
    sort: int = 0
    is_active: bool = True


class RoleFieldPolicyItem(BaseModel):
    field_id: int
    scope: str  # visible / hidden / own


class RoleFieldPolicyUpdate(BaseModel):
    policies: list[RoleFieldPolicyItem] = Field(default_factory=list)


class RoleFieldPolicyOut(BaseModel):
    field_id: int
    scope: str


# --- 数据权限 -----------------------------------------------------------


class DataScopeDefinitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str | None = None
    sort: int = 0
    is_active: bool = True


class RoleDataPolicyOut(BaseModel):
    scope_id: int
    scope: str
    user_ids: list[int] = Field(default_factory=list)


class RoleDataPolicyUpdate(BaseModel):
    scope_id: int
    scope: str
    user_ids: list[int] = Field(default_factory=list)


PermissionTreeNode.model_rebuild()
