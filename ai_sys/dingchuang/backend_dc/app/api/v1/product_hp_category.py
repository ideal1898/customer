"""货盘产品分类 API：独立表 basic_product_hp_category 的增删改查。

- 与 /product-categories（产品管理复用新品项目）分属两套数据，互不影响；
- 分类与供应商的关联通过交叉表 basic_product_hp_catgory_supplier 维护，
  新增/编辑分类时传 supplier_ids 即可整体替换关联；
- 删除分类时解绑货盘产品并清掉交叉表关联。
"""

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import DbSession, SuperUser
from app.models import ProductHP, ProductHPCategory, ProductHPCategorySupplier, Supplier
from app.schemas.product_hp_category import (
    ProductHpCategoryCreate,
    ProductHpCategoryOut,
    ProductHpCategoryUpdate,
)

router = APIRouter(prefix="/product-hp-categories", tags=["货盘产品分类"])


def _check_name_unique(db: DbSession, name: str, exclude_id: int | None = None) -> None:
    query = db.query(ProductHPCategory).filter(ProductHPCategory.name == name)
    if exclude_id is not None:
        query = query.filter(ProductHPCategory.id != exclude_id)
    if db.query(query.exists()).scalar():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="分类名称已存在")


def _get_or_404(db: DbSession, category_id: int) -> ProductHPCategory:
    row = db.get(ProductHPCategory, category_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="分类不存在")
    return row


def _validate_suppliers(db: DbSession, supplier_ids: list[int]) -> list[int]:
    """校验供应商存在并去重。"""
    ids = list(dict.fromkeys(supplier_ids))
    if not ids:
        return []
    found = {row[0] for row in db.query(Supplier.id).filter(Supplier.id.in_(ids)).all()}
    if len(found) != len(ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="关联供应商不存在")
    return ids


def _sync_suppliers(db: DbSession, category_id: int, supplier_ids: list[int]) -> None:
    """整体替换分类的供应商关联。"""
    db.query(ProductHPCategorySupplier).filter(
        ProductHPCategorySupplier.category_id == category_id
    ).delete(synchronize_session=False)
    for supplier_id in supplier_ids:
        db.add(
            ProductHPCategorySupplier(category_id=category_id, supplier_id=supplier_id)
        )
    db.flush()


def _out(db: DbSession, row: ProductHPCategory) -> ProductHpCategoryOut:
    data = ProductHpCategoryOut.model_validate(row)
    data.supplier_ids = [
        item[0]
        for item in db.query(ProductHPCategorySupplier.supplier_id)
        .filter(ProductHPCategorySupplier.category_id == row.id)
        .order_by(ProductHPCategorySupplier.id)
        .all()
    ]
    return data


@router.get("", response_model=list[ProductHpCategoryOut], summary="货盘产品分类列表")
def list_product_hp_categories(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    status_flag: str | None = Query(None, alias="status", description="状态筛选"),
    keyword: str | None = Query(None, description="分类名称模糊搜索"),
) -> list[ProductHpCategoryOut]:
    query = db.query(ProductHPCategory)
    if status_flag:
        query = query.filter(ProductHPCategory.status == status_flag)
    if keyword:
        query = query.filter(ProductHPCategory.name.like(f"%{keyword}%"))
    rows = (
        query.order_by(ProductHPCategory.sort, ProductHPCategory.id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_out(db, row) for row in rows]


@router.post(
    "",
    response_model=ProductHpCategoryOut,
    status_code=status.HTTP_201_CREATED,
    summary="新建货盘产品分类",
)
def create_product_hp_category(
    payload: ProductHpCategoryCreate, db: DbSession, _: SuperUser
) -> ProductHpCategoryOut:
    _check_name_unique(db, payload.name)
    supplier_ids = _validate_suppliers(db, payload.supplier_ids)
    row = ProductHPCategory(**payload.model_dump(exclude={"supplier_ids"}))
    db.add(row)
    db.flush()
    _sync_suppliers(db, row.id, supplier_ids)
    db.commit()
    db.refresh(row)
    return _out(db, row)


@router.get("/{category_id}", response_model=ProductHpCategoryOut, summary="货盘产品分类详情")
def get_product_hp_category(
    category_id: int, db: DbSession, _: SuperUser
) -> ProductHpCategoryOut:
    return _out(db, _get_or_404(db, category_id))


@router.patch("/{category_id}", response_model=ProductHpCategoryOut, summary="更新货盘产品分类")
def update_product_hp_category(
    category_id: int, payload: ProductHpCategoryUpdate, db: DbSession, _: SuperUser
) -> ProductHpCategoryOut:
    row = _get_or_404(db, category_id)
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


@router.delete(
    "/{category_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除货盘产品分类"
)
def delete_product_hp_category(category_id: int, db: DbSession, _: SuperUser) -> None:
    row = _get_or_404(db, category_id)
    # 先解绑引用与交叉关联，数据库外键的 ON DELETE SET NULL / CASCADE 兜底
    db.query(ProductHP).filter(ProductHP.category_id == category_id).update(
        {ProductHP.category_id: None}, synchronize_session=False
    )
    db.query(ProductHPCategorySupplier).filter(
        ProductHPCategorySupplier.category_id == category_id
    ).delete(synchronize_session=False)
    db.delete(row)
    db.commit()
