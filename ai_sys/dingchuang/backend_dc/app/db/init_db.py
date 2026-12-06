"""初始化数据库：建表 + 六模块与信用卡信息权限种子 + 初始管理员。

用法：
    cd /home/ubuntu/apps/dingchuang/backend
    APP_CONFIG_FILE=/home/ubuntu/sysconfig/dingchuang/.env \
      PYTHONPATH=<backend 目录> .venv/bin/python -m app.db.init_db

幂等：可重复执行，仅补齐缺失的表/权限/角色/管理员，不覆盖已有业务数据。
"""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import Base, SessionLocal, engine
from app.models import (
    Department,
    Permission,
    Role,
    RolePermission,
    User,
)

# 六模块 + 信用卡信息功能权限：模块 → 功能 → 操作
PERMISSION_TREE: list[tuple[str, str, list[tuple[str, str, list[tuple[str, str]]]]]] = [
    (
        "system",
        "系统管理",
        [
            ("user", "用户管理", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
            ("role", "角色管理", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
            ("department", "部门管理", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
        ],
    ),
    (
        "base",
        "基础资料",
        [
            ("company", "公司主体", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
            ("service_provider", "服务商", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
            ("shop", "店铺管理", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
            ("address", "地址管理", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
            ("address_usage", "地址使用记录", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
        ],
    ),
    (
        "finance",
        "财务管理",
        [
            ("credit_card", "信用卡信息", [("view", "查看"), ("add", "添加"), ("edit", "编辑"), ("delete", "删除")]),
        ],
    ),
    (
        "ziniao",
        "紫鸟",
        [
            ("device", "设备", [("view", "查看"), ("sync", "同步")]),
            ("price", "价格", [("view", "查看"), ("sync", "同步")]),
            ("store", "店铺", [("view", "查看"), ("sync", "同步")]),
            ("store_user", "店铺账号", [("view", "查看"), ("sync", "同步")]),
            ("user_store", "用户店铺", [("view", "查看"), ("sync", "同步")]),
            ("staff", "员工", [("view", "查看"), ("sync", "同步")]),
        ],
    ),
]

DEPARTMENTS: list[tuple[str, str]] = [
    ("HQ", "总部"),
    ("SALES", "销售部"),
    ("OPS", "运营部"),
]

ROLES: list[tuple[str, str, bool]] = [
    ("admin", "超级管理员", True),
    ("operator", "运营人员", False),
    ("viewer", "只读用户", False),
]


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)
    print(f"[init] 表结构已创建: {len(Base.metadata.tables)} 张")


def seed(db: Session) -> None:
    # --- 部门 ---
    dept_map: dict[str, Department] = {}
    for code, name in DEPARTMENTS:
        dept = db.query(Department).filter(Department.code == code).first()
        if dept is None:
            dept = Department(code=code, name=name)
            db.add(dept)
        dept_map[code] = dept
    db.flush()

    # --- 功能权限 ---
    perm_map: dict[str, Permission] = {}
    sort_idx = 0
    for module_code, module_name, functions in PERMISSION_TREE:
        for function_code, function_name, actions in functions:
            for action_code, action_name in actions:
                code = f"{module_code}:{function_code}:{action_code}"
                sort_idx += 1
                perm = db.query(Permission).filter(Permission.code == code).first()
                if perm is None:
                    perm = Permission(code=code)
                    db.add(perm)
                perm.description = f"{module_name}-{function_name}-{action_name}"
                perm.module_code = module_code
                perm.module_name = module_name
                perm.function_code = function_code
                perm.function_name = function_name
                perm.action = action_code
                perm.action_name = action_name
                perm.sort = sort_idx
                perm_map[code] = perm
    db.flush()

    # 清理已下线权限（保留本系统定义的权限码）
    keep_codes = set(perm_map.keys())
    stale = [p.id for p in db.query(Permission).all() if p.code not in keep_codes and p.id]
    if stale:
        db.execute(delete(RolePermission).where(RolePermission.permission_id.in_(stale)))
        db.execute(delete(Permission).where(Permission.id.in_(stale)))
        print(f"[init] 清理下线权限 {len(stale)} 条")
        db.flush()

    # --- 角色 ---
    role_map: dict[str, Role] = {}
    for idx, (name, desc, builtin) in enumerate(ROLES, start=1):
        role = db.query(Role).filter(Role.name == name).first()
        if role is None:
            role = Role(name=name)
            db.add(role)
        role.description = desc
        role.is_builtin = builtin
        role.sort = idx
        role_map[name] = role
    db.flush()

    # admin 全部权限；operator 增改查同步；viewer 只读
    all_perms = list(perm_map.values())
    viewer_codes = [c for c in perm_map if c.endswith(":view")]
    operator_codes = [c for c in perm_map if c.endswith((":view", ":edit", ":add", ":sync"))]
    role_map["admin"].permissions = all_perms
    role_map["operator"].permissions = [perm_map[c] for c in operator_codes]
    role_map["viewer"].permissions = [perm_map[c] for c in viewer_codes]

    # --- 初始管理员 ---
    admin = db.query(User).filter(User.username == settings.INITIAL_ADMIN_USERNAME).first()
    if admin is None:
        admin = User(
            username=settings.INITIAL_ADMIN_USERNAME,
            full_name="超级管理员",
            hashed_password=hash_password(settings.INITIAL_ADMIN_PASSWORD),
            is_active=True,
            is_superuser=True,
            department_id=dept_map["HQ"].id,
        )
        admin.roles = [role_map["admin"]]
        db.add(admin)
        print(f"[init] 初始管理员已创建: {settings.INITIAL_ADMIN_USERNAME}")
    else:
        print("[init] 管理员已存在，跳过")

    db.commit()
    print("[init] 种子数据完成")


def main() -> None:
    print(f"[init] 数据库: {settings.DB_NAME} @ {settings.DB_HOST}:{settings.DB_PORT}")
    create_tables()
    with SessionLocal() as db:
        seed(db)
    print("[init] 全部完成")


if __name__ == "__main__":
    main()
