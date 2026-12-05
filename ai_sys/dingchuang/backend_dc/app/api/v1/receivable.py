"""往来管理：应收台账 + 收款单（含核销与审批流）。

约定：
- 应收单登记客户的应收金额（原币 + 汇率 → 折人民币），received_cny 为累计已收；
- 收款单登记实际到账金额，可同时核销多笔应收，核销合计（折人民币）不得超过到账金额，
  差额作为未核销（预收）保留；
- 核销金额按「应收单」的币种与汇率折算，避免与收款币种不一致时口径错乱；
- 收款单提交后先走「设置-工作流设计」里收款单的审批流，通过后才真正核销应收、写资金流水；
  草稿/待审批/已驳回的核销明细不计入应收余额（口径见 services/receipt_confirm.py）。
"""

from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_

from app.api.deps import CurrentUser, DbSession
from app.api.v1.payment_requests import _normalize_money
from app.models import FinanceFundAccount, PaymentTransaction, User, WfTask
from app.models.receivable import (
    RECEIPT_BIZ_LABELS,
    RECEIPT_STATUS_LABELS,
    RECEIVABLE_STATUS_LABELS,
    FinanceReceivable,
    ReceiptOrder,
    ReceiptSettlement,
)
from app.schemas.receivable import (
    ReceiptCreate,
    ReceiptOut,
    ReceiptUpdate,
    ReceivableCreate,
    ReceivableOut,
    ReceivableSummaryOut,
    ReceivableUpdate,
    SettlementIn,
    SettlementOut,
)
from app.services import receipt_confirm, workflow_engine
from app.services.receipt_confirm import (
    apply_settlements,
    clear_settlements,
    confirm_receipt,
    recalc_receivable,
    rollback_receipt,
)

receivables_router = APIRouter(prefix="/finance/receivables", tags=["财务管理-往来管理"])
receipts_router = APIRouter(prefix="/finance/receipts", tags=["财务管理-往来管理"])

ZERO = Decimal("0.00")


def _q(value) -> Decimal:
    return Decimal(value or 0).quantize(Decimal("0.01"))


def _gen_no(db, model, field, prefix: str) -> str:
    head = prefix + datetime.now().strftime("%Y%m%d")
    col = getattr(model, field)
    last = db.query(func.max(col)).filter(col.like(f"{head}%")).scalar()
    seq = 1 if not last else int(last[-4:]) + 1
    return f"{head}{seq:04d}"


# =========================================================================
# 应收台账
# =========================================================================


def _get_receivable(db, rid: int) -> FinanceReceivable:
    item = db.get(FinanceReceivable, rid)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="应收单不存在")
    return item


def _rec_out(item: FinanceReceivable) -> ReceivableOut:
    out = ReceivableOut.model_validate(item)
    out.balance_cny = _q(Decimal(item.amount_cny or 0) - Decimal(item.received_cny or 0))
    out.status_label = RECEIVABLE_STATUS_LABELS.get(item.status, item.status)
    return out


@receivables_router.get("/summary", response_model=ReceivableSummaryOut, summary="应收汇总")
def receivable_summary(db: DbSession, _: CurrentUser) -> ReceivableSummaryOut:
    rows = db.query(FinanceReceivable).filter(FinanceReceivable.status != "void").all()
    total = sum((Decimal(r.amount_cny or 0) for r in rows), ZERO)
    received = sum((Decimal(r.received_cny or 0) for r in rows), ZERO)
    today = date.today()
    overdue = sum(1 for r in rows if r.due_date and r.due_date < today and _q(Decimal(r.amount_cny or 0) - Decimal(r.received_cny or 0)) > ZERO)
    return ReceivableSummaryOut(
        count=len(rows),
        total_cny=_q(total),
        received_cny=_q(received),
        balance_cny=_q(total - received),
        overdue_count=overdue,
    )


