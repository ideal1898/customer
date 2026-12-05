from datetime import date

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import DbSession, SuperUser
from app.models.product import Product
from app.models.purchase import Supplier
from app.models.warehouse import (
    WAREHOUSE_PLATFORMS,
    WAREHOUSE_TYPE_PLATFORM,
    WAREHOUSE_TYPE_SUPPLIER,
    WAREHOUSE_TYPE_THIRD_PARTY,
    Inventory,
    InventoryMovement,
    Warehouse,
)
from app.schemas.warehouse import (
    InventoryRowOut,
    MovementRowOut,
    StockReportOut,
    WarehouseCreate,
    WarehouseOut,
    WarehouseUpdate,
)
from app.services.stock_report import build_stock_report, render_stock_report_xlsx

router = APIRouter(prefix="/warehouses", tags=["仓库管理"])


# --- 静态路径（库存/流水查询）必须先于 /{warehouse_id} 注册 ----------------


@router.get("/inventories", response_model=list[InventoryRowOut], summary="库存余额查询")
def list_inventories(
    db: DbSession,
    _: SuperUser,
    warehouse_id: int | None = Query(None, description="按仓库筛选"),
    keyword: str | None = Query(None, description="产品编码/名称/批次号 模糊搜索"),
    only_in_stock: bool = Query(False, description="只看有库存的行"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
) -> list[InventoryRowOut]:
    query = db.query(Inventory).join(Product, Inventory.product_id == Product.id)
    if warehouse_id is not None:
        query = query.filter(Inventory.warehouse_id == warehouse_id)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(Product.code.like(like), Product.name.like(like), Inventory.batch_no.like(like))
        )
    if only_in_stock:
        query = query.filter(Inventory.quantity > 0)
    rows = query.order_by(Inventory.warehouse_id, Inventory.product_id, Inventory.id).offset(skip).limit(limit).all()
    return [
        InventoryRowOut(
            id=row.id,
            warehouse_id=row.warehouse_id,
            warehouse_name=row.warehouse.name if row.warehouse else None,
            product_id=row.product_id,
            product_code=row.product.code if row.product else None,
            product_name=row.product.name if row.product else None,
            batch_no=row.batch_no,
            production_date=row.production_date,
            quantity=row.quantity,
            locked_quantity=row.locked_quantity,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


@router.get("/movements", response_model=list[MovementRowOut], summary="库存流水查询")
def list_movements(
    db: DbSession,
    _: SuperUser,
    warehouse_id: int | None = Query(None, description="按仓库筛选"),
    movement_type: str | None = Query(None, description="按流水类型筛选"),
    keyword: str | None = Query(None, description="产品编码/名称/批次/单据号 模糊搜索"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
) -> list[MovementRowOut]:
    query = db.query(InventoryMovement).join(Product, InventoryMovement.product_id == Product.id)
    if warehouse_id is not None:
        query = query.filter(InventoryMovement.warehouse_id == warehouse_id)
    if movement_type:
        query = query.filter(InventoryMovement.movement_type == movement_type)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(
                Product.code.like(like),
                Product.name.like(like),
                InventoryMovement.batch_no.like(like),
                InventoryMovement.ref_doc_no.like(like),
            )
        )
    rows = (
        query.order_by(InventoryMovement.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [
        MovementRowOut(
            id=row.id,
            warehouse_id=row.warehouse_id,
            warehouse_name=row.warehouse.name if row.warehouse else None,
            product_id=row.product_id,
            product_code=row.product.code if row.product else None,
            product_name=row.product.name if row.product else None,
            batch_no=row.batch_no,
            movement_type=row.movement_type,
            direction=row.direction,
            quantity=row.quantity,
            before_quantity=row.before_quantity,
            after_quantity=row.after_quantity,
            ref_doc_type=row.ref_doc_type,
            ref_doc_id=row.ref_doc_id,
            ref_doc_no=row.ref_doc_no,
            remark=row.remark,
            created_by=row.created_by,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/stock-report", response_model=StockReportOut, summary="进销存报表")
def stock_report(
    db: DbSession,
    _: SuperUser,
    warehouse_id: int | None = Query(None, description="按仓库筛选"),
    keyword: str | None = Query(None, description="产品编码/名称/批次号 模糊搜索"),
    date_from: date | None = Query(None, description="统计开始日期（含）"),
    date_to: date | None = Query(None, description="统计结束日期（含）"),
    only_in_stock: bool = Query(False, description="只看有结存的行"),
    limit: int = Query(5000, ge=1, le=20000),
) -> StockReportOut:
    rows, summary = build_stock_report(
        db,
        warehouse_id=warehouse_id,
        keyword=keyword,
        date_from=date_from,
        date_to=date_to,
        only_in_stock=only_in_stock,
        limit=limit,
    )
    return StockReportOut(date_from=date_from, date_to=date_to, rows=rows, summary=summary)


@router.get("/stock-report/export", summary="进销存报表导出 Excel")
def export_stock_report(
    db: DbSession,
    _: SuperUser,
    warehouse_id: int | None = Query(None),
    keyword: str | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    only_in_stock: bool = Query(False),
) -> StreamingResponse:
    rows, summary = build_stock_report(
        db,
        warehouse_id=warehouse_id,
        keyword=keyword,
        date_from=date_from,
        date_to=date_to,
        only_in_stock=only_in_stock,
        limit=20000,
    )
    content = render_stock_report_xlsx(rows, summary, date_from=date_from, date_to=date_to)
    filename = f"stock-report-{date_from or 'all'}-{date_to or 'all'}.xlsx"
    return StreamingResponse(
        iter([content]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --- 仓库目录 CRUD -------------------------------------------------------


def _validate_type_fields(
    db: Session, wtype: str, supplier_id: int | None, platform: str | None
) -> tuple[int | None, str | None]:
    """按仓库类型校验并归一化：供应商仓必须选供应商，第三方仓必须选服务商，
    平台仓必须选平台，自建仓两者清空。"""
    if wtype in (WAREHOUSE_TYPE_SUPPLIER, WAREHOUSE_TYPE_THIRD_PARTY):
        label = "供应商仓必须选择供应商" if wtype == WAREHOUSE_TYPE_SUPPLIER else "第三方仓必须选择服务商"
        if not supplier_id:
            raise HTTPException(status_code=400, detail=label)
        if not db.get(Supplier, supplier_id):
            raise HTTPException(status_code=400, detail="所选供应商/服务商不存在")
        return supplier_id, None
    if wtype == WAREHOUSE_TYPE_PLATFORM:
        if not platform:
            raise HTTPException(status_code=400, detail="平台仓必须选择所属平台")
        if platform not in WAREHOUSE_PLATFORMS:
            raise HTTPException(status_code=400, detail="不支持的平台")
        return None, platform
    return None, None

@router.get("", response_model=list[WarehouseOut], summary="仓库列表")
def list_warehouses(
    db: DbSession,
    _: SuperUser,
    type: str | None = Query(None, description="按仓库类型筛选"),
    is_active: bool | None = Query(None, description="按启用状态筛选"),
    keyword: str | None = Query(None, description="仓库编码/名称/地址 模糊搜索"),
) -> list[Warehouse]:
    query = db.query(Warehouse)
    if type:
        query = query.filter(Warehouse.type == type)
    if is_active is not None:
        query = query.filter(Warehouse.is_active == is_active)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(
                Warehouse.code.like(like),
                Warehouse.name.like(like),
                Warehouse.address.like(like),
                Warehouse.manager.like(like),
            )
        )
    return query.order_by(Warehouse.id).all()


@router.post("", response_model=WarehouseOut, status_code=status.HTTP_201_CREATED, summary="创建仓库")
def create_warehouse(payload: WarehouseCreate, db: DbSession, _: SuperUser) -> Warehouse:
    if db.query(Warehouse).filter(Warehouse.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="仓库编码已存在")
    if db.query(Warehouse).filter(Warehouse.name == payload.name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="仓库名称已存在")

    data = payload.model_dump()
    data["supplier_id"], data["platform"] = _validate_type_fields(
        db, data["type"], data.get("supplier_id"), data.get("platform")
    )
    warehouse = Warehouse(**data)
    db.add(warehouse)
    db.commit()
    db.refresh(warehouse)
    return warehouse


@router.get("/{warehouse_id}", response_model=WarehouseOut, summary="仓库详情")
def get_warehouse(warehouse_id: int, db: DbSession, _: SuperUser) -> Warehouse:
    warehouse = db.get(Warehouse, warehouse_id)
    if warehouse is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="仓库不存在")
    return warehouse


@router.patch("/{warehouse_id}", response_model=WarehouseOut, summary="更新仓库")
def update_warehouse(
    warehouse_id: int, payload: WarehouseUpdate, db: DbSession, _: SuperUser
) -> Warehouse:
    warehouse = db.get(Warehouse, warehouse_id)
    if warehouse is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="仓库不存在")

    data = payload.model_dump(exclude_unset=True)
    new_code = data.get("code")
    if new_code and new_code != warehouse.code:
        if db.query(Warehouse).filter(Warehouse.code == new_code).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="仓库编码已存在")
    new_name = data.get("name")
    if new_name and new_name != warehouse.name:
        if db.query(Warehouse).filter(Warehouse.name == new_name).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="仓库名称已存在")

    if {"type", "supplier_id", "platform"} & data.keys():
        effective_type = data.get("type", warehouse.type)
        effective_supplier = data.get("supplier_id", warehouse.supplier_id)
        effective_platform = data.get("platform", warehouse.platform)
        data["supplier_id"], data["platform"] = _validate_type_fields(
            db, effective_type, effective_supplier, effective_platform
        )

    for key, value in data.items():
        setattr(warehouse, key, value)
    db.commit()
    db.refresh(warehouse)
    return warehouse


@router.delete("/{warehouse_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除仓库")
def delete_warehouse(warehouse_id: int, db: DbSession, _: SuperUser) -> None:
    warehouse = db.get(Warehouse, warehouse_id)
    if warehouse is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="仓库不存在")
    has_inventory = db.query(Inventory).filter(Inventory.warehouse_id == warehouse_id).first()
    if has_inventory:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该仓库下已有库存记录，请先清空库存或停用仓库",
        )
    db.delete(warehouse)
    db.commit()
