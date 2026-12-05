"""货盘产品「系列 / 分组」档案 API。

两套维度结构与「产品类别」对称：档案表 + 供应商交叉表，
新增/编辑传 supplier_ids 整体替换关联，删除时解绑引用与交叉关联。
路由：/product-hp-series、/product-hp-groups。
"""

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import DbSession, SuperUser
from app.models import (
    ProductHP,
    ProductHPGroup,
    ProductHPGroupSupplier,
    ProductHPSeries,
    ProductHPSeriesSupplier,
    Supplier,
)
from app.schemas.product_hp_dim import (
    ProductHpDimCreate,
    ProductHpDimOut,
    ProductHpDimUpdate,
)

router = APIRouter(tags=["货盘产品系列与分组"])

# (路由前缀, 档案模型, 交叉表模型, 主表外键列名, 中文名)
DIMS = {
    "series": (
        "/product-hp-series", ProductHPSeries, ProductHPSeriesSupplier, "series_id", "系列"
    ),
    "group": (
        "/product-hp-groups", ProductHPGroup, ProductHPGroupSupplier, "group_id", "分组"
    ),
}


def _spec(dim: str):
    return DIMS[dim]


def _build_routes(dim: str) -> APIRouter:
    _, model, cross, fk_field, label = _spec(dim)
    sub = APIRouter()

    def _check_name_unique(db: DbSession, name: str, exclude_id: int | None = None) -> None:
        query = db.query(model).filter(model.name == name)
        if exclude_id is not None:
            query = query.filter(model.id != exclude_id)
        if db.query(query.exists()).scalar():
            raise HTTPException(status_code=409, detail=f"{label}名称已存在")

    def _get_or_404(db: DbSession, row_id: int):
        row = db.get(model, row_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"{label}不存在")
        return row

    def _validate_suppliers(db: DbSession, ids: list[int]) -> list[int]:
        ids = list(dict.fromkeys(ids))
        if not ids:
            return []
        found = {r[0] for r in db.query(Supplier.id).filter(Supplier.id.in_(ids)).all()}
        if len(found) != len(ids):
            raise HTTPException(status_code=400, detail="关联供应商不存在")
        return ids

    def _sync_suppliers(db: DbSession, row_id: int, ids: list[int]) -> None:
        id_field = f"{dim}_id"
        db.query(cross).filter(getattr(cross, id_field) == row_id).delete(
            synchronize_session=False
        )
        for supplier_id in ids:
            db.add(cross(**{id_field: row_id, "supplier_id": supplier_id}))
        db.flush()

    def _out(db: DbSession, row) -> ProductHpDimOut:
        data = ProductHpDimOut.model_validate(row)
        id_field = f"{dim}_id"
        data.supplier_ids = [
            r[0]
            for r in db.query(cross.supplier_id)
            .filter(getattr(cross, id_field) == row.id)
            .order_by(cross.id)
            .all()
        ]
        return data

    @sub.get("", response_model=list[ProductHpDimOut], summary=f"货盘产品{label}列表")
    def list_rows(
        db: DbSession,
        _: SuperUser,
        skip: int = Query(0, ge=0),
        limit: int = Query(200, ge=1, le=1000),
        status_flag: str | None = Query(None, alias="status"),
        keyword: str | None = Query(None),
    ) -> list[ProductHpDimOut]:
        query = db.query(model)
        if status_flag:
            query = query.filter(model.status == status_flag)
        if keyword:
            query = query.filter(model.name.like(f"%{keyword}%"))
        rows = query.order_by(model.sort, model.id).offset(skip).limit(limit).all()
        return [_out(db, row) for row in rows]

    @sub.post(
        "", response_model=ProductHpDimOut, status_code=status.HTTP_201_CREATED,
        summary=f"新建货盘产品{label}",
    )
    def create_row(payload: ProductHpDimCreate, db: DbSession, _: SuperUser) -> ProductHpDimOut:
        _check_name_unique(db, payload.name)
        ids = _validate_suppliers(db, payload.supplier_ids)
        row = model(**payload.model_dump(exclude={"supplier_ids"}))
        db.add(row)
        db.flush()
        _sync_suppliers(db, row.id, ids)
        db.commit()
        db.refresh(row)
        return _out(db, row)

    @sub.get("/{row_id}", response_model=ProductHpDimOut, summary=f"货盘产品{label}详情")
    def get_row(row_id: int, db: DbSession, _: SuperUser) -> ProductHpDimOut:
        return _out(db, _get_or_404(db, row_id))

    @sub.patch("/{row_id}", response_model=ProductHpDimOut, summary=f"更新货盘产品{label}")
    def update_row(
        row_id: int, payload: ProductHpDimUpdate, db: DbSession, _: SuperUser
    ) -> ProductHpDimOut:
        row = _get_or_404(db, row_id)
        data = payload.model_dump(exclude_unset=True)
        supplier_ids = data.pop("supplier_ids", None)
        new_name = data.get("name")
        if new_name and new_name != row.name:
            _check_name_unique(db, new_name, exclude_id=row.id)
        for key, value in data.items():
            setattr(row, key, value)
        if supplier_ids is not None:
            _sync_suppliers(db, row.id, _validate_suppliers(db, supplier_ids))
        db.commit()
        db.refresh(row)
        return _out(db, row)

    @sub.delete(
        "/{row_id}", status_code=status.HTTP_204_NO_CONTENT, summary=f"删除货盘产品{label}"
    )
    def delete_row(row_id: int, db: DbSession, _: SuperUser) -> None:
        row = _get_or_404(db, row_id)
        db.query(ProductHP).filter(getattr(ProductHP, fk_field) == row_id).update(
            {getattr(ProductHP, fk_field): None}, synchronize_session=False
        )
        id_field = f"{dim}_id"
        db.query(cross).filter(getattr(cross, id_field) == row_id).delete(
            synchronize_session=False
        )
        db.delete(row)
        db.commit()

    return sub


for _dim in ("series", "group"):
    _prefix = _spec(_dim)[0]
    router.include_router(_build_routes(_dim), prefix=_prefix)