@receivables_router.get("", response_model=list[ReceivableOut], summary="应收台账列表")
def list_receivables(
    db: DbSession,
    _: CurrentUser,
    status_filter: str | None = Query(default=None, alias="status"),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=500, le=1000),
) -> list[ReceivableOut]:
    query = db.query(FinanceReceivable)
    if status_filter:
        query = query.filter(FinanceReceivable.status == status_filter)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                FinanceReceivable.customer_name.like(like),
                FinanceReceivable.receivable_no.like(like),
                FinanceReceivable.source_no.like(like),
            )
        )
    rows = query.order_by(FinanceReceivable.id.desc()).limit(limit).all()
    return [_rec_out(r) for r in rows]


@receivables_router.post(
    "", response_model=ReceivableOut, status_code=status.HTTP_201_CREATED, summary="登记应收"
)
def create_receivable(
    payload: ReceivableCreate, db: DbSession, user: CurrentUser
) -> ReceivableOut:
    data = payload.model_dump()
    code, rate, amount_cny = _normalize_money(
        data.get("currency"), data.get("exchange_rate"), data["amount"]
    )
    data["currency"] = code
    data["exchange_rate"] = rate
    data["amount_cny"] = amount_cny
    item = FinanceReceivable(
        receivable_no=_gen_no(db, FinanceReceivable, "receivable_no", "AR"),
        status="open",
        received_cny=ZERO,
        created_by=user.id,
        **data,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _rec_out(item)


@receivables_router.get("/{rid}", response_model=ReceivableOut, summary="应收详情")
def get_receivable(rid: int, db: DbSession, _: CurrentUser) -> ReceivableOut:
    return _rec_out(_get_receivable(db, rid))


@receivables_router.patch("/{rid}", response_model=ReceivableOut, summary="修改应收")
def update_receivable(
    rid: int, payload: ReceivableUpdate, db: DbSession, _: CurrentUser
) -> ReceivableOut:
    item = _get_receivable(db, rid)
    if item.status == "void":
        raise HTTPException(status_code=409, detail="已作废的应收单不能修改")
    data = payload.model_dump(exclude_unset=True)

    if {"amount", "currency", "exchange_rate"} & set(data):
        amount = data.get("amount", item.amount)
        code, rate, amount_cny = _normalize_money(
            data.get("currency", item.currency), data.get("exchange_rate", item.exchange_rate), amount
        )
        data["currency"] = code
        data["exchange_rate"] = rate
        data["amount_cny"] = amount_cny
        if amount_cny + Decimal("0.005") < Decimal(item.received_cny or 0):
            raise HTTPException(status_code=400, detail="应收金额不能小于已核销金额")

    for key, value in data.items():
        setattr(item, key, value)
    recalc_receivable(db, item)
    db.commit()
    db.refresh(item)
    return _rec_out(item)


@receivables_router.delete(
    "/{rid}", status_code=status.HTTP_204_NO_CONTENT, summary="删除应收"
)
def delete_receivable(rid: int, db: DbSession, _: CurrentUser) -> Response:
    item = _get_receivable(db, rid)
    used = (
        db.query(func.count(ReceiptSettlement.id))
        .filter(ReceiptSettlement.receivable_id == rid)
        .scalar()
    )
    if used:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该应收单已有 {used} 条核销记录，不能删除",
        )
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# 应收重算已迁到 services/receipt_confirm.py：只有「已确认」收款单的核销
# 才计入 received_cny，避免挂着审批的单子提前占掉应收余额。


# =========================================================================
# 收款单
# =========================================================================


def _get_receipt(db, rid: int) -> ReceiptOrder:
    item = db.get(ReceiptOrder, rid)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="收款单不存在")
    return item


