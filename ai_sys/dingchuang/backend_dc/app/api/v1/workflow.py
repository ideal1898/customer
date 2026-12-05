"""工作流设计：流程模板配置 + 审批待办 + 审批轨迹。

菜单对应「设置 → 工作流设计」。配置端只做两件事：维护节点、发布版本；
业务端（财务 → 待我审批）通过 /my-tasks 与 /tasks/{id}/* 处理待办。

版本约定：
- 保存只动 draft 版本，published 不动；有在途单据时改配置不会影响它们；
- 发布时把同一定义下旧的 published 归档，保证同一时刻只有一个生效版本；
- 发布前校验每个节点的审批人配置，避免发出去之后单据提交时才报错。
"""

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models import Department, Role, User
from app.models.workflow import (
    APPROVER_ROLE,
    APPROVER_SELF_SELECT,
    APPROVER_TYPE_LABELS,
    APPROVER_TYPES,
    APPROVER_USER,
    APPROVE_MODE_ANY,
    APPROVE_MODE_LABELS,
    APPROVE_MODES,
    BIZ_TYPE_LABELS,
    BIZ_TYPES,
    INSTANCE_STATUS_LABELS,
    REJECT_ACTION_LABELS,
    REJECT_ACTIONS,
    REJECT_TO_APPLICANT,
    TASK_STATUS_LABELS,
    VERSION_ARCHIVED,
    VERSION_DRAFT,
    VERSION_PUBLISHED,
    VERSION_STATUS_LABELS,
    WfDefinition,
    WfFlowBinding,
    WfInstance,
    WfNode,
    WfTask,
    WfVersion,
)
from app.services import workflow_engine

router = APIRouter(prefix="/workflow", tags=["系统管理-工作流"])


# ---------------------------------------------------------------------------
# 出入参
# ---------------------------------------------------------------------------


class NodeIn(BaseModel):
    name: str = Field(min_length=1, max_length=64, description="节点名称")
    approver_type: str = Field(default=APPROVER_ROLE, description="user/role/dept_leader/self_select")
    approver_ids: list[int] = Field(default_factory=list, description="指定人或角色ID")
    approve_mode: str = Field(default=APPROVE_MODE_ANY, description="any 或签 / all 会签")
    reject_action: str = Field(default=REJECT_TO_APPLICANT, description="applicant/prev_node/terminate")
    allow_transfer: bool = True
    allow_add_sign: bool = False
    deadline_hours: int | None = None
    remark: str | None = Field(default=None, max_length=255)


class DefinitionIn(BaseModel):
    name: str | None = Field(default=None, max_length=64)
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)
    nodes: list[NodeIn] = Field(default_factory=list)


class NodeOut(BaseModel):
    id: int
    seq: int
    name: str
    approver_type: str
    approver_type_label: str | None = None
    approver_ids: list[int] = Field(default_factory=list)
    approver_names: list[str] = Field(default_factory=list)
    approve_mode: str
    approve_mode_label: str | None = None
    reject_action: str
    reject_action_label: str | None = None
    allow_transfer: bool = True
    allow_add_sign: bool = False
    deadline_hours: int | None = None
    remark: str | None = None


class VersionOut(BaseModel):
    id: int
    version_no: int
    status: str
    status_label: str | None = None
    remark: str | None = None
    published_by_name: str | None = None
    published_at: datetime | None = None
    node_count: int = 0
    nodes: list[NodeOut] = Field(default_factory=list)


class BindingOut(BaseModel):
    id: int
    biz_type: str
    biz_type_label: str
    definition_id: int
    definition_name: str
    enabled: bool
    remark: str | None = None


class BindingIn(BaseModel):
    definition_id: int
    enabled: bool = True
    remark: str | None = Field(default=None, max_length=255)


class DefinitionOut(BaseModel):
    biz_type: str
    biz_type_label: str
    name: str
    is_active: bool
    remark: str | None = None
    published_version: VersionOut | None = None
    draft_version: VersionOut | None = None
    has_pending_instance: bool = False


