"""审批流引擎：模板匹配、实例创建、节点推进、审批动作。

引擎只管流程本身，不碰业务表；流程结束时通过 services/workflow_biz 注册的回调
落地单据状态，避免业务模块和引擎互相 import。

设计取舍：
- 审批人解析失败（比如申请人没挂部门、部门没配主管）时直接抛 400，让提交人当场看到原因，
  而不是让单据卡在一个没人能处理的任务上；
- 或签节点一人通过后，同节点其余任务置 skipped 并留日志，避免待办里残留僵尸任务；
- 会签节点必须全部通过才推进，任一人驳回按节点配置的驳回策略处理。
"""

import json
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Department, User, UserRole
from app.models.workflow import (
    APPROVE_MODE_ALL,
    APPROVER_DEPT_LEADER,
    APPROVER_ROLE,
    APPROVER_SELF_SELECT,
    APPROVER_USER,
    INSTANCE_APPROVED,
    INSTANCE_CANCELLED,
    INSTANCE_REJECTED,
    INSTANCE_RUNNING,
    LOG_APPROVE,
    LOG_CANCEL,
    LOG_FINISH,
    LOG_REJECT,
    LOG_START,
    LOG_TRANSFER,
    REJECT_TERMINATE,
    REJECT_TO_APPLICANT,
    REJECT_TO_PREV,
    TASK_APPROVED,
    TASK_PENDING,
    TASK_REJECTED,
    TASK_SKIPPED,
    TASK_TRANSFERRED,
    VERSION_PUBLISHED,
    WfDefinition,
    WfInstance,
    WfLog,
    WfNode,
    WfTask,
    WfVersion,
)


def user_label(user) -> str:
    return getattr(user, "full_name", None) or getattr(user, "username", "") or ""


def _parse_ids(raw: str | None) -> list[int]:
    if not raw:
        return []
    out: list[int] = []
    for part in str(raw).replace("，", ",").split(","):
        part = part.strip()
        if part.isdigit():
            out.append(int(part))
    return out


def find_active_version(db: Session, biz_type: str) -> tuple[WfDefinition | None, WfVersion | None]:
    """取业务类型当前启用流程的已发布版本；未配置或已停用返回 (None|definition, None)。"""
    from app.models.workflow import WfFlowBinding

    binding = (
        db.query(WfFlowBinding)
        .filter(WfFlowBinding.biz_type == biz_type, WfFlowBinding.enabled.is_(True))
        .first()
    )
    if binding is not None:
        definition = db.get(WfDefinition, binding.definition_id)
    else:
        definition = db.query(WfDefinition).filter(WfDefinition.biz_type == biz_type).first()
    if definition is None or not definition.is_active:
        return definition, None
    version = (
        db.query(WfVersion)
        .filter(
            WfVersion.definition_id == definition.id,
            WfVersion.status == VERSION_PUBLISHED,
        )
        .order_by(WfVersion.version_no.desc())
        .first()
    )
    return definition, version


def resolve_assignees(db: Session, node: WfNode, instance: WfInstance) -> list[User]:
    """按节点配置解析出实际审批人，过滤掉停用账号。"""
    ids: list[int] = []

    if node.approver_type == APPROVER_USER:
        ids = _parse_ids(node.approver_ids)
    elif node.approver_type == APPROVER_ROLE:
        role_ids = _parse_ids(node.approver_ids)
        if role_ids:
            rows = db.query(UserRole.user_id).filter(UserRole.role_id.in_(role_ids)).all()
            ids = [r[0] for r in rows]
    elif node.approver_type == APPROVER_DEPT_LEADER:
        if not instance.applicant_dept_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"节点「{node.name}」按部门主管审批，但申请人未设置所属部门",
            )
        dept = db.get(Department, instance.applicant_dept_id)
        if dept is None or not dept.leader_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"节点「{node.name}」按部门主管审批，但部门「{getattr(dept, 'name', '')}」未配置主管",
            )
        ids = [dept.leader_user_id]
    elif node.approver_type == APPROVER_SELF_SELECT:
        mapping = {}
        if instance.self_approvers_json:
            try:
                mapping = json.loads(instance.self_approvers_json)
            except (TypeError, ValueError):
                mapping = {}
        ids = [int(x) for x in mapping.get(str(node.seq), []) if str(x).isdigit()]

    ids = list(dict.fromkeys(ids))
    if not ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"节点「{node.name}」没有匹配到可用的审批人，请先完善流程配置",
        )

    users = (
        db.query(User)
        .filter(User.id.in_(ids), User.is_active.is_(True))
        .order_by(User.id)
        .all()
    )
    if not users:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"节点「{node.name}」的审批人账号已停用，请先调整流程配置",
        )
    return users


