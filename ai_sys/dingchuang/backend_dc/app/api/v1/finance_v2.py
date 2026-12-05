"""财务扩展 API：请款类型 / 收款账号档案 / 其他请款申请单 / 分录规则 / 记账凭证。

分录引擎：match_rule(entity, source, request_type_id) 三维精确匹配，priority 小者优先。
贷方 @account 按付款账户动态带出：
  - mainland + company → 1002 银行存款
  - mainland + personal → 1221 其他应收款-备用金（按持有主体）
  - mainland + cash → 1001 库存现金
  - hk（万里汇） → 1010 银行存款（万里汇），手续费 5200 单独一借
"""

import hashlib
import uuid
from datetime import date, datetime
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.models import (
    AccountingRule,
    AccountingSubject,
    AuxiliaryDimension,
    AuxiliaryArchive,
    FinanceFundAccount,
    OtherPaymentRequest,
    PayeeAccount,
    PaymentRequest,
    RequestType,
    SubjectAuxiliary,
    User,
    Voucher,
    VoucherEntry,
    VoucherEntryAuxiliary,
)
from app.models.finance_v2 import ENTITY_LABELS, SOURCE_LABELS, VoucherAttachment

router = APIRouter(prefix="/finance/v2", tags=["财务管理-请款凭证扩展"])

Q2 = Decimal("0.01")

ALLOWED_VOUCHER_EXT = {
    ".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif",
    ".doc", ".docx", ".xls", ".xlsx", ".csv", ".zip", ".rar", ".7z", ".txt",
}
MAX_VOUCHER_ATTACHMENT_SIZE = 20 * 1024 * 1024


def _voucher_upload_root() -> Path:
    root = Path(getattr(settings, "UPLOAD_DIR", "/home/ubuntu/app_data/qiyuan_sys_erp/uploads"))
    root.mkdir(parents=True, exist_ok=True)
    return root



def _stable_rt_id(pool_cat: str) -> int:
    """pool_cat → 稳定正整数，填旧列 request_type_id（沿用数据库旧唯一约束）。"""
    return int(hashlib.md5(pool_cat.encode("utf-8")).hexdigest()[:8], 16) % 2_000_000_000


def money(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Q2, rounding=ROUND_HALF_UP)


def next_no(db, prefix: str, table, col, entity: str | None = None) -> str:
    """按当天日期 + 当天最大序号生成单号，无需额外序列表。"""
    today = date.today().strftime("%Y%m%d")
    like = f"{prefix}-{today}-%"
    q = db.query(func.max(col)).filter(col.like(like))
    if entity is not None:
        q = q.filter(table.entity == entity)
    last = q.scalar()
    seq = 1
    if last:
        try:
            seq = int(str(last).rsplit("-", 1)[-1]) + 1
        except ValueError:
            seq = 1
    return f"{prefix}-{today}-{seq:03d}"


# ==================== 请款类型 ====================

class RequestTypeIn(BaseModel):
    name: str
    source: str = "request"
    nature: str = "expense"
    default_debit_subject: str | None = None
    default_debit_subject_hk: str | None = None
    is_active: bool = True
    sort: int = 0
    remark: str | None = None


@router.get("/request-types")
def list_request_types(
    db: DbSession, _: CurrentUser, source: str | None = None
) -> list[dict]:
    q = db.query(RequestType)
    if source:
        q = q.filter(RequestType.source == source)
    rows = q.order_by(RequestType.sort, RequestType.id).all()
    return [_rt(r) for r in rows]


def _rt(r: RequestType) -> dict:
    return {
        "id": r.id, "name": r.name, "source": r.source, "nature": r.nature,
        "default_debit_subject": r.default_debit_subject,
        "default_debit_subject_hk": r.default_debit_subject_hk,
        "is_active": r.is_active, "sort": r.sort, "remark": r.remark,
    }


@router.post("/request-types")
def create_request_type(payload: RequestTypeIn, db: DbSession, _: CurrentUser) -> dict:
    dup = db.query(RequestType).filter(
        RequestType.source == payload.source, RequestType.name == payload.name
    ).first()
    if dup:
        raise HTTPException(400, "同一单据下请款类型名称重复")
    r = RequestType(**payload.model_dump())
    db.add(r)
    db.commit()
    db.refresh(r)
    return _rt(r)


@router.put("/request-types/{rid}")
def update_request_type(rid: int, payload: RequestTypeIn, db: DbSession, _: CurrentUser) -> dict:
    r = db.get(RequestType, rid)
    if not r:
        raise HTTPException(404, "请款类型不存在")
    for k, v in payload.model_dump().items():
        setattr(r, k, v)
    db.commit()
    db.refresh(r)
    return _rt(r)


@router.delete("/request-types/{rid}")
def delete_request_type(rid: int, db: DbSession, _: CurrentUser) -> dict:
    r = db.get(RequestType, rid)
    if not r:
        raise HTTPException(404, "请款类型不存在")
    used = db.query(OtherPaymentRequest).filter(OtherPaymentRequest.request_type_id == rid).count()
    if used:
        raise HTTPException(400, f"已有 {used} 张请款申请单使用，不能删除")
    db.delete(r)
    db.commit()
    return {"ok": True}


# ==================== 收款账号档案 ====================

class PayeeIn(BaseModel):
    account_type: str = "bank"
    account_no: str
    account_name: str
    bank_name: str | None = None
    remark: str | None = None
    is_active: bool = True


@router.get("/payee-accounts")
def list_payees(db: DbSession, _: CurrentUser, account_type: str | None = None) -> list[dict]:
    q = db.query(PayeeAccount)
    if account_type:
        q = q.filter(PayeeAccount.account_type == account_type)
    return [_payee(r) for r in q.order_by(PayeeAccount.id).all()]


def _payee(r: PayeeAccount) -> dict:
    return {
        "id": r.id, "account_type": r.account_type, "account_no": r.account_no,
        "account_name": r.account_name, "bank_name": r.bank_name,
        "remark": r.remark, "is_active": r.is_active,
    }


@router.post("/payee-accounts")
def create_payee(payload: PayeeIn, db: DbSession, _: CurrentUser) -> dict:
    r = PayeeAccount(**payload.model_dump())
    db.add(r)
    db.commit()
    db.refresh(r)
    return _payee(r)


