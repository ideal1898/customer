"""采购管理模块 API。

路由：
- /suppliers        供应商
- /price-list       采购价目表（含调价）
- /price-changes    调价记录查询
- /purchase-orders  普通采购订单（明细价格快照，可关联价目行）
- /mold-orders      模具采购订单（含付款节点）
- /sample-orders    样品采购
"""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select

from app.api.deps import CurrentUser, DbSession
from app.core.code_seq import next_code
from app.models import NewProductProject
from app.models.purchase import (
    MoldOrder,
    MoldOrderItem,
    MoldPaymentNode,
    PriceChangeLog,
    PriceList,
    PurchaseOrder,
    PurchaseOrderItem,
    SampleOrder,
    SampleOrderItem,
    Supplier,
)
from app.schemas.purchase import (
    MoldOrderIn,
    MoldOrderItemIn,
    MoldOrderOut,
    MoldOrderUpdate,
    PriceChangeIn,
    PriceChangeOut,
    PriceListIn,
    PriceListOut,
    PriceListUpdate,
    PurchaseOrderIn,
    PurchaseOrderOut,
    PurchaseOrderUpdate,
    SampleOrderIn,
    SampleOrderItemIn,
    SampleOrderOut,
    SampleOrderUpdate,
    SupplierIn,
    SupplierOut,
    SupplierUpdate,
)

router = APIRouter()

# 各类单据状态允许的流转
ORDER_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"submitted", "closed"},
    "submitted": {"approved", "draft"},
    "approved": {"partial", "completed", "closed"},
    "partial": {"completed", "closed"},
    "completed": {"closed"},
    "closed": set(),
}
MOLD_TRANSITIONS: dict[str, set[str]] = {
    "designing": {"molding", "accepted"},
    "molding": {"trial", "accepted"},
    "trial": {"accepted"},
    "accepted": {"settled"},
    "settled": set(),
}
SAMPLE_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"received"},
    "received": {"accepted", "rejected"},
    "accepted": set(),
    "rejected": set(),
}


def _apply_transition(current: str, target: str, transitions: dict[str, set[str]]) -> None:
    if target not in transitions.get(current, set()):
        raise HTTPException(status_code=400, detail=f"不允许从 {current} 流转到 {target}")


def _gen_no(db, prefix: str, model, column) -> str:
    """生成单号：前缀 + 日期 + 4 位流水，同一天内递增，碰撞时重试。"""
    today = date.today()
    head = f"{prefix}{today:%Y%m%d}"
    seq = (
        db.scalar(
            select(func.count()).select_from(model).where(column.like(f"{head}%"))
        )
        or 0
    )
    for _ in range(50):
        seq += 1
        no = f"{head}{seq:04d}"
        exists = db.scalar(select(func.count()).select_from(model).where(column == no))
        if not exists:
            return no
    raise HTTPException(status_code=500, detail="单号生成失败，请重试")


def _order_amount(items) -> Decimal:
    return sum((it.quantity * it.unit_price for it in items), Decimal("0"))


def _resolve_category(db, category_id: int | None, category_name: str | None):
    """校验表头产品分类（新品项目）并返回 (id, name) 快照；未选则返回 (None, None)。

    分类 id 不存在时直接报错，避免脏数据。名称以库里的最新名称为准（快照）。
    """
    if category_id is None:
        return None, None
    project = db.get(NewProductProject, category_id)
    if project is None:
        raise HTTPException(status_code=400, detail="产品分类不存在")
    return project.id, project.name


# ==================== 供应商 ====================
@router.get("/suppliers", response_model=list[SupplierOut], tags=["采购管理-供应商"])
def list_suppliers(
    db: DbSession,
    user: CurrentUser,
    keyword: str | None = Query(None, description="编码/名称模糊搜索"),
    is_active: bool | None = Query(None),
    type_flag: str | None = Query(None, description="general/mold/sample/hp"),
):
    stmt = select(Supplier).order_by(Supplier.id.desc())
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(or_(Supplier.code.like(like), Supplier.name.like(like)))
    if is_active is not None:
        stmt = stmt.where(Supplier.is_active == is_active)
    if type_flag:
        stmt = stmt.where(Supplier.types.contains(type_flag))
    return list(db.scalars(stmt))


