"""仓库单据 API：9 类单据共用。

统一动作：
- 创建/编辑/删除（仅草稿）
- 审核（按单据类型过账到库存）
- 作废（已审核单据按流水反向冲销）
- 选项接口：可收货的采购订单、可质检的收货单
"""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_, select

from app.api.deps import CurrentUser, DbSession
from app.models.product import Product
from app.models.purchase import PurchaseOrder
from app.models.warehouse import (
    MOVEMENT_OTHER_IN,
    MOVEMENT_OTHER_OUT,
    MOVEMENT_PURCHASE_IN,
    MOVEMENT_REMOVAL_IN,
    MOVEMENT_RETURN_IN,
    MOVEMENT_SALE_OUT,
    MOVEMENT_STOCKING_IN,
    MOVEMENT_STOCKING_OUT,
    MOVEMENT_TRANSFER_IN,
    MOVEMENT_TRANSFER_OUT,
)
from app.models.warehouse_doc import (
    DOC_TYPE_META,
    DOC_TYPES_WITH_ACTUAL,
    DOC_TYPES_WITH_QUALITY,
    DOC_TYPES_WITH_TARGET,
    WarehouseDocument,
    WarehouseDocumentItem,
)
from app.schemas.warehouse_doc import (
    DocIn,
    DocItemOut,
    DocOut,
    DocUpdate,
    PoOption,
    PoOptionItem,
)
from app.services import stock

router = APIRouter(prefix="/warehouse/docs", tags=["仓库-单据"])

ZERO = Decimal("0")


# --- 工具 ----------------------------------------------------------------


def _gen_doc_no(db, doc_type: str) -> str:
    prefix = DOC_TYPE_META[doc_type][1]
    head = f"{prefix}{date.today():%Y%m%d}"
    seq = (
        db.scalar(
            select(func.count())
            .select_from(WarehouseDocument)
            .where(WarehouseDocument.doc_no.like(f"{head}%"))
        )
        or 0
    )
    for _ in range(100):
        seq += 1
        no = f"{head}{seq:04d}"
        if not db.scalar(select(func.count()).select_from(WarehouseDocument).where(WarehouseDocument.doc_no == no)):
            return no
    raise HTTPException(status_code=500, detail="单号生成失败，请重试")


def _item_out(item: WarehouseDocumentItem) -> DocItemOut:
    data = DocItemOut.model_validate(item)
    data.product_code = item.product.code if item.product else None
    data.product_name = item.product.name if item.product else None
    data.unit = item.product.unit if item.product else None
    return data


def _doc_out(doc: WarehouseDocument) -> DocOut:
    data = DocOut.model_validate(doc)
    data.warehouse_name = doc.warehouse.name if doc.warehouse else None
    data.target_warehouse_name = doc.target_warehouse.name if doc.target_warehouse else None
    data.items = [_item_out(i) for i in doc.items]
    return data


def _replace_items(doc: WarehouseDocument, items_in) -> None:
    doc.items.clear()
    total = ZERO
    for idx, it in enumerate(items_in, start=1):
        doc.items.append(
            WarehouseDocumentItem(
                line_no=idx,
                product_id=it.product_id,
                batch_no=it.batch_no or "",
                production_date=it.production_date,
                quantity=it.quantity or ZERO,
                book_quantity=it.book_quantity,
                actual_quantity=it.actual_quantity,
                qualified_quantity=it.qualified_quantity,
                unqualified_quantity=it.unqualified_quantity,
                remark=it.remark,
            )
        )
        total += it.quantity or ZERO
    doc.total_quantity = total


def _validate_products(db, items_in) -> None:
    ids = {it.product_id for it in items_in}
    found = {row[0] for row in db.query(Product.id).filter(Product.id.in_(ids)).all()} if ids else set()
    missing = ids - found
    if missing:
        raise HTTPException(status_code=400, detail=f"产品不存在：{sorted(missing)}")


def _validate_doc(db, doc: WarehouseDocument) -> None:
    stock.warehouse_or_404(db, doc.warehouse_id)
    if doc.doc_type in DOC_TYPES_WITH_TARGET:
        if not doc.target_warehouse_id:
            raise HTTPException(status_code=400, detail="请选择目标仓库")
        if doc.target_warehouse_id == doc.warehouse_id:
            raise HTTPException(status_code=400, detail="目标仓库不能与主仓库相同")
        stock.warehouse_or_404(db, doc.target_warehouse_id)
    if not doc.items:
        raise HTTPException(status_code=400, detail="单据明细不能为空")
    for it in doc.items:
        if doc.doc_type in DOC_TYPES_WITH_ACTUAL:
            if it.actual_quantity is None:
                raise HTTPException(status_code=400, detail=f"第 {it.line_no} 行缺少实盘数量")
            if (it.actual_quantity or ZERO) < ZERO:
                raise HTTPException(status_code=400, detail=f"第 {it.line_no} 行实盘数量不能为负")
        elif doc.doc_type in DOC_TYPES_WITH_QUALITY:
            qualified = it.qualified_quantity or ZERO
            unqualified = it.unqualified_quantity or ZERO
            if qualified + unqualified <= ZERO:
                raise HTTPException(status_code=400, detail=f"第 {it.line_no} 行缺少质检数量")
        else:
            if (it.quantity or ZERO) <= ZERO:
                raise HTTPException(status_code=400, detail=f"第 {it.line_no} 行数量必须大于 0")