@router.put("/payee-accounts/{pid}")
def update_payee(pid: int, payload: PayeeIn, db: DbSession, _: CurrentUser) -> dict:
    r = db.get(PayeeAccount, pid)
    if not r:
        raise HTTPException(404, "收款账号不存在")
    for k, v in payload.model_dump().items():
        setattr(r, k, v)
    db.commit()
    db.refresh(r)
    return _payee(r)


@router.delete("/payee-accounts/{pid}")
def delete_payee(pid: int, db: DbSession, _: CurrentUser) -> dict:
    r = db.get(PayeeAccount, pid)
    if not r:
        raise HTTPException(404, "收款账号不存在")
    db.delete(r)
    db.commit()
    return {"ok": True}


# ==================== 分录规则 ====================

class RuleIn(BaseModel):
    name: str
    entity: str = "mainland"
    source: str = "request"
    pool_cat: str = Field(description="来源请款池类型，如 other/purchase/first_leg/overseas_warehouse/operation")
    debit_subject: str
    credit_mode: str = "account"
    credit_subject: str | None = None
    fee_subject: str | None = None
    priority: int = 99
    is_active: bool = True
    remark: str | None = None


@router.get("/rules")
def list_rules(
    db: DbSession, _: CurrentUser,
    entity: str | None = None, source: str | None = None,
) -> list[dict]:
    q = db.query(AccountingRule)
    if entity:
        q = q.filter(AccountingRule.entity == entity)
    if source:
        q = q.filter(AccountingRule.source == source)
    return [_rule(r) for r in q.order_by(AccountingRule.priority, AccountingRule.id).all()]


def _rule(r: AccountingRule) -> dict:
    return {
        "id": r.id, "name": r.name, "entity": r.entity, "source": r.source,
        "pool_cat": r.pool_cat, "debit_subject": r.debit_subject,
        "credit_mode": r.credit_mode, "credit_subject": r.credit_subject,
        "fee_subject": r.fee_subject, "priority": r.priority,
        "is_active": r.is_active, "remark": r.remark,
    }


@router.post("/rules")
def create_rule(payload: RuleIn, db: DbSession, _: CurrentUser) -> dict:
    dup = db.query(AccountingRule).filter(
        AccountingRule.entity == payload.entity,
        AccountingRule.source == payload.source,
        AccountingRule.pool_cat == payload.pool_cat,
    ).first()
    if dup:
        raise HTTPException(400, "该主体+单据+来源请款池类型已有规则")
    data_ = payload.model_dump()
    data_["request_type_id"] = _stable_rt_id(payload.pool_cat)
    r = AccountingRule(**data_)
    db.add(r)
    db.commit()
    db.refresh(r)
    return _rule(r)


@router.put("/rules/{rid}")
def update_rule(rid: int, payload: RuleIn, db: DbSession, _: CurrentUser) -> dict:
    r = db.get(AccountingRule, rid)
    if not r:
        raise HTTPException(404, "规则不存在")
    for k, v in payload.model_dump().items():
        setattr(r, k, v)
    r.request_type_id = _stable_rt_id(payload.pool_cat)
    db.commit()
    db.refresh(r)
    return _rule(r)


@router.delete("/rules/{rid}")
def delete_rule(rid: int, db: DbSession, _: CurrentUser) -> dict:
    r = db.get(AccountingRule, rid)
    if not r:
        raise HTTPException(404, "规则不存在")
    db.delete(r)
    db.commit()
    return {"ok": True}


@router.post("/rules/test")
def test_rule(
    payload: dict, db: DbSession, _: CurrentUser
) -> dict:
    entity = payload.get("entity", "mainland")
    source = payload.get("source", "request")
    pool_cat = payload.get("pool_cat")
    from app.services import pool_chain
    r = pool_chain.match_pool_rule(db, entity, pool_cat)
    if not r:
        return {"matched": False, "message": "未命中任何启用规则"}
    credit = credit_subject_for(db, r, payload.get("pay_account_id"))
    return {
        "matched": True, "rule": _rule(r),
        "debit_subject": r.debit_subject, "credit_subject": credit,
        "fee_subject": r.fee_subject if entity == "hk" else None,
    }


def match_rule(db, entity: str, source: str, pool_cat=None) -> AccountingRule | None:
    """兼容旧调用：按来源请款池类型匹配（pool_cat）。"""
    from app.services import pool_chain
    if isinstance(pool_cat, int) or (isinstance(pool_cat, str) and pool_cat.isdigit()):
        return (
            db.query(AccountingRule)
            .filter(AccountingRule.entity == entity, AccountingRule.request_type_id == int(pool_cat),
                    AccountingRule.is_active.is_(True))
            .order_by(AccountingRule.priority, AccountingRule.id)
            .first()
        )
    return pool_chain.match_pool_rule(db, entity, pool_cat or "")


def credit_subject_for(db, rule: AccountingRule, pay_account_id) -> str:
    if rule.credit_mode == "fixed" and rule.credit_subject:
        return rule.credit_subject
    acc = db.get(FinanceFundAccount, pay_account_id) if pay_account_id else None
    if rule.entity == "hk":
        return "1010 银行存款（万里汇） Bank at WF"
    if not acc:
        return "1002 银行存款"
    nature = (getattr(acc, "account_nature", None) or "company")
    atype = (acc.account_type or "").lower()
    if nature == "personal":
        return f"122101 其他应收款-备用金-{acc.owner_entity or acc.account_name}"
    if atype == "cash":
        return "1001 库存现金"
    return getattr(acc, "default_subject", None) or "1002 银行存款"


# ==================== 其他请款申请单 ====================

class OtherRequestIn(BaseModel):
    entity: str = "mainland"
    applicant_name: str = ""
    department: str | None = None
    apply_date: date | None = None
    purpose: str = ""
    request_type_id: int
    subject_code: str | None = None
    subject_name: str | None = None
    amount: Decimal
    currency: str = "CNY"
    exchange_rate: Decimal = Decimal("1")
    fee: Decimal = Decimal("0")
    pay_account_id: int | None = None
    account_type: str = "bank"
    payee: str
    payee_account_id: int | None = None
    rcv_account: str | None = None
    rcv_name: str | None = None
    rcv_bank: str | None = None
    rcv_remark: str | None = None
    expect_pay_date: date | None = None
    status: str = "draft"
    remark: str | None = None


