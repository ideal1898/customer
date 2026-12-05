"""店铺规划 API：品牌信息 + 产品分类关联（账号类型在店铺主表字段上维护）。

品牌来自 basic_brands（商标库），产品分类来自 pro_dev_projects（新品项目分类树）。
规划明细表：basic_shop_plan_items（一行 = 品牌 + 父级分类）；旧关联表 basic_shop_brands /
basic_shop_product_categories 及对应接口保留兼容，供历史数据与其他页面使用。
"""

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_, select

from app.api.deps import DbSession, SuperUser
from app.models import (
    Brand,
    NewProductProject,
    Shop,
    ShopBrand,
    ShopPlanItem,
    ShopProductCategory,
)
from app.schemas.shop import (
    NavAccountType,
    NavBrand,
    NavCategory,
    NavTreeOut,
    PlanBrandOut,
    PlanCategoryOut,
    PlanItemIn,
    PlanItemOut,
    PlanPairIn,
    ShopPlanItemsOut,
    ShopPlanOut,
)

ACCOUNT_TYPE_NAMES = ("主店铺", "分销店铺", "测评店铺")

router = APIRouter(prefix="/shop-planning", tags=["店铺管理-店铺规划"])


def _get_shop_or_404(db: DbSession, shop_id: int) -> Shop:
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=404, detail="店铺不存在")
    return shop


def _brand_out(b: Brand) -> PlanBrandOut:
    return PlanBrandOut(
        id=b.id,
        name=b.name,
        jurisdiction=b.jurisdiction,
        registration_no=b.registration_no,
        nice_classes=b.nice_classes,
        owner_name=b.owner_name,
        status_text=b.status_text,
        status_live=b.status_live,
        expiry_date=b.expiry_date,
        code=b.code,
        sort=b.sort or 0,
        status=b.status or "active",
    )


def _category_out(c: NewProductProject, parent_names: dict[int, str]) -> PlanCategoryOut:
    return PlanCategoryOut(
        id=c.id,
        name=c.name,
        parent_id=c.parent_id,
        parent_name=parent_names.get(c.parent_id) if c.parent_id else None,
        level=c.level or 1,
        sub_type=c.sub_type,
        sort=c.sort or 0,
        status=c.status or "draft",
        remark=c.remark,
    )


def _load_plan(db: DbSession, shop: Shop) -> ShopPlanOut:
    brands = db.execute(
        select(Brand)
        .join(ShopBrand, ShopBrand.brand_id == Brand.id)
        .where(ShopBrand.shop_id == shop.id)
        .order_by(ShopBrand.id)
    ).scalars().all()
    cats = db.execute(
        select(NewProductProject)
        .join(ShopProductCategory, ShopProductCategory.category_id == NewProductProject.id)
        .where(ShopProductCategory.shop_id == shop.id)
        .order_by(ShopProductCategory.id)
    ).scalars().all()
    parent_ids = {c.parent_id for c in cats if c.parent_id}
    parent_names: dict[int, str] = {}
    if parent_ids:
        parent_names = {
            p.id: p.name
            for p in db.query(NewProductProject)
            .filter(NewProductProject.id.in_(parent_ids))
            .all()
        }
    return ShopPlanOut(
        account_type=shop.account_type or "主店铺",
        brands=[_brand_out(b) for b in brands],
        categories=[_category_out(c, parent_names) for c in cats],
    )


