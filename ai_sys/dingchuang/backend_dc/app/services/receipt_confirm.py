"""收款单确认：核销应收 + 写资金流水。

从 api/v1/receivable.py 抽出来，是因为「确认」不再由创建动作触发，而是要等审批通过后
由流程回调触发。放在 service 里，API 层和 workfow 回调都能复用，不会互相 import。

口径约定（重要）：
- receivable.received_cny 只统计「已确认」收款单的核销明细，草稿/待审批的明细不计入；
  否则一张挂着审批的收款单会提前占掉应收余额，别人看到的就是假账；
- 所以提交审批时做一次余额校验只为了快速失败，真正以确认时的复核为准。
"""

from datetime import datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func

from app.models import FinanceFundAccount, PaymentTransaction
from app.models.receivable import FinanceReceivable, ReceiptOrder, ReceiptSettlement

ZERO = Decimal("0.00")
TOLERANCE = Decimal("0.005")


def q(value) -> Decimal:
    return Decimal(value or 0).quantize(Decimal("0.01"))


def gen_tx_no(db) -> str:
    prefix = "TX" + datetime.now().strftime("%Y%m%d")
    last = (
        db.query(func.max(PaymentTransaction.transaction_no))
        .filter(PaymentTransaction.transaction_no.like(f"{prefix}%"))
        .scalar()
    )
    seq = 1 if not last else int(last[-4:]) + 1
    return f"{prefix}{seq:04d}"


def received_cny(db, receivable_id: int) -> Decimal:
    """已确认收款单的累计核销（折人民币）。"""
    total = (
        db.query(func.coalesce(func.sum(ReceiptSettlement.amount_cny), 0))
        .join(ReceiptOrder, ReceiptOrder.id == ReceiptSettlement.receipt_id)
        .filter(
            ReceiptSettlement.receivable_id == receivable_id,
            ReceiptOrder.status == "confirmed",
        )
        .scalar()
    )
    return q(total)


def recalc_receivable(db, item: FinanceReceivable) -> None:
    """按已确认的核销明细重算累计已收与状态。"""
    received = received_cny(db, item.id)
    item.received_cny = received
    if item.status == "void":
        return
    if received <= 0:
        item.status = "open"
    elif received + TOLERANCE >= Decimal(item.amount_cny or 0):
        item.status = "settled"
    else:
        item.status = "partial"


def clear_settlements(db, receipt: ReceiptOrder) -> set[int]:
    affected = {s.receivable_id for s in receipt.settlements}
    for row in list(receipt.settlements):
        db.delete(row)
    db.flush()
    receipt.settlements = []
    receipt.settled_cny = ZERO
    return affected


def apply_settlements(db, receipt: ReceiptOrder, items) -> set[int]:
    """校验并写入核销明细。只落明细，不动应收余额——余额留到确认时再算。"""
    affected: set[int] = set()
    used_cny = ZERO
    buffer: list[ReceiptSettlement] = []

    for row in items:
        rec = db.get(FinanceReceivable, row.receivable_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"应收单 {row.receivable_id} 不存在")
        if rec.status == "void":
            raise HTTPException(status_code=400, detail=f"应收单 {rec.receivable_no} 已作废")

        amount_cny = q(Decimal(row.amount) * Decimal(rec.exchange_rate or 1))
        balance = q(Decimal(rec.amount_cny or 0) - received_cny(db, rec.id))
        if amount_cny > balance + TOLERANCE:
            raise HTTPException(
                status_code=400,
                detail=f"应收单 {rec.receivable_no} 余额 ¥{balance}，核销 ¥{amount_cny} 超出",
            )
        used_cny += amount_cny
        affected.add(rec.id)
        buffer.append(
            ReceiptSettlement(
                receipt_id=receipt.id,
                receivable_id=rec.id,
                receivable_no=rec.receivable_no,
                amount=Decimal(row.amount),
                amount_cny=amount_cny,
                remark=row.remark,
            )
        )

    if used_cny > Decimal(receipt.amount_cny or 0) + TOLERANCE:
        raise HTTPException(
            status_code=400,
            detail=f"核销合计 ¥{used_cny} 超过收款金额 ¥{q(receipt.amount_cny)}",
        )

    for row in buffer:
        db.add(row)
    db.flush()
    receipt.settled_cny = used_cny
    return affected


