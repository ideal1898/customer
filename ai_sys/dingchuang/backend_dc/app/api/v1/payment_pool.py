"""请款池：待付事项登记 → 勾选生成请款申请单。

与请款申请单的分工：
- 池子（本模块）只负责收集付款需求，字段是请款申请单的"预填"；
- 生成请款申请单时把池内事项转成 PaymentRequest（默认草稿，可选择直接提交审批），
  池内事项置 generated 并回写请款申请单号，一条需求只能生成一张单；
- 付款仍由请款申请单/请款池批量付款接口完成，池内事项不重复记账。
"""

from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_

from app.api.deps import CurrentUser, DbSession
from app.api.v1.payment_requests import (
    _gen_request_no,
    _normalize_money,
    _sync_dict_snapshots,
)
from app.models import AccountingSubject, FinanceExpenseType, PaymentRequest
from app.services import pool_chain, wecom_approval
from app.models.payment_pool import (
    POOL_CATEGORIES,
    POOL_CATEGORY_LABELS,
    POOL_STATUS_LABELS,
    SETTLE_TYPE_LABELS,
    PaymentPoolItem,
)
from app.schemas.payment_pool import (
    GenerateItemResult,
    GeneratePayload,
    GenerateResult,
    PoolItemCreate,
    PoolItemOut,
    PoolItemUpdate,
)

router = APIRouter(prefix="/finance/payment-pool", tags=["财务管理-请款池"])

EDITABLE = {"pending"}


def _gen_item_no(db, category: str = "purchase", apply_date=None) -> str:
    return pool_chain.gen_pool_no(db, category, apply_date)


def _get_item(db, item_id: int) -> PaymentPoolItem:
    item = db.get(PaymentPoolItem, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="请款池事项不存在")
    return item


def _to_out(item: PaymentPoolItem) -> PoolItemOut:
    out = PoolItemOut.model_validate(item)
    out.status_label = POOL_STATUS_LABELS.get(item.status, item.status)
    out.settle_type_label = SETTLE_TYPE_LABELS.get(item.settle_type, item.settle_type)
    out.category_label = POOL_CATEGORY_LABELS.get(item.category, item.category)
    return out


def _sync_snapshots(db, data: dict) -> None:
    """费用类型/会计科目转名称快照，字典改名不影响历史事项。"""
    if "expense_type_id" in data:
        et_id = data["expense_type_id"]
        if et_id:
            et = db.get(FinanceExpenseType, et_id)
            if et is None:
                raise HTTPException(status_code=404, detail="费用类型不存在")
            data["expense_type_name"] = et.name
        else:
            data["expense_type_name"] = None

    if "subject_id" in data:
        subject_id = data["subject_id"]
        if subject_id:
            subject = db.get(AccountingSubject, subject_id)
            if subject is None:
                raise HTTPException(status_code=404, detail="会计科目不存在")
            if not subject.is_leaf:
                raise HTTPException(status_code=400, detail="只能选择末级科目")
            data["subject_code"] = subject.code
            data["subject_name"] = subject.name
        else:
            data["subject_code"] = None
            data["subject_name"] = None


def _apply_money(data: dict, amount: Decimal | None, currency: str | None, rate) -> None:
    code, real_rate, amount_cny = _normalize_money(currency, rate, amount)
    data["currency"] = code
    data["exchange_rate"] = real_rate
    data["amount_cny"] = amount_cny


# --- 固定路径需在 /{item_id} 之前 ---------------------------------------


@router.get("/summary", summary="请款池汇总")
def pool_summary(
    db: DbSession,
    _: CurrentUser,
    category: str | None = Query(default=None, description="款项分类，空为全部"),
) -> dict:
    pending_query = db.query(PaymentPoolItem).filter(PaymentPoolItem.status == "pending")
    generated_query = db.query(func.count(PaymentPoolItem.id)).filter(
        PaymentPoolItem.status == "generated"
    )
    if category:
        pending_query = pending_query.filter(PaymentPoolItem.category == category)
        generated_query = generated_query.filter(PaymentPoolItem.category == category)

    rows = pending_query.all()
    total = sum((Decimal(r.amount_cny or 0) for r in rows), Decimal("0"))
    by_currency: dict[str, dict] = {}
    for r in rows:
        bucket = by_currency.setdefault(
            r.currency, {"currency": r.currency, "amount": Decimal("0"), "count": 0}
        )
        bucket["amount"] += Decimal(r.amount or 0)
        bucket["count"] += 1
    generated = generated_query.scalar()
    return {
        "count": len(rows),
        "total_cny": total.quantize(Decimal("0.01")),
        "by_currency": [
            {
                "currency": v["currency"],
                "amount": v["amount"].quantize(Decimal("0.01")),
                "count": v["count"],
            }
            for v in by_currency.values()
        ],
        "generated_count": generated or 0,
    }


