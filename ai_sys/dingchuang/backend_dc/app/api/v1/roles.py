"""角色管理 API。

覆盖角色管理的四个页签：
- 角色用户：/roles/{id}/users
- 功能权限：/roles/permission-tree、/roles/{id}/permissions
- 字段权限：/roles/field-definitions、/roles/{id}/field-policies
- 数据权限：/roles/data-scopes、/roles/{id}/data-policies
"""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import DbSession, SuperUser
from app.models import (
    DATA_SCOPE_ALL,
    DATA_SCOPE_ASSIGNED,
    DataScopeDefinition,
    FieldDefinition,
    Permission,
    Role,
    RoleDataPolicy,
    RoleFieldPolicy,
    User,
)
from app.schemas import (
    DataScopeDefinitionOut,
    FieldDefinitionOut,
    PermissionOut,
    PermissionTreeNode,
    RoleCreate,
    RoleDataPolicyOut,
    RoleDuplicate,
    RoleDataPolicyUpdate,
    RoleFieldPolicyOut,
    RoleFieldPolicyUpdate,
    RoleOut,
    RolePermissionUpdate,
    RoleUpdate,
    RoleUserBind,
    RoleUserOut,
    RoleUserRemove,
)

router = APIRouter(prefix="/roles", tags=["角色管理"])


def _get_role(db, role_id: int) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")
    return role


def _parse_ids(raw: str | None) -> list[int]:
    if not raw:
        return []
    result: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit():
            result.append(int(part))
    return result


def _dump_ids(ids: list[int]) -> str:
    return ",".join(str(i) for i in ids)


# --- 角色 CRUD ----------------------------------------------------------


@router.get("", response_model=list[RoleOut], summary="角色列表")
def list_roles(db: DbSession, _: SuperUser) -> list[Role]:
    return db.query(Role).order_by(Role.sort, Role.id).all()


@router.post("", response_model=RoleOut, status_code=status.HTTP_201_CREATED, summary="创建角色")
def create_role(payload: RoleCreate, db: DbSession, _: SuperUser) -> Role:
    exists = db.query(Role).filter(Role.name == payload.name).first()
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="角色标识已存在")

    role = Role(name=payload.name, description=payload.description)
    if payload.permission_ids:
        role.permissions = (
            db.query(Permission).filter(Permission.id.in_(payload.permission_ids)).all()
        )
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


@router.get("/permissions/all", response_model=list[PermissionOut], summary="权限列表")
def list_permissions(db: DbSession, _: SuperUser) -> list[Permission]:
    return db.query(Permission).order_by(Permission.sort, Permission.id).all()


@router.get(
    "/permission-tree", response_model=list[PermissionTreeNode], summary="功能权限树"
)
def permission_tree(db: DbSession, _: SuperUser) -> list[PermissionTreeNode]:
    """按 模块 → 功能 → 操作 组装权限树，供「功能权限」页签左侧导航使用。"""
    perms = (
        db.query(Permission)
        .filter(Permission.module_code.isnot(None))
        .order_by(Permission.sort, Permission.id)
        .all()
    )

    modules: dict[str, PermissionTreeNode] = {}
    functions: dict[tuple[str, str], PermissionTreeNode] = {}

    for p in perms:
        module_code = p.module_code or ""
        module_name = p.module_name or module_code
        function_code = p.function_code or ""
        function_name = p.function_name or function_code

        module = modules.get(module_code)
        if module is None:
            module = PermissionTreeNode(code=module_code, name=module_name, type="module")
            modules[module_code] = module

        func = functions.get((module_code, function_code))
        if func is None:
            func = PermissionTreeNode(code=function_code, name=function_name, type="function")
            functions[(module_code, function_code)] = func
            module.children.append(func)

        func.actions.append(
            PermissionOut(
                id=p.id,
                code=p.code,
                description=p.description,
                module_code=p.module_code,
                module_name=p.module_name,
                function_code=p.function_code,
                function_name=p.function_name,
                action=p.action,
                action_name=p.action_name,
                sort=p.sort,
            )
        )

    return list(modules.values())


@router.get(
    "/field-definitions", response_model=list[FieldDefinitionOut], summary="字段字典"
)
def list_field_definitions(db: DbSession, _: SuperUser) -> list[FieldDefinition]:
    return (
        db.query(FieldDefinition)
        .filter(FieldDefinition.is_active.is_(True))
        .order_by(FieldDefinition.sort, FieldDefinition.id)
        .all()
    )


