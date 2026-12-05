"""部门组织架构。

审批流要按「部门主管」派任务，而请款申请单上的 department 只是申请人手填的自由文本，
无法机器判定归属。因此单建部门表，用户通过 users.department_id 挂到部门上。

一期约定：一个部门一个主管（leader_user_id），不做多主管、不做审批代理人。
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Department(Base):
    __tablename__ = "sys_departments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="部门编码")
    name: Mapped[str] = mapped_column(String(64), index=True, comment="部门名称")
    wecom_dept_id: Mapped[int | None] = mapped_column(
        Integer,
        unique=True,
        nullable=True,
        index=True,
        comment="企业微信部门ID，组织架构同步时用于对齐，本地手工建的部门为空",
    )
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_departments.id"), nullable=True, index=True, comment="上级部门ID"
    )
    leader_user_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
        comment="部门主管用户ID，审批流按此派单（不建外键：users.department_id 反向引用本表，双向外键会导致建表循环依赖）",
    )
    sort: Mapped[int] = mapped_column(Integer, default=0, comment="排序")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