def _orr(r: OtherPaymentRequest) -> dict:
    return {
        "id": r.id, "request_no": r.request_no, "entity": r.entity,
        "entity_label": ENTITY_LABELS.get(r.entity, r.entity),
        "applicant_name": r.applicant_name, "department": r.department,
        "apply_date": r.apply_date.isoformat() if r.apply_date else None,
        "purpose": r.purpose, "request_type_id": r.request_type_id,
        "request_type_name": r.request_type_name,
        "subject_code": r.subject_code, "subject_name": r.subject_name,
        "amount": float(r.amount), "currency": r.currency,
        "exchange_rate": float(r.exchange_rate), "amount_cny": float(r.amount_cny),
        "fee": float(r.fee), "pay_account_id": r.pay_account_id,
        "pay_account_name": r.pay_account_name, "account_type": r.account_type,
        "payee": r.payee, "payee_account_id": r.payee_account_id,
        "rcv_account": r.rcv_account, "rcv_name": r.rcv_name, "rcv_bank": r.rcv_bank,
        "rcv_remark": r.rcv_remark,
        "expect_pay_date": r.expect_pay_date.isoformat() if r.expect_pay_date else None,
        "status": r.status, "voucher_id": r.voucher_id, "remark": r.remark,
    }


@router.get("/other-requests")
def list_other_requests(
    db: DbSession, _: CurrentUser,
    status: str | None = None, entity: str | None = None,
    keyword: str | None = None, limit: int = 200,
) -> list[dict]:
    q = db.query(OtherPaymentRequest)
    if status:
        q = q.filter(OtherPaymentRequest.status == status)
    if entity:
        q = q.filter(OtherPaymentRequest.entity == entity)
    if keyword:
        kw = f"%{keyword}%"
        q = q.filter(
            (OtherPaymentRequest.request_no.like(kw))
            | (OtherPaymentRequest.purpose.like(kw))
            | (OtherPaymentRequest.payee.like(kw))
            | (OtherPaymentRequest.rcv_account.like(kw))
        )
    return [_orr(r) for r in q.order_by(OtherPaymentRequest.id.desc()).limit(limit).all()]


@router.post("/other-requests")
def create_other_request(payload: OtherRequestIn, db: DbSession, user: CurrentUser) -> dict:
    return _save_other_request(None, payload, db, user)


@router.put("/other-requests/{rid}")
def update_other_request(rid: int, payload: OtherRequestIn, db: DbSession, user: CurrentUser) -> dict:
    return _save_other_request(rid, payload, db, user)


def _save_other_request(rid, payload: OtherRequestIn, db, user) -> dict:
    rt = db.get(RequestType, payload.request_type_id)
    if not rt:
        raise HTTPException(400, "请款类型不存在")
    if payload.account_type == "bank" and not payload.rcv_account:
        raise HTTPException(400, "银行转账必须从档案选择收款账号")
    acc = db.get(FinanceFundAccount, payload.pay_account_id) if payload.pay_account_id else None
    amt = money(payload.amount)
    rate = Decimal(str(payload.exchange_rate or 1))
    if rid:
        r = db.get(OtherPaymentRequest, rid)
        if not r:
            raise HTTPException(404, "请款申请单不存在")
        if r.status == "paid":
            raise HTTPException(400, "已付款单据不能修改")
    else:
        r = OtherPaymentRequest()
        r.request_no = next_no(db, "QKQT", OtherPaymentRequest, OtherPaymentRequest.request_no)
        r.created_by = user.id
    data = payload.model_dump()
    data.pop("request_type_id", None)
    for k, v in data.items():
        setattr(r, k, v)
    r.request_type_id = rt.id
    r.request_type_name = rt.name
    r.amount = amt
    r.exchange_rate = rate
    r.amount_cny = money(amt * rate)
    r.fee = money(payload.fee)
    r.pay_account_name = acc.account_name if acc else None
    r.apply_date = payload.apply_date or date.today()
    db.add(r)
    db.commit()
    db.refresh(r)
    return _orr(r)


@router.post("/other-requests/{rid}/preview")
def preview_entry(rid: int, db: DbSession, _: CurrentUser) -> dict:
    r = db.get(OtherPaymentRequest, rid)
    if not r:
        raise HTTPException(404, "请款申请单不存在")
    rule = match_rule(db, r.entity, "request", r.request_type_id)
    if not rule:
        return {"matched": False, "message": "未命中任何启用规则，过账时不会生成凭证"}
    credit = credit_subject_for(db, rule, r.pay_account_id)
    lines = [{"direction": "debit", "subject": rule.debit_subject,
              "amount": float(r.amount), "is_fee": False}]
    if r.entity == "hk" and money(r.fee) > 0:
        lines.append({"direction": "debit", "subject": rule.fee_subject or "5200 银行手续费 Bank charges",
                      "amount": float(money(r.fee)), "is_fee": True})
    total = money(r.amount) + (money(r.fee) if r.entity == "hk" else Decimal("0"))
    lines.append({"direction": "credit", "subject": credit, "amount": float(total), "is_fee": False})
    return {"matched": True, "rule": _rule(rule), "lines": lines, "currency": r.currency}