def _log(
    db: Session,
    instance: WfInstance,
    action: str,
    operator=None,
    comment: str | None = None,
    node: WfNode | None = None,
    seq: int | None = None,
) -> None:
    db.add(
        WfLog(
            instance_id=instance.id,
            seq=seq if seq is not None else (node.seq if node else None),
            node_name=node.name if node else instance.current_node_name,
            action=action,
            operator_id=getattr(operator, "id", None),
            operator_name=user_label(operator) if operator else None,
            comment=comment,
        )
    )


def _dispatch(db: Session, instance: WfInstance, node: WfNode, applicant=None) -> None:
    assignees = resolve_assignees(db, node, instance)
    for user in assignees:
        db.add(
            WfTask(
                instance_id=instance.id,
                node_id=node.id,
                seq=node.seq,
                node_name=node.name,
                assignee_id=user.id,
                assignee_name=user_label(user),
                status=TASK_PENDING,
            )
        )
    instance.current_seq = node.seq
    instance.current_node_name = node.name
    db.flush()

    from app.services import workflow_biz

    workflow_biz.sync_node(db, instance)


def start(
    db: Session,
    biz_type: str,
    biz_id: int,
    biz_no: str | None,
    applicant,
    *,
    summary: str | None = None,
    amount=None,
    biz_date=None,
    snapshot: dict | None = None,
    self_approvers: dict | None = None,
) -> WfInstance | None:
    """为单据开流程。未配置流程或流程停用时返回 None，表示免审、直接生效。"""
    definition, version = find_active_version(db, biz_type)
    if version is None:
        return None

    nodes = sorted(version.nodes, key=lambda n: n.seq)
    if not nodes:
        return None

    running = (
        db.query(WfInstance)
        .filter(
            WfInstance.biz_type == biz_type,
            WfInstance.biz_id == biz_id,
            WfInstance.status == INSTANCE_RUNNING,
        )
        .first()
    )
    if running is not None:
        return running

    instance = WfInstance(
        biz_type=biz_type,
        biz_id=biz_id,
        biz_no=biz_no,
        definition_id=definition.id,
        version_id=version.id,
        current_seq=nodes[0].seq,
        current_node_name=nodes[0].name,
        status=INSTANCE_RUNNING,
        applicant_id=applicant.id,
        applicant_name=user_label(applicant),
        applicant_dept_id=getattr(applicant, "department_id", None),
        summary=summary,
        biz_amount=amount,
        biz_date=biz_date,
        snapshot_json=json.dumps(snapshot, ensure_ascii=False, default=str) if snapshot else None,
        self_approvers_json=json.dumps(self_approvers, ensure_ascii=False) if self_approvers else None,
    )
    db.add(instance)
    db.flush()

    _log(db, instance, LOG_START, applicant, node=nodes[0])
    _dispatch(db, instance, nodes[0], applicant)
    db.flush()
    return instance


def _finish(db: Session, instance: WfInstance, result: str, operator=None, comment=None) -> None:
    instance.status = result
    instance.finished_at = datetime.now()
    _log(db, instance, LOG_FINISH, operator, comment or _result_comment(result))
    db.flush()

    from app.services import workflow_biz

    handler = workflow_biz.get_handler(instance.biz_type)
    if handler is not None:
        if result == INSTANCE_APPROVED:
            handler.on_approved(db, instance)
        elif result == INSTANCE_REJECTED:
            handler.on_rejected(db, instance)
        elif result == INSTANCE_CANCELLED:
            handler.on_cancelled(db, instance)


def _result_comment(result: str) -> str:
    return {
        INSTANCE_APPROVED: "审批完成",
        INSTANCE_REJECTED: "流程结束：已驳回",
        INSTANCE_CANCELLED: "流程结束：已撤回",
    }.get(result, "流程结束")


def _skip_pending(db: Session, instance: WfInstance, seq: int, operator=None) -> None:
    rows = (
        db.query(WfTask)
        .filter(
            WfTask.instance_id == instance.id,
            WfTask.seq == seq,
            WfTask.status == TASK_PENDING,
        )
        .all()
    )
    for row in rows:
        row.status = TASK_SKIPPED
        row.acted_at = datetime.now()


def _next_node(db: Session, instance: WfInstance) -> WfNode | None:
    return (
        db.query(WfNode)
        .filter(WfNode.version_id == instance.version_id, WfNode.seq > instance.current_seq)
        .order_by(WfNode.seq)
        .first()
    )


