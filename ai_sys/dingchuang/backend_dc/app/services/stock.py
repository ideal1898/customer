"""库存过账服务。

所有库存变动必须走这里的函数，保证：
1. inventories 余额与 inventory_movements 流水一一对应；
2. 出库支持指定批次与 FIFO 自动分配；
3. 单据作废可按流水反向冲销（reverse_document）。
"""

from datetime import datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.warehouse import (
    MOVEMENT_ADJUST,
    Inventory,
    InventoryMovement,
    Warehouse,
)
from app.models.warehouse_doc import WarehouseDocument

ZERO = Decimal("0")

DIRECTION_IN = "in"
DIRECTION_OUT = "out"
DIRECTION_ADJUST = "adjust"


def ensure_inventory(
    db: Session,
    warehouse_id: int,
    product_id: int,
    batch_no: str,
    production_date=None,
) -> Inventory:
    """取库存行，不存在则建行（数量 0）。"""
    batch_no = batch_no or ""
    row = (
        db.query(Inventory)
        .filter(
            Inventory.warehouse_id == warehouse_id,
            Inventory.product_id == product_id,
            Inventory.batch_no == batch_no,
        )
        .first()
    )
    if row is not None:
        if production_date and row.production_date is None:
            row.production_date = production_date
        return row

    row = Inventory(
        warehouse_id=warehouse_id,
        product_id=product_id,
        batch_no=batch_no,
        production_date=production_date,
        quantity=ZERO,
        locked_quantity=ZERO,
    )
    db.add(row)
    db.flush()
    return row


def _write_movement(
    db: Session,
    row: Inventory,
    movement_type: str,
    direction: str,
    quantity: Decimal,
    before: Decimal,
    after: Decimal,
    doc: WarehouseDocument | None,
    user_id: int | None,
    remark: str | None = None,
) -> InventoryMovement:
    movement = InventoryMovement(
        warehouse_id=row.warehouse_id,
        product_id=row.product_id,
        batch_no=row.batch_no,
        movement_type=movement_type,
        direction=direction,
        quantity=quantity,
        before_quantity=before,
        after_quantity=after,
        ref_doc_type="warehouse_document" if doc else None,
        ref_doc_id=doc.id if doc else None,
        ref_doc_no=doc.doc_no if doc else None,
        remark=remark,
        created_by=user_id,
    )
    db.add(movement)
    return movement


def stock_in(
    db: Session,
    *,
    warehouse_id: int,
    product_id: int,
    batch_no: str,
    quantity: Decimal,
    movement_type: str,
    doc: WarehouseDocument | None = None,
    user_id: int | None = None,
    production_date=None,
    remark: str | None = None,
) -> None:
    """入库：指定批次直接加，批次为空则加进"无批次"库存行。"""
    if quantity <= ZERO:
        return
    row = ensure_inventory(db, warehouse_id, product_id, batch_no, production_date)
    before = row.quantity or ZERO
    row.quantity = before + quantity
    _write_movement(
        db, row, movement_type, DIRECTION_IN, quantity, before, row.quantity, doc, user_id, remark
    )


def stock_out(
    db: Session,
    *,
    warehouse_id: int,
    product_id: int,
    batch_no: str,
    quantity: Decimal,
    movement_type: str,
    doc: WarehouseDocument | None = None,
    user_id: int | None = None,
    remark: str | None = None,
) -> None:
    """出库：指定批次则从该批次扣；批次为空则 FIFO 自动分配。"""
    if quantity <= ZERO:
        return

    batch_no = batch_no or ""
    if batch_no:
        row = ensure_inventory(db, warehouse_id, product_id, batch_no)
        available = row.quantity or ZERO
        if available < quantity:
            product = db.get(Product, product_id)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{product.code if product else product_id} 批次 {batch_no} 库存不足：可用 {available}，需 {quantity}",
            )
        before = available
        row.quantity = before - quantity
        _write_movement(
            db, row, movement_type, DIRECTION_OUT, quantity, before, row.quantity, doc, user_id, remark
        )
        return

    # FIFO：按生产日期（空值最后）+ 入库先后
    rows = (
        db.query(Inventory)
        .filter(
            Inventory.warehouse_id == warehouse_id,
            Inventory.product_id == product_id,
            Inventory.quantity > 0,
        )
        .order_by(
            Inventory.production_date.is_(None),
            Inventory.production_date,
            Inventory.id,
        )
        .all()
    )
    remaining = quantity
    available = sum((row.quantity or ZERO) for row in rows)
    if available < quantity:
        product = db.get(Product, product_id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{product.code if product else product_id} 库存不足：可用 {available}，需 {quantity}",
        )

    for row in rows:
        if remaining <= ZERO:
            break
        take = min(row.quantity, remaining)
        before = row.quantity
        row.quantity = before - take
        _write_movement(
            db, row, movement_type, DIRECTION_OUT, take, before, row.quantity, doc, user_id, remark
        )
        remaining -= take