class TaskOut(BaseModel):
    id: int
    instance_id: int
    seq: int
    node_name: str | None = None
    assignee_id: int
    assignee_name: str | None = None
    status: str
    status_label: str | None = None
    comment: str | None = None
    created_at: datetime | None = None
    acted_at: datetime | None = None

    biz_type: str
    biz_type_label: str | None = None
    biz_id: int
    biz_no: str | None = None
    summary: str | None = None
    amount: Decimal | None = None
    biz_date: datetime | None = None
    applicant_id: int
    applicant_name: str | None = None
    started_at: datetime | None = None


class ActionPayload(BaseModel):
    comment: str | None = Field(default=None, max_length=500)
    transfer_to: int | None = None


class InstanceOut(BaseModel):
    id: int
    biz_type: str
    biz_type_label: str | None = None
    biz_id: int
    biz_no: str | None = None
    status: str
    status_label: str | None = None
    current_node_name: str | None = None
    applicant_name: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class LogOut(BaseModel):
    id: int
    seq: int | None = None
    node_name: str | None = None
    action: str
    action_label: str | None = None
    operator_name: str | None = None
    comment: str | None = None
    created_at: datetime | None = None


class TraceOut(InstanceOut):
    tasks: list[TaskOut] = Field(default_factory=list)
    logs: list[LogOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 内部工具
# ---------------------------------------------------------------------------

ACTION_LABELS = {
    "start": "提交审批",
    "approve": "审批通过",
    "reject": "驳回",
    "transfer": "转交",
    "cancel": "撤回",
    "finish": "流程结束",
}


def _check_biz_type(biz_type: str) -> None:
    if biz_type not in BIZ_TYPES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"不支持的流程类型 {biz_type}，可选：{'、'.join(BIZ_TYPES)}",
        )


def _ensure_definition(db, biz_type: str) -> WfDefinition:
    defn = db.query(WfDefinition).filter(WfDefinition.biz_type == biz_type).first()
    if defn is None:
        defn = WfDefinition(
            biz_type=biz_type,
            name=f"{BIZ_TYPE_LABELS.get(biz_type, biz_type)}审批",
            is_active=True,
        )
        db.add(defn)
        db.flush()
    return defn


def _latest_version(db, definition_id: int, status_value: str | None = None):
    query = db.query(WfVersion).filter(WfVersion.definition_id == definition_id)
    if status_value:
        query = query.filter(WfVersion.status == status_value)
    return query.order_by(WfVersion.version_no.desc()).first()


def _draft_version(db, defn: WfDefinition, user) -> WfVersion:
    draft = _latest_version(db, defn.id, VERSION_DRAFT)
    if draft is not None:
        return draft
    last = _latest_version(db, defn.id)
    draft = WfVersion(
        definition_id=defn.id,
        version_no=(last.version_no if last else 0) + 1,
        status=VERSION_DRAFT,
        created_by=getattr(user, "id", None),
    )
    db.add(draft)
    db.flush()
    return draft


def _node_out(db, node: WfNode) -> NodeOut:
    ids = workflow_engine._parse_ids(node.approver_ids)
    names: list[str] = []
    if ids:
        if node.approver_type == APPROVER_USER:
            users = db.query(User).filter(User.id.in_(ids)).all()
            mapping = {u.id: workflow_engine.user_label(u) for u in users}
            names = [mapping[i] for i in ids if i in mapping]
        elif node.approver_type == APPROVER_ROLE:
            roles = db.query(Role).filter(Role.id.in_(ids)).all()
            mapping = {r.id: r.description or r.name for r in roles}
            names = [mapping[i] for i in ids if i in mapping]
    return NodeOut(
        id=node.id,
        seq=node.seq,
        name=node.name,
        approver_type=node.approver_type,
        approver_type_label=APPROVER_TYPE_LABELS.get(node.approver_type, node.approver_type),
        approver_ids=ids,
        approver_names=names,
        approve_mode=node.approve_mode,
        approve_mode_label=APPROVE_MODE_LABELS.get(node.approve_mode, node.approve_mode),
        reject_action=node.reject_action,
        reject_action_label=REJECT_ACTION_LABELS.get(node.reject_action, node.reject_action),
        allow_transfer=node.allow_transfer,
        allow_add_sign=node.allow_add_sign,
        deadline_hours=node.deadline_hours,
        remark=node.remark,
    )