def _prev_node(db: Session, instance: WfInstance, seq: int) -> WfNode | None:
    return (
        db.query(WfNode)
        .filter(WfNode.version_id == instance.version_id, WfNode.seq < seq)
        .order_by(WfNode.seq.desc())
        .first()
    )


def _advance(db: Session, instance: WfInstance) -> None:
    node = _next_node(db, instance)
    if node is None:
        _finish(db, instance, INSTANCE_APPROVED)
        return
    _dispatch(db, instance, node)
    db.flush()


def _applicant_of(db: Session, instance: WfInstance):
    return db.get(User, instance.applicant_id)


def act(
    db: Session,
    task_id: int,
    action: str,
    operator,
    comment: str | None = None,
    transfer_to: int | None = None,
) -> WfInstance:
    """处理一条待办：approve / reject / transfer。"""
    task = db.get(WfTask, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="待办不存在")

    instance = db.get(WfInstance, task.instance_id)
    if instance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="流程实例不存在")
    if instance.status != INSTANCE_RUNNING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="流程已结束，无法处理")
    if task.status != TASK_PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该待办已处理，请刷新后重试",
        )
    if task.assignee_id != operator.id and not getattr(operator, "is_superuser", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="这条待办不属于你")

    node = db.get(WfNode, task.node_id)
    if node is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="节点配置已丢失")

    if action == "approve":
        task.status = TASK_APPROVED
        task.acted_at = datetime.now()
        task.comment = comment
        _log(db, instance, LOG_APPROVE, operator, comment, node=node)
        db.flush()

        if node.approve_mode == APPROVE_MODE_ALL:
            left = (
                db.query(WfTask)
                .filter(
                    WfTask.instance_id == instance.id,
                    WfTask.seq == node.seq,
                    WfTask.status == TASK_PENDING,
                )
                .count()
            )
            if left:
                return instance

        _skip_pending(db, instance, node.seq, operator)
        _advance(db, instance)

    elif action == "reject":
        task.status = TASK_REJECTED
        task.acted_at = datetime.now()
        task.comment = comment
        _log(db, instance, LOG_REJECT, operator, comment, node=node)
        _skip_pending(db, instance, node.seq, operator)

        if node.reject_action == REJECT_TO_PREV:
            prev = _prev_node(db, instance, node.seq)
            if prev is not None:
                instance.current_seq = prev.seq
                _dispatch(db, instance, prev)
                db.flush()
                return instance
        if node.reject_action == REJECT_TERMINATE:
            _finish(db, instance, INSTANCE_REJECTED, operator, comment)
        else:
            # 退回申请人：流程终止，单据回到可编辑状态，改完重新提交会开新实例
            _finish(db, instance, INSTANCE_REJECTED, operator, comment)

    elif action == "transfer":
        if not node.allow_transfer:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该节点不允许转交")
        if not transfer_to:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择转交对象")
        target = db.get(User, transfer_to)
        if target is None or not target.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="转交对象不存在或已停用")
        task.status = TASK_TRANSFERRED
        task.acted_at = datetime.now()
        task.transferred_to = target.id
        task.comment = comment
        db.add(
            WfTask(
                instance_id=instance.id,
                node_id=task.node_id,
                seq=task.seq,
                node_name=task.node_name,
                assignee_id=target.id,
                assignee_name=user_label(target),
                status=TASK_PENDING,
            )
        )
        _log(db, instance, LOG_TRANSFER, operator, comment or f"转交给 {user_label(target)}", node=node)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不支持的审批动作")

    db.flush()
    return instance


def cancel(db: Session, instance: WfInstance, operator, comment: str | None = None) -> None:
    """申请人撤回：任何人的待办都作废，单据回到可编辑状态。"""
    if instance.status != INSTANCE_RUNNING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="流程已结束，无需撤回")
    _skip_pending(db, instance, instance.current_seq, operator)
    _finish(db, instance, INSTANCE_CANCELLED, operator, comment or "申请人撤回")


def running_instance(db: Session, biz_type: str, biz_id: int) -> WfInstance | None:
    return (
        db.query(WfInstance)
        .filter(
            WfInstance.biz_type == biz_type,
            WfInstance.biz_id == biz_id,
            WfInstance.status == INSTANCE_RUNNING,
        )
        .first()
    )


def latest_instance(db: Session, biz_type: str, biz_id: int) -> WfInstance | None:
    return (
        db.query(WfInstance)
        .filter(WfInstance.biz_type == biz_type, WfInstance.biz_id == biz_id)
        .order_by(WfInstance.id.desc())
        .first()
    )
