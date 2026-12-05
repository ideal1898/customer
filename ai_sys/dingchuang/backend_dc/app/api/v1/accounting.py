from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import text

from app.api.deps import CurrentUser, DbSession
from app.models import AccountingSubject, AuxiliaryArchive, AuxiliaryDimension, SubjectAuxiliary
from app.schemas.accounting import (
    AccountingSubjectCreate,
    AccountingSubjectOut,
    AccountingSubjectUpdate,
    AuxiliaryDimensionCreate,
    AuxiliaryDimensionOut,
    AuxiliaryDimensionUpdate,
)

subjects_router = APIRouter(prefix="/finance/accounting-subjects", tags=["财务管理-会计科目"])
dimensions_router = APIRouter(prefix="/finance/auxiliary-dimensions", tags=["财务管理-辅助核算"])


# --- 会计科目 -----------------------------------------------------------


def _aux_codes(db, subject_id: int) -> list[str]:
    rows = (
        db.query(AuxiliaryDimension.code)
        .join(SubjectAuxiliary, SubjectAuxiliary.dimension_id == AuxiliaryDimension.id)
        .filter(SubjectAuxiliary.subject_id == subject_id)
        .order_by(AuxiliaryDimension.sort_order, AuxiliaryDimension.id)
        .all()
    )
    return [r[0] for r in rows]


def _refresh_leaf(db, subject_id: int | None) -> None:
    """按是否有子科目维护 is_leaf 标记。"""
    if subject_id is None:
        return
    item = db.get(AccountingSubject, subject_id)
    if item is None:
        return
    item.is_leaf = (
        db.query(AccountingSubject)
        .filter(AccountingSubject.parent_id == subject_id)
        .first()
        is None
    )


def _sync_auxiliaries(db, subject_id: int, codes: list[str]) -> None:
    if codes:
        dims = db.query(AuxiliaryDimension).filter(AuxiliaryDimension.code.in_(codes)).all()
        found = {d.code for d in dims}
        missing = sorted(set(codes) - found)
        if missing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"辅助核算维度不存在：{', '.join(missing)}",
            )
    db.query(SubjectAuxiliary).filter(SubjectAuxiliary.subject_id == subject_id).delete()
    if codes:
        by_code = {
            d.code: d.id
            for d in db.query(AuxiliaryDimension).filter(AuxiliaryDimension.code.in_(codes)).all()
        }
        for code in codes:
            db.add(SubjectAuxiliary(subject_id=subject_id, dimension_id=by_code[code]))


def _check_parent(db, parent_id: int | None, self_id: int | None = None) -> None:
    """上级必须存在；更新时不得把自己挂到自己的子孙上。"""
    if parent_id is None:
        return
    if self_id is not None and parent_id == self_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上级科目不能是自己")
    cur: int | None = parent_id
    seen: set[int] = set()
    while cur is not None and cur not in seen:
        if self_id is not None and cur == self_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="不能把科目挂到自己的下级上"
            )
        seen.add(cur)
        parent = db.get(AccountingSubject, cur)
        if parent is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="上级科目不存在")
        cur = parent.parent_id


@subjects_router.get(
    "", response_model=list[AccountingSubjectOut], summary="科目列表（扁平，前端组树）"
)
def list_subjects(
    db: DbSession, _: CurrentUser, keyword: str | None = None, is_active: bool | None = None
) -> list[AccountingSubjectOut]:
    query = db.query(AccountingSubject).order_by(AccountingSubject.code)
    if keyword:
        kw = f"%{keyword}%"
        query = query.filter(AccountingSubject.code.like(kw) | AccountingSubject.name.like(kw))
    if is_active is not None:
        query = query.filter(AccountingSubject.is_active == is_active)
    subjects = query.all()
    return [
        AccountingSubjectOut(auxiliary_codes=_aux_codes(db, s.id), **{
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "category": s.category,
            "direction": s.direction,
            "parent_id": s.parent_id,
            "is_leaf": s.is_leaf,
            "is_active": s.is_active,
            "remark": s.remark,
            "created_at": s.created_at,
            "updated_at": s.updated_at,
        })
        for s in subjects
    ]


@subjects_router.get("/{subject_id}", response_model=AccountingSubjectOut, summary="科目详情")
def get_subject(subject_id: int, db: DbSession, _: CurrentUser) -> AccountingSubjectOut:
    subject = db.get(AccountingSubject, subject_id)
    if subject is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="科目不存在")
    return AccountingSubjectOut(
        auxiliary_codes=_aux_codes(db, subject.id),
        **{
            "id": subject.id,
            "code": subject.code,
            "name": subject.name,
            "category": subject.category,
            "direction": subject.direction,
            "parent_id": subject.parent_id,
            "is_leaf": subject.is_leaf,
            "is_active": subject.is_active,
            "remark": subject.remark,
            "created_at": subject.created_at,
            "updated_at": subject.updated_at,
        },
    )