@router.get("/categories", summary="请款池分类统计（左侧分类栏）")
def category_stats(db: DbSession, _: CurrentUser) -> dict:
    rows = (
        db.query(
            PaymentPoolItem.category,
            PaymentPoolItem.status,
            func.count(PaymentPoolItem.id),
            func.coalesce(func.sum(PaymentPoolItem.amount_cny), 0),
        )
        .group_by(PaymentPoolItem.category, PaymentPoolItem.status)
        .all()
    )

    buckets: dict[str, dict] = {
        code: {
            "code": code,
            "label": label,
            "pending_count": 0,
            "pending_amount_cny": Decimal("0"),
            "generated_count": 0,
        }
        for code, label in POOL_CATEGORIES
    }

    for code, item_status, count, amount in rows:
        bucket = buckets.get(code)
        if bucket is None:  # 历史数据里的未知分类，兜底展示
            bucket = buckets[code] = {
                "code": code,
                "label": POOL_CATEGORY_LABELS.get(code, code) or "未分类",
                "pending_count": 0,
                "pending_amount_cny": Decimal("0"),
                "generated_count": 0,
            }
        if item_status == "pending":
            bucket["pending_count"] += count
            bucket["pending_amount_cny"] += Decimal(amount or 0)
        elif item_status == "generated":
            bucket["generated_count"] += count

    categories = []
    for bucket in buckets.values():
        categories.append(
            {
                **bucket,
                "pending_amount_cny": bucket["pending_amount_cny"].quantize(Decimal("0.01")),
            }
        )

    return {
        "total": {
            "pending_count": sum(c["pending_count"] for c in categories),
            "pending_amount_cny": sum(
                (c["pending_amount_cny"] for c in categories), Decimal("0.00")
            ),
            "generated_count": sum(c["generated_count"] for c in categories),
        },
        "categories": categories,
    }


@router.post("/generate", response_model=GenerateResult, summary="勾选事项生成请款申请单")
def generate_requests(
    payload: GeneratePayload, db: DbSession, user: CurrentUser
) -> GenerateResult:
    result = GenerateResult()
    applicant = getattr(user, "full_name", None) or user.username

    for pool_id in payload.ids:
        item = db.get(PaymentPoolItem, pool_id)
        if item is None:
            result.skipped.append(
                GenerateItemResult(pool_id=pool_id, ok=False, message="池事项不存在")
            )
            continue
        if item.status != "pending":
            result.skipped.append(
                GenerateItemResult(
                    pool_id=pool_id,
                    item_no=item.item_no,
                    ok=False,
                    message=f"当前状态为「{POOL_STATUS_LABELS.get(item.status, item.status)}」，不能生成请款申请单",
                )
            )
            continue

        request = PaymentRequest(
            request_no=_gen_request_no(db),
            applicant_id=user.id,
            applicant_name=item.applicant_name or applicant,
            department=(payload.department or item.department),
            apply_date=date.today(),
            purpose=item.title,
            payment_note=getattr(item, "payment_note", None),
            is_paid=bool(getattr(item, "is_paid", False)),
            pool_no=item.item_no,
            pool_cat=item.category,
            product_cat=getattr(item, "product_cat", None),
            entity=getattr(item, "entity", "mainland"),
            account_type=getattr(item, "account_type", "bank") or "bank",
            rcv_account=getattr(item, "rcv_account", None) or item.payee_account_no,
            rcv_name=getattr(item, "rcv_name", None),
            rcv_bank=getattr(item, "rcv_bank", None) or item.payee_bank,
            rcv_remark=getattr(item, "rcv_remark", None),
            fee=getattr(item, "fee", Decimal("0")) or Decimal("0"),
            pay_account_id=getattr(item, "pay_account_id", None),
            expense_type_id=item.expense_type_id,
            expense_type_name=item.expense_type_name,
            subject_id=item.subject_id,
            subject_code=item.subject_code,
            subject_name=item.subject_name,
            amount=item.amount,
            currency=item.currency,
            exchange_rate=item.exchange_rate,
            amount_cny=item.amount_cny,
            payee=item.payee,
            payee_account_no=item.payee_account_no,
            payee_bank=item.payee_bank,
            expect_pay_date=item.expect_pay_date,
            settle_type=item.settle_type,
            status="draft",
            submitted_at=None,
            remark=(payload.remark or item.remark or None),
        )
        db.add(request)
        db.flush()  # 拿到 request.id，同时让下一条单号查询能读到已插入数据

        # 企微直连：生成后提交走企微审批（请款说明必填、申请人需绑定企微）
        # 单条失败只 expunge 这张单（池事项保持 pending 可重试），不 rollback 整个批量事务
        if payload.submit and wecom_approval.enabled():
            note = (request.payment_note or "").strip()
            fail_msg = None
            if not note:
                fail_msg = "请款说明不能为空，无法提交企微审批"
            else:
                try:
                    wecom_approval.submit(db, request)
                    request.status = "pending"
                    request.current_node_name = "企微审批中"
                except Exception as exc:
                    fail_msg = f"提交企微审批失败：{exc}"
            if fail_msg:
                db.expunge(request)  # 丢弃这张单，池事项不动，下次还能重新生成
                result.skipped.append(
                    GenerateItemResult(pool_id=pool_id, item_no=item.item_no, ok=False,
                                       message=fail_msg)
                )
                continue

        item.status = "generated"
        item.request_id = request.id
        item.request_no = request.request_no
        item.generated_at = datetime.now()

        # 回写关联资金流水（由「资金流水→生成池项」转入的），把请款申请单号带回流水
        from sqlalchemy import text as _text
        db.execute(
            _text("UPDATE finance_cash_flow SET req_id = :rid, req_no = :rno, updated_at = NOW() WHERE pool_item_id = :pid"),
            {"rid": request.id, "rno": request.request_no, "pid": item.id},
        )

        result.generated.append(
            GenerateItemResult(
                pool_id=pool_id,
                item_no=item.item_no,
                request_id=request.id,
                request_no=request.request_no,
            )
        )

    db.commit()
    return result