def _post_stock(db, doc: WarehouseDocument, user_id: int | None) -> None:
    """按单据类型过账。"""
    dtype = doc.doc_type

    if dtype == "receipt":
        # 收货单只记录实收，不直接影响库存；质检合格后由入库单入账
        return

    if dtype == "inspection":
        # 合格数自动生成并过账一张入库单
        qualified_items = [it for it in doc.items if (it.qualified_quantity or ZERO) > ZERO]
        if not qualified_items:
            return
        inbound = WarehouseDocument(
            doc_no=_gen_doc_no(db, "inbound"),
            doc_type="inbound",
            status="approved",
            warehouse_id=doc.warehouse_id,
            biz_date=date.today(),
            source_doc_type="inspection",
            source_doc_id=doc.id,
            source_doc_no=doc.doc_no,
            total_quantity=sum((it.qualified_quantity or ZERO) for it in qualified_items),
            remark=f"质检单 {doc.doc_no} 合格自动入库",
            created_by=user_id,
            creator_name=doc.creator_name,
            approved_by=user_id,
            approver_name=doc.approver_name,
            approved_at=stock.now(),
        )
        for idx, it in enumerate(qualified_items, start=1):
            inbound.items.append(
                WarehouseDocumentItem(
                    line_no=idx,
                    product_id=it.product_id,
                    batch_no=it.batch_no,
                    production_date=it.production_date,
                    quantity=it.qualified_quantity or ZERO,
                    remark=it.remark,
                )
            )
        db.add(inbound)
        db.flush()
        for it in inbound.items:
            stock.stock_in(
                db,
                warehouse_id=inbound.warehouse_id,
                product_id=it.product_id,
                batch_no=it.batch_no,
                quantity=it.quantity,
                movement_type=MOVEMENT_PURCHASE_IN if doc.source_doc_type == "receipt" else MOVEMENT_OTHER_IN,
                doc=inbound,
                user_id=user_id,
                production_date=it.production_date,
            )
        return

    if dtype in ("inbound",):
        movement = MOVEMENT_PURCHASE_IN if doc.source_doc_type else MOVEMENT_OTHER_IN
        for it in doc.items:
            stock.stock_in(
                db,
                warehouse_id=doc.warehouse_id,
                product_id=it.product_id,
                batch_no=it.batch_no,
                quantity=it.quantity,
                movement_type=movement,
                doc=doc,
                user_id=user_id,
                production_date=it.production_date,
            )
        return

    if dtype in ("outbound", "sales_return", "removal"):
        if dtype == "outbound":
            for it in doc.items:
                stock.stock_out(
                    db,
                    warehouse_id=doc.warehouse_id,
                    product_id=it.product_id,
                    batch_no=it.batch_no,
                    quantity=it.quantity,
                    movement_type=MOVEMENT_SALE_OUT,
                    doc=doc,
                    user_id=user_id,
                )
        else:
            movement = MOVEMENT_RETURN_IN if dtype == "sales_return" else MOVEMENT_REMOVAL_IN
            for it in doc.items:
                stock.stock_in(
                    db,
                    warehouse_id=doc.warehouse_id,
                    product_id=it.product_id,
                    batch_no=it.batch_no,
                    quantity=it.quantity,
                    movement_type=movement,
                    doc=doc,
                    user_id=user_id,
                    production_date=it.production_date,
                )
        return

    if dtype in ("transfer", "overseas_stocking"):
        out_type = MOVEMENT_TRANSFER_OUT if dtype == "transfer" else MOVEMENT_STOCKING_OUT
        in_type = MOVEMENT_TRANSFER_IN if dtype == "transfer" else MOVEMENT_STOCKING_IN
        for it in doc.items:
            stock.stock_out(
                db,
                warehouse_id=doc.warehouse_id,
                product_id=it.product_id,
                batch_no=it.batch_no,
                quantity=it.quantity,
                movement_type=out_type,
                doc=doc,
                user_id=user_id,
            )
            stock.stock_in(
                db,
                warehouse_id=doc.target_warehouse_id,
                product_id=it.product_id,
                batch_no=it.batch_no,
                quantity=it.quantity,
                movement_type=in_type,
                doc=doc,
                user_id=user_id,
                production_date=it.production_date,
            )
        return

    if dtype == "stocktake":
        for it in doc.items:
            stock.stock_adjust(
                db,
                warehouse_id=doc.warehouse_id,
                product_id=it.product_id,
                batch_no=it.batch_no,
                new_quantity=it.actual_quantity or ZERO,
                doc=doc,
                user_id=user_id,
                production_date=it.production_date,
                remark=f"盘点 {doc.doc_no}",
            )
        return

    raise HTTPException(status_code=400, detail=f"不支持的单据类型：{dtype}")