def _version_out(db, version: WfVersion | None, with_nodes: bool = True) -> VersionOut | None:
    if version is None:
        return None
    return VersionOut(
        id=version.id,
        version_no=version.version_no,
        status=version.status,
        status_label=VERSION_STATUS_LABELS.get(version.status, version.status),
        remark=version.remark,
        published_by_name=version.published_by_name,
        published_at=version.published_at,
        node_count=len(version.nodes),
        nodes=[_node_out(db, n) for n in version.nodes] if with_nodes else [],
    )


def _instance_out(instance: WfInstance) -> InstanceOut:
    return InstanceOut(
        id=instance.id,
        biz_type=instance.biz_type,
        biz_type_label=BIZ_TYPE_LABELS.get(instance.biz_type, instance.biz_type),
        biz_id=instance.biz_id,
        biz_no=instance.biz_no,
        status=instance.status,
        status_label=INSTANCE_STATUS_LABELS.get(instance.status, instance.status),
        current_node_name=instance.current_node_name,
        applicant_name=instance.applicant_name,
        started_at=instance.started_at,
        finished_at=instance.finished_at,
    )


def _task_out(task: WfTask, instance: WfInstance) -> TaskOut:
    return TaskOut(
        id=task.id,
        instance_id=instance.id,
        seq=task.seq,
        node_name=task.node_name,
        assignee_id=task.assignee_id,
        assignee_name=task.assignee_name,
        status=task.status,
        status_label=TASK_STATUS_LABELS.get(task.status, task.status),
        comment=task.comment,
        created_at=task.created_at,
        acted_at=task.acted_at,
        biz_type=instance.biz_type,
        biz_type_label=BIZ_TYPE_LABELS.get(instance.biz_type, instance.biz_type),
        biz_id=instance.biz_id,
        biz_no=instance.biz_no,
        summary=instance.summary,
        amount=instance.biz_amount,
        biz_date=instance.biz_date,
        applicant_id=instance.applicant_id,
        applicant_name=instance.applicant_name,
        started_at=instance.started_at,
    )


# ---------------------------------------------------------------------------
# 流程定义
# ---------------------------------------------------------------------------


@router.get("/meta", summary="流程设计元数据：业务类型、审批人来源、审批方式等")
def meta() -> dict:
    return {
        "biz_types": [{"value": t, "label": BIZ_TYPE_LABELS.get(t, t)} for t in BIZ_TYPES],
        "approver_types": [
            {"value": t, "label": APPROVER_TYPE_LABELS.get(t, t)} for t in APPROVER_TYPES
        ],
        "approve_modes": [
            {"value": m, "label": APPROVE_MODE_LABELS.get(m, m)} for m in APPROVE_MODES
        ],
        "reject_actions": [
            {"value": r, "label": REJECT_ACTION_LABELS.get(r, r)} for r in REJECT_ACTIONS
        ],
    }


@router.get("/options", summary="选择审批人用的用户/角色/部门列表")
def options(db: DbSession, _: CurrentUser) -> dict:
    users = db.query(User).filter(User.is_active.is_(True)).order_by(User.id).all()
    roles = db.query(Role).order_by(Role.sort, Role.id).all()
    depts = db.query(Department).filter(Department.is_active.is_(True)).order_by(Department.sort).all()
    return {
        "users": [
            {"id": u.id, "name": workflow_engine.user_label(u), "username": u.username}
            for u in users
        ],
        "roles": [{"id": r.id, "name": r.description or r.name, "code": r.name} for r in roles],
        "departments": [
            {"id": d.id, "name": d.name, "leader_user_id": d.leader_user_id} for d in depts
        ],
    }