def stock_adjust(
    db: Session,
    *,
    warehouse_id: int,
    product_id: int,
    batch_no: str,
    new_quantity: Decimal,
    doc: WarehouseDocument | None = None,
    user_id: int | None = None,
    production_date=None,
    remark: str | None = None,
) -> None:
    """盘点调整：把库存直接改成 new_quantity，差额写 adjust 流水。

    direction 用 in/out 表达盈亏方向（而不是 adjust），否则作废时无法判断反向。
    """
    row = ensure_inventory(db, warehouse_id, product_id, batch_no, production_date)
    before = row.quantity or ZERO
    diff = new_quantity - before
    if diff == ZERO:
        return
    row.quantity = new_quantity
    _write_movement(
        db,
        row,
        MOVEMENT_ADJUST,
        DIRECTION_IN if diff > ZERO else DIRECTION_OUT,
        abs(diff),
        before,
        new_quantity,
        doc,
        user_id,
        remark,
    )


def reverse_document(db: Session, doc: WarehouseDocument, user_id: int | None) -> None:
    """按原流水反向冲销一张已审核单据（不改历史流水，新增冲销流水）。

    冲销前先校验：反向扣减不得把库存打负（例如入库单的货已被出库用掉），
    否则拒绝作废，提示先处理后续单据。
    """
    movements = (
        db.query(InventoryMovement)
        .filter(
            InventoryMovement.ref_doc_type == "warehouse_document",
            InventoryMovement.ref_doc_id == doc.id,
        )
        .all()
    )

    # 预检：逐条冲销后的库存不能为负
    for mv in movements:
        if mv.direction != DIRECTION_IN:
            continue
        row = ensure_inventory(db, mv.warehouse_id, mv.product_id, mv.batch_no)
        if (row.quantity or ZERO) - mv.quantity < ZERO:
            product = db.get(Product, mv.product_id)
            warehouse = db.get(Warehouse, mv.warehouse_id)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"无法作废：{warehouse.name if warehouse else mv.warehouse_id} 的 "
                    f"{product.code if product else mv.product_id}"
                    f"（批次 {mv.batch_no or '无批次'}）现有库存 {row.quantity}，"
                    f"不足以冲销本次 {mv.quantity}；请先处理后续出库/调拨单据"
                ),
            )

    for mv in movements:
        row = ensure_inventory(db, mv.warehouse_id, mv.product_id, mv.batch_no)
        before = row.quantity or ZERO
        if mv.direction == DIRECTION_IN:
            row.quantity = before - mv.quantity
            direction = DIRECTION_OUT
        else:
            row.quantity = before + mv.quantity
            direction = DIRECTION_IN
        _write_movement(
            db,
            row,
            mv.movement_type,
            direction,
            mv.quantity,
            before,
            row.quantity,
            doc,
            user_id,
            f"作废冲销：{mv.movement_type}",
        )


def warehouse_or_404(db: Session, warehouse_id: int | None) -> Warehouse:
    warehouse = db.get(Warehouse, warehouse_id) if warehouse_id else None
    if warehouse is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库不存在")
    if not warehouse.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"仓库「{warehouse.name}」已停用"
        )
    return warehouse


def now() -> datetime:
    return datetime.now()
