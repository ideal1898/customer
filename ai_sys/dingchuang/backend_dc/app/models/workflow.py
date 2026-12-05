"""审批流：流程定义 → 版本 → 节点，实例 → 任务 → 日志。

设计约定：
- 一个业务类型（biz_type）只允许一条启用中的流程定义，按金额分档不做，匹配逻辑保持线性；
- 节点即审批节点，审批人来源四选一：指定人 / 角色 / 部门主管 / 发起人自选；
- 版本化：流程发布后节点冻结，改动生成新版本，在途实例继续按原版本（version_id）推进，
  避免「改配置把在途单据改到一半」这类事故；
- 引擎不改业务表，审批结束后通过业务回调（services/workflow_biz.py）落地单据状态；
- 实例的 snapshot_json 保存提单时关键字段，后续单据被改动也不影响流程判断与回溯。
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

# --- 业务类型 ---
BIZ_TYPES: list[str] = ["payment_request", "receipt_order"]
BIZ_TYPE_LABELS: dict[str, str] = {
    "payment_request": "请款申请单",
    "receipt_order": "收款单",
}

# --- 版本状态 ---
VERSION_DRAFT = "draft"
VERSION_PUBLISHED = "published"
VERSION_ARCHIVED = "archived"
VERSION_STATUS_LABELS: dict[str, str] = {
    VERSION_DRAFT: "草稿",
    VERSION_PUBLISHED: "已发布",
    VERSION_ARCHIVED: "已归档",
}

# --- 实例状态 ---
INSTANCE_RUNNING = "running"
INSTANCE_APPROVED = "approved"
INSTANCE_REJECTED = "rejected"
INSTANCE_CANCELLED = "cancelled"
INSTANCE_STATUS_LABELS: dict[str, str] = {
    INSTANCE_RUNNING: "审批中",
    INSTANCE_APPROVED: "已通过",
    INSTANCE_REJECTED: "已驳回",
    INSTANCE_CANCELLED: "已撤回",
}

# --- 任务状态 ---
TASK_PENDING = "pending"
TASK_APPROVED = "approved"
TASK_REJECTED = "rejected"
TASK_TRANSFERRED = "transferred"
TASK_SKIPPED = "skipped"
TASK_STATUS_LABELS: dict[str, str] = {
    TASK_PENDING: "待处理",
    TASK_APPROVED: "已同意",
    TASK_REJECTED: "已驳回",
    TASK_TRANSFERRED: "已转交",
    TASK_SKIPPED: "已跳过",
}

# --- 审批人来源 ---
APPROVER_USER = "user"
APPROVER_ROLE = "role"
APPROVER_DEPT_LEADER = "dept_leader"
APPROVER_SELF_SELECT = "self_select"
APPROVER_TYPES: list[str] = [
    APPROVER_USER,
    APPROVER_ROLE,
    APPROVER_DEPT_LEADER,
    APPROVER_SELF_SELECT,
]
APPROVER_TYPE_LABELS: dict[str, str] = {
    APPROVER_USER: "指定人员",
    APPROVER_ROLE: "按角色",
    APPROVER_DEPT_LEADER: "部门主管",
    APPROVER_SELF_SELECT: "发起人自选",
}

# --- 审批方式 ---
APPROVE_MODE_ANY = "any"  # 或签：一人通过即过
APPROVE_MODE_ALL = "all"  # 会签：全部通过才过
APPROVE_MODES: list[str] = [APPROVE_MODE_ANY, APPROVE_MODE_ALL]
APPROVE_MODE_LABELS: dict[str, str] = {
    APPROVE_MODE_ANY: "或签（任一人通过）",
    APPROVE_MODE_ALL: "会签（全部通过）",
}

# --- 驳回后去向 ---
REJECT_TO_APPLICANT = "applicant"  # 退回申请人，修改后重新走全流程
REJECT_TO_PREV = "prev_node"  # 退回上一节点
REJECT_TERMINATE = "terminate"  # 直接终止
REJECT_ACTIONS: list[str] = [REJECT_TO_APPLICANT, REJECT_TO_PREV, REJECT_TERMINATE]
REJECT_ACTION_LABELS: dict[str, str] = {
    REJECT_TO_APPLICANT: "退回申请人",
    REJECT_TO_PREV: "退回上一节点",
    REJECT_TERMINATE: "直接终止",
}

# --- 日志动作 ---
LOG_START = "start"
LOG_APPROVE = "approve"
LOG_REJECT = "reject"
LOG_TRANSFER = "transfer"
LOG_CANCEL = "cancel"
LOG_FINISH = "finish"
LOG_ACTION_LABELS: dict[str, str] = {
    LOG_START: "提交审批",
    LOG_APPROVE: "审批通过",
    LOG_REJECT: "驳回",
    LOG_TRANSFER: "转交",
    LOG_CANCEL: "撤回",
    LOG_FINISH: "流程结束",
}


class WfDefinition(Base):
    """流程定义：一个业务类型一条，开启后该单据提交即走审批。"""

    __tablename__ = "workflow_definitions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    biz_type: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="业务类型 payment_request/receipt_order"
    )
    name: Mapped[str] = mapped_column(String(64), comment="流程名称")
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, comment="是否启用；停用则单据提交后直接生效"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    versions: Mapped[list["WfVersion"]] = relationship(
        back_populates="definition",
        cascade="all, delete-orphan",
        order_by="WfVersion.version_no",
        lazy="selectin",
    )


class WfVersion(Base):
    """流程版本：发布即冻结，节点挂在版本上。同一时刻只有一个 published 版本。"""

    __tablename__ = "workflow_versions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    definition_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_definitions.id", ondelete="CASCADE"), index=True, comment="所属流程定义"
    )
    version_no: Mapped[int] = mapped_column(Integer, default=1, comment="版本号，从 1 递增")
    status: Mapped[str] = mapped_column(
        String(16), default=VERSION_DRAFT, index=True, comment="draft/published/archived"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="版本说明")
    published_by: Mapped[int | None] = mapped_column(nullable=True, comment="发布人用户ID")
    published_by_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="发布时间")
    created_by: Mapped[int | None] = mapped_column(nullable=True, comment="创建人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    definition: Mapped[WfDefinition] = relationship(back_populates="versions")
    nodes: Mapped[list["WfNode"]] = relationship(
        back_populates="version",
        cascade="all, delete-orphan",
        order_by="WfNode.seq",
        lazy="selectin",
    )


class WfNode(Base):
    """审批节点：seq 从 1 递增，推进时按 seq 顺序走。"""

    __tablename__ = "workflow_nodes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    version_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_versions.id", ondelete="CASCADE"), index=True, comment="所属版本"
    )
    seq: Mapped[int] = mapped_column(Integer, default=1, comment="节点顺序，从 1 开始")
    name: Mapped[str] = mapped_column(String(64), comment="节点名称，如 部门主管审批")

    approver_type: Mapped[str] = mapped_column(
        String(16), default=APPROVER_ROLE, comment="user/role/dept_leader/self_select"
    )
    approver_ids: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="指定人或角色ID，逗号分隔；dept_leader/self_select 不用"
    )
    approve_mode: Mapped[str] = mapped_column(
        String(8), default=APPROVE_MODE_ANY, comment="any 或签 / all 会签"
    )

    reject_action: Mapped[str] = mapped_column(
        String(16), default=REJECT_TO_APPLICANT, comment="applicant/prev_node/terminate"
    )
    allow_transfer: Mapped[bool] = mapped_column(Boolean, default=True, comment="允许转交")
    allow_add_sign: Mapped[bool] = mapped_column(Boolean, default=False, comment="允许加签")
    deadline_hours: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="超时提醒小时数，空表示不提醒"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)

    version: Mapped[WfVersion] = relationship(back_populates="nodes")


class WfInstance(Base):
    """流程实例：一张单据同时只允许一个 running 实例。"""

    __tablename__ = "workflow_instances"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    biz_type: Mapped[str] = mapped_column(String(32), index=True, comment="业务类型")
    biz_id: Mapped[int] = mapped_column(Integer, index=True, comment="单据主键")
    biz_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="单据号快照")
    definition_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_definitions.id"), index=True, comment="流程定义"
    )
    version_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_versions.id"), index=True, comment="按此版本的节点推进"
    )
    current_seq: Mapped[int] = mapped_column(Integer, default=1, comment="当前节点顺序")
    current_node_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="当前节点名称快照，列表直接展示"
    )
    status: Mapped[str] = mapped_column(
        String(16), default=INSTANCE_RUNNING, index=True, comment="running/approved/rejected/cancelled"
    )

    applicant_id: Mapped[int] = mapped_column(index=True, comment="申请人用户ID")
    applicant_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    applicant_dept_id: Mapped[int | None] = mapped_column(
        nullable=True, comment="申请人部门ID快照，部门主管节点按此派单"
    )

    biz_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2), nullable=True, comment="单据金额快照，仅展示用"
    )
    biz_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="单据日期快照")
    summary: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="单据摘要，待办列表展示")
    snapshot_json: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="提单时关键字段快照，JSON 字符串"
    )
    self_approvers_json: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="发起人自选节点的人选，形如 {\"2\":[3,5]}"
    )

    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    tasks: Mapped[list["WfTask"]] = relationship(
        back_populates="instance",
        cascade="all, delete-orphan",
        order_by="WfTask.id",
        lazy="selectin",
    )
    logs: Mapped[list["WfLog"]] = relationship(
        back_populates="instance",
        cascade="all, delete-orphan",
        order_by="WfLog.id",
        lazy="selectin",
    )


class WfTask(Base):
    """审批任务：一个节点按解析出的审批人数量派生多条，会签时全部完成后才推进。"""

    __tablename__ = "workflow_tasks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    instance_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_instances.id", ondelete="CASCADE"), index=True, comment="所属实例"
    )
    node_id: Mapped[int] = mapped_column(ForeignKey("workflow_nodes.id"), index=True, comment="所属节点")
    seq: Mapped[int] = mapped_column(Integer, comment="节点顺序冗余，便于按节点聚合")
    node_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="节点名称快照")

    assignee_id: Mapped[int] = mapped_column(index=True, comment="处理人用户ID")
    assignee_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="处理人姓名快照")
    status: Mapped[str] = mapped_column(
        String(16), default=TASK_PENDING, index=True, comment="pending/approved/rejected/transferred/skipped"
    )
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="审批意见")
    transferred_to: Mapped[int | None] = mapped_column(nullable=True, comment="转交目标用户ID")

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    acted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="处理时间")

    instance: Mapped[WfInstance] = relationship(back_populates="tasks")


class WfLog(Base):
    """审批日志：提交、通过、驳回、转交、撤回全量留痕，单据详情按此渲染时间线。"""

    __tablename__ = "workflow_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    instance_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_instances.id", ondelete="CASCADE"), index=True, comment="所属实例"
    )
    seq: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="节点顺序")
    node_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    action: Mapped[str] = mapped_column(
        String(16), comment="start/approve/reject/transfer/cancel/finish"
    )
    operator_id: Mapped[int | None] = mapped_column(nullable=True, comment="操作人用户ID")
    operator_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="意见/说明")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    instance: Mapped[WfInstance] = relationship(back_populates="logs")


class WfFlowBinding(Base):
    """表单类型 → 流程定义绑定：多个表单可共用一条流程定义。

    未绑定的 biz_type 回退到 WfDefinition.biz_type 精确匹配（兼容旧数据）。
    一个 biz_type 最多一条绑定（unique 约束）。
    """

    __tablename__ = "workflow_flow_bindings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    biz_type: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="业务类型"
    )
    definition_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_definitions.id", ondelete="CASCADE"),
        index=True,
        comment="共用的流程定义 ID",
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用该绑定")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    definition: Mapped["WfDefinition"] = relationship()