@router.get("/definitions", response_model=list[DefinitionOut], summary="流程定义列表")
def list_definitions(db: DbSession, _: CurrentUser) -> list[DefinitionOut]:
    result: list[DefinitionOut] = []
    for biz_type in BIZ_TYPES:
        defn = db.query(WfDefinition).filter(WfDefinition.biz_type == biz_type).first()
        if defn is None:
            result.append(
                DefinitionOut(
                    biz_type=biz_type,
                    biz_type_label=BIZ_TYPE_LABELS.get(biz_type, biz_type),
                    name=f"{BIZ_TYPE_LABELS.get(biz_type, biz_type)}审批",
                    is_active=False,
                    published_version=None,
                    draft_version=None,
                )
            )
            continue
        running = (
            db.query(func.count(WfInstance.id))
            .filter(WfInstance.biz_type == biz_type, WfInstance.status == "running")
            .scalar()
            or 0
        )
        result.append(
            DefinitionOut(
                biz_type=biz_type,
                biz_type_label=BIZ_TYPE_LABELS.get(biz_type, biz_type),
                name=defn.name,
                is_active=defn.is_active,
                remark=defn.remark,
                published_version=_version_out(
                    db, _latest_version(db, defn.id, VERSION_PUBLISHED), with_nodes=False
                ),
                draft_version=_version_out(
                    db, _latest_version(db, defn.id, VERSION_DRAFT), with_nodes=False
                ),
                has_pending_instance=bool(running),
            )
        )
    return result


@router.get("/definitions/{biz_type}", response_model=DefinitionOut, summary="流程定义详情")
def get_definition(biz_type: str, db: DbSession, _: CurrentUser) -> DefinitionOut:
    _check_biz_type(biz_type)
    defn = db.query(WfDefinition).filter(WfDefinition.biz_type == biz_type).first()
    if defn is None:
        return DefinitionOut(
            biz_type=biz_type,
            biz_type_label=BIZ_TYPE_LABELS.get(biz_type, biz_type),
            name=f"{BIZ_TYPE_LABELS.get(biz_type, biz_type)}审批",
            is_active=False,
        )
    return DefinitionOut(
        biz_type=biz_type,
        biz_type_label=BIZ_TYPE_LABELS.get(biz_type, biz_type),
        name=defn.name,
        is_active=defn.is_active,
        remark=defn.remark,
        published_version=_version_out(db, _latest_version(db, defn.id, VERSION_PUBLISHED)),
        draft_version=_version_out(db, _latest_version(db, defn.id, VERSION_DRAFT)),
    )


@router.put("/definitions/{biz_type}", response_model=DefinitionOut, summary="保存流程草稿")
def save_definition(
    biz_type: str, payload: DefinitionIn, db: DbSession, user: CurrentUser
) -> DefinitionOut:
    _check_biz_type(biz_type)
    defn = _ensure_definition(db, biz_type)
    if payload.name:
        defn.name = payload.name.strip()
    defn.is_active = payload.is_active
    defn.remark = payload.remark

    draft = _draft_version(db, defn, user)
    for node in list(draft.nodes):
        db.delete(node)
    db.flush()

    for idx, item in enumerate(payload.nodes, start=1):
        if item.approver_type not in APPROVER_TYPES:
            raise HTTPException(status_code=400, detail=f"节点「{item.name}」审批人类型不合法")
        if item.approve_mode not in APPROVE_MODES:
            raise HTTPException(status_code=400, detail=f"节点「{item.name}」审批方式不合法")
        if item.reject_action not in REJECT_ACTIONS:
            raise HTTPException(status_code=400, detail=f"节点「{item.name}」驳回策略不合法")
        db.add(
            WfNode(
                version_id=draft.id,
                seq=idx,
                name=item.name.strip(),
                approver_type=item.approver_type,
                approver_ids=",".join(str(x) for x in item.approver_ids) or None,
                approve_mode=item.approve_mode,
                reject_action=item.reject_action,
                allow_transfer=item.allow_transfer,
                allow_add_sign=item.allow_add_sign,
                deadline_hours=item.deadline_hours,
                remark=item.remark,
            )
        )
    db.commit()
    db.refresh(defn)
    return get_definition(biz_type, db, user)


