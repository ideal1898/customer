"""请款池链路：单号规则 + 分录匹配（按来源请款池类型）+ 审批生成凭证。

设计：
- 池单号 = 前缀 + 申请年月 YYYYMM + 5位流水，按「前缀+年月」独立递增：
    purchase→pur / first_leg→logistic / overseas_warehouse→wh_logistic / operation→SO
- 分录规则三维匹配：entity + source + pool_cat（来源请款池类型）
- 请款申请单审批通过后自动生成记账凭证（幂等），复用 finance_v2 的 Voucher/VoucherEntry 表
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func

from app.models.finance_v2 import AccountingRule, Voucher, VoucherEntry
from app.models.payment_request import PaymentRequest

# 池单号前缀（来源请款池类型 → 前缀）
POOL_NO_PREFIX = {
    "purchase": "pur",
    "first_leg": "logistic",
    "overseas_warehouse": "wh_logistic",
    "operation": "SO",
    "rent": "rent",
}
POOL_CAT_LABELS = {
    "purchase": "采购款",
    "first_leg": "头程款",
    "overseas_warehouse": "海外仓款",
    "operation": "运营款",
    "rent": "租金请款申请单",
}
Q2 = Decimal("0.01")


def money(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Q2)


def gen_pool_no(db, category: str, apply_date: date | None) -> str:
    """按分类前缀 + 申请年月 + 5位流水生成请款池单号。"""
    from app.models.payment_pool import PaymentPoolItem
    prefix = POOL_NO_PREFIX.get(category, "purchase")
    ym = (apply_date or date.today()).strftime("%Y%m")
    head = f"{prefix}{ym}"
    last = (
        db.query(func.max(PaymentPoolItem.item_no))
        .filter(PaymentPoolItem.item_no.like(f"{head}%"))
        .scalar()
    )
    seq = 1 if not last else int(last[len(head):]) + 1
    return f"{head}{seq:05d}"


def _next_voucher_no(db, entity: str) -> str:
    head = "JZ" + datetime.now().strftime("%Y%m%d")
    last = (
        db.query(func.max(Voucher.voucher_no))
        .filter(Voucher.voucher_no.like(f"{head}%"), Voucher.entity == entity)
        .scalar()
    )
    seq = 1 if not last else int(last[-3:]) + 1
    return f"{head}{seq:03d}"


def match_pool_rule(db, entity: str, pool_cat: str) -> AccountingRule | None:
    """分录规则：主体 + 单据(request) + 来源请款池类型 三维精确匹配。"""
    if not pool_cat:
        return None
    return (
        db.query(AccountingRule)
        .filter(
            AccountingRule.entity == entity,
            AccountingRule.source == "request",
            AccountingRule.pool_cat == pool_cat,
            AccountingRule.is_active.is_(True),
        )
        .order_by(AccountingRule.priority, AccountingRule.id)
        .first()
    )


def _credit_subject(db, rule: AccountingRule, entity: str, pay_account_id) -> str:
    if rule.credit_mode == "fixed" and rule.credit_subject:
        return rule.credit_subject
    if entity == "hk":
        return "1010 银行存款（万里汇） Bank at WF"
    if not pay_account_id:
        return "1002 银行存款"
    from app.models.finance_v2 import FinanceFundAccount
    acc = db.get(FinanceFundAccount, pay_account_id)
    if not acc:
        return "1002 银行存款"
    nature = getattr(acc, "account_nature", None) or "company"
    atype = (acc.account_type or "").lower()
    if nature == "personal":
        return f"122101 其他应收款-备用金-{acc.owner_entity or acc.account_name}"
    if atype == "cash":
        return "1001 库存现金"
    return getattr(acc, "default_subject", None) or "1002 银行存款"


def create_voucher_for_request(db, req: PaymentRequest, user) -> Voucher | None:
    """请款申请单审批通过 → 生成凭证（幂等）。未命中规则返回 None。"""
    if req.voucher_id:
        return db.get(Voucher, req.voucher_id)
    entity = req.entity or "mainland"
    pool_cat = req.pool_cat or "purchase"
    rule = match_pool_rule(db, entity, pool_cat)
    if not rule:
        return None

    credit = _credit_subject(db, rule, entity, req.pay_account_id)
    amount = money(req.amount)
    fee = money(req.fee) if entity == "hk" else Decimal("0")
    total = amount + fee

    v = Voucher()
    v.voucher_no = _next_voucher_no(db, entity)
    v.voucher_date = req.apply_date or date.today()
    v.entity = entity
    v.source_type = "payment_request"
    v.source_id = req.id
    v.source_no = req.request_no
    v.summary = req.purpose or POOL_CAT_LABELS.get(pool_cat, pool_cat)
    v.currency = req.currency
    v.total_debit = total
    v.total_credit = total
    v.status = "posted"
    v.rcv_name = req.rcv_name or req.payee
    v.account_type = req.account_type
    v.rcv_account = req.rcv_account
    v.rcv_remark = req.rcv_remark
    v.posted_at = datetime.now()
    v.created_by = getattr(user, "id", None)
    db.add(v)
    db.flush()

    # 单据可提供的辅助维度候选值：产品分类 / 部门 / 收款方→供应商
    aux_candidates = {
        "product_category": req.product_cat,
        "department": req.department,
        "supplier": req.payee,
    }
    lines = [("debit", rule.debit_subject, amount, False)]
    if fee > 0:
        lines.append(("debit", rule.fee_subject or "5200 银行手续费 Bank charges", fee, True))
    lines.append(("credit", credit, total, False))
    for i, (direction, subject, amt, is_fee) in enumerate(lines, 1):
        # 延迟导入，避免 services 与 api 循环依赖
        from app.api.v1.finance_v2 import auto_auxiliaries, _aux_text, _write_entry_auxiliaries
        auxs, dim_names = auto_auxiliaries(db, subject, aux_candidates)
        aux_text = _aux_text(auxs, dim_names)
        e = VoucherEntry(
            voucher_id=v.id, line_no=i, direction=direction, subject=subject,
            amount=amt, currency=req.currency, exchange_rate=req.exchange_rate or Decimal("1"),
            auxiliary=aux_text, summary=v.summary, is_fee=is_fee,
        )
        db.add(e)
        db.flush()
        if auxs:
            _write_entry_auxiliaries(db, e.id, auxs)

    req.voucher_id = v.id
    db.flush()
    return v