@router.get("/nav-tree", response_model=NavTreeOut, summary="店铺管理-侧边栏三级导航树")
def get_nav_tree(db: DbSession, _: SuperUser) -> NavTreeOut:
    """产品分类 → 品牌 → 账号类型三级树，每个节点带对应店铺 ID 集合。

    基于规划明细表 basic_shop_plan_items（一行 = 店铺+品牌+父级分类）推导：
    - 分类节点：该分类下所有规划记录涉及的店铺
    - 品牌节点：该分类+品牌配对涉及的店铺
    - 账号类型节点：上述店铺中账号类型匹配的店铺（固定三类，含 0）
    """
    shops = db.query(Shop).order_by(Shop.id).all()
    all_shop_ids = [s.id for s in shops]
    account_of = {s.id: (s.account_type or "主店铺") for s in shops}

    parent_cats = (
        db.query(NewProductProject)
        .filter(or_(NewProductProject.level == 1, NewProductProject.level.is_(None)))
        .order_by(NewProductProject.sort, NewProductProject.id)
        .all()
    )
    brands = {b.id: b for b in db.query(Brand).order_by(Brand.sort, Brand.id).all()}

    links = db.query(ShopPlanItem).all()
    # category_id -> brand_id -> set(shop_id)
    by_cat_brand: dict[int, dict[int, set[int]]] = {}
    cat_shop_ids: dict[int, set[int]] = {}
    for link in links:
        by_cat_brand.setdefault(link.category_id, {}).setdefault(link.brand_id, set()).add(
            link.shop_id
        )
        cat_shop_ids.setdefault(link.category_id, set()).add(link.shop_id)

    categories: list[NavCategory] = []
    for cat in parent_cats:
        cat_ids = cat_shop_ids.get(cat.id)
        if not cat_ids:
            continue  # 仅展示已有规划的分类（与 demo 一致）
        brands_out: list[NavBrand] = []
        for brand_id, shop_id_set in by_cat_brand.get(cat.id, {}).items():
            brand = brands.get(brand_id)
            if brand is None:
                continue
            types_out: list[NavAccountType] = []
            for type_name in ACCOUNT_TYPE_NAMES:
                ids = [sid for sid in shop_id_set if account_of.get(sid) == type_name]
                types_out.append(NavAccountType(name=type_name, count=len(ids), shop_ids=ids))
            brands_out.append(
                NavBrand(
                    id=brand.id,
                    name=brand.name,
                    count=len(shop_id_set),
                    shop_ids=sorted(shop_id_set),
                    account_types=types_out,
                )
            )
        categories.append(
            NavCategory(
                id=cat.id,
                name=cat.name,
                count=len(cat_ids),
                shop_ids=sorted(cat_ids),
                brands=brands_out,
            )
        )
    return NavTreeOut(all_shop_ids=all_shop_ids, categories=categories)


@router.get("/brand-options", response_model=list[PlanBrandOut], summary="店铺规划-可选品牌")
def list_brand_options(
    db: DbSession,
    _: SuperUser,
    keyword: str | None = Query(None, description="品牌名称关键字"),
    limit: int = Query(500, ge=1, le=1000),
) -> list[PlanBrandOut]:
    query = db.query(Brand)
    if keyword:
        query = query.filter(Brand.name.like(f"%{keyword}%"))
    return [_brand_out(b) for b in query.order_by(Brand.id).limit(limit).all()]


@router.get("/category-options", response_model=list[PlanCategoryOut], summary="店铺规划-可选产品分类")
def list_category_options(
    db: DbSession,
    _: SuperUser,
) -> list[PlanCategoryOut]:
    cats = (
        db.query(NewProductProject)
        .filter(or_(NewProductProject.level == 1, NewProductProject.level.is_(None)))
        .order_by(NewProductProject.id)
        .limit(1000)
        .all()
    )
    names = {c.id: c.name for c in cats}
    return [_category_out(c, names) for c in cats]


@router.get("/{shop_id}/plan", response_model=ShopPlanOut, summary="店铺规划详情")
def get_shop_plan(shop_id: int, db: DbSession, _: SuperUser) -> ShopPlanOut:
    return _load_plan(db, _get_shop_or_404(db, shop_id))


@router.post(
    "/{shop_id}/brands",
    response_model=ShopPlanOut,
    status_code=status.HTTP_201_CREATED,
    summary="关联品牌到店铺",
)
def add_shop_brand(shop_id: int, payload: PlanItemIn, db: DbSession, _: SuperUser) -> ShopPlanOut:
    shop = _get_shop_or_404(db, shop_id)
    if db.get(Brand, payload.id) is None:
        raise HTTPException(status_code=404, detail="品牌不存在")
    exists = db.execute(
        select(ShopBrand).where(ShopBrand.shop_id == shop_id, ShopBrand.brand_id == payload.id)
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="该品牌已关联到当前店铺")
    db.add(ShopBrand(shop_id=shop_id, brand_id=payload.id))
    db.commit()
    return _load_plan(db, shop)


@router.delete("/{shop_id}/brands/{brand_id}", response_model=ShopPlanOut, summary="取消店铺品牌关联")
def remove_shop_brand(shop_id: int, brand_id: int, db: DbSession, _: SuperUser) -> ShopPlanOut:
    shop = _get_shop_or_404(db, shop_id)
    link = db.execute(
        select(ShopBrand).where(ShopBrand.shop_id == shop_id, ShopBrand.brand_id == brand_id)
    ).scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=404, detail="关联记录不存在")
    db.delete(link)
    db.commit()
    return _load_plan(db, shop)