def write_receipt_tx(db, receipt: ReceiptOrder, account: FinanceFundAccount, operator) -> None:
    tx = PaymentTransaction(
        transaction_no=gen_tx_no(db),
        direction=1,
        biz_type="receipt_order",
        biz_id=receipt.id,
        biz_no=receipt.receipt_no,
        counterparty=receipt.customer_name,
        amount=receipt.amount,
        currency=receipt.currency,
        account_id=account.id,
        pay_method=receipt.pay_method or "转账",
        trans_time=datetime.now(),
        operator_id=getattr(operator, "id", None),
        remark=receipt.remark or f"收款单 {receipt.receipt_no} 收款",
        extra={
            "receipt_no": receipt.receipt_no,
            "exchange_rate": str(receipt.exchange_rate),
            "amount_cny": str(receipt.amount_cny),
            "settled_cny": str(receipt.settled_cny),
        },
        idempotent_key=f"receipt_order:{receipt.receipt_no}",
    )
    db.add(tx)
    db.flush()
    receipt.transaction_id = tx.id


def confirm_receipt(db, receipt: ReceiptOrder, operator) -> ReceiptOrder:
    """把收款单落成已确认：复核核销余额 → 重算应收 → 写资金流水。

    复核这步不能省：提交审批期间别的收款单可能已经把同一笔应收核销掉了。
    """
    if receipt.status == "confirmed":
        return receipt
    if receipt.status not in ("draft", "pending"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"收款单当前状态为 {receipt.status}，不可确认",
        )

    affected: set[int] = set()
    used_cny = ZERO
    for row in receipt.settlements:
        rec = db.get(FinanceReceivable, row.receivable_id)
        if rec is None:
            raise HTTPException(status_code=400, detail=f"应收单 {row.receivable_id} 已被删除")
        if rec.status == "void":
            raise HTTPException(status_code=400, detail=f"应收单 {rec.receivable_no} 已作废")
        balance = q(Decimal(rec.amount_cny or 0) - received_cny(db, rec.id))
        if Decimal(row.amount_cny or 0) > balance + TOLERANCE:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"应收单 {rec.receivable_no} 余额 ¥{balance}，"
                    f"本单核销 ¥{q(row.amount_cny)} 已超出，请调整核销明细后重新提交"
                ),
            )
        used_cny += Decimal(row.amount_cny or 0)
        affected.add(rec.id)

    if used_cny > Decimal(receipt.amount_cny or 0) + TOLERANCE:
        raise HTTPException(
            status_code=400,
            detail=f"核销合计 ¥{q(used_cny)} 超过收款金额 ¥{q(receipt.amount_cny)}",
        )

    receipt.settled_cny = used_cny
    receipt.status = "confirmed"
    db.flush()

    for rid in affected:
        rec = db.get(FinanceReceivable, rid)
        if rec is not None:
            recalc_receivable(db, rec)

    if receipt.account_id:
        account = db.get(FinanceFundAccount, receipt.account_id)
        if account is None:
            raise HTTPException(status_code=400, detail="收款账户不存在")
        if receipt.transaction_id is None:
            write_receipt_tx(db, receipt, account, operator)

    db.flush()
    return receipt


def rollback_receipt(db, receipt: ReceiptOrder) -> None:
    """删除/作废前回滚：清核销明细、删资金流水、重算应收。"""
    affected = clear_settlements(db, receipt)
    if receipt.transaction_id:
        tx = db.get(PaymentTransaction, receipt.transaction_id)
        if tx is not None:
            db.delete(tx)
        receipt.transaction_id = None
    db.flush()
    for rid in affected:
        rec = db.get(FinanceReceivable, rid)
        if rec is not None:
            recalc_receivable(db, rec)