@router.post("/suppliers", response_model=SupplierOut, tags=["采购管理-供应商"])
def create_supplier(db: DbSession, user: CurrentUser, data: SupplierIn):
    payload = data.model_dump()
    code = (payload.pop("code", None) or "").strip()
    if not code:
        # 保存时自动生成 SUP+5位流水，允许断号（删除不回收）
        code = next_code(db)
    if db.scalar(select(func.count()).select_from(Supplier).where(Supplier.code == code)):
        raise HTTPException(status_code=400, detail=f"供应商编码 {code} 已存在")
    obj = Supplier(code=code, **payload)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/suppliers/{supplier_id}", response_model=SupplierOut, tags=["采购管理-供应商"])
def update_supplier(db: DbSession, user: CurrentUser, supplier_id: int, data: SupplierUpdate):
    obj = db.get(Supplier, supplier_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="供应商不存在")
    # 停用校验：存在未完结订单不能停用
    if data.is_active is False:
        open_order = db.scalar(
            select(func.count())
            .select_from(PurchaseOrder)
            .where(
                PurchaseOrder.supplier_id == supplier_id,
                PurchaseOrder.status.notin_(["completed", "closed"]),
            )
        )
        if open_order:
            raise HTTPException(status_code=400, detail="该供应商存在未完结订单，不能停用")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/suppliers/{supplier_id}", tags=["采购管理-供应商"])
def delete_supplier(db: DbSession, user: CurrentUser, supplier_id: int):
    obj = db.get(Supplier, supplier_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="供应商不存在")
    used = (
        db.scalar(select(func.count()).select_from(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier_id))
        + db.scalar(select(func.count()).select_from(MoldOrder).where(MoldOrder.supplier_id == supplier_id))
        + db.scalar(select(func.count()).select_from(SampleOrder).where(SampleOrder.supplier_id == supplier_id))
        + db.scalar(select(func.count()).select_from(PriceList).where(PriceList.supplier_id == supplier_id))
    )
    if used:
        raise HTTPException(status_code=400, detail="该供应商已有业务数据，请使用停用而不是删除")
    db.delete(obj)
    db.commit()
    return {"ok": True}


# ==================== 采购价目表 ====================
@router.get("/price-list", response_model=list[PriceListOut], tags=["采购管理-价目表"])
def list_price_list(
    db: DbSession,
    user: CurrentUser,
    supplier_id: int | None = Query(None),
    keyword: str | None = Query(None, description="物料编码/名称模糊搜索"),
    is_active: bool | None = Query(None),
):
    stmt = select(PriceList).order_by(PriceList.id.desc())
    if supplier_id:
        stmt = stmt.where(PriceList.supplier_id == supplier_id)
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(or_(PriceList.material_code.like(like), PriceList.material_name.like(like)))
    if is_active is not None:
        stmt = stmt.where(PriceList.is_active == is_active)
    return list(db.scalars(stmt))