@router.post(
    "/{shop_id}/categories",
    response_model=ShopPlanOut,
    status_code=status.HTTP_201_CREATED,
    summary="添加产品分类到店铺规划",
)
def add_shop_category(shop_id: int, payload: PlanItemIn, db: DbSession, _: SuperUser) -> ShopPlanOut:
    shop = _get_shop_or_404(db, shop_id)
    if db.get(NewProductProject, payload.id) is None:
        raise HTTPException(status_code=404, detail="产品分类不存在")
    exists = db.execute(
        select(ShopProductCategory).where(
            ShopProductCategory.shop_id == shop_id, ShopProductCategory.category_id == payload.id
        )
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="该分类已在当前店铺规划中")
    db.add(ShopProductCategory(shop_id=shop_id, category_id=payload.id))
    db.commit()
    return _load_plan(db, shop)


@router.delete(
    "/{shop_id}/categories/{category_id}",
    response_model=ShopPlanOut,
    summary="从店铺规划移除产品分类",
)
def remove_shop_category(
    shop_id: int, category_id: int, db: DbSession, _: SuperUser
) -> ShopPlanOut:
    shop = _get_shop_or_404(db, shop_id)
    link = db.execute(
        select(ShopProductCategory).where(
            ShopProductCategory.shop_id == shop_id,
            ShopProductCategory.category_id == category_id,
        )
    ).scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=404, detail="关联记录不存在")
    db.delete(link)
    db.commit()
    return _load_plan(db, shop)


# ---- 合并明细表：一行 = 品牌 + 父级分类 --------------------------------

def _load_plan_items(db: DbSession, shop: Shop) -> ShopPlanItemsOut:
    links = db.execute(
        select(ShopPlanItem).where(ShopPlanItem.shop_id == shop.id).order_by(ShopPlanItem.id)
    ).scalars().all()
    items: list[PlanItemOut] = []
    for link in links:
        brand = db.get(Brand, link.brand_id)
        cat = db.get(NewProductProject, link.category_id)
        if brand is None or cat is None:
            continue
        items.append(
            PlanItemOut(id=link.id, brand=_brand_out(brand), category=_category_out(cat, {}))
        )
    return ShopPlanItemsOut(account_type=shop.account_type or "主店铺", items=items)


@router.get("/{shop_id}/items", response_model=ShopPlanItemsOut, summary="店铺规划明细列表")
def list_shop_plan_items(shop_id: int, db: DbSession, _: SuperUser) -> ShopPlanItemsOut:
    return _load_plan_items(db, _get_shop_or_404(db, shop_id))


@router.post(
    "/{shop_id}/items",
    response_model=ShopPlanItemsOut,
    status_code=status.HTTP_201_CREATED,
    summary="新增规划明细（品牌 + 父级分类）",
)
def add_shop_plan_item(
    shop_id: int, payload: PlanPairIn, db: DbSession, _: SuperUser
) -> ShopPlanItemsOut:
    shop = _get_shop_or_404(db, shop_id)
    if db.get(Brand, payload.brand_id) is None:
        raise HTTPException(status_code=404, detail="品牌不存在")
    cat = db.get(NewProductProject, payload.category_id)
    if cat is None:
        raise HTTPException(status_code=404, detail="产品分类不存在")
    if (cat.level or 1) != 1:
        raise HTTPException(status_code=400, detail="产品分类只能选择父级（L1）")
    exists = db.execute(
        select(ShopPlanItem).where(
            ShopPlanItem.shop_id == shop_id,
            ShopPlanItem.brand_id == payload.brand_id,
            ShopPlanItem.category_id == payload.category_id,
        )
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="该规划已存在")
    db.add(
        ShopPlanItem(
            shop_id=shop_id, brand_id=payload.brand_id, category_id=payload.category_id
        )
    )
    db.commit()
    return _load_plan_items(db, shop)


@router.delete(
    "/{shop_id}/items/{item_id}",
    response_model=ShopPlanItemsOut,
    summary="移除一条规划明细",
)
def remove_shop_plan_item(
    shop_id: int, item_id: int, db: DbSession, _: SuperUser
) -> ShopPlanItemsOut:
    shop = _get_shop_or_404(db, shop_id)
    link = db.execute(
        select(ShopPlanItem).where(ShopPlanItem.shop_id == shop_id, ShopPlanItem.id == item_id)
    ).scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=404, detail="规划记录不存在")
    db.delete(link)
    db.commit()
    return _load_plan_items(db, shop)
