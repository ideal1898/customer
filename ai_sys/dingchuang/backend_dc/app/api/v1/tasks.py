"""任务清单：轻量待办的增删改查，四状态筛选。

权限：所有已登录用户共享一张清单（不做按人过滤），创建人记 created_by。
"""

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_, text

from app.api.deps import CurrentUser, DbSession
from app.models import Task, User
from app.models.new_product import NewProductProject
from app.models.task import (
    PRIORITY_LABELS,
    PRIORITIES,
    SOURCES,
    STATUS_LABELS,
    STATUSES,
    TYPES,
)
from app.schemas.task import TaskCreate, TaskMeta, TaskOut, TaskUpdate
from app.schemas.task_check import DailyCheckBoard, DailyCheckCell, DailyCheckTask

router = APIRouter(prefix="/tasks", tags=["任务清单"])


def _resolve_assignee_name(db, assignee_id: int) -> str | None:
    user = db.get(User, assignee_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="执行人不存在")
    return user.full_name or user.username


@router.get("/meta", response_model=TaskMeta, summary="任务下拉元数据")
def get_task_meta(_: CurrentUser) -> TaskMeta:
    return TaskMeta(
        types=list(TYPES),
        statuses=[{"value": s, "label": STATUS_LABELS[s]} for s in STATUSES],
        priorities=[{"value": p, "label": PRIORITY_LABELS[p]} for p in PRIORITIES],
        sources=list(SOURCES),
    )


@router.get("/daily-check", response_model=DailyCheckBoard, summary="每日导入统计（今天+过去6天）")
def daily_check_board(db: DbSession, _: CurrentUser) -> DailyCheckBoard:
    today = date.today()
    dates = [today - timedelta(days=i) for i in range(7)]
    start, end = dates[-1], dates[0]

    tasks = db.query(Task).filter(Task.is_daily_check.is_(True)).all()
    assignee_ids = {t.assignee_id for t in tasks}
    project_ids = {t.check_project_id for t in tasks if t.check_project_id}
    users = (
        {u.id: u for u in db.query(User).filter(User.id.in_(assignee_ids)).all()}
        if assignee_ids else {}
    )
    projects = (
        {p.id: p.name for p in db.query(NewProductProject).filter(NewProductProject.id.in_(project_ids)).all()}
        if project_ids else {}
    )

    rows = db.execute(
        text(
            "SELECT check_date, menu_name, project_name, dim_key, row_count, evidence "
            "FROM view_task_daycount_dataimport WHERE check_date BETWEEN :start AND :end"
        ),
        {"start": start, "end": end},
    ).mappings().all()

    def slot() -> dict:
        return {"menu": None, "count": 0, "evidences": []}

    by_full: dict[tuple, dict] = {}
    by_loose: dict[tuple, dict] = {}
    for r in rows:
        raw = r["check_date"]
        d = raw.date() if hasattr(raw, "date") else raw
        full = (d, r["dim_key"], r["project_name"])
        loose = (d, r["dim_key"])
        for target, key in ((by_full, full), (by_loose, loose)):
            cur = target.setdefault(key, slot())
            cur["count"] += int(r["row_count"] or 0)
            if r["menu_name"] and not cur["menu"]:
                cur["menu"] = r["menu_name"]
            if r["evidence"]:
                cur["evidences"].append(str(r["evidence"]))

    result: list[DailyCheckTask] = []
    for t in tasks:
        user = users.get(t.assignee_id)
        project_name = projects.get(t.check_project_id) if t.check_project_id else None
        cells: list[DailyCheckCell] = []
        for d in dates:
            hit = None
            if project_name:
                hit = by_full.get((d, t.check_key, project_name))
            if hit is None:
                hit = by_loose.get((d, t.check_key))
            if hit and hit["count"] > 0:
                cells.append(DailyCheckCell(
                    date=d, status="done", menu_name=hit["menu"],
                    row_count=hit["count"], evidence="；".join(hit["evidences"]),
                ))
            else:
                cells.append(DailyCheckCell(date=d, status="todo"))
        result.append(DailyCheckTask(
            id=t.id, title=t.title, project_name=project_name,
            market=t.check_key,
            requester_name=t.requester_name,
            assignee_name=(user.full_name or user.username) if user else t.assignee_name,
            days=cells,
        ))

    return DailyCheckBoard(dates=dates, tasks=result)


@router.get("", response_model=list[TaskOut], summary="任务列表")
def list_tasks(
    db: DbSession,
    _: CurrentUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    status_filter: str | None = Query(None, alias="status", description="按状态筛选"),
    task_type: str | None = Query(None, description="按类型筛选"),
    assignee_id: int | None = Query(None, description="按执行人筛选"),
    keyword: str | None = Query(None, description="标题/正文 模糊搜索"),
) -> list[Task]:
    query = db.query(Task)
    if status_filter:
        query = query.filter(Task.status == status_filter)
    if task_type:
        query = query.filter(Task.task_type == task_type)
    if assignee_id:
        query = query.filter(Task.assignee_id == assignee_id)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(or_(Task.title.like(like), Task.content.like(like)))
    # 截止日近的在前，无截止日的排后面；同级按 id 倒序（新任务在前）
    return (
        # MySQL 不支持 NULLS LAST：用布尔表达式先把无截止日的排到后面
        query.order_by(Task.due_date.is_(None).asc(), Task.due_date.asc(), Task.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED, summary="创建任务")
def create_task(payload: TaskCreate, db: DbSession, current: CurrentUser) -> Task:
    assignee_name = _resolve_assignee_name(db, payload.assignee_id)
    data = payload.model_dump()
    data["assignee_name"] = assignee_name
    data["created_by"] = current.id
    task = Task(**data)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("/{task_id}", response_model=TaskOut, summary="任务详情")
def get_task(task_id: int, db: DbSession, _: CurrentUser) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    return task


@router.patch("/{task_id}", response_model=TaskOut, summary="更新任务")
def update_task(task_id: int, payload: TaskUpdate, db: DbSession, _: CurrentUser) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")

    data = payload.model_dump(exclude_unset=True)
    if "assignee_id" in data and data["assignee_id"] is not None:
        data["assignee_name"] = _resolve_assignee_name(db, data["assignee_id"])
    for key, value in data.items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    return task


@router.post("/{task_id}/toggle", response_model=TaskOut, summary="勾选完成/取消完成")
def toggle_task(task_id: int, db: DbSession, _: CurrentUser) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    task.status = "done" if task.status == "todo" else "todo"
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除任务")
def delete_task(task_id: int, db: DbSession, _: CurrentUser) -> None:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    db.delete(task)
    db.commit()
