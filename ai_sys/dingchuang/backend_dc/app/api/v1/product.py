"""产品管理 API：产品 CRUD（普通/组合）+ 分类（复用新品项目）。

分类说明：
- 产品分类不再单独建表，统一取「新品开发 → 新品项目」，本模块只读不维护；
- 分类的新增 / 改名 / 删除统一在「新品项目」页面操作，两处数据天然同源。

组合产品规则：
- 子品必须是启用的普通产品（禁止组合嵌套）；
- 成本 = Σ(子品成本 × 数量)，后端自动计算，不信任前端；
- price_mode=auto 时售价 = Σ(子品售价 × 数量)，manual 时用传入售价。
"""

from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession, SuperUser
from app.models import NewProductProject, Product, ProductBundleItem, ProductSource
from app.models.product import (
    PRICE_MODE_AUTO,
    PRICE_MODE_MANUAL,
    PRODUCT_STATUS_ACTIVE,
    PRODUCT_TYPE_COMBO,
    PRODUCT_TYPE_NORMAL,
)
from app.models.product_source import PLATFORM_LABELS
from app.schemas.product import (
    BundleItemOut,
    BundleItemPayload,
    CategoryOut,
    ProductCreate,
    ProductOut,
    ProductUpdate,
)
from app.schemas.product_source import (
    ParseRequest,
    ParseResultOut,
    ProductSourceCreate,
    ProductSourceOut,
)
from app.services.product_link import LinkParseError, parse_link

router = APIRouter(tags=["产品管理"])
category_router = APIRouter(prefix="/product-categories", tags=["产品管理"])
source_router = APIRouter(tags=["产品管理"])


# --- 内部工具 -----------------------------------------------------------


def _bundle_item_out(db: DbSession, row: ProductBundleItem) -> BundleItemOut:
    item = row.item
    return BundleItemOut(
        id=row.id,
        combo_id=row.combo_id,
        item_id=row.item_id,
        quantity=row.quantity,
        item_code=item.code if item else None,
        item_name=item.name if item else None,
        item_unit=item.unit if item else None,
        item_price=item.price if item else None,
        item_cost=item.cost if item else None,
    )


def _source_out(row: ProductSource) -> ProductSourceOut:
    data = ProductSourceOut.model_validate(row)
    data.platform_label = PLATFORM_LABELS.get(row.platform, row.platform)
    return data


def _product_out(db: DbSession, product: Product) -> ProductOut:
    data = ProductOut.model_validate(product)
    data.category_name = product.category.name if product.category else None
    data.bundle_items = [_bundle_item_out(db, row) for row in product.bundle_items]
    data.sources = [_source_out(row) for row in product.sources]
    return data


def _validate_bundle_items(
    db: DbSession, combo_id: int | None, items: list[BundleItemPayload]
) -> list[tuple[int, Decimal]]:
    """校验组合明细：子品存在、是启用的普通产品、不重复、不引用自己。"""
    if not items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="组合产品至少需要一个子产品"
        )
    seen: set[int] = set()
    pairs: list[tuple[int, Decimal]] = []
    for payload in items:
        if combo_id is not None and payload.item_id == combo_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="组合产品不能把自己作为子品"
            )
        if payload.item_id in seen:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="子产品重复，请合并数量"
            )
        seen.add(payload.item_id)
        child = db.get(Product, payload.item_id)
        if child is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=f"子产品 {payload.item_id} 不存在"
            )
        if child.product_type != PRODUCT_TYPE_NORMAL:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"子产品 {child.name} 是组合产品，不允许组合嵌套",
            )
        if child.status != PRODUCT_STATUS_ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=f"子产品 {child.name} 已停用"
            )
        pairs.append((payload.item_id, payload.quantity))
    return pairs


def _apply_bundle_items(
    db: DbSession, product: Product, pairs: list[tuple[int, Decimal]]
) -> None:
    """整体替换组合明细，并自动计算成本 / auto 售价。"""
    product.bundle_items.clear()
    db.flush()
    total_cost = Decimal("0")
    total_price = Decimal("0")
    for item_id, quantity in pairs:
        child = db.get(Product, item_id)
        assert child is not None
        product.bundle_items.append(ProductBundleItem(item_id=item_id, quantity=quantity))
        total_cost += child.cost * quantity
        total_price += child.price * quantity
    product.cost = total_cost.quantize(Decimal("0.01"))
    if product.price_mode == PRICE_MODE_AUTO:
        product.price = total_price.quantize(Decimal("0.01"))