@router.post(
    "/definitions/{biz_type}/publish", response_model=DefinitionOut, summary="发布流程"
)
def publish_definition(biz_type: str, db: DbSession, user: CurrentUser) -> DefinitionOut:
    _check_biz_type(biz_type)
    defn = db.query(WfDefinition).filter(WfDefinition.biz_type == biz_type).first()
    if defn is None:
        raise HTTPException(status_code=404, detail="流程尚未创建")
    draft = _latest_version(db, defn.id, VERSION_DRAFT)
    if draft is None or not draft.nodes:
        raise HTTPException(status_code=400, detail="请先配置至少一个审批节点")

    for node in draft.nodes:
        if node.approver_type in (APPROVER_USER, APPROVER_ROLE) and not workflow_engine._parse_ids(
            node.approver_ids
        ):
            raise HTTPException(
                status_code=400, detail=f"节点「{node.name}」还没有选择审批人"
            )
        if node.approver_type == APPROVER_SELF_SELECT:
            # 发起人自选：提交时由申请人当场指定，节点上不预存人员
            continue

    db.query(WfVersion).filter(
        WfVersion.definition_id == defn.id, WfVersion.status == VERSION_PUBLISHED
    ).update({"status": VERSION_ARCHIVED}, synchronize_session=False)

    draft.status = VERSION_PUBLISHED
    draft.published_at = datetime.now()
    draft.published_by = user.id
    draft.published_by_name = workflow_engine.user_label(user)
    defn.is_active = True
    db.commit()
    db.refresh(defn)
    return get_definition(biz_type, db, user)


@router.get(
    "/definitions/{biz_type}/versions",
    response_model=list[VersionOut],
    summary="流程版本历史",
)
def list_versions(biz_type: str, db: DbSession, _: CurrentUser) -> list[VersionOut]:
    _check_biz_type(biz_type)
    defn = db.query(WfDefinition).filter(WfDefinition.biz_type == biz_type).first()
    if defn is None:
        return []
    rows = (
        db.query(WfVersion)
        .filter(WfVersion.definition_id == defn.id)
        .order_by(WfVersion.version_no.desc())
        .all()
    )
    return [_version_out(db, v) for v in rows]


# ---------------------------------------------------------------------------
# 待办与审批
# ---------------------------------------------------------------------------


@router.get("/my-tasks", response_model=list[TaskOut], summary="我的待办/已办")
def my_tasks(
    db: DbSession,
    user: CurrentUser,
    task_status: str = Query(
        default="pending", description="pending 待办 / done 已处理 / 空 全部"
    ),
    limit: int = Query(default=200, le=500),
) -> list[TaskOut]:
    query = (
        db.query(WfTask, WfInstance)
        .join(WfInstance, WfInstance.id == WfTask.instance_id)
        .filter(WfTask.assignee_id == user.id)
    )
    if task_status == "done":
        query = query.filter(WfTask.status.in_(["approved", "rejected", "transferred"]))
    elif task_status:
        query = query.filter(WfTask.status == task_status)
    rows = query.order_by(WfTask.id.desc()).limit(limit).all()
    return [_task_out(task, instance) for task, instance in rows]


@router.get("/pending-count", summary="我的待办数量")
def pending_count(db: DbSession, user: CurrentUser) -> dict:
    count = (
        db.query(func.count(WfTask.id))
        .filter(WfTask.assignee_id == user.id, WfTask.status == "pending")
        .scalar()
        or 0
    )
    return {"count": count}


@router.post("/tasks/{task_id}/approve", response_model=InstanceOut, summary="审批通过")
def approve_task(
    task_id: int, db: DbSession, user: CurrentUser, payload: ActionPayload | None = None
) -> InstanceOut:
    instance = workflow_engine.act(
        db, task_id, "approve", user, payload.comment if payload else None
    )
    db.commit()
    db.refresh(instance)
    return _instance_out(instance)


@router.post("/tasks/{task_id}/reject", response_model=InstanceOut, summary="驳回")
def reject_task(
    task_id: int, db: DbSession, user: CurrentUser, payload: ActionPayload | None = None
) -> InstanceOut:
    instance = workflow_engine.act(
        db, task_id, "reject", user, payload.comment if payload else None
    )
    db.commit()
    db.refresh(instance)
    return _instance_out(instance)