# --- 选项接口（须先于 /{doc_id} 注册） ------------------------------------


@router.get("/options/purchase-orders", response_model=list[PoOption], summary="可收货的采购订单")
def purchase_order_options(db: DbSession, _: CurrentUser):
    orders = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.status.in_(["approved", "partial"]))
        .order_by(PurchaseOrder.id.desc())
        .limit(200)
        .all()
    )
    code_map = {p.code: p.id for p in db.query(Product).all()}
    result: list[PoOption] = []
    for order in orders:
        items = [it for it in order.items if (it.quantity or ZERO) > (it.received_qty or ZERO)]
        if not items:
            continue
        result.append(
            PoOption(
                id=order.id,
                order_no=order.order_no,
                supplier_name=order.supplier.name if order.supplier else None,
                status=order.status,
                order_date=order.order_date,
                items=[
                    PoOptionItem(
                        material_code=it.material_code,
                        material_name=it.material_name,
                        unit=it.unit,
                        quantity=it.quantity,
                        received_qty=it.received_qty or ZERO,
                        product_id=code_map.get(it.material_code),
                    )
                    for it in items
                ],
            )
        )
    return result


@router.get("/options/receipts", response_model=list[DocOut], summary="待质检的收货单")
def receipt_options(db: DbSession, _: CurrentUser):
    inspected = {
        row[0]
        for row in db.query(WarehouseDocument.source_doc_id)
        .filter(
            WarehouseDocument.doc_type == "inspection",
            WarehouseDocument.status == "approved",
            WarehouseDocument.source_doc_id.isnot(None),
        )
        .all()
    }
    receipts = (
        db.query(WarehouseDocument)
        .filter(WarehouseDocument.doc_type == "receipt", WarehouseDocument.status == "approved")
        .order_by(WarehouseDocument.id.desc())
        .limit(200)
        .all()
    )
    return [_doc_out(r) for r in receipts if r.id not in inspected]


# --- 单据 CRUD -----------------------------------------------------------


@router.get("", response_model=list[DocOut], summary="单据列表")
def list_docs(
    db: DbSession,
    _: CurrentUser,
    doc_type: str = Query(..., description="单据类型"),
    status_filter: str | None = Query(None, alias="status"),
    warehouse_id: int | None = None,
    keyword: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(200, ge=1, le=500),
    skip: int = Query(0, ge=0),
):
    if doc_type not in DOC_TYPE_META:
        raise HTTPException(status_code=400, detail="未知单据类型")
    query = db.query(WarehouseDocument).filter(WarehouseDocument.doc_type == doc_type)
    if status_filter:
        query = query.filter(WarehouseDocument.status == status_filter)
    if warehouse_id:
        query = query.filter(WarehouseDocument.warehouse_id == warehouse_id)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(
                WarehouseDocument.doc_no.like(like),
                WarehouseDocument.source_doc_no.like(like),
                WarehouseDocument.remark.like(like),
            )
        )
    if start_date:
        query = query.filter(WarehouseDocument.biz_date >= start_date)
    if end_date:
        query = query.filter(WarehouseDocument.biz_date <= end_date)
    docs = query.order_by(WarehouseDocument.id.desc()).offset(skip).limit(limit).all()
    return [_doc_out(d) for d in docs]


@router.post("", response_model=DocOut, status_code=status.HTTP_201_CREATED, summary="创建单据")
def create_doc(payload: DocIn, db: DbSession, user: CurrentUser):
    if payload.doc_type not in DOC_TYPE_META:
        raise HTTPException(status_code=400, detail="未知单据类型")
    _validate_products(db, payload.items)

    doc = WarehouseDocument(
        doc_no=_gen_doc_no(db, payload.doc_type),
        doc_type=payload.doc_type,
        status="draft",
        warehouse_id=payload.warehouse_id,
        target_warehouse_id=payload.target_warehouse_id,
        source_doc_type=payload.source_doc_type,
        source_doc_id=payload.source_doc_id,
        source_doc_no=payload.source_doc_no,
        biz_date=payload.biz_date or date.today(),
        remark=payload.remark,
        created_by=user.id,
        creator_name=user.full_name or user.username,
    )
    _replace_items(doc, payload.items)
    _validate_doc(db, doc)
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return _doc_out(doc)