def _check_code_unique(db: DbSession, code: str, exclude_id: int | None = None) -> None:
    query = db.query(Product).filter(Product.code == code)
    if exclude_id is not None:
        query = query.filter(Product.id != exclude_id)
    if db.query(query.exists()).scalar():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="产品编码已存在")


def _get_product_or_404(db: DbSession, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="产品不存在")
    return product


# --- 产品分类（= 新品项目，只读） ---------------------------------------


@category_router.get("", response_model=list[CategoryOut], summary="分类列表")
def list_categories(db: DbSession, _: SuperUser) -> list[NewProductProject]:
    """产品分类直接取新品项目，新增/改名/删除请到「新品项目」页面维护。"""
    return db.query(NewProductProject).order_by(NewProductProject.id).all()


# --- 产品 ---------------------------------------------------------------


@router.get("/products", response_model=list[ProductOut], summary="产品列表")
def list_products(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    product_type: str | None = Query(None, description="类型筛选 normal/combo"),
    category_id: int | None = Query(None, description="分类筛选"),
    status_flag: str | None = Query(None, alias="status", description="状态筛选"),
    keyword: str | None = Query(None, description="编码/名称 模糊搜索"),
) -> list[ProductOut]:
    query = db.query(Product)
    if product_type:
        query = query.filter(Product.product_type == product_type)
    if category_id:
        query = query.filter(Product.category_id == category_id)
    if status_flag:
        query = query.filter(Product.status == status_flag)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(or_(Product.code.like(like), Product.name.like(like)))
    rows = (
        query.order_by(Product.product_type, Product.id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_product_out(db, row) for row in rows]


@router.post(
    "/products",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
    summary="新建产品（普通/组合）",
)
def create_product(payload: ProductCreate, db: DbSession, _: SuperUser) -> ProductOut:
    _check_code_unique(db, payload.code)
    if payload.category_id is not None and db.get(NewProductProject, payload.category_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="所属分类不存在")

    product = Product(
        code=payload.code,
        name=payload.name,
        category_id=payload.category_id,
        unit=payload.unit,
        product_type=payload.product_type,
        price=payload.price,
        cost=payload.cost,
        price_mode=payload.price_mode,
        stock_qty=payload.stock_qty,
        safe_stock_qty=payload.safe_stock_qty,
        status=payload.status,
        remark=payload.remark,
    )
    if payload.product_type == PRODUCT_TYPE_COMBO:
        pairs = _validate_bundle_items(db, None, payload.bundle_items)
        db.add(product)
        db.flush()
        _apply_bundle_items(db, product, pairs)
    else:
        db.add(product)

    db.commit()
    db.refresh(product)
    return _product_out(db, product)


@router.get("/products/{product_id}", response_model=ProductOut, summary="产品详情")
def get_product(product_id: int, db: DbSession, _: SuperUser) -> ProductOut:
    return _product_out(db, _get_product_or_404(db, product_id))


@router.patch("/products/{product_id}", response_model=ProductOut, summary="更新产品（含改价）")
def update_product(
    product_id: int, payload: ProductUpdate, db: DbSession, _: SuperUser
) -> ProductOut:
    product = _get_product_or_404(db, product_id)
    data = payload.model_dump(exclude_unset=True)

    new_code = data.get("code")
    if new_code and new_code != product.code:
        _check_code_unique(db, new_code, exclude_id=product.id)
    if "category_id" in data and data["category_id"] is not None:
        if db.get(NewProductProject, data["category_id"]) is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="所属分类不存在")

    replace_items = data.pop("bundle_items", None)
    for key, value in data.items():
        setattr(product, key, value)

    if product.product_type == PRODUCT_TYPE_COMBO:
        if replace_items is not None:
            pairs = _validate_bundle_items(db, product.id, replace_items)
            _apply_bundle_items(db, product, pairs)
        elif product.price_mode == PRICE_MODE_AUTO:
            # 明细没变但切到 auto 定价，也要按当前明细重算售价
            _apply_bundle_items(
                db, product, [(row.item_id, row.quantity) for row in product.bundle_items]
            )
    elif replace_items is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="普通产品没有组合明细"
        )

    db.commit()
    db.refresh(product)
    return _product_out(db, product)