@router.post("/other-requests/{rid}/post")
def post_other_request(rid: int, db: DbSession, user: CurrentUser) -> dict:
    """过账：生成凭证（主表+分录明细），单据状态置 paid。幂等：已有凭证直接返回。"""
    r = db.get(OtherPaymentRequest, rid)
    if not r:
        raise HTTPException(404, "请款申请单不存在")
    if r.voucher_id:
        v = db.get(Voucher, r.voucher_id)
        return {"ok": True, "voucher": _voucher(v, [], db), "reused": True}
    if r.status == "cancelled":
        raise HTTPException(400, "已取消单据不能过账")
    rule = match_rule(db, r.entity, "request", r.request_type_id)
    if not rule:
        raise HTTPException(400, "未命中任何启用规则，请先配置分录规则")
    credit = credit_subject_for(db, rule, r.pay_account_id)
    fee = money(r.fee) if r.entity == "hk" else Decimal("0")
    total = money(r.amount) + fee

    v = Voucher()
    v.voucher_no = next_no(db, "JZ", Voucher, Voucher.voucher_no, entity=r.entity)
    v.voucher_date = r.apply_date or date.today()
    v.entity = r.entity
    v.source_type = "other_payment_request"
    v.source_id = r.id
    v.source_no = r.request_no
    v.summary = r.purpose or r.request_type_name
    v.currency = r.currency
    v.total_debit = total
    v.total_credit = total
    v.status = "posted"
    v.pay_account_name = r.pay_account_name
    v.rcv_name = r.rcv_name
    v.account_type = r.account_type
    v.rcv_account = r.rcv_account
    v.rcv_remark = r.rcv_remark
    v.posted_at = datetime.now()
    v.created_by = user.id
    db.add(v)
    db.flush()

    # 单据可提供的辅助维度候选值（部门 / 收款方→供应商），按科目配置决定是否带出
    aux_candidates: dict[str, str | None] = {"department": r.department, "supplier": r.payee}
    entries = []
    lines = [("debit", rule.debit_subject, money(r.amount), False)]
    if fee > 0:
        lines.append(("debit", rule.fee_subject or "5200 银行手续费 Bank charges", fee, True))
    lines.append(("credit", credit, total, False))
    for i, (direction, subject, amount, is_fee) in enumerate(lines, 1):
        auxs, dim_names = auto_auxiliaries(db, subject, aux_candidates)
        aux_text = _aux_text(auxs, dim_names)
        e = VoucherEntry(
            voucher_id=v.id, line_no=i, direction=direction, subject=subject,
            amount=amount, currency=r.currency, exchange_rate=r.exchange_rate,
            auxiliary=aux_text, summary=v.summary, is_fee=is_fee,
        )
        db.add(e)
        db.flush()
        if auxs:
            _write_entry_auxiliaries(db, e.id, auxs)
        entries.append(e)

    r.status = "paid"
    r.voucher_id = v.id
    db.commit()
    db.refresh(v)
    return {"ok": True, "voucher": _voucher(v, entries, db), "reused": False}


@router.delete("/other-requests/{rid}")
def delete_other_request(rid: int, db: DbSession, _: CurrentUser) -> dict:
    r = db.get(OtherPaymentRequest, rid)
    if not r:
        raise HTTPException(404, "请款申请单不存在")
    if r.status == "paid":
        raise HTTPException(400, "已过账单据不能删除")
    db.delete(r)
    db.commit()
    return {"ok": True}


# ==================== 记账凭证 ====================

class EntryAuxiliaryIn(BaseModel):
    dimension_code: str = Field(min_length=1, max_length=32)
    ref_id: int = Field(gt=0)
    ref_code: str = Field(min_length=1, max_length=64)
    ref_name: str = Field(min_length=1, max_length=128)


class ManualVoucherEntryIn(BaseModel):
    direction: str = Field(pattern="^(debit|credit)$")
    subject: str = Field(min_length=1, max_length=128)
    amount: float = Field(gt=0)
    auxiliary: str | None = Field(default=None, max_length=128)
    summary: str | None = Field(default=None, max_length=255)
    auxiliaries: list[EntryAuxiliaryIn] = Field(default_factory=list)


class ManualVoucherIn(BaseModel):
    entity: str = Field(default="mainland", pattern="^(mainland|hk)$")
    voucher_date: date
    voucher_kind: str = Field(default="journal", pattern="^(journal|receipt|payment|transfer)$")
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    exchange_rate: float = Field(default=1, gt=0)
    summary: str = Field(min_length=1, max_length=255)
    remark: str | None = Field(default=None, max_length=255)
    status: str = Field(default="posted", pattern="^(draft|posted)$")
    entries: list[ManualVoucherEntryIn] = Field(min_length=2)


class BatchVoucherIn(BaseModel):
    """批量记账/取消记账：仅传凭证 ID 列表，服务端只改状态字段。"""
    ids: list[int] = Field(default_factory=list)


def _check_manual_subject(db, subject: str) -> AccountingSubject:
    """手工分录科目必须是会计科目表中启用的末级科目（格式：编码 名称）。"""
    parts = subject.strip().split(maxsplit=1)
    code = parts[0] if parts else ""
    if not code.isdigit():
        raise HTTPException(400, f"科目格式应为“编码 名称”：{subject}")
    row = db.query(AccountingSubject).filter(AccountingSubject.code == code).first()
    if not row or not row.is_active or not row.is_leaf:
        raise HTTPException(400, f"科目不存在或非末级：{subject}")
    return row


def _required_aux_codes(db, subject_id: int) -> list[str]:
    """读取该科目在会计科目设置中勾选的辅助核算维度。"""
    rows = (
        db.query(AuxiliaryDimension.code)
        .join(SubjectAuxiliary, SubjectAuxiliary.dimension_id == AuxiliaryDimension.id)
        .filter(SubjectAuxiliary.subject_id == subject_id)
        .order_by(AuxiliaryDimension.sort_order, AuxiliaryDimension.id)
        .all()
    )
    return [r[0] for r in rows]