@subjects_router.post(
    "",
    response_model=AccountingSubjectOut,
    status_code=status.HTTP_201_CREATED,
    summary="创建科目",
)
def create_subject(
    payload: AccountingSubjectCreate, db: DbSession, _: CurrentUser
) -> AccountingSubjectOut:
    exists = db.query(AccountingSubject).filter(AccountingSubject.code == payload.code).first()
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="科目编码已存在")
    _check_parent(db, payload.parent_id)

    subject = AccountingSubject(
        code=payload.code,
        name=payload.name,
        category=payload.category,
        direction=payload.direction,
        parent_id=payload.parent_id,
        is_active=payload.is_active,
        remark=payload.remark,
        is_leaf=True,
    )
    db.add(subject)
    db.flush()
    _sync_auxiliaries(db, subject.id, payload.auxiliary_codes)
    _refresh_leaf(db, subject.parent_id)
    db.commit()
    db.refresh(subject)
    return AccountingSubjectOut(auxiliary_codes=_aux_codes(db, subject.id), **{
        "id": subject.id,
        "code": subject.code,
        "name": subject.name,
        "category": subject.category,
        "direction": subject.direction,
        "parent_id": subject.parent_id,
        "is_leaf": subject.is_leaf,
        "is_active": subject.is_active,
        "remark": subject.remark,
        "created_at": subject.created_at,
        "updated_at": subject.updated_at,
    })


@subjects_router.patch("/{subject_id}", response_model=AccountingSubjectOut, summary="更新科目")
def update_subject(
    subject_id: int, payload: AccountingSubjectUpdate, db: DbSession, _: CurrentUser
) -> AccountingSubjectOut:
    subject = db.get(AccountingSubject, subject_id)
    if subject is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="科目不存在")
    data = payload.model_dump(exclude_unset=True)

    if "code" in data and data["code"] != subject.code:
        exists = (
            db.query(AccountingSubject).filter(AccountingSubject.code == data["code"]).first()
        )
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="科目编码已存在")

    if "parent_id" in data and data["parent_id"] != subject.parent_id:
        old_parent = subject.parent_id
        _check_parent(db, data["parent_id"], self_id=subject_id)
        subject.parent_id = data["parent_id"]
        db.flush()
        _refresh_leaf(db, old_parent)
        _refresh_leaf(db, data["parent_id"])

    if "auxiliary_codes" in data and data["auxiliary_codes"] is not None:
        _sync_auxiliaries(db, subject.id, data["auxiliary_codes"])

    for key in ("code", "name", "category", "direction", "is_active", "remark"):
        if key in data:
            setattr(subject, key, data[key])

    db.commit()
    db.refresh(subject)
    return AccountingSubjectOut(auxiliary_codes=_aux_codes(db, subject.id), **{
        "id": subject.id,
        "code": subject.code,
        "name": subject.name,
        "category": subject.category,
        "direction": subject.direction,
        "parent_id": subject.parent_id,
        "is_leaf": subject.is_leaf,
        "is_active": subject.is_active,
        "remark": subject.remark,
        "created_at": subject.created_at,
        "updated_at": subject.updated_at,
    })


