"""企微通讯录同步：按配置的 root 部门拉取子树，落快照并自动绑定 ERP 用户/部门。

只从企微往 ERP 同步，一期不回写企微。范围外的数据不删除，只标记 in_scope=False，
保留历史绑定与审计链。
"""

import json
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Department, User
from app.models.wecom import (
    WecomDepartment,
    WecomDepartmentBinding,
    WecomSyncLog,
    WecomUser,
    WecomUserBinding,
)
from app.services import wecom_client


def _upsert_departments(db: Session, rows: list[dict], root_id: int) -> tuple[int, int]:
    created = 0
    updated = 0

    # 父部门优先，保证建 ERP 部门时父节点已存在
    ordered = sorted(rows, key=lambda x: (x.get("parentid") or 0, x.get("id") or 0))
    dept_map: dict[int, WecomDepartment] = {}

    for row in ordered:
        did = int(row.get("id") or 0)
        if not did:
            continue
        obj = db.get(WecomDepartment, did)
        if obj is None:
            obj = WecomDepartment(wecom_dept_id=did)
            db.add(obj)
            created += 1
        else:
            updated += 1
        obj.name = row.get("name") or ""
        obj.parent_wecom_dept_id = int(row.get("parentid") or 0) or None
        obj.order_no = int(row.get("order") or 0)
        obj.in_scope = True
        obj.synced_at = datetime.now()
        dept_map[did] = obj

    # 范围内不再出现的部门标为 out of scope
    ids = set(dept_map)
    for obj in db.query(WecomDepartment).filter(WecomDepartment.in_scope.is_(True)).all():
        if obj.wecom_dept_id not in ids:
            obj.in_scope = False

    db.flush()

    # ERP 部门：按企微部门树自动建节点并绑定
    for did, wd in dept_map.items():
        binding = (
            db.query(WecomDepartmentBinding)
            .filter(WecomDepartmentBinding.wecom_dept_id == did)
            .first()
        )
        if binding is not None:
            continue

        erp_dept = (
            db.query(Department).filter(Department.wecom_dept_id == did).first()
        )
        if erp_dept is None:
            erp_dept = (
                db.query(Department).filter(Department.code == f"WX{did}").first()
            )
        if erp_dept is None:
            parent_binding = None
            if wd.parent_wecom_dept_id:
                parent_binding = (
                    db.query(WecomDepartmentBinding)
                    .filter(
                        WecomDepartmentBinding.wecom_dept_id == wd.parent_wecom_dept_id
                    )
                    .first()
                )
            erp_dept = Department(
                code=f"WX{did}",
                name=wd.name,
                parent_id=parent_binding.erp_dept_id if parent_binding else None,
                wecom_dept_id=did,
                sort=wd.order_no,
                is_active=True,
            )
            db.add(erp_dept)
            db.flush()
            created += 1

        db.add(
            WecomDepartmentBinding(
                erp_dept_id=erp_dept.id,
                wecom_dept_id=did,
                bind_type="auto",
                status="active",
                remark="企微子树自动同步",
            )
        )
        db.flush()

    return created, updated


def _auto_bind_user(db: Session, wecom_user: WecomUser) -> bool:
    """按姓名精确匹配唯一活跃 ERP 用户；已有任一绑定则跳过。"""
    existing_by_wecom = (
        db.query(WecomUserBinding)
        .filter(WecomUserBinding.wecom_userid == wecom_user.wecom_userid)
        .first()
    )
    if existing_by_wecom is not None:
        return False

    matches = (
        db.query(User)
        .filter(User.full_name == wecom_user.name, User.is_active.is_(True))
        .all()
    )
    if len(matches) != 1:
        return False

    erp_user = matches[0]
    existing_by_erp = (
        db.query(WecomUserBinding)
        .filter(WecomUserBinding.erp_user_id == erp_user.id)
        .first()
    )
    if existing_by_erp is not None:
        return False

    db.add(
        WecomUserBinding(
            erp_user_id=erp_user.id,
            wecom_userid=wecom_user.wecom_userid,
            bind_type="auto_name",
            status="active",
            remark="姓名精确匹配",
        )
    )
    db.flush()
    return True


def _upsert_users(db: Session, rows: list[dict]) -> tuple[int, int, int]:
    created = 0
    updated = 0
    failed = 0
    seen: set[str] = set()

    for row in rows:
        userid = str(row.get("userid") or "").strip()
        if not userid:
            continue
        seen.add(userid)
        obj = db.get(WecomUser, userid)
        if obj is None:
            obj = WecomUser(wecom_userid=userid)
            db.add(obj)
            created += 1
        else:
            updated += 1
        obj.name = row.get("name") or ""
        obj.status = int(row.get("status") or 1)
        obj.departments_json = json.dumps(row.get("department") or [], ensure_ascii=False)
        obj.position = row.get("position") or None
        obj.in_scope = True
        obj.synced_at = datetime.now()
        db.flush()
        try:
            _auto_bind_user(db, obj)
        except Exception:
            failed += 1

    for obj in db.query(WecomUser).filter(WecomUser.in_scope.is_(True)).all():
        if obj.wecom_userid not in seen:
            obj.in_scope = False

    return created, updated, failed


def sync_directory(db: Session) -> dict:
    """全量对账；返回汇总 dict。异常写入 WecomSyncLog 后重抛。"""
    root = settings.WECOM_SCOPE_DEPT_ID
    log = WecomSyncLog(
        sync_type="full",
        scope_root_dept_id=root or None,
        status="running",
    )
    db.add(log)
    db.flush()

    try:
        if not root:
            raise ValueError("未配置 WECOM_SCOPE_DEPT_ID，拒绝同步全公司通讯录")

        dept_result = wecom_client.api_get(
            "/cgi-bin/department/list", {"id": root}
        )
        dept_rows = dept_result.get("department") or []
        user_result = wecom_client.api_get(
            "/cgi-bin/user/list", {"department_id": root, "fetch_child": 1}
        )
        user_rows = user_result.get("userlist") or []

        dept_created, dept_updated = _upsert_departments(db, dept_rows, root)
        user_created, user_updated, failed = _upsert_users(db, user_rows)

        log.total = len(user_rows)
        log.created = dept_created + user_created
        log.updated = dept_updated + user_updated
        log.failed = failed
        log.status = "success"
        log.message = f"部门 {len(dept_rows)} 个，成员 {len(user_rows)} 人"
        log.finished_at = datetime.now()
        db.commit()
        return {
            "status": "success",
            "departments": len(dept_rows),
            "users": len(user_rows),
            "created": log.created,
            "updated": log.updated,
            "failed": failed,
        }
    except Exception as exc:
        log.status = "failed"
        log.message = str(exc)[:2000]
        log.finished_at = datetime.now()
        db.commit()
        raise