@router.post("/tasks/{task_id}/transfer", response_model=InstanceOut, summary="转交")
def transfer_task(
    task_id: int, payload: ActionPayload, db: DbSession, user: CurrentUser
) -> InstanceOut:
    instance = workflow_engine.act(
        db, task_id, "transfer", user, payload.comment, payload.transfer_to
    )
    db.commit()
    db.refresh(instance)
    return _instance_out(instance)


@router.get("/instances/{biz_type}/{biz_id}", response_model=TraceOut | None, summary="单据审批轨迹")
def instance_trace(
    biz_type: str, biz_id: int, db: DbSession, _: CurrentUser
) -> TraceOut | None:
    _check_biz_type(biz_type)
    instance = workflow_engine.latest_instance(db, biz_type, biz_id)
    if instance is None:
        return None
    base = _instance_out(instance)
    return TraceOut(
        **base.model_dump(),
        tasks=[_task_out(t, instance) for t in instance.tasks],
        logs=[
            LogOut(
                id=log.id,
                seq=log.seq,
                node_name=log.node_name,
                action=log.action,
                action_label=ACTION_LABELS.get(log.action, log.action),
                operator_name=log.operator_name,
                comment=log.comment,
                created_at=log.created_at,
            )
            for log in instance.logs
        ],
    )


# ---------------------------------------------------------------------------
# 表单 → 流程绑定（多表单共用审批流）
# ---------------------------------------------------------------------------


@router.get("/definition-list", summary="所有流程定义（供绑定下拉选择）")
def definition_list(db: DbSession, _: CurrentUser) -> list[dict]:
    defs = db.query(WfDefinition).order_by(WfDefinition.id).all()
    return [{"id": d.id, "name": d.name} for d in defs]


@router.get("/bindings", response_model=list[BindingOut], summary="表单与流程的绑定关系")
def list_bindings(db: DbSession, _: CurrentUser) -> list[BindingOut]:
    rows = db.query(WfFlowBinding).order_by(WfFlowBinding.biz_type).all()
    result: list[BindingOut] = []
    for row in rows:
        defn = db.get(WfDefinition, row.definition_id)
        result.append(
            BindingOut(
                id=row.id,
                biz_type=row.biz_type,
                biz_type_label=BIZ_TYPE_LABELS.get(row.biz_type, row.biz_type),
                definition_id=row.definition_id,
                definition_name=defn.name if defn else f"#{row.definition_id}（已删除）",
                enabled=row.enabled,
                remark=row.remark,
            )
        )
    return result


@router.put("/bindings/{biz_type}", response_model=BindingOut, summary="绑定表单到指定流程")
def save_binding(
    biz_type: str, payload: BindingIn, db: DbSession, _: CurrentUser
) -> BindingOut:
    _check_biz_type(biz_type)
    defn = db.get(WfDefinition, payload.definition_id)
    if defn is None:
        raise HTTPException(status_code=404, detail="目标流程定义不存在")
    row = db.query(WfFlowBinding).filter(WfFlowBinding.biz_type == biz_type).first()
    if row is None:
        row = WfFlowBinding(biz_type=biz_type, definition_id=payload.definition_id)
        db.add(row)
    else:
        row.definition_id = payload.definition_id
    row.enabled = payload.enabled
    row.remark = payload.remark
    db.commit()
    db.refresh(row)
    return BindingOut(
        id=row.id,
        biz_type=row.biz_type,
        biz_type_label=BIZ_TYPE_LABELS.get(row.biz_type, row.biz_type),
        definition_id=row.definition_id,
        definition_name=defn.name,
        enabled=row.enabled,
        remark=row.remark,
    )


@router.delete("/bindings/{biz_type}", status_code=status.HTTP_204_NO_CONTENT, summary="解除表单绑定")
def delete_binding(biz_type: str, db: DbSession, _: CurrentUser):
    row = db.query(WfFlowBinding).filter(WfFlowBinding.biz_type == biz_type).first()
    if row is None:
        raise HTTPException(status_code=404, detail="该表单没有绑定记录")
    db.delete(row)
    db.commit()