def _validate_entry_auxiliaries(
    db, subject_row: AccountingSubject, auxiliaries: list[EntryAuxiliaryIn], line_no: int
) -> dict[str, str]:
    """服务端校验：提交的维度必须与科目配置完全一致，防止绕过前端。"""
    from app.api.v1.accounting import DIMENSION_ARCHIVE_SOURCES

    required = _required_aux_codes(db, subject_row.id)
    provided = [a.dimension_code for a in auxiliaries]
    missing = [c for c in required if c not in provided]
    extra = [c for c in provided if c not in required]
    if missing:
        names = {
            r[0]: r[1]
            for r in db.query(AuxiliaryDimension.code, AuxiliaryDimension.name)
            .filter(AuxiliaryDimension.code.in_(missing)).all()
        }
        label = "、".join(names.get(c, c) for c in missing)
        raise HTTPException(400, f"第 {line_no} 行分录缺少辅助核算：{label}")
    if extra:
        raise HTTPException(400, f"第 {line_no} 行分录提交了科目未配置的辅助核算维度：{'、'.join(extra)}")
    if len(set(provided)) != len(provided):
        raise HTTPException(400, f"第 {line_no} 行分录的同一辅助核算维度不能重复")
    if not auxiliaries:
        return {}

    active = {
        r[0] for r in db.query(AuxiliaryDimension.code)
        .filter(AuxiliaryDimension.is_active.is_(True)).all()
    }
    dim_names: dict[str, str] = {}
    for a in auxiliaries:
        if a.dimension_code not in active:
            raise HTTPException(400, f"第 {line_no} 行分录的辅助核算维度「{a.dimension_code}」已停用")
        src = DIMENSION_ARCHIVE_SOURCES.get(a.dimension_code)
        if not src:
            raise HTTPException(400, f"第 {line_no} 行分录的辅助核算维度「{a.dimension_code}」未配置档案来源")
        table = src[0]
        exists = db.execute(
            text(f"SELECT 1 FROM {table} WHERE id = :rid LIMIT 1"), {"rid": a.ref_id}
        ).first()
        if not exists:
            raise HTTPException(400, f"第 {line_no} 行分录选择的档案不存在（{a.ref_name}）")
        dim_names[a.dimension_code] = (
            db.query(AuxiliaryDimension.name)
            .filter(AuxiliaryDimension.code == a.dimension_code).scalar() or a.dimension_code
        )
    return dim_names


def _aux_text(auxiliaries: list[EntryAuxiliaryIn], dim_names: dict[str, str]) -> str | None:
    """结构化辅助项生成冗余展示文本，兼容旧字段与列表快速预览。"""
    if not auxiliaries:
        return None
    text_value = " | ".join(
        f"{dim_names.get(a.dimension_code, a.dimension_code)}:{a.ref_code} {a.ref_name}"
        for a in auxiliaries
    )
    return text_value[:128]


def _write_entry_auxiliaries(db, entry_id: int, auxiliaries: list[EntryAuxiliaryIn]) -> None:
    db.query(VoucherEntryAuxiliary).filter(
        VoucherEntryAuxiliary.entry_id == entry_id
    ).delete()
    for a in auxiliaries:
        db.add(VoucherEntryAuxiliary(
            entry_id=entry_id,
            dimension_code=a.dimension_code,
            ref_id=a.ref_id,
            ref_code=a.ref_code,
            ref_name=a.ref_name,
        ))


# 自动凭证带出的辅助维度：客户维度暂无档案表，先跳过（用户确认）
AUTO_AUX_SKIP_DIMS = ("customer",)


def auto_auxiliaries(
    db, subject: str, name_by_dim: dict[str, str | None] | None = None
) -> tuple[list[EntryAuxiliaryIn], dict[str, str]]:
    """自动凭证辅助项：按分录科目配置的维度，从单据现有文本字段按名称匹配档案。

    - 只处理科目真正勾选的维度，且客户维度跳过；
    - 单据没有对应字段、或档案里找不到同名的，不强行带出也不阻断过账；
    - 返回 (结构化辅助项, 维度名称映射)，供写表与冗余文本共用。
    """
    from app.api.v1.accounting import DIMENSION_ARCHIVE_SOURCES

    parts = (subject or "").strip().split(maxsplit=1)
    code = parts[0] if parts else ""
    subject_row = db.query(AccountingSubject).filter(AccountingSubject.code == code).first()
    if not subject_row:
        return [], {}
    required = _required_aux_codes(db, subject_row.id)
    if not required or not name_by_dim:
        return [], {}
    auxiliaries: list[EntryAuxiliaryIn] = []
    dim_names: dict[str, str] = {}
    for dim in required:
        if dim in AUTO_AUX_SKIP_DIMS:
            continue
        name = name_by_dim.get(dim)
        if not name or not str(name).strip():
            continue
        src = DIMENSION_ARCHIVE_SOURCES.get(dim)
        if not src:
            continue
        table, code_col, name_col, has_active = src
        sql = f"SELECT id, {code_col} AS ref_code, {name_col} AS ref_name FROM {table} WHERE {name_col} = :nm"
        if has_active:
            sql += " AND is_active = 1"
        sql += " LIMIT 1"
        row = db.execute(text(sql), {"nm": str(name).strip()}).first()
        if not row:
            continue
        auxiliaries.append(EntryAuxiliaryIn(
            dimension_code=dim,
            ref_id=int(row[0]),
            ref_code=str(row[1] if row[1] is not None else row[0]),
            ref_name=str(row[2] or name).strip(),
        ))
        dim_names[dim] = (
            db.query(AuxiliaryDimension.name)
            .filter(AuxiliaryDimension.code == dim).scalar() or dim
        )
    return auxiliaries, dim_names


def _entry_aux_map(db, entry_ids: list[int]) -> dict[int, list[dict]]:
    if db is None or not entry_ids:
        return {}
    rows = (
        db.query(VoucherEntryAuxiliary)
        .filter(VoucherEntryAuxiliary.entry_id.in_(entry_ids))
        .all()
    )
    result: dict[int, list[dict]] = {}
    for r in rows:
        result.setdefault(r.entry_id, []).append({
            "dimension_code": r.dimension_code,
            "ref_id": r.ref_id,
            "ref_code": r.ref_code,
            "ref_name": r.ref_name,
        })
    return result


def _next_manual_voucher_no(db, entity: str, day: date) -> str:
    head = "JZ" + day.strftime("%Y%m%d")
    last = (
        db.query(func.max(Voucher.voucher_no))
        .filter(Voucher.voucher_no.like(f"{head}%"), Voucher.entity == entity)
        .scalar()
    )
    seq = 1 if not last else int(str(last)[-3:]) + 1
    return f"{head}{seq:03d}"


def _entry_dict(e: VoucherEntry, aux_map: dict[int, list[dict]]) -> dict:
    return {
        "id": e.id, "line_no": e.line_no, "direction": e.direction,
        "subject": e.subject, "amount": float(e.amount), "currency": e.currency,
        "auxiliary": e.auxiliary, "summary": e.summary, "is_fee": e.is_fee,
        "auxiliaries": aux_map.get(e.id, []),
    }