@router.get("/{doc_id}", response_model=DocOut, summary="单据详情")
def get_doc(doc_id: int, db: DbSession, _: CurrentUser):
    doc = db.get(WarehouseDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="单据不存在")
    return _doc_out(doc)


@router.patch("/{doc_id}", response_model=DocOut, summary="编辑单据（仅草稿）")
def update_doc(doc_id: int, payload: DocUpdate, db: DbSession, _: CurrentUser):
    doc = db.get(WarehouseDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="单据不存在")
    if doc.status != "draft":
        raise HTTPException(status_code=400, detail="只有草稿状态可以编辑")

    data = payload.model_dump(exclude_unset=True)
    items = data.pop("items", None)
    for key, value in data.items():
        setattr(doc, key, value)
    if items is not None:
        _validate_products(db, payload.items or [])
        _replace_items(doc, payload.items or [])
    _validate_doc(db, doc)
    db.commit()
    db.refresh(doc)
    return _doc_out(doc)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除单据（仅草稿）")
def delete_doc(doc_id: int, db: DbSession, _: CurrentUser):
    doc = db.get(WarehouseDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="单据不存在")
    if doc.status != "draft":
        raise HTTPException(status_code=400, detail="已审核单据不能删除，请先作废")
    db.delete(doc)
    db.commit()


@router.post("/{doc_id}/approve", response_model=DocOut, summary="审核单据")
def approve_doc(doc_id: int, db: DbSession, user: CurrentUser):
    doc = db.get(WarehouseDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="单据不存在")
    if doc.status != "draft":
        raise HTTPException(status_code=400, detail="只有草稿状态可以审核")
    _validate_doc(db, doc)

    doc.status = "approved"
    doc.approved_by = user.id
    doc.approver_name = user.full_name or user.username
    doc.approved_at = stock.now()
    try:
        _post_stock(db, doc, user.id)
        # 收货单审核后回写采购订单已收数量
        if doc.doc_type == "receipt" and doc.source_doc_type == "purchase_order" and doc.source_doc_id:
            order = db.get(PurchaseOrder, doc.source_doc_id)
            if order is not None:
                by_code: dict[str, Decimal] = {}
                for it in doc.items:
                    product = db.get(Product, it.product_id)
                    if product is not None:
                        by_code[product.code] = by_code.get(product.code, ZERO) + (it.quantity or ZERO)
                for po_item in order.items:
                    inc = by_code.get(po_item.material_code)
                    if inc:
                        po_item.received_qty = (po_item.received_qty or ZERO) + inc
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(doc)
    return _doc_out(doc)


@router.post("/{doc_id}/cancel", response_model=DocOut, summary="作废单据")
def cancel_doc(doc_id: int, db: DbSession, user: CurrentUser):
    doc = db.get(WarehouseDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="单据不存在")
    if doc.status == "cancelled":
        raise HTTPException(status_code=400, detail="单据已作废")

    try:
        if doc.status == "approved":
            stock.reverse_document(db, doc, user.id)
            # 质检单作废时，一并冲销它自动生成的入库单
            if doc.doc_type == "inspection":
                generated = (
                    db.query(WarehouseDocument)
                    .filter(
                        WarehouseDocument.doc_type == "inbound",
                        WarehouseDocument.source_doc_type == "inspection",
                        WarehouseDocument.source_doc_id == doc.id,
                        WarehouseDocument.status == "approved",
                    )
                    .all()
                )
                for child in generated:
                    stock.reverse_document(db, child, user.id)
                    child.status = "cancelled"
            # 收货单作废时，回退采购订单已收数量
            if doc.doc_type == "receipt" and doc.source_doc_type == "purchase_order" and doc.source_doc_id:
                order = db.get(PurchaseOrder, doc.source_doc_id)
                if order is not None:
                    by_code: dict[str, Decimal] = {}
                    for it in doc.items:
                        product = db.get(Product, it.product_id)
                        if product is not None:
                            by_code[product.code] = by_code.get(product.code, ZERO) + (it.quantity or ZERO)
                    for po_item in order.items:
                        dec = by_code.get(po_item.material_code)
                        if dec:
                            po_item.received_qty = max(ZERO, (po_item.received_qty or ZERO) - dec)
        doc.status = "cancelled"
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(doc)
    return _doc_out(doc)