@router.delete(
    "/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除产品"
)
def delete_product(product_id: int, db: DbSession, _: SuperUser) -> None:
    product = _get_product_or_404(db, product_id)
    if product.product_type == PRODUCT_TYPE_NORMAL:
        ref = (
            db.query(ProductBundleItem)
            .filter(ProductBundleItem.item_id == product_id)
            .first()
        )
        if ref is not None:
            combo = db.get(Product, ref.combo_id)
            name = combo.name if combo else str(ref.combo_id)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"该产品被组合产品「{name}」引用，无法删除",
            )
    db.delete(product)
    db.commit()


# --- 线上来源链接 -------------------------------------------------------


def _source_conflict(db: DbSession, platform: str, item_id: str) -> ProductSource | None:
    return (
        db.query(ProductSource)
        .filter(ProductSource.platform == platform, ProductSource.item_id == item_id)
        .first()
    )


@source_router.post(
    "/product-sources/parse",
    response_model=ParseResultOut,
    summary="解析线上商品链接（预览，不落库）",
)
def parse_product_source(
    payload: ParseRequest, db: DbSession, _: SuperUser
) -> ParseResultOut:
    """1688 / 京东会解析出 offerId / skuId 并查重。

    淘宝、天猫、拼多多暂只识别平台、保留原始链接，返回 supported=false 供前端降级展示。
    """
    try:
        parsed = parse_link(payload.text)
    except LinkParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    data = ParseResultOut(
        platform=parsed.platform,
        platform_label=parsed.platform_label,
        item_id=parsed.item_id,
        url=parsed.url,
        raw_text=parsed.raw_text,
        supported=parsed.supported,
        message=parsed.message,
    )
    if not parsed.item_id:
        return data

    conflict = _source_conflict(db, parsed.platform, parsed.item_id)
    if conflict is None:
        return data
    if payload.product_id is not None and conflict.product_id == payload.product_id:
        data.already_attached = True
        return data

    owner = db.get(Product, conflict.product_id)
    data.occupied_by_id = conflict.product_id
    data.occupied_by_code = owner.code if owner else None
    data.occupied_by_name = owner.name if owner else None
    return data


@source_router.post(
    "/products/{product_id}/sources",
    response_model=ProductSourceOut,
    status_code=status.HTTP_201_CREATED,
    summary="给产品挂一条线上来源链接",
)
def add_product_source(
    product_id: int, payload: ProductSourceCreate, db: DbSession, _: SuperUser
) -> ProductSourceOut:
    product = _get_product_or_404(db, product_id)
    try:
        parsed = parse_link(payload.text)
    except LinkParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    if parsed.item_id:
        conflict = _source_conflict(db, parsed.platform, parsed.item_id)
        if conflict is not None:
            if conflict.product_id == product.id:
                return _source_out(conflict)
            owner = db.get(Product, conflict.product_id)
            label = f"{owner.code} {owner.name}" if owner else str(conflict.product_id)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"该链接已属于产品「{label}」",
            )

    row = ProductSource(
        product_id=product.id,
        platform=parsed.platform,
        item_id=parsed.item_id,
        url=parsed.url[:500],
        raw_input=(parsed.raw_text or "")[:500] or None,
        remark=payload.remark,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:  # 并发下唯一索引兜底
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="该链接已被其他产品占用"
        ) from exc
    db.refresh(row)
    return _source_out(row)


@source_router.delete(
    "/products/{product_id}/sources/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="解除产品的来源链接",
)
def delete_product_source(
    product_id: int, source_id: int, db: DbSession, _: SuperUser
) -> None:
    _get_product_or_404(db, product_id)
    row = db.get(ProductSource, source_id)
    if row is None or row.product_id != product_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="来源链接不存在")
    db.delete(row)
    db.commit()