def _voucher(v: Voucher, entries: list[VoucherEntry], db=None) -> dict:
    if not entries:
        entries = (
            v.__dict__.get("_entries_cache")
            or []
        )
    aux_map = _entry_aux_map(db, [e.id for e in entries if e.id])
    es = [_entry_dict(e, aux_map) for e in entries]
    if not es:
        from app.db.session import SessionLocal
        with SessionLocal() as d:
            db_entries = (
                d.query(VoucherEntry)
                .filter(VoucherEntry.voucher_id == v.id)
                .order_by(VoucherEntry.line_no)
                .all()
            )
            es = [_entry_dict(e, _entry_aux_map(d, [e.id for e in db_entries])) for e in db_entries]
    creator_name = ""
    if v.created_by and db is not None:
        u = db.get(User, v.created_by)
        if u:
            creator_name = u.full_name or u.username
        else:
            creator_name = str(v.created_by)
    atts = []
    if db is not None:
        atts = [{
            "id": a.id, "file_name": a.file_name, "file_size": a.file_size,
            "content_type": a.content_type, "uploaded_by": a.uploaded_by,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        } for a in db.query(VoucherAttachment).filter(
            VoucherAttachment.voucher_id == v.id
        ).order_by(VoucherAttachment.id).all()]
    # 请款申请单凭证的来源请款池单号 / 产品分类保存在请款申请单表头，凭证表未冗余
    pool_no = None
    product_cat = None
    if db is not None and v.source_type == "payment_request" and v.source_id:
        req = db.get(PaymentRequest, v.source_id)
        if req:
            pool_no = req.pool_no
            product_cat = req.product_cat
    return {
        "id": v.id, "voucher_no": v.voucher_no,
        "voucher_date": v.voucher_date.isoformat() if v.voucher_date else None,
        "entity": v.entity, "entity_label": ENTITY_LABELS.get(v.entity, v.entity),
        "source_type": v.source_type, "source_no": v.source_no,
        "pool_no": pool_no, "product_cat": product_cat,
        "voucher_kind": getattr(v, "voucher_kind", None) or "journal",
        "summary": v.summary, "remark": getattr(v, "remark", None),
        "currency": v.currency,
        "total_debit": float(v.total_debit), "total_credit": float(v.total_credit),
        "status": v.status, "pay_account_name": v.pay_account_name,
        "rcv_name": v.rcv_name, "account_type": v.account_type,
        "rcv_account": v.rcv_account, "rcv_remark": v.rcv_remark,
        "created_by": v.created_by, "created_by_name": creator_name,
        "posted_at": v.posted_at.isoformat() if v.posted_at else None,
        "entries": es,
        "attachments": atts,
    }


@router.get("/vouchers")
def list_vouchers(
    db: DbSession, _: CurrentUser,
    entity: str | None = None, source_type: str | None = None,
    keyword: str | None = None, limit: int = 200,
) -> list[dict]:
    q = db.query(Voucher)
    if entity:
        q = q.filter(Voucher.entity == entity)
    if source_type:
        q = q.filter(Voucher.source_type == source_type)
    if keyword:
        kw = f"%{keyword}%"
        q = q.filter((Voucher.voucher_no.like(kw)) | (Voucher.summary.like(kw)) | (Voucher.source_no.like(kw)))
    return [_voucher(v, [], db) for v in q.order_by(Voucher.id.desc()).limit(limit).all()]


@router.get("/vouchers/auxiliary-ledger", summary="辅助核算明细账")
def auxiliary_ledger(
    db: DbSession, _: CurrentUser,
    dimension_code: str = Query(..., min_length=1, max_length=32),
    ref_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    subject: str | None = None,
    limit: int = Query(default=500, ge=1, le=2000),
) -> list[dict]:
    """按辅助核算维度 + 具体档案 + 期间查询已过账/草稿分录（作废凭证不计）。"""
    sql = """
        SELECT v.voucher_date, v.voucher_no, e.line_no, e.subject, e.summary,
               e.direction, e.amount, a.dimension_code, a.ref_id, a.ref_code, a.ref_name
        FROM finance_voucher_entry_auxiliaries a
        JOIN finance_voucher_entries e ON e.id = a.entry_id
        JOIN finance_vouchers v ON v.id = e.voucher_id
        WHERE a.dimension_code = :dim AND v.status <> 'void'
    """
    params: dict = {"dim": dimension_code, "lim": limit}
    if ref_id is not None:
        sql += " AND a.ref_id = :rid"
        params["rid"] = ref_id
    if date_from is not None:
        sql += " AND v.voucher_date >= :dfrom"
        params["dfrom"] = date_from
    if date_to is not None:
        sql += " AND v.voucher_date <= :dto"
        params["dto"] = date_to
    if subject:
        sql += " AND e.subject LIKE :subj"
        params["subj"] = f"%{subject}%"
    sql += " ORDER BY v.voucher_date, v.voucher_no, e.line_no LIMIT :lim"
    rows = db.execute(text(sql), params).all()
    return [{
        "voucher_date": r[0].isoformat() if r[0] else None,
        "voucher_no": r[1], "line_no": r[2], "subject": r[3], "summary": r[4],
        "direction": r[5], "amount": float(r[6]),
        "dimension_code": r[7], "ref_id": r[8], "ref_code": r[9], "ref_name": r[10],
    } for r in rows]


@router.get("/vouchers/{vid}")
def get_voucher(vid: int, db: DbSession, _: CurrentUser) -> dict:
    v = db.get(Voucher, vid)
    if not v:
        raise HTTPException(404, "凭证不存在")
    return _voucher(v, [], db)