def _receipt_out(item: ReceiptOrder) -> ReceiptOut:
    out = ReceiptOut.model_validate(item)
    out.settlements = [SettlementOut.model_validate(s) for s in item.settlements]
    out.settled_cny = _q(item.settled_cny)
    out.unsettled_cny = _q(Decimal(item.amount_cny or 0) - Decimal(item.settled_cny or 0))
    out.status_label = RECEIPT_STATUS_LABELS.get(item.status, item.status)
    out.biz_type_label = RECEIPT_BIZ_LABELS.get(item.biz_type, item.biz_type)
    return out


def _submit_flow(db, receipt: ReceiptOrder, user):
    """提交审批：开流程实例；未配置收款单流程时直接确认生效（免审）。"""
    applicant = db.get(User, receipt.created_by) or user
    instance = workflow_engine.start(
        db,
        biz_type="receipt_order",
        biz_id=receipt.id,
        biz_no=receipt.receipt_no,
        applicant=applicant,
        summary=f"{receipt.customer_name} 回款",
        amount=receipt.amount_cny,
        biz_date=receipt.receipt_date,
        snapshot={
            "receipt_no": receipt.receipt_no,
            "customer_name": receipt.customer_name,
            "biz_type": receipt.biz_type,
            "amount": str(receipt.amount),
            "currency": receipt.currency,
            "amount_cny": str(receipt.amount_cny),
            "settled_cny": str(receipt.settled_cny),
            "account_name": receipt.account_name,
        },
    )
    receipt.submitted_at = datetime.now()
    receipt.reject_reason = None

    if instance is None:
        receipt.status = "draft"
        confirm_receipt(db, receipt, user)
    else:
        receipt.status = "pending"
        receipt.wf_instance_id = instance.id
        receipt.current_node_name = instance.current_node_name
    return instance


@receipts_router.get("", response_model=list[ReceiptOut], summary="收款单列表")
def list_receipts(
    db: DbSession,
    _: CurrentUser,
    keyword: str | None = Query(default=None),
    biz_type: str | None = Query(default=None),
    limit: int = Query(default=500, le=1000),
) -> list[ReceiptOut]:
    query = db.query(ReceiptOrder)
    if biz_type:
        query = query.filter(ReceiptOrder.biz_type == biz_type)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                ReceiptOrder.customer_name.like(like),
                ReceiptOrder.receipt_no.like(like),
                ReceiptOrder.remark.like(like),
            )
        )
    rows = query.order_by(ReceiptOrder.id.desc()).limit(limit).all()
    return [_receipt_out(r) for r in rows]


@receipts_router.post(
    "", response_model=ReceiptOut, status_code=status.HTTP_201_CREATED, summary="新增收款单"
)
def create_receipt(
    payload: ReceiptCreate,
    db: DbSession,
    user: CurrentUser,
    submit: bool = Query(default=True, description="创建后直接提交审批，默认是"),
) -> ReceiptOut:
    data = payload.model_dump(exclude={"settlements"})
    code, rate, amount_cny = _normalize_money(
        data.get("currency"), data.get("exchange_rate"), data["amount"]
    )
    data["currency"] = code
    data["exchange_rate"] = rate
    data["amount_cny"] = amount_cny
    data["receipt_date"] = data.get("receipt_date") or date.today()

    if data.get("account_id"):
        account = db.get(FinanceFundAccount, data["account_id"])
        if account is None:
            raise HTTPException(status_code=404, detail="收款账户不存在")
        if not account.is_active:
            raise HTTPException(status_code=400, detail="收款账户已停用")
        data["account_name"] = account.account_name

    receipt = ReceiptOrder(
        receipt_no=_gen_no(db, ReceiptOrder, "receipt_no", "RC"),
        status="draft",
        settled_cny=ZERO,
        created_by=user.id,
        **data,
    )
    db.add(receipt)
    db.flush()

    # 核销明细先落库（待审批期间不计入应收余额），确认时才真正核销
    apply_settlements(db, receipt, payload.settlements)

    if submit:
        _submit_flow(db, receipt, user)

    db.commit()
    db.refresh(receipt)
    return _receipt_out(receipt)