@router.post("/price-list", response_model=PriceListOut, tags=["采购管理-价目表"])
def create_price_list(db: DbSession, user: CurrentUser, data: PriceListIn):
    if db.get(Supplier, data.supplier_id) is None:
        raise HTTPException(status_code=400, detail="供应商不存在")
    dup = db.scalar(
        select(func.count())
        .select_from(PriceList)
        .where(PriceList.supplier_id == data.supplier_id, PriceList.material_code == data.material_code)
    )
    if dup:
        raise HTTPException(status_code=400, detail="该供应商下已存在此物料的价目行，请直接调价")
    obj = PriceList(**data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/price-list/{price_id}", response_model=PriceListOut, tags=["采购管理-价目表"])
def update_price_list(db: DbSession, user: CurrentUser, price_id: int, data: PriceListUpdate):
    obj = db.get(PriceList, price_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="价目行不存在")
    # 价格本身不允许直接改，必须走调价接口留痕
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/price-list/{price_id}", tags=["采购管理-价目表"])
def delete_price_list(db: DbSession, user: CurrentUser, price_id: int):
    obj = db.get(PriceList, price_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="价目行不存在")
    used = db.scalar(
        select(func.count())
        .select_from(PurchaseOrderItem)
        .where(PurchaseOrderItem.price_list_id == price_id)
    )
    if used:
        raise HTTPException(status_code=400, detail="该价目行已被订单引用，请使用停用而不是删除")
    db.delete(obj)
    db.commit()
    return {"ok": True}


@router.post("/price-list/{price_id}/change-price", response_model=PriceChangeOut,
             tags=["采购管理-价目表"])
def change_price(db: DbSession, user: CurrentUser, price_id: int, data: PriceChangeIn):
    """调价：更新当前价并写入调价记录。"""
    obj = db.get(PriceList, price_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="价目行不存在")
    if data.new_price == obj.current_price:
        raise HTTPException(status_code=400, detail="新价格与当前价格相同")
    log = PriceChangeLog(
        price_list_id=price_id,
        old_price=obj.current_price,
        new_price=data.new_price,
        reason=data.reason,
        changed_by=user.id,
    )
    db.add(log)
    obj.current_price = data.new_price
    db.commit()
    db.refresh(log)
    return log


@router.get("/price-changes", response_model=list[PriceChangeOut], tags=["采购管理-价目表"])
def list_price_changes(
    db: DbSession,
    user: CurrentUser,
    price_list_id: int = Query(..., description="价目行ID"),
):
    stmt = (
        select(PriceChangeLog)
        .where(PriceChangeLog.price_list_id == price_list_id)
        .order_by(PriceChangeLog.changed_at.desc())
    )
    return list(db.scalars(stmt))


# ==================== 普通采购订单 ====================
@router.get("/purchase-orders", response_model=list[PurchaseOrderOut], tags=["采购管理-采购订单"])
def list_purchase_orders(
    db: DbSession,
    user: CurrentUser,
    supplier_id: int | None = Query(None),
    status: str | None = Query(None),
    keyword: str | None = Query(None, description="订单号模糊搜索"),
):
    stmt = select(PurchaseOrder).order_by(PurchaseOrder.id.desc())
    if supplier_id:
        stmt = stmt.where(PurchaseOrder.supplier_id == supplier_id)
    if status:
        stmt = stmt.where(PurchaseOrder.status == status)
    if keyword:
        stmt = stmt.where(PurchaseOrder.order_no.like(f"%{keyword}%"))
    return list(db.scalars(stmt))


@router.get("/purchase-orders/{order_id}", response_model=PurchaseOrderOut,
            tags=["采购管理-采购订单"])
def get_purchase_order(db: DbSession, user: CurrentUser, order_id: int):
    obj = db.get(PurchaseOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    return obj


@router.post("/purchase-orders", response_model=PurchaseOrderOut, tags=["采购管理-采购订单"])
def create_purchase_order(db: DbSession, user: CurrentUser, data: PurchaseOrderIn):
    if db.get(Supplier, data.supplier_id) is None:
        raise HTTPException(status_code=400, detail="供应商不存在")
    cat_id, cat_name = _resolve_category(db, data.product_category_id, data.product_category_name)
    obj = PurchaseOrder(
        order_no=_gen_no(db, "PO", PurchaseOrder, PurchaseOrder.order_no),
        supplier_id=data.supplier_id,
        product_category_id=cat_id,
        product_category_name=cat_name,
        order_date=data.order_date,
        delivery_date=data.delivery_date,
        remark=data.remark,
        status="draft",
        created_by=user.id,
        items=[
            PurchaseOrderItem(
                material_code=it.material_code,
                material_name=it.material_name,
                product_category_id=cat_id,      # 由表头强制带入，忽略行级传入
                product_category_name=cat_name,
                unit=it.unit,
                quantity=it.quantity,
                unit_price=it.unit_price,
                tax_rate=it.tax_rate,
                price_list_id=it.price_list_id,
                amount=it.quantity * it.unit_price,
            )
            for it in data.items
        ],
    )
    obj.total_amount = _order_amount(obj.items)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/purchase-orders/{order_id}", response_model=PurchaseOrderOut,
              tags=["采购管理-采购订单"])
def update_purchase_order(db: DbSession, user: CurrentUser, order_id: int, data: PurchaseOrderUpdate):
    obj = db.get(PurchaseOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    if obj.status != "draft":
        raise HTTPException(status_code=400, detail="只有草稿状态的订单可以修改")
    payload = data.model_dump(exclude_unset=True)
    # 表头分类：显式传入时校验并更新；未传则沿用现有值
    if "product_category_id" in payload:
        cat_id, cat_name = _resolve_category(
            db, data.product_category_id, data.product_category_name
        )
        obj.product_category_id = cat_id
        obj.product_category_name = cat_name
    else:
        cat_id, cat_name = obj.product_category_id, obj.product_category_name
    if "items" in payload:
        obj.items.clear()
        db.flush()
        for it in data.items or []:
            obj.items.append(
                PurchaseOrderItem(
                    material_code=it.material_code,
                    material_name=it.material_name,
                    product_category_id=cat_id,      # 由表头强制带入，忽略行级传入
                    product_category_name=cat_name,
                    unit=it.unit,
                    quantity=it.quantity,
                    unit_price=it.unit_price,
                    tax_rate=it.tax_rate,
                    price_list_id=it.price_list_id,
                    amount=it.quantity * it.unit_price,
                )
            )
    else:
        # 表头分类变化时，同步刷新已有明细行的分类快照
        if "product_category_id" in payload:
            for row in obj.items:
                row.product_category_id = cat_id
                row.product_category_name = cat_name
    for key in ("delivery_date", "remark"):
        if key in payload:
            setattr(obj, key, payload[key])
    obj.total_amount = _order_amount(obj.items)
    db.commit()
    db.refresh(obj)
    return obj


@router.post("/purchase-orders/{order_id}/submit", response_model=PurchaseOrderOut,
             tags=["采购管理-采购订单"])
def submit_purchase_order(db: DbSession, user: CurrentUser, order_id: int):
    obj = db.get(PurchaseOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    _apply_transition(obj.status, "submitted", ORDER_TRANSITIONS)
    obj.status = "submitted"
    db.commit()
    db.refresh(obj)
    return obj


@router.post("/purchase-orders/{order_id}/approve", response_model=PurchaseOrderOut,
             tags=["采购管理-采购订单"])
def approve_purchase_order(db: DbSession, user: CurrentUser, order_id: int):
    """审核通过。审批流后置：当前一步到位，audit 字段已预留。"""
    obj = db.get(PurchaseOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    _apply_transition(obj.status, "approved", ORDER_TRANSITIONS)
    obj.status = "approved"
    obj.audit_user_id = user.id
    db.commit()
    db.refresh(obj)
    return obj


@router.post("/purchase-orders/{order_id}/close", response_model=PurchaseOrderOut,
             tags=["采购管理-采购订单"])
def close_purchase_order(db: DbSession, user: CurrentUser, order_id: int):
    obj = db.get(PurchaseOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    _apply_transition(obj.status, "closed", ORDER_TRANSITIONS)
    obj.status = "closed"
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/purchase-orders/{order_id}", tags=["采购管理-采购订单"])
def delete_purchase_order(db: DbSession, user: CurrentUser, order_id: int):
    obj = db.get(PurchaseOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    if obj.status != "draft":
        raise HTTPException(status_code=400, detail="只有草稿状态的订单可以删除")
    db.delete(obj)
    db.commit()
    return {"ok": True}


# ==================== 模具采购订单 ====================
@router.get("/mold-orders", response_model=list[MoldOrderOut], tags=["采购管理-模具订单"])
def list_mold_orders(
    db: DbSession,
    user: CurrentUser,
    supplier_id: int | None = Query(None),
    status: str | None = Query(None),
    keyword: str | None = Query(None, description="订单号/模具编号/名称模糊搜索"),
):
    stmt = select(MoldOrder).order_by(MoldOrder.id.desc())
    if supplier_id:
        stmt = stmt.where(MoldOrder.supplier_id == supplier_id)
    if status:
        stmt = stmt.where(MoldOrder.status == status)
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(
            or_(MoldOrder.order_no.like(like), MoldOrder.mold_code.like(like), MoldOrder.mold_name.like(like))
        )
    return list(db.scalars(stmt))


@router.post("/mold-orders", response_model=MoldOrderOut, tags=["采购管理-模具订单"])
def create_mold_order(db: DbSession, user: CurrentUser, data: MoldOrderIn):
    if db.get(Supplier, data.supplier_id) is None:
        raise HTTPException(status_code=400, detail="供应商不存在")
    cat_id, cat_name = _resolve_category(db, data.product_category_id, data.product_category_name)
    # 明细行有值时，主表的模具摘要取第一行、总价按明细合计（无明细则沿用表头手工填写）
    first = data.items[0] if data.items else None
    total = sum((it.price for it in data.items), Decimal("0")) if data.items else data.total_price
    obj = MoldOrder(
        order_no=_gen_no(db, "MO", MoldOrder, MoldOrder.order_no),
        supplier_id=data.supplier_id,
        product_category_id=cat_id,
        product_category_name=cat_name,
        mold_code=first.mold_code if first else data.mold_code,
        mold_name=first.mold_name if first else data.mold_name,
        cavity_count=first.cavity_count if first else data.cavity_count,
        mold_material=first.mold_material if first else data.mold_material,
        life_cycles=first.life_cycles if first else data.life_cycles,
        total_price=total,
        acceptance_criteria=data.acceptance_criteria,
        order_date=data.order_date,
        expected_delivery=data.expected_delivery,
        remark=data.remark,
        status="designing",
        created_by=user.id,
        items=[
            MoldOrderItem(
                product_category_id=cat_id,      # 由表头强制带入，忽略行级传入
                product_category_name=cat_name,
                mold_code=it.mold_code,
                mold_name=it.mold_name,
                cavity_count=it.cavity_count,
                mold_material=it.mold_material,
                life_cycles=it.life_cycles,
                price=it.price,
            )
            for it in data.items
        ],
        payment_nodes=[
            MoldPaymentNode(
                stage_no=n.stage_no, ratio=n.ratio, amount=n.amount,
                trigger_desc=n.trigger_desc, is_paid=n.is_paid,
            )
            for n in data.payment_nodes
        ],
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/mold-orders/{order_id}", response_model=MoldOrderOut, tags=["采购管理-模具订单"])
def update_mold_order(db: DbSession, user: CurrentUser, order_id: int, data: MoldOrderUpdate):
    obj = db.get(MoldOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="模具订单不存在")
    if obj.status == "settled":
        raise HTTPException(status_code=400, detail="已结清的订单不能修改")
    payload = data.model_dump(exclude_unset=True)
    # 表头分类：显式传入时校验并更新，随后所有明细行强制同步
    if "product_category_id" in payload:
        cat_id, cat_name = _resolve_category(
            db, data.product_category_id, data.product_category_name
        )
        obj.product_category_id = cat_id
        obj.product_category_name = cat_name
    else:
        cat_id, cat_name = obj.product_category_id, obj.product_category_name
    if "items" in payload:
        obj.items.clear()
        db.flush()
        for it in data.items or []:
            obj.items.append(
                MoldOrderItem(
                    product_category_id=cat_id,
                    product_category_name=cat_name,
                    mold_code=it.mold_code,
                    mold_name=it.mold_name,
                    cavity_count=it.cavity_count,
                    mold_material=it.mold_material,
                    life_cycles=it.life_cycles,
                    price=it.price,
                )
            )
        # 主表摘要同步明细第一行 + 合计
        if data.items:
            first = data.items[0]
            obj.mold_code = first.mold_code
            obj.mold_name = first.mold_name
            obj.cavity_count = first.cavity_count
            obj.mold_material = first.mold_material
            obj.life_cycles = first.life_cycles
            obj.total_price = sum((it.price for it in data.items), Decimal("0"))
    elif "product_category_id" in payload:
        for row in obj.items:
            row.product_category_id = cat_id
            row.product_category_name = cat_name
    if "payment_nodes" in payload:
        obj.payment_nodes.clear()
        db.flush()
        for n in data.payment_nodes or []:
            obj.payment_nodes.append(
                MoldPaymentNode(
                    stage_no=n.stage_no, ratio=n.ratio, amount=n.amount,
                    trigger_desc=n.trigger_desc, is_paid=n.is_paid,
                )
            )
    for key in ("mold_name", "cavity_count", "mold_material", "life_cycles",
                "total_price", "acceptance_criteria", "expected_delivery", "remark"):
        if key in payload:
            setattr(obj, key, payload[key])
    db.commit()
    db.refresh(obj)
    return obj


@router.post("/mold-orders/{order_id}/status", response_model=MoldOrderOut,
             tags=["采购管理-模具订单"])
def change_mold_order_status(db: DbSession, user: CurrentUser, order_id: int, target: str = Query(...)):
    obj = db.get(MoldOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="模具订单不存在")
    _apply_transition(obj.status, target, MOLD_TRANSITIONS)
    obj.status = target
    if target == "settled":
        for node in obj.payment_nodes:
            node.is_paid = True
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/mold-orders/{order_id}", tags=["采购管理-模具订单"])
def delete_mold_order(db: DbSession, user: CurrentUser, order_id: int):
    obj = db.get(MoldOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="模具订单不存在")
    if obj.status not in ("designing",):
        raise HTTPException(status_code=400, detail="只有设计中的模具订单可以删除")
    db.delete(obj)
    db.commit()
    return {"ok": True}


# ==================== 样品采购 ====================
@router.get("/sample-orders", response_model=list[SampleOrderOut], tags=["采购管理-样品采购"])
def list_sample_orders(
    db: DbSession,
    user: CurrentUser,
    supplier_id: int | None = Query(None),
    status: str | None = Query(None),
    keyword: str | None = Query(None, description="样品单号/名称模糊搜索"),
):
    stmt = select(SampleOrder).order_by(SampleOrder.id.desc())
    if supplier_id:
        stmt = stmt.where(SampleOrder.supplier_id == supplier_id)
    if status:
        stmt = stmt.where(SampleOrder.status == status)
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(or_(SampleOrder.sample_no.like(like), SampleOrder.sample_name.like(like)))
    return list(db.scalars(stmt))


@router.post("/sample-orders", response_model=SampleOrderOut, tags=["采购管理-样品采购"])
def create_sample_order(db: DbSession, user: CurrentUser, data: SampleOrderIn):
    if db.get(Supplier, data.supplier_id) is None:
        raise HTTPException(status_code=400, detail="供应商不存在")
    cat_id, cat_name = _resolve_category(db, data.product_category_id, data.product_category_name)
    first = data.items[0] if data.items else None
    total = _order_amount(data.items) if data.items else data.quantity * data.unit_price
    obj = SampleOrder(
        sample_no=_gen_no(db, "SP", SampleOrder, SampleOrder.sample_no),
        supplier_id=data.supplier_id,
        product_category_id=cat_id,
        product_category_name=cat_name,
        sample_name=first.sample_name if first else data.sample_name,
        quantity=first.quantity if first else data.quantity,
        unit=first.unit if first else data.unit,
        unit_price=first.unit_price if first else data.unit_price,
        amount=total,
        fee_bearer=data.fee_bearer,
        purpose=data.purpose,
        order_date=data.order_date,
        remark=data.remark,
        status="draft",
        created_by=user.id,
        items=[
            SampleOrderItem(
                product_category_id=cat_id,      # 由表头强制带入，忽略行级传入
                product_category_name=cat_name,
                sample_name=it.sample_name,
                quantity=it.quantity,
                unit=it.unit,
                unit_price=it.unit_price,
                amount=it.quantity * it.unit_price,
            )
            for it in data.items
        ],
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/sample-orders/{order_id}", response_model=SampleOrderOut,
              tags=["采购管理-样品采购"])
def update_sample_order(db: DbSession, user: CurrentUser, order_id: int, data: SampleOrderUpdate):
    obj = db.get(SampleOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="样品单不存在")
    if obj.status != "draft":
        raise HTTPException(status_code=400, detail="只有草稿状态的样品单可以修改")
    payload = data.model_dump(exclude_unset=True)
    # 表头分类：显式传入时校验并更新，随后所有明细行强制同步
    if "product_category_id" in payload:
        cat_id, cat_name = _resolve_category(
            db, data.product_category_id, data.product_category_name
        )
        obj.product_category_id = cat_id
        obj.product_category_name = cat_name
    else:
        cat_id, cat_name = obj.product_category_id, obj.product_category_name
    if "items" in payload:
        obj.items.clear()
        db.flush()
        for it in data.items or []:
            obj.items.append(
                SampleOrderItem(
                    product_category_id=cat_id,
                    product_category_name=cat_name,
                    sample_name=it.sample_name,
                    quantity=it.quantity,
                    unit=it.unit,
                    unit_price=it.unit_price,
                    amount=it.quantity * it.unit_price,
                )
            )
        if data.items:
            first = data.items[0]
            obj.sample_name = first.sample_name
            obj.quantity = first.quantity
            obj.unit = first.unit
            obj.unit_price = first.unit_price
    elif "product_category_id" in payload:
        for row in obj.items:
            row.product_category_id = cat_id
            row.product_category_name = cat_name
    skip = {"items", "product_category_id", "product_category_name"}
    for key, value in payload.items():
        if key not in skip:
            setattr(obj, key, value)
    # 金额：有明细行时按明细合计，否则按主表数量×单价
    obj.amount = _order_amount(obj.items) if obj.items else obj.quantity * obj.unit_price
    db.commit()
    db.refresh(obj)
    return obj


@router.post("/sample-orders/{order_id}/status", response_model=SampleOrderOut,
             tags=["采购管理-样品采购"])
def change_sample_order_status(db: DbSession, user: CurrentUser, order_id: int,
                               target: str = Query(...)):
    obj = db.get(SampleOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="样品单不存在")
    _apply_transition(obj.status, target, SAMPLE_TRANSITIONS)
    obj.status = target
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/sample-orders/{order_id}", tags=["采购管理-样品采购"])
def delete_sample_order(db: DbSession, user: CurrentUser, order_id: int):
    obj = db.get(SampleOrder, order_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="样品单不存在")
    if obj.status != "draft":
        raise HTTPException(status_code=400, detail="只有草稿状态的样品单可以删除")
    db.delete(obj)
    db.commit()
    return {"ok": True}