@router.post("/vouchers")
def create_manual_voucher(payload: ManualVoucherIn, db: DbSession, user: CurrentUser) -> dict:
    """手工录入凭证：不经过分录规则，服务端校验科目与借贷平衡。"""
    summary = payload.summary.strip()
    if not summary:
        raise HTTPException(400, "摘要不能为空")
    if payload.entity not in ENTITY_LABELS:
        raise HTTPException(400, "主体不合法")

    rate = Decimal(str(payload.exchange_rate)).quantize(Decimal("0.000001"))
    amounts = [money(e.amount) for e in payload.entries]
    debit_total = sum((a for a, e in zip(amounts, payload.entries) if e.direction == "debit"), Decimal("0")).quantize(Q2)
    credit_total = sum((a for a, e in zip(amounts, payload.entries) if e.direction == "credit"), Decimal("0")).quantize(Q2)
    if debit_total <= 0 or credit_total <= 0:
        raise HTTPException(400, "借贷双方都必须有金额")
    if debit_total != credit_total:
        raise HTTPException(400, f"借贷不平衡：借 {debit_total} / 贷 {credit_total}")
    aux_texts: list[str | None] = []
    for line_no, e in enumerate(payload.entries, 1):
        subject_row = _check_manual_subject(db, e.subject.strip())
        dim_names = _validate_entry_auxiliaries(db, subject_row, e.auxiliaries, line_no)
        aux_texts.append(_aux_text(e.auxiliaries, dim_names))

    for _attempt in range(3):
        v = Voucher()
        v.voucher_no = _next_manual_voucher_no(db, payload.entity, payload.voucher_date)
        v.voucher_date = payload.voucher_date
        v.entity = payload.entity
        v.source_type = "manual"
        v.source_id = None
        v.source_no = None
        v.voucher_kind = payload.voucher_kind
        v.summary = summary
        v.remark = payload.remark.strip() if payload.remark else None
        v.currency = payload.currency.upper()
        v.total_debit = debit_total
        v.total_credit = credit_total
        v.status = payload.status
        v.posted_at = datetime.now() if payload.status == "posted" else None
        v.created_by = user.id
        db.add(v)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            continue

        entries: list[VoucherEntry] = []
        for i, (e, amount, aux_text) in enumerate(zip(payload.entries, amounts, aux_texts), 1):
            entry = VoucherEntry(
                voucher_id=v.id, line_no=i, direction=e.direction,
                subject=e.subject.strip(), amount=amount, currency=v.currency,
                exchange_rate=rate, auxiliary=aux_text or e.auxiliary, summary=e.summary,
                is_fee=False,
            )
            db.add(entry)
            db.flush()
            _write_entry_auxiliaries(db, entry.id, e.auxiliaries)
            entries.append(entry)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        return _voucher(v, entries, db)
    raise HTTPException(409, "凭证号生成冲突，请重试")


@router.put("/vouchers/{vid}")
def update_manual_voucher(vid: int, payload: ManualVoucherIn, db: DbSession, user: CurrentUser) -> dict:
    """修改手工凭证：保留凭证号/制单人/附件，校验后重写分录。"""
    v = db.get(Voucher, vid)
    if not v:
        raise HTTPException(404, "凭证不存在")
    if v.source_type != "manual":
        raise HTTPException(400, "仅手工凭证可修改，业务凭证由单据链路管理")
    if v.status == "void":
        raise HTTPException(400, "已作废凭证不可修改")
    if payload.entity != v.entity:
        raise HTTPException(400, "主体不可修改；如需变更主体请参照生成新凭证")

    summary = payload.summary.strip()
    if not summary:
        raise HTTPException(400, "摘要不能为空")
    if payload.entity not in ENTITY_LABELS:
        raise HTTPException(400, "主体不合法")

    rate = Decimal(str(payload.exchange_rate)).quantize(Decimal("0.000001"))
    amounts = [money(e.amount) for e in payload.entries]
    debit_total = sum(
        (a for a, e in zip(amounts, payload.entries) if e.direction == "debit"), Decimal("0")
    ).quantize(Q2)
    credit_total = sum(
        (a for a, e in zip(amounts, payload.entries) if e.direction == "credit"), Decimal("0")
    ).quantize(Q2)
    if debit_total <= 0 or credit_total <= 0:
        raise HTTPException(400, "借贷双方都必须有金额")
    if debit_total != credit_total:
        raise HTTPException(400, f"借贷不平衡：借 {debit_total} / 贷 {credit_total}")
    aux_texts: list[str | None] = []
    for line_no, e in enumerate(payload.entries, 1):
        subject_row = _check_manual_subject(db, e.subject.strip())
        dim_names = _validate_entry_auxiliaries(db, subject_row, e.auxiliaries, line_no)
        aux_texts.append(_aux_text(e.auxiliaries, dim_names))

    v.voucher_date = payload.voucher_date
    v.voucher_kind = payload.voucher_kind
    v.summary = summary
    v.remark = payload.remark.strip() if payload.remark else None
    v.currency = payload.currency.upper()
    v.total_debit = debit_total
    v.total_credit = credit_total
    v.status = payload.status
    if payload.status == "posted" and not v.posted_at:
        v.posted_at = datetime.now()
    elif payload.status != "posted":
        v.posted_at = None

    old_entries = db.query(VoucherEntry).filter(VoucherEntry.voucher_id == v.id).all()
    old_ids = [e.id for e in old_entries]
    if old_ids:
        db.query(VoucherEntryAuxiliary).filter(
            VoucherEntryAuxiliary.entry_id.in_(old_ids)
        ).delete(synchronize_session=False)
    for old in old_entries:
        db.delete(old)
    db.flush()

    new_entries: list[VoucherEntry] = []
    for i, (e, amount, aux_text) in enumerate(zip(payload.entries, amounts, aux_texts), 1):
        entry = VoucherEntry(
            voucher_id=v.id, line_no=i, direction=e.direction,
            subject=e.subject.strip(), amount=amount, currency=v.currency,
            exchange_rate=rate, auxiliary=aux_text or e.auxiliary, summary=e.summary,
            is_fee=False,
        )
        db.add(entry)
        db.flush()
        _write_entry_auxiliaries(db, entry.id, e.auxiliaries)
        new_entries.append(entry)
    db.commit()
    return _voucher(v, new_entries, db)