@receipts_router.get("/{rid}", response_model=ReceiptOut, summary="收款单详情")
def get_receipt(rid: int, db: DbSession, _: CurrentUser) -> ReceiptOut:
    return _receipt_out(_get_receipt(db, rid))


@receipts_router.patch("/{rid}", response_model=ReceiptOut, summary="修改收款单")
def update_receipt(
    rid: int, payload: ReceiptUpdate, db: DbSession, user: CurrentUser
) -> ReceiptOut:
    receipt = _get_receipt(db, rid)
    if receipt.status not in ("draft", "rejected"):
        label = RECEIPT_STATUS_LABELS.get(receipt.status, receipt.status)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"当前状态为「{label}」，只有草稿或已驳回的收款单可以修改",
        )

    data = payload.model_dump(exclude_unset=True)
    settlements = data.pop("settlements", None)

    if {"amount", "currency", "exchange_rate"} & set(data):
        amount = data.get("amount", receipt.amount)
        code, rate, amount_cny = _normalize_money(
            data.get("currency", receipt.currency),
            data.get("exchange_rate", receipt.exchange_rate),
            amount,
        )
        data["currency"] = code
        data["exchange_rate"] = rate
        data["amount_cny"] = amount_cny

    if "account_id" in data:
        acc_id = data.get("account_id")
        if acc_id:
            account = db.get(FinanceFundAccount, acc_id)
            if account is None:
                raise HTTPException(status_code=404, detail="收款账户不存在")
            data["account_name"] = account.account_name
        else:
            data["account_name"] = None

    for key, value in data.items():
        setattr(receipt, key, value)

    # 金额/币种变动或显式传入核销明细时，整体重算核销（仍只落明细，不动应收余额）
    old_rows = [
        SettlementIn(receivable_id=s.receivable_id, amount=s.amount, remark=s.remark)
        for s in receipt.settlements
    ]
    clear_settlements(db, receipt)
    rows = settlements if settlements is not None else old_rows
    apply_settlements(db, receipt, rows)

    db.commit()
    db.refresh(receipt)
    return _receipt_out(receipt)


@receipts_router.post("/{rid}/submit", response_model=ReceiptOut, summary="提交审批")
def submit_receipt(rid: int, db: DbSession, user: CurrentUser) -> ReceiptOut:
    receipt = _get_receipt(db, rid)
    if receipt.status not in ("draft", "rejected"):
        label = RECEIPT_STATUS_LABELS.get(receipt.status, receipt.status)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"当前状态为「{label}」，不能提交"
        )
    _submit_flow(db, receipt, user)
    db.commit()
    db.refresh(receipt)
    return _receipt_out(receipt)


@receipts_router.post("/{rid}/withdraw", response_model=ReceiptOut, summary="撤回审批")
def withdraw_receipt(rid: int, db: DbSession, user: CurrentUser) -> ReceiptOut:
    receipt = _get_receipt(db, rid)
    if receipt.status != "pending":
        label = RECEIPT_STATUS_LABELS.get(receipt.status, receipt.status)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"当前状态为「{label}」，不能撤回"
        )
    instance = workflow_engine.running_instance(db, "receipt_order", receipt.id)
    if instance is not None:
        workflow_engine.cancel(db, instance, user, "申请人撤回")
    receipt.status = "draft"
    receipt.current_node_name = None
    db.commit()
    db.refresh(receipt)
    return _receipt_out(receipt)


@receipts_router.delete(
    "/{rid}", status_code=status.HTTP_204_NO_CONTENT, summary="删除收款单（回滚核销）"
)
def delete_receipt(rid: int, db: DbSession, _: CurrentUser) -> Response:
    receipt = _get_receipt(db, rid)
    if receipt.status == "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="收款单正在审批中，请先撤回再删除"
        )
    if receipt.status == "confirmed":
        rollback_receipt(db, receipt)
    else:
        clear_settlements(db, receipt)
    db.flush()
    db.delete(receipt)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
