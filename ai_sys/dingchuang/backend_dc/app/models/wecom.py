from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class WecomDepartment(Base):
    """企业微信部门快照（只落 scope 配置的子树）。"""

    __tablename__ = "sys_wecom_departments"

    wecom_dept_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=False, comment="企微部门ID"
    )
    name: Mapped[str] = mapped_column(String(128), default="", comment="部门名称")
    parent_wecom_dept_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="企微上级部门ID"
    )
    order_no: Mapped[int] = mapped_column(Integer, default=0, comment="排序")
    in_scope: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否在同步范围内")
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="最近同步时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class WecomUser(Base):
    """企业微信成员快照（只落 scope 子树下的成员）。"""

    __tablename__ = "sys_wecom_users"

    wecom_userid: Mapped[str] = mapped_column(
        String(64), primary_key=True, comment="企微成员userid"
    )
    name: Mapped[str] = mapped_column(String(64), default="", comment="企微成员姓名")
    status: Mapped[int] = mapped_column(Integer, default=1, comment="1 启用 2 禁用 4 离职")
    departments_json: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="所属企微部门ID列表，JSON 数组"
    )
    position: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="职位")
    in_scope: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否在同步范围内")
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class WecomDepartmentBinding(Base):
    """ERP 部门 ↔ 企微部门 一对一映射。"""

    __tablename__ = "sys_wecom_department_bindings"
    __table_args__ = (
        Index("ix_wecom_dept_binding_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    erp_dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_departments.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    wecom_dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_wecom_departments.wecom_dept_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    bind_type: Mapped[str] = mapped_column(
        String(16), default="auto", comment="auto 自动建部门 / manual 手工绑定"
    )
    status: Mapped[str] = mapped_column(String(16), default="active", comment="active/disabled")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class WecomUserBinding(Base):
    """ERP 用户 ↔ 企微成员 一对一映射。通知按这张表解析收件人。"""

    __tablename__ = "sys_wecom_user_bindings"
    __table_args__ = (
        Index("ix_wecom_user_binding_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    erp_user_id: Mapped[int] = mapped_column(
        ForeignKey("sys_users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    wecom_userid: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True, comment="企微成员userid"
    )
    bind_type: Mapped[str] = mapped_column(
        String(16), default="auto_name", comment="auto_name 按姓名匹配 / manual 手工绑定"
    )
    status: Mapped[str] = mapped_column(String(16), default="active", comment="active/disabled")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class WecomSyncLog(Base):
    """通讯录同步审计日志。"""

    __tablename__ = "sys_wecom_sync_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sync_type: Mapped[str] = mapped_column(String(16), default="full", comment="full 全量对账")
    scope_root_dept_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="范围根部门ID")
    total: Mapped[int] = mapped_column(Integer, default=0, comment="范围内成员数")
    created: Mapped[int] = mapped_column(Integer, default=0, comment="新增快照数")
    updated: Mapped[int] = mapped_column(Integer, default=0, comment="更新快照数")
    failed: Mapped[int] = mapped_column(Integer, default=0, comment="失败数")
    status: Mapped[str] = mapped_column(String(16), default="running", comment="running/success/failed")
    message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="摘要或错误信息")
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class WecomNotifyLog(Base):
    """企微通知发送记录，用于审计、排错与补发。"""

    __tablename__ = "sys_wecom_notify_logs"
    __table_args__ = (
        Index("ix_wecom_notify_biz", "biz_type", "biz_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    biz_type: Mapped[str] = mapped_column(String(32), default="payment_request")
    biz_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="业务单据ID")
    event: Mapped[str] = mapped_column(String(32), comment="submit/approved/rejected/paid")
    touser: Mapped[str] = mapped_column(String(64), comment="企微userid")
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="消息摘要")
    errcode: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="企微返回码")
    errmsg: Mapped[str | None] = mapped_column(String(255), nullable=True)
    msgid: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="企微消息ID")
    status: Mapped[str] = mapped_column(
        String(16), default="success", comment="success/failed/skipped"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