@router.get(
    "/data-scopes", response_model=list[DataScopeDefinitionOut], summary="数据权限维度"
)
def list_data_scopes(db: DbSession, _: SuperUser) -> list[DataScopeDefinition]:
    return (
        db.query(DataScopeDefinition)
        .filter(DataScopeDefinition.is_active.is_(True))
        .order_by(DataScopeDefinition.sort, DataScopeDefinition.id)
        .all()
    )


@router.get("/{role_id}", response_model=RoleOut, summary="角色详情")
def get_role(role_id: int, db: DbSession, _: SuperUser) -> Role:
    return _get_role(db, role_id)


@router.patch("/{role_id}", response_model=RoleOut, summary="更新角色")
def update_role(role_id: int, payload: RoleUpdate, db: DbSession, _: SuperUser) -> Role:
    role = _get_role(db, role_id)

    data = payload.model_dump(exclude_unset=True)
    permission_ids = data.pop("permission_ids", None)

    if "name" in data and data["name"] != role.name:
        exists = db.query(Role).filter(Role.name == data["name"]).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="角色标识已存在")

    for key, value in data.items():
        setattr(role, key, value)
    if permission_ids is not None:
        role.permissions = (
            db.query(Permission).filter(Permission.id.in_(permission_ids)).all()
        )

    db.commit()
    db.refresh(role)
    return role


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除角色")
def delete_role(role_id: int, db: DbSession, _: SuperUser) -> None:
    role = _get_role(db, role_id)
    if role.name == "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能删除 admin 角色")

    used = db.query(User).join(User.roles).filter(Role.id == role_id).count()
    if used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"该角色已被 {used} 个用户使用，无法删除",
        )

    db.delete(role)
    db.commit()


@router.post(
    "/{role_id}/duplicate",
    response_model=RoleOut,
    status_code=status.HTTP_201_CREATED,
    summary="复制角色",
)
def duplicate_role(
    role_id: int, payload: RoleDuplicate, db: DbSession, _: SuperUser
) -> Role:
    """复制角色：继承功能权限、字段权限、数据权限，不复制用户绑定。

    新角色始终为自定义角色（is_builtin=False），名称必须唯一。
    """
    source = _get_role(db, role_id)

    exists = db.query(Role).filter(Role.name == payload.name).first()
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="角色标识已存在")

    new_role = Role(
        name=payload.name,
        description=payload.description,
        is_builtin=False,
        sort=source.sort,
        permissions=list(source.permissions),
    )
    db.add(new_role)
    db.flush()  # 取得新角色 id，供策略表关联

    for field_policy in (
        db.query(RoleFieldPolicy).filter(RoleFieldPolicy.role_id == role_id).all()
    ):
        db.add(
            RoleFieldPolicy(
                role_id=new_role.id,
                field_id=field_policy.field_id,
                scope=field_policy.scope,
            )
        )

    for data_policy in (
        db.query(RoleDataPolicy).filter(RoleDataPolicy.role_id == role_id).all()
    ):
        db.add(
            RoleDataPolicy(
                role_id=new_role.id,
                scope_id=data_policy.scope_id,
                scope=data_policy.scope,
                user_ids=data_policy.user_ids,
            )
        )

    db.commit()
    db.refresh(new_role)
    return new_role


# --- 角色用户 -----------------------------------------------------------


@router.get("/{role_id}/users", response_model=list[RoleUserOut], summary="角色下的用户")
def list_role_users(role_id: int, db: DbSession, _: SuperUser) -> list[User]:
    role = _get_role(db, role_id)
    users = (
        db.query(User)
        .join(User.roles)
        .filter(Role.id == role_id)
        .order_by(User.id)
        .all()
    )
    # 保持 role 引用，避免 ORM 认为 relationship 未加载
    del role
    return users


@router.post(
    "/{role_id}/users", response_model=list[RoleUserOut], summary="添加用户到角色"
)
def add_role_users(
    role_id: int, payload: RoleUserBind, db: DbSession, _: SuperUser
) -> list[User]:
    role = _get_role(db, role_id)
    users = db.query(User).filter(User.id.in_(payload.user_ids)).all()
    if len(users) != len(set(payload.user_ids)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="存在无效的用户"
        )

    for user in users:
        if role not in user.roles:
            user.roles.append(role)

    db.commit()
    for user in users:
        db.refresh(user)
    return users


@router.post(
    "/{role_id}/users/remove", response_model=list[RoleUserOut], summary="批量移除用户"
)
def remove_role_users(
    role_id: int, payload: RoleUserRemove, db: DbSession, _: SuperUser
) -> list[User]:
    role = _get_role(db, role_id)
    users = db.query(User).filter(User.id.in_(payload.user_ids)).all()

    for user in users:
        if role in user.roles:
            user.roles.remove(role)

    db.commit()
    for user in users:
        db.refresh(user)
    return users