# --- 池内事项 CRUD ------------------------------------------------------


@router.get("", response_model=list[PoolItemOut], summary="请款池列表")
def list_items(
    db: DbSession,
    _: CurrentUser,
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None, description="款项分类，空为全部"),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=500, le=1000),
) -> list[PoolItemOut]:
    query = db.query(PaymentPoolItem)
    if status_filter:
        query = query.filter(PaymentPoolItem.status == status_filter)
    if category:
        query = query.filter(PaymentPoolItem.category == category)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                PaymentPoolItem.title.like(like),
                PaymentPoolItem.payee.like(like),
                PaymentPoolItem.item_no.like(like),
                PaymentPoolItem.department.like(like),
            )
        )
    rows = query.order_by(PaymentPoolItem.id.desc()).limit(limit).all()
    return [_to_out(r) for r in rows]


@router.post("", response_model=PoolItemOut, status_code=status.HTTP_201_CREATED, summary="新增池事项")
def create_item(payload: PoolItemCreate, db: DbSession, user: CurrentUser) -> PoolItemOut:
    data = payload.model_dump()
    _sync_snapshots(db, data)
    _apply_money(data, data["amount"], data.get("currency"), data.get("exchange_rate"))
    item = PaymentPoolItem(
        item_no=_gen_item_no(db, data.get("category"), data.get("apply_date")), status="pending", created_by=user.id, **data
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_out(item)


@router.get("/{item_id}", response_model=PoolItemOut, summary="池事项详情")
def get_item(item_id: int, db: DbSession, _: CurrentUser) -> PoolItemOut:
    return _to_out(_get_item(db, item_id))


@router.patch("/{item_id}", response_model=PoolItemOut, summary="修改池事项（仅待生成）")
def update_item(
    item_id: int, payload: PoolItemUpdate, db: DbSession, _: CurrentUser
) -> PoolItemOut:
    item = _get_item(db, item_id)
    if item.status not in EDITABLE:
        label = POOL_STATUS_LABELS.get(item.status, item.status)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"当前状态为「{label}」，不能再修改",
        )
    data = payload.model_dump(exclude_unset=True)
    _sync_snapshots(db, data)

    if "amount" in data or "currency" in data or "exchange_rate" in data:
        amount = data.get("amount", item.amount)
        currency = data.get("currency", item.currency)
        rate = data.get("exchange_rate", item.exchange_rate)
        _apply_money(data, amount, currency, rate)

    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return _to_out(item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除池事项")
def delete_item(item_id: int, db: DbSession, _: CurrentUser) -> Response:
    item = _get_item(db, item_id)
    if item.status == "generated":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该事项已生成请款申请单 {item.request_no}，不能删除",
        )
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{item_id}/cancel", response_model=PoolItemOut, summary="作废池事项")
def cancel_item(item_id: int, db: DbSession, _: CurrentUser) -> PoolItemOut:
    item = _get_item(db, item_id)
    if item.status == "generated":
        raise HTTPException(status_code=409, detail="已生成请款申请单的事项不能作废")
    item.status = "cancelled"
    db.commit()
    db.refresh(item)
    return _to_out(item)
