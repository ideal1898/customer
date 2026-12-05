"""企业微信对接管理接口：通讯录同步、映射维护、通知自检。"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from urllib.parse import quote

from fastapi.responses import RedirectResponse

from app.api.deps import CurrentUser, DbSession, SuperUser
from app.core.config import settings
from app.models import Department, User
from app.models.wecom import (
    WecomDepartment,
    WecomDepartmentBinding,
    WecomNotifyLog,
    WecomSyncLog,
    WecomUser,
    WecomUserBinding,
)
from app.services import wecom_client, wecom_notify, wecom_oauth, wecom_sync

router = APIRouter(prefix="/wecom", tags=["系统设置-企业微信"])


class BindPayload(BaseModel):
    erp_user_id: int
    wecom_userid: str


class TestMessagePayload(BaseModel):
    wecom_userid: str | None = None
    content: str = "起源 ERP 企微对接测试消息"


@router.get("/config", summary="企微配置状态（脱敏）")
def read_config(_: SuperUser) -> dict:
    corp = settings.WECOM_CORP_ID or ""
    masked = corp[:4] + "****" + corp[-4:] if len(corp) > 8 else (corp and "****")
    return {
        "configured": wecom_client.configured(),
        "corp_id": masked,
        "agent_id": settings.WECOM_AGENT_ID,
        "scope_dept_id": settings.WECOM_SCOPE_DEPT_ID,
        "notify_enabled": settings.WECOM_NOTIFY_ENABLED,
    }


@router.post("/sync", summary="同步企微通讯录（仅配置范围内部门）")
def sync_now(db: DbSession, _: SuperUser) -> dict:
    try:
        return wecom_sync.sync_directory(db)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"企微同步失败：{exc}"
        ) from exc


@router.get("/sync-logs", summary="同步日志")
def sync_logs(db: DbSession, _: CurrentUser, limit: int = 20) -> list[dict]:
    rows = (
        db.query(WecomSyncLog)
        .order_by(WecomSyncLog.id.desc())
        .limit(min(limit, 100))
        .all()
    )
    return [
        {
            "id": r.id,
            "sync_type": r.sync_type,
            "scope_root_dept_id": r.scope_root_dept_id,
            "total": r.total,
            "created": r.created,
            "updated": r.updated,
            "failed": r.failed,
            "status": r.status,
            "message": r.message,
            "started_at": r.started_at,
            "finished_at": r.finished_at,
        }
        for r in rows
    ]


@router.get("/departments", summary="企微部门快照")
def departments(db: DbSession, _: CurrentUser) -> list[dict]:
    rows = (
        db.query(WecomDepartment, WecomDepartmentBinding)
        .outerjoin(
            WecomDepartmentBinding,
            WecomDepartmentBinding.wecom_dept_id == WecomDepartment.wecom_dept_id,
        )
        .filter(WecomDepartment.in_scope.is_(True))
        .order_by(WecomDepartment.parent_wecom_dept_id, WecomDepartment.order_no)
        .all()
    )
    return [
        {
            "wecom_dept_id": d.wecom_dept_id,
            "name": d.name,
            "parent_wecom_dept_id": d.parent_wecom_dept_id,
            "erp_dept_id": b.erp_dept_id if b else None,
            "synced_at": d.synced_at,
        }
        for d, b in rows
    ]


@router.get("/users", summary="企微成员快照")
def users(db: DbSession, _: CurrentUser) -> list[dict]:
    rows = (
        db.query(WecomUser, WecomUserBinding, User)
        .outerjoin(
            WecomUserBinding,
            WecomUserBinding.wecom_userid == WecomUser.wecom_userid,
        )
        .outerjoin(User, User.id == WecomUserBinding.erp_user_id)
        .filter(WecomUser.in_scope.is_(True))
        .order_by(WecomUser.name)
        .all()
    )
    return [
        {
            "wecom_userid": w.wecom_userid,
            "name": w.name,
            "status": w.status,
            "departments": w.departments_json,
            "erp_user_id": b.erp_user_id if b else None,
            "erp_username": u.username if u else None,
            "bind_type": b.bind_type if b else None,
        }
        for w, b, u in rows
    ]


@router.get("/bindings", summary="ERP 用户 ↔ 企微成员映射")
def bindings(db: DbSession, _: CurrentUser) -> list[dict]:
    rows = (
        db.query(WecomUserBinding, User)
        .outerjoin(User, User.id == WecomUserBinding.erp_user_id)
        .order_by(WecomUserBinding.id)
        .all()
    )
    return [
        {
            "id": b.id,
            "erp_user_id": b.erp_user_id,
            "erp_username": u.username if u else None,
            "erp_full_name": u.full_name if u else None,
            "wecom_userid": b.wecom_userid,
            "bind_type": b.bind_type,
            "status": b.status,
        }
        for b, u in rows
    ]


@router.post("/bindings", summary="手工绑定 ERP 用户与企微成员")
def bind_user(payload: BindPayload, db: DbSession, _: SuperUser) -> dict:
    erp_user = db.get(User, payload.erp_user_id)
    if erp_user is None:
        raise HTTPException(status_code=404, detail="ERP 用户不存在")
    wecom_user = db.get(WecomUser, payload.wecom_userid.strip())
    if wecom_user is None:
        raise HTTPException(status_code=404, detail="企微成员快照不存在，请先同步通讯录")

    conflict = (
        db.query(WecomUserBinding)
        .filter(
            (WecomUserBinding.erp_user_id == payload.erp_user_id)
            | (WecomUserBinding.wecom_userid == payload.wecom_userid.strip())
        )
        .first()
    )
    if conflict is not None:
        raise HTTPException(status_code=409, detail="该 ERP 用户或企微成员已存在绑定，请先解绑")

    row = WecomUserBinding(
        erp_user_id=payload.erp_user_id,
        wecom_userid=payload.wecom_userid.strip(),
        bind_type="manual",
        status="active",
        remark="管理员手工绑定",
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "status": "created"}


@router.delete("/bindings/{binding_id}", status_code=status.HTTP_204_NO_CONTENT, summary="解绑")
def unbind_user(binding_id: int, db: DbSession, _: SuperUser):
    row = db.get(WecomUserBinding, binding_id)
    if row is None:
        raise HTTPException(status_code=404, detail="绑定不存在")
    db.delete(row)
    db.commit()


@router.post("/test-message", summary="发送测试消息")
def test_message(payload: TestMessagePayload, db: DbSession, user: CurrentUser) -> dict:
    target = payload.wecom_userid
    if not target:
        target = wecom_notify._resolve_userid(db, user.id)
    if not target:
        raise HTTPException(status_code=400, detail="当前用户未绑定企微成员，请先绑定或指定 userid")
    try:
        result = wecom_client.api_post(
            "/cgi-bin/message/send",
            {
                "touser": target,
                "msgtype": "text",
                "agentid": settings.WECOM_AGENT_ID,
                "text": {"content": payload.content},
                "safe": 0,
            },
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"发送失败：{exc}") from exc
    return {"errcode": result.get("errcode"), "errmsg": result.get("errmsg"), "touser": target}


@router.get("/notify-logs", summary="通知日志")
def notify_logs(db: DbSession, _: CurrentUser, limit: int = 50) -> list[dict]:
    rows = (
        db.query(WecomNotifyLog)
        .order_by(WecomNotifyLog.id.desc())
        .limit(min(limit, 200))
        .all()
    )
    return [
        {
            "id": r.id,
            "biz_type": r.biz_type,
            "biz_id": r.biz_id,
            "event": r.event,
            "touser": r.touser,
            "errcode": r.errcode,
            "errmsg": r.errmsg,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in rows
    ]

class DeptBindPayload(BaseModel):
    erp_dept_id: int
    wecom_dept_id: int


class LoginLinkPayload(BaseModel):
    redirect: str = "/dashboard"


@router.get("/department-bindings", summary="ERP 部门 ↔ 企微部门映射")
def department_bindings(db: DbSession, _: CurrentUser) -> list[dict]:
    rows = (
        db.query(WecomDepartmentBinding, Department, WecomDepartment)
        .outerjoin(Department, Department.id == WecomDepartmentBinding.erp_dept_id)
        .outerjoin(
            WecomDepartment,
            WecomDepartment.wecom_dept_id == WecomDepartmentBinding.wecom_dept_id,
        )
        .order_by(WecomDepartmentBinding.id)
        .all()
    )
    return [
        {
            "id": b.id,
            "erp_dept_id": b.erp_dept_id,
            "erp_dept_name": d.name if d else None,
            "wecom_dept_id": b.wecom_dept_id,
            "wecom_dept_name": w.name if w else None,
            "bind_type": b.bind_type,
            "status": b.status,
        }
        for b, d, w in rows
    ]


@router.post("/department-bindings", summary="手工绑定 ERP 部门与企微部门")
def bind_department(payload: DeptBindPayload, db: DbSession, _: SuperUser) -> dict:
    erp_dept = db.get(Department, payload.erp_dept_id)
    if erp_dept is None:
        raise HTTPException(status_code=404, detail="ERP 部门不存在")
    wecom_dept = db.get(WecomDepartment, payload.wecom_dept_id)
    if wecom_dept is None:
        raise HTTPException(status_code=404, detail="企微部门快照不存在，请先同步通讯录")

    conflict = (
        db.query(WecomDepartmentBinding)
        .filter(
            (WecomDepartmentBinding.erp_dept_id == payload.erp_dept_id)
            | (WecomDepartmentBinding.wecom_dept_id == payload.wecom_dept_id)
        )
        .first()
    )
    if conflict is not None:
        raise HTTPException(status_code=409, detail="该 ERP 部门或企微部门已存在绑定，请先解绑")

    row = WecomDepartmentBinding(
        erp_dept_id=payload.erp_dept_id,
        wecom_dept_id=payload.wecom_dept_id,
        bind_type="manual",
        status="active",
        remark="管理员手工绑定",
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "status": "created"}


@router.delete("/department-bindings/{binding_id}", status_code=status.HTTP_204_NO_CONTENT, summary="部门解绑")
def unbind_department(binding_id: int, db: DbSession, _: SuperUser):
    row = db.get(WecomDepartmentBinding, binding_id)
    if row is None:
        raise HTTPException(status_code=404, detail="绑定不存在")
    db.delete(row)
    db.commit()


@router.post("/login-link", summary="生成企微免登链接（供前端复制/跳转）")
def login_link(payload: LoginLinkPayload) -> dict:
    if not wecom_client.configured():
        raise HTTPException(status_code=503, detail="企微未配置")
    return {"url": wecom_oauth.authorize_url(payload.redirect)}

