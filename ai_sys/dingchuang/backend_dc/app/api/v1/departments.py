"""部门维护。

审批流「按部门主管审批」依赖两件事：用户挂到部门（users.department_id），
部门配主管（departments.leader_user_id）。这里提供部门维度的 CRUD。
"""

from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models import Department, User

router = APIRouter(prefix="/departments", tags=["系统管理-部门"])


class DepartmentIn(BaseModel):
    code: str = Field(min_length=1, max_length=32, description="部门编码")
    name: str = Field(min_length=1, max_length=64, description="部门名称")
    wecom_dept_id: int | None = Field(default=None, description="企业微信部门ID，同步写入")
    parent_id: int | None = None
    leader_user_id: int | None = Field(default=None, description="部门主管用户ID")
    sort: int = 0
    is_active: bool = True
    remark: str | None = Field(default=None, max_length=255)


class DepartmentUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=64)
    wecom_dept_id: int | None = None
    parent_id: int | None = None
    leader_user_id: int | None = None
    sort: int | None = None
    is_active: bool | None = None
    remark: str | None = Field(default=None, max_length=255)


class DepartmentOut(BaseModel):
    id: int
    code: str
    name: str
    wecom_dept_id: int | None = None
    parent_id: int | None = None
    leader_user_id: int | None = None
    leader_name: str | None = None
    member_count: int = 0
    sort: int = 0
    is_active: bool = True
    remark: str | None = None
    created_at: datetime | None = None


def _to_out(dept: Department, leader: User | None, member_count: int) -> DepartmentOut:
    return DepartmentOut(
        id=dept.id,
        code=dept.code,
        name=dept.name,
        wecom_dept_id=dept.wecom_dept_id,
        parent_id=dept.parent_id,
        leader_user_id=dept.leader_user_id,
        leader_name=(getattr(leader, "full_name", None) or leader.username) if leader else None,
        member_count=member_count,
        sort=dept.sort,
        is_active=dept.is_active,
        remark=dept.remark,
        created_at=dept.created_at,
    )


@router.get("", response_model=list[DepartmentOut], summary="部门列表")
def list_departments(db: DbSession, _: CurrentUser) -> list[DepartmentOut]:
    rows = db.query(Department).order_by(Department.sort, Department.id).all()
    counts = dict(
        db.query(User.department_id, func.count(User.id))
        .filter(User.department_id.isnot(None))
        .group_by(User.department_id)
        .all()
    )
    leaders = {
        u.id: u
        for u in db.query(User)
        .filter(User.id.in_([d.leader_user_id for d in rows if d.leader_user_id]))
        .all()
    }
    return [_to_out(d, leaders.get(d.leader_user_id), counts.get(d.id, 0)) for d in rows]


@router.post("", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED, summary="新增部门")
def create_department(payload: DepartmentIn, db: DbSession, _: CurrentUser) -> DepartmentOut:
    if db.query(Department).filter(Department.code == payload.code.strip()).first():
        raise HTTPException(status_code=400, detail=f"部门编码 {payload.code} 已存在")
    if payload.leader_user_id and db.get(User, payload.leader_user_id) is None:
        raise HTTPException(status_code=404, detail="指定的主管用户不存在")

    dept = Department(**payload.model_dump())
    db.add(dept)
    db.commit()
    db.refresh(dept)
    leader = db.get(User, dept.leader_user_id) if dept.leader_user_id else None
    return _to_out(dept, leader, 0)


@router.patch("/{dept_id}", response_model=DepartmentOut, summary="修改部门")
def update_department(
    dept_id: int, payload: DepartmentUpdate, db: DbSession, _: CurrentUser
) -> DepartmentOut:
    dept = db.get(Department, dept_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="部门不存在")

    data = payload.model_dump(exclude_unset=True)
    if data.get("leader_user_id") and db.get(User, data["leader_user_id"]) is None:
        raise HTTPException(status_code=404, detail="指定的主管用户不存在")
    if "parent_id" in data and data["parent_id"] == dept_id:
        raise HTTPException(status_code=400, detail="上级部门不能是自己")

    for key, value in data.items():
        setattr(dept, key, value)
    db.commit()
    db.refresh(dept)
    leader = db.get(User, dept.leader_user_id) if dept.leader_user_id else None
    count = db.query(func.count(User.id)).filter(User.department_id == dept.id).scalar() or 0
    return _to_out(dept, leader, count)


@router.delete("/{dept_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除部门")
def delete_department(dept_id: int, db: DbSession, _: CurrentUser) -> None:
    dept = db.get(Department, dept_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="部门不存在")
    members = db.query(func.count(User.id)).filter(User.department_id == dept_id).scalar() or 0
    if members:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该部门下还有 {members} 名成员，请先把人员调到其他部门",
        )
    children = db.query(func.count(Department.id)).filter(Department.parent_id == dept_id).scalar() or 0
    if children:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该部门下还有 {children} 个子部门，请先删除子部门",
        )
    db.delete(dept)
    db.commit()