@subjects_router.delete(
    "/{subject_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除科目"
)
def delete_subject(subject_id: int, db: DbSession, _: CurrentUser) -> Response:
    subject = db.get(AccountingSubject, subject_id)
    if subject is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="科目不存在")
    if (
        db.query(AccountingSubject)
        .filter(AccountingSubject.parent_id == subject_id)
        .first()
        is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="存在下级科目，请先删除下级"
        )
    parent_id = subject.parent_id
    db.query(SubjectAuxiliary).filter(SubjectAuxiliary.subject_id == subject_id).delete()
    db.delete(subject)
    db.flush()
    _refresh_leaf(db, parent_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 辅助核算维度 -------------------------------------------------------

# 维度编码 → (档案表, 编码列, 名称列, 是否有 is_active 字段)
# 客户维度没有独立业务档案表，走 auxiliary_archives 通用档案。
DIMENSION_ARCHIVE_SOURCES: dict[str, tuple[str, str, str, bool]] = {
    "customer": ("auxiliary_archives", "ref_code", "ref_name", True),
    "supplier": ("basic_suppliers", "code", "name", True),
    "department": ("sys_departments", "code", "name", True),
    "shop": ("basic_shops", "shop_code", "shop_name", False),
    "brand": ("basic_brands", "CAST(id AS CHAR)", "name", False),
    # 产品分类口径 = 新品项目（pro_dev_projects），与采购单/新品项目模块一致；
    # 全部显示（含一级项目与二级子项目），无 is_active 字段故末位为 False。
    "product_category": ("pro_dev_projects", "CAST(id AS CHAR)", "name", False),
    # 资金账号：账号编号为空时用 ID 兜底，只列启用账户
    "fund_account": (
        "finance_fund_accounts",
        "COALESCE(account_no, CAST(id AS CHAR))",
        "account_name",
        True,
    ),
    # 员工：取系统账号档案（含 admin 超级管理员），只列启用账号
    "employee": ("sys_users", "username", "full_name", True),
}


@dimensions_router.get(
    "/{code}/archives", summary="维度档案搜索（凭证辅助核算选值用）"
)
def search_dimension_archives(
    code: str,
    db: DbSession,
    _: CurrentUser,
    keyword: str | None = None,
    limit: int = Query(default=30, ge=1, le=100),
) -> list[dict]:
    """按维度编码从对应业务档案表搜索，返回 id/code/name 三元组。"""
    src = DIMENSION_ARCHIVE_SOURCES.get(code)
    if not src:
        return []
    table, code_col, name_col, has_active = src
    # 表名和列名均来自服务端常量映射，不接收用户输入；keyword 走参数绑定。
    sql = f"SELECT id, {code_col} AS ref_code, {name_col} AS ref_name FROM {table} WHERE 1=1"
    params: dict = {}
    if has_active:
        sql += " AND is_active = 1"
    if keyword and keyword.strip():
        sql += f" AND ({name_col} LIKE :kw OR {code_col} LIKE :kw)"
        params["kw"] = f"%{keyword.strip()}%"
    sql += " ORDER BY id LIMIT :lim"
    params["lim"] = limit
    rows = db.execute(text(sql), params).all()
    return [
        {
            "id": int(r[0]),
            "code": str(r[1] or r[0]),
            "name": str(r[2] or ""),
        }
        for r in rows
        if r[2]
    ]


@dimensions_router.get(
    "", response_model=list[AuxiliaryDimensionOut], summary="辅助核算维度列表"
)
def list_dimensions(
    db: DbSession, _: CurrentUser, is_active: bool | None = None
) -> list[AuxiliaryDimension]:
    query = db.query(AuxiliaryDimension).order_by(
        AuxiliaryDimension.sort_order, AuxiliaryDimension.id
    )
    if is_active is not None:
        query = query.filter(AuxiliaryDimension.is_active == is_active)
    return query.all()


@dimensions_router.get("/{dimension_id}", response_model=AuxiliaryDimensionOut, summary="维度详情")
def get_dimension(dimension_id: int, db: DbSession, _: CurrentUser) -> AuxiliaryDimension:
    item = db.get(AuxiliaryDimension, dimension_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="辅助核算维度不存在")
    return item


@dimensions_router.post(
    "",
    response_model=AuxiliaryDimensionOut,
    status_code=status.HTTP_201_CREATED,
    summary="创建维度",
)
def create_dimension(
    payload: AuxiliaryDimensionCreate, db: DbSession, _: CurrentUser
) -> AuxiliaryDimension:
    exists = (
        db.query(AuxiliaryDimension).filter(AuxiliaryDimension.code == payload.code).first()
    )
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="维度编码已存在")
    item = AuxiliaryDimension(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@dimensions_router.patch("/{dimension_id}", response_model=AuxiliaryDimensionOut, summary="更新维度")
def update_dimension(
    dimension_id: int, payload: AuxiliaryDimensionUpdate, db: DbSession, _: CurrentUser
) -> AuxiliaryDimension:
    item = db.get(AuxiliaryDimension, dimension_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="辅助核算维度不存在")
    data = payload.model_dump(exclude_unset=True)
    if "code" in data and data["code"] != item.code:
        exists = (
            db.query(AuxiliaryDimension).filter(AuxiliaryDimension.code == data["code"]).first()
        )
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="维度编码已存在")
    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@dimensions_router.delete(
    "/{dimension_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除维度"
)
def delete_dimension(dimension_id: int, db: DbSession, _: CurrentUser) -> Response:
    item = db.get(AuxiliaryDimension, dimension_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="辅助核算维度不存在")
    # 删除维度时同步清理科目上的启用关系
    db.query(SubjectAuxiliary).filter(SubjectAuxiliary.dimension_id == dimension_id).delete()
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