# --- 功能权限 -----------------------------------------------------------


@router.get(
    "/{role_id}/permissions", response_model=list[int], summary="角色的功能权限"
)
def list_role_permissions(role_id: int, db: DbSession, _: SuperUser) -> list[int]:
    role = _get_role(db, role_id)
    return [p.id for p in role.permissions]


@router.put(
    "/{role_id}/permissions", response_model=RoleOut, summary="保存角色的功能权限"
)
def update_role_permissions(
    role_id: int, payload: RolePermissionUpdate, db: DbSession, _: SuperUser
) -> Role:
    role = _get_role(db, role_id)
    role.permissions = (
        db.query(Permission).filter(Permission.id.in_(payload.permission_ids)).all()
        if payload.permission_ids
        else []
    )
    db.commit()
    db.refresh(role)
    return role


# --- 字段权限 -----------------------------------------------------------


@router.get(
    "/{role_id}/field-policies", response_model=list[RoleFieldPolicyOut], summary="角色的字段权限"
)
def list_role_field_policies(
    role_id: int, db: DbSession, _: SuperUser
) -> list[RoleFieldPolicy]:
    _get_role(db, role_id)
    return (
        db.query(RoleFieldPolicy)
        .filter(RoleFieldPolicy.role_id == role_id)
        .all()
    )


@router.put(
    "/{role_id}/field-policies", response_model=list[RoleFieldPolicyOut], summary="保存角色的字段权限"
)
def update_role_field_policies(
    role_id: int, payload: RoleFieldPolicyUpdate, db: DbSession, _: SuperUser
) -> list[RoleFieldPolicy]:
    _get_role(db, role_id)

    valid_ids = {
        f.id
        for f in db.query(FieldDefinition)
        .filter(FieldDefinition.id.in_([p.field_id for p in payload.policies]))
        .all()
    }
    if len(valid_ids) != len({p.field_id for p in payload.policies}):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="存在无效的字段"
        )

    db.query(RoleFieldPolicy).filter(RoleFieldPolicy.role_id == role_id).delete()

    policies = [
        RoleFieldPolicy(role_id=role_id, field_id=item.field_id, scope=item.scope)
        for item in payload.policies
    ]
    db.add_all(policies)
    db.commit()
    return policies


# --- 数据权限 -----------------------------------------------------------


@router.get(
    "/{role_id}/data-policies", response_model=list[RoleDataPolicyOut], summary="角色的数据权限"
)
def list_role_data_policies(
    role_id: int, db: DbSession, _: SuperUser
) -> list[RoleDataPolicy]:
    _get_role(db, role_id)
    rows = (
        db.query(RoleDataPolicy).filter(RoleDataPolicy.role_id == role_id).all()
    )
    return [
        RoleDataPolicyOut(
            scope_id=row.scope_id,
            scope=row.scope,
            user_ids=_parse_ids(row.user_ids),
        )
        for row in rows
    ]


@router.put(
    "/{role_id}/data-policies", response_model=list[RoleDataPolicyOut], summary="保存角色的数据权限"
)
def update_role_data_policies(
    role_id: int, payload: list[RoleDataPolicyUpdate], db: DbSession, _: SuperUser
) -> list[RoleDataPolicy]:
    _get_role(db, role_id)

    scope_ids = {item.scope_id for item in payload}
    valid_scope_ids = {
        s.id
        for s in db.query(DataScopeDefinition)
        .filter(DataScopeDefinition.id.in_(scope_ids))
        .all()
    }
    if len(valid_scope_ids) != len(scope_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="存在无效的数据权限维度"
        )

    db.query(RoleDataPolicy).filter(RoleDataPolicy.role_id == role_id).delete()

    rows = []
    for item in payload:
        scope = item.scope if item.scope in (DATA_SCOPE_ALL, DATA_SCOPE_ASSIGNED) else DATA_SCOPE_ALL
        row = RoleDataPolicy(
            role_id=role_id,
            scope_id=item.scope_id,
            scope=scope,
            user_ids=_dump_ids(item.user_ids),
        )
        db.add(row)
        rows.append(row)

    db.commit()
    for row in rows:
        db.refresh(row)
    return [
        RoleDataPolicyOut(
            scope_id=row.scope_id,
            scope=row.scope,
            user_ids=_parse_ids(row.user_ids),
        )
        for row in rows
    ]