@router.post("/vouchers/{vid}/void")
def void_voucher(vid: int, db: DbSession, _: CurrentUser) -> dict:
    """作废手工凭证：只改状态，保留分录与制单痕迹。"""
    v = db.get(Voucher, vid)
    if not v:
        raise HTTPException(404, "凭证不存在")
    if v.source_type != "manual":
        raise HTTPException(400, "仅手工凭证可作废，业务凭证由单据链路管理")
    if v.status == "void":
        raise HTTPException(400, "凭证已作废")
    v.status = "void"
    db.commit()
    return _voucher(v, [], db)


def _batch_change_status(payload: BatchVoucherIn, db: DbSession, to_post: bool) -> dict:
    """批量记账/取消记账公共逻辑：仅手工凭证，只改 status 与 posted_at。

    记账时从分录重算借贷校验（借贷都必须有金额且相等），不平的跳过。
    逐条处理，单条不符只跳过并记录原因，不影响其他凭证。
    """
    succeeded: list[dict] = []
    failed: list[dict] = []
    seen: set[int] = set()
    for vid in payload.ids:
        if vid in seen:
            continue
        seen.add(vid)
        v = db.get(Voucher, vid)
        if not v:
            failed.append({"id": vid, "voucher_no": None, "reason": "凭证不存在"})
            continue
        if v.source_type != "manual":
            failed.append({"id": vid, "voucher_no": v.voucher_no, "reason": "非手工凭证，不参与批量操作"})
            continue
        required = "draft" if to_post else "posted"
        if v.status != required:
            failed.append({
                "id": vid, "voucher_no": v.voucher_no,
                "reason": f"当前状态为{v.status}，仅{('草稿' if to_post else '已过账')}凭证可{'记账' if to_post else '取消记账'}",
            })
            continue
        if to_post:
            # 记账校验：从分录重算借贷，防止草稿被直接改库后借贷不平
            entries = db.query(VoucherEntry).filter(VoucherEntry.voucher_id == v.id).all()
            amounts = [money(e.amount) for e in entries]
            debit_total = sum((a for a, e in zip(amounts, entries) if e.direction == "debit"), Decimal("0")).quantize(Q2)
            credit_total = sum((a for a, e in zip(amounts, entries) if e.direction == "credit"), Decimal("0")).quantize(Q2)
            if debit_total <= 0 or credit_total <= 0:
                failed.append({"id": vid, "voucher_no": v.voucher_no, "reason": "借贷双方都必须有金额"})
                continue
            if debit_total != credit_total:
                failed.append({
                    "id": vid, "voucher_no": v.voucher_no,
                    "reason": f"借贷不平衡：借 {debit_total} / 贷 {credit_total}",
                })
                continue
            v.status = "posted"
            v.posted_at = datetime.now()
        else:
            v.status = "draft"
            v.posted_at = None
        succeeded.append({"id": vid, "voucher_no": v.voucher_no})
    db.commit()
    return {
        "ok": True,
        "succeeded": succeeded,
        "failed": failed,
        "succeeded_count": len(succeeded),
        "failed_count": len(failed),
    }


@router.post("/vouchers/batch-post")
def batch_post_vouchers(payload: BatchVoucherIn, db: DbSession, _: CurrentUser) -> dict:
    """批量记账：草稿手工凭证校验借贷平衡后过账，只改状态与过账时间。"""
    return _batch_change_status(payload, db, to_post=True)


@router.post("/vouchers/batch-unpost")
def batch_unpost_vouchers(payload: BatchVoucherIn, db: DbSession, _: CurrentUser) -> dict:
    """批量取消记账：已过账手工凭证退回草稿，只改状态与清空过账时间。"""
    return _batch_change_status(payload, db, to_post=False)


@router.post("/vouchers/{vid}/attachments", status_code=status.HTTP_201_CREATED)
def upload_voucher_attachment(
    vid: int, db: DbSession, user: CurrentUser, file: UploadFile = File(...)
) -> dict:
    """上传凭证附件（发票/截图等），单文件不超过 20MB。"""
    v = db.get(Voucher, vid)
    if not v:
        raise HTTPException(404, "凭证不存在")

    original = (file.filename or "attachment").strip() or "attachment"
    suffix = Path(original).suffix.lower()
    if suffix not in ALLOWED_VOUCHER_EXT:
        raise HTTPException(400, f"不支持的文件类型 {suffix or '（无扩展名）'}")

    rel_dir = Path("vouchers") / str(v.id)
    abs_dir = _voucher_upload_root() / rel_dir
    abs_dir.mkdir(parents=True, exist_ok=True)
    abs_path = abs_dir / (uuid.uuid4().hex + suffix)

    size = 0
    with abs_path.open("wb") as out:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_VOUCHER_ATTACHMENT_SIZE:
                out.close()
                abs_path.unlink(missing_ok=True)
                raise HTTPException(400, "单个附件不能超过 20MB")
            out.write(chunk)

    att = VoucherAttachment(
        voucher_id=v.id, file_name=original, stored_path=str(rel_dir / abs_path.name),
        file_size=size, content_type=file.content_type, uploaded_by=user.id,
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    return {
        "id": att.id, "voucher_id": att.voucher_id, "file_name": att.file_name,
        "file_size": att.file_size, "content_type": att.content_type,
        "uploaded_by": att.uploaded_by,
        "created_at": att.created_at.isoformat() if att.created_at else None,
    }


@router.get("/vouchers/attachments/{aid}/download")
def download_voucher_attachment(aid: int, db: DbSession, _: CurrentUser):
    att = db.get(VoucherAttachment, aid)
    if not att:
        raise HTTPException(404, "附件不存在")
    path = _voucher_upload_root() / att.stored_path
    if not path.exists():
        raise HTTPException(404, "附件文件已丢失")
    return FileResponse(
        path, filename=att.file_name,
        media_type=att.content_type or "application/octet-stream",
    )


@router.delete("/vouchers/attachments/{aid}", status_code=status.HTTP_204_NO_CONTENT)
def delete_voucher_attachment(aid: int, db: DbSession, _: CurrentUser) -> Response:
    att = db.get(VoucherAttachment, aid)
    if not att:
        raise HTTPException(404, "附件不存在")
    path = _voucher_upload_root() / att.stored_path
    if path.exists():
        path.unlink(missing_ok=True)
    db.delete(att)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
