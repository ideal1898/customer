"""请款池：请款申请单 CRUD + 审批流 + 附件 + 批量付款。

流程约定：
- 提交 → 按「设置-工作流设计」里请款申请单的流程逐级审批 → 全部通过后 status=approved，
  才会进请款池 → 出纳选账户付款（写资金流水）；
- 未配置流程时提交即免审直批（status 直接 approved），保持老行为可预期；
- 币种默认 CNY，非 CNY 必须带汇率，amount_cny 在写库时算好。
"""

import shutil
import uuid
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.models import (
    AccountingSubject,
    FinanceFundAccount,
    FinanceExpenseType,
    PaymentRequest,
    PaymentRequestAttachment,
    PaymentRequestSettlement,
    PaymentTransaction,
    User,
    WfTask,
)
from app.models.payment_request import (
    SETTLE_TYPE_LABELS,
    SETTLE_WAY_LABELS,
    STATUS_LABELS,
)
from app.models.payment_request import PaymentRequestSettlement
from app.services import workflow_engine, wecom_notify, wecom_approval
from app.schemas.payment_request import (
    AttachmentOut,
    DepositSettlementCreate,
    DepositSettlementOut,
    BatchPayPayload,
    BatchPayResult,
    PaymentRequestCreate,
    PaymentRequestOut,
    PaymentRequestUpdate,
    PayPayload,
    PoolSummaryOut,
    RejectPayload,
)

router = APIRouter(prefix="/finance/payment-requests", tags=["财务管理-请款池"])

DEFAULT_UPLOAD_DIR = "/home/ubuntu/app_data/qiyuan_sys_erp/uploads"
ALLOWED_EXT = {
    ".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif",
    ".doc", ".docx", ".xls", ".xlsx", ".csv",
    ".zip", ".rar", ".7z", ".txt",
}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 单文件 20MB

EDITABLE_STATUSES = {"draft", "rejected", "cancelled"}
# 企微审批直连模式下，提交后（pending/approved）一律锁定编辑
WECOM_LOCKED_STATUSES = {"pending", "approved", "paid"}


# --- 内部工具 -----------------------------------------------------------


def _upload_root() -> Path:
    root = Path(getattr(settings, "UPLOAD_DIR", DEFAULT_UPLOAD_DIR))
    root.mkdir(parents=True, exist_ok=True)
    return root


def _gen_request_no(db) -> str:
    prefix = "PR" + datetime.now().strftime("%Y%m%d")
    last = (
        db.query(func.max(PaymentRequest.request_no))
        .filter(PaymentRequest.request_no.like(f"{prefix}%"))
        .scalar()
    )
    seq = 1 if not last else int(last[-4:]) + 1
    return f"{prefix}{seq:04d}"


def _gen_tx_no(db) -> str:
    prefix = "TX" + datetime.now().strftime("%Y%m%d")
    last = (
        db.query(func.max(PaymentTransaction.transaction_no))
        .filter(PaymentTransaction.transaction_no.like(f"{prefix}%"))
        .scalar()
    )
    seq = 1 if not last else int(last[-4:]) + 1
    return f"{prefix}{seq:04d}"


def _normalize_money(currency: str | None, rate: Decimal | None, amount: Decimal):
    """返回 (币种大写, 汇率, 折人民币金额)；非 CNY 缺汇率则 400。"""
    code = (currency or "CNY").strip().upper()
    if not code:
        code = "CNY"
    if code == "CNY":
        return code, Decimal("1"), amount
    if rate is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"币种 {code} 必须填写汇率"
        )
    if rate <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="汇率必须大于 0")
    return code, rate, (amount * rate).quantize(Decimal("0.01"))


def _sync_dict_snapshots(db, payload: dict) -> None:
    """费用类型/会计科目只存名称快照，避免字典改名后历史单据串味。"""
    if "expense_type_id" in payload:
        et_id = payload["expense_type_id"]
        if et_id:
            et = db.get(FinanceExpenseType, et_id)
            if et is None:
                raise HTTPException(status_code=404, detail="费用类型不存在")
            payload["expense_type_name"] = et.name
        else:
            payload["expense_type_name"] = None

    if "subject_id" in payload:
        subject_id = payload["subject_id"]
        if subject_id:
            subject = db.get(AccountingSubject, subject_id)
            if subject is None:
                raise HTTPException(status_code=404, detail="会计科目不存在")
            payload["subject_code"] = subject.code
            payload["subject_name"] = subject.name
        else:
            payload["subject_code"] = None
            payload["subject_name"] = None


def _get_request(db, request_id: int) -> PaymentRequest:
    item = db.get(PaymentRequest, request_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="请款申请单不存在")
    return item


def _to_out(item: PaymentRequest) -> PaymentRequestOut:
    out = PaymentRequestOut.model_validate(item)
    out.status_label = STATUS_LABELS.get(item.status, item.status)
    out.settle_type_label = SETTLE_TYPE_LABELS.get(item.settle_type, item.settle_type)
    out.settled_cny = Decimal(item.settled_cny or 0).quantize(Decimal("0.01"))
    out.settle_balance_cny = (
        Decimal(item.amount_cny or 0) - out.settled_cny
    ).quantize(Decimal("0.01"))
    out.settlements = [
        DepositSettlementOut(
            id=s.id,
            settle_way=s.settle_way,
            settle_way_label=SETTLE_WAY_LABELS.get(s.settle_way, s.settle_way),
            amount=s.amount,
            amount_cny=s.amount_cny,
            settled_at=s.settled_at,
            ref_no=s.ref_no,
            remark=s.remark,
        )
        for s in item.settlements
    ]
    return out


def _assert_status(item: PaymentRequest, allowed: set[str], action: str) -> None:
    if item.status not in allowed:
        label = STATUS_LABELS.get(item.status, item.status)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"当前状态为「{label}」，不能{action}",
        )


def _start_flow(db, item: PaymentRequest, user, self_approvers: dict | None = None):
    """提交审批：开流程实例；没配流程则直接批准（免审）。"""
    applicant = db.get(User, item.applicant_id) or user
    instance = workflow_engine.start(
        db,
        biz_type="payment_request",
        biz_id=item.id,
        biz_no=item.request_no,
        applicant=applicant,
        summary=item.purpose,
        amount=item.amount_cny,
        biz_date=item.apply_date,
        snapshot={
            "request_no": item.request_no,
            "purpose": item.purpose,
            "amount": str(item.amount),
            "currency": item.currency,
            "amount_cny": str(item.amount_cny),
            "payee": item.payee,
            "department": item.department,
            "expense_type_name": item.expense_type_name,
        },
        self_approvers=self_approvers,
    )
    item.submitted_at = datetime.now()
    item.reject_reason = None
    if instance is None:
        item.status = "approved"
        item.wf_instance_id = None
        item.current_node_name = None
        item.approved_by = user.id
        item.approved_by_name = getattr(user, "full_name", None) or user.username
        item.approved_at = datetime.now()
        from app.services import pool_chain
        try:
            pool_chain.create_voucher_for_request(db, item, user)
        except Exception:
            pass
    else:
        item.status = "pending"
        item.wf_instance_id = instance.id
        item.current_node_name = instance.current_node_name
    return instance


def _my_pending_task(db, item: PaymentRequest, user) -> WfTask | None:
    if not item.wf_instance_id:
        return None
    return (
        db.query(WfTask)
        .filter(
            WfTask.instance_id == item.wf_instance_id,
            WfTask.assignee_id == user.id,
            WfTask.status == "pending",
        )
        .first()
    )


# --- 请款池（固定路径需在 /{request_id} 之前注册）-----------------------


@router.get("/pool", response_model=list[PaymentRequestOut], summary="请款池：已批准待付款")
def list_pool(db: DbSession, _: CurrentUser) -> list[PaymentRequestOut]:
    rows = (
        db.query(PaymentRequest)
        .filter(PaymentRequest.status == "approved")
        .order_by(PaymentRequest.expect_pay_date.is_(None), PaymentRequest.expect_pay_date)
        .all()
    )
    return [_to_out(r) for r in rows]


@router.get("/pool/summary", response_model=PoolSummaryOut, summary="请款池汇总（按币种）")
def pool_summary(db: DbSession, _: CurrentUser) -> PoolSummaryOut:
    rows = (
        db.query(
            PaymentRequest.currency,
            func.count(PaymentRequest.id),
            func.coalesce(func.sum(PaymentRequest.amount), 0),
            func.coalesce(func.sum(PaymentRequest.amount_cny), 0),
        )
        .filter(PaymentRequest.status == "approved")
        .group_by(PaymentRequest.currency)
        .all()
    )
    by_currency = [
        {
            "currency": currency,
            "count": count,
            "amount": str(Decimal(str(amount)).quantize(Decimal("0.01"))),
            "amount_cny": str(Decimal(str(amount_cny)).quantize(Decimal("0.01"))),
        }
        for currency, count, amount, amount_cny in rows
    ]
    total_count = sum(item["count"] for item in by_currency)
    total_cny = sum((Decimal(item["amount_cny"]) for item in by_currency), Decimal("0"))
    return PoolSummaryOut(
        count=total_count, total_cny=total_cny, by_currency=by_currency
    )


@router.post("/pool/pay", response_model=BatchPayResult, summary="请款池批量付款")
def batch_pay(payload: BatchPayPayload, db: DbSession, user: CurrentUser) -> BatchPayResult:
    account = db.get(FinanceFundAccount, payload.account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="付款账户不存在")
    if not account.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="付款账户已停用")

    result = BatchPayResult()
    for request_id in payload.ids:
        item = db.get(PaymentRequest, request_id)
        if item is None:
            result.skipped.append({"id": request_id, "reason": "请款申请单不存在"})
            continue
        if item.status != "approved":
            result.skipped.append(
                {
                    "id": request_id,
                    "request_no": item.request_no,
                    "reason": f"状态为{STATUS_LABELS.get(item.status, item.status)}，不可付款",
                }
            )
            continue
        _apply_payment(db, item, account, payload.pay_time, payload.pay_method, payload.remark, user)
        result.paid.append(item.request_no)

    db.commit()
    for paid_no in result.paid:
        paid_row = (
            db.query(PaymentRequest)
            .filter(PaymentRequest.request_no == paid_no)
            .first()
        )
        if paid_row is not None:
            wecom_notify.notify_paid_async(paid_row.id)
    return result


# --- 列表与单据 ---------------------------------------------------------


@router.get("", response_model=list[PaymentRequestOut], summary="请款申请单列表")
def list_requests(
    db: DbSession,
    _: CurrentUser,
    status_in: list[str] | None = Query(default=None, alias="status", description="按状态筛选，可多值"),
    keyword: str | None = Query(default=None, description="单号/用途/收款方/申请人 模糊匹配"),
    currency: str | None = Query(default=None, description="币种"),
    date_from: date | None = Query(default=None, description="申请日期起"),
    date_to: date | None = Query(default=None, description="申请日期止"),
    limit: int = Query(default=200, ge=1, le=1000),
) -> list[PaymentRequestOut]:
    query = db.query(PaymentRequest)
    if status_in:
        query = query.filter(PaymentRequest.status.in_(status_in))
    if currency:
        query = query.filter(PaymentRequest.currency == currency.strip().upper())
    if date_from:
        query = query.filter(PaymentRequest.apply_date >= date_from)
    if date_to:
        query = query.filter(PaymentRequest.apply_date <= date_to)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                PaymentRequest.request_no.like(kw),
                PaymentRequest.purpose.like(kw),
                PaymentRequest.payee.like(kw),
                PaymentRequest.applicant_name.like(kw),
                PaymentRequest.department.like(kw),
            )
        )
    rows = query.order_by(PaymentRequest.id.desc()).limit(limit).all()
    return [_to_out(r) for r in rows]


@router.post(
    "", response_model=PaymentRequestOut, status_code=status.HTTP_201_CREATED, summary="创建请款申请单"
)
def create_request(
    payload: PaymentRequestCreate,
    db: DbSession,
    user: CurrentUser,
    submit: bool = Query(default=False, description="创建后直接提交审批"),
) -> PaymentRequestOut:
    data = payload.model_dump()
    _sync_dict_snapshots(db, data)

    code, rate, amount_cny = _normalize_money(
        data.get("currency"), data.get("exchange_rate"), data["amount"]
    )
    data["currency"] = code
    data["exchange_rate"] = rate
    data["amount_cny"] = amount_cny
    data["apply_date"] = data.get("apply_date") or date.today()

    item = PaymentRequest(
        request_no=_gen_request_no(db),
        applicant_id=user.id,
        applicant_name=getattr(user, "full_name", None) or user.username,
        status="draft",
        **data,
    )
    db.add(item)
    db.flush()

    if submit:
        if wecom_approval.enabled():
            note = (item.payment_note or "").strip()
            if not note:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请款说明不能为空")
            try:
                wecom_approval.submit(db, item)
                item.status = "pending"
                item.current_node_name = "企微审批中"
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
            except Exception as exc:
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"企微审批提交失败: {exc}") from exc
        else:
            _start_flow(db, item, user)

    db.commit()
    if submit and item.status == "pending" and not wecom_approval.enabled():
        wecom_notify.notify_submit_async(item.id)
    db.refresh(item)
    return _to_out(item)


@router.get("/{request_id}", response_model=PaymentRequestOut, summary="请款申请单详情")
def get_request(request_id: int, db: DbSession, _: CurrentUser) -> PaymentRequestOut:
    return _to_out(_get_request(db, request_id))


@router.patch("/{request_id}", response_model=PaymentRequestOut, summary="修改请款申请单（草稿/已驳回）")
def update_request(
    request_id: int, payload: PaymentRequestUpdate, db: DbSession, _: CurrentUser
) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    _assert_status(item, EDITABLE_STATUSES, "修改")
    if wecom_approval.enabled() and item.wecom_sp_no and item.status in WECOM_LOCKED_STATUSES:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="审批中或已通过的单据不可修改")

    data = payload.model_dump(exclude_unset=True)
    _sync_dict_snapshots(db, data)

    if "amount" in data or "currency" in data or "exchange_rate" in data:
        amount = data.get("amount", item.amount)
        currency = data.get("currency", item.currency)
        rate = data.get("exchange_rate", item.exchange_rate)
        code, rate, amount_cny = _normalize_money(currency, rate, Decimal(str(amount)))
        data["currency"] = code
        data["exchange_rate"] = rate
        data["amount_cny"] = amount_cny

    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return _to_out(item)


@router.delete(
    "/{request_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除请款申请单（草稿/已驳回）"
)
def delete_request(request_id: int, db: DbSession, _: CurrentUser) -> Response:
    item = _get_request(db, request_id)
    _assert_status(item, EDITABLE_STATUSES, "删除")
    for att in item.attachments:
        target = _upload_root() / att.stored_path
        if target.exists():
            target.unlink(missing_ok=True)
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 状态流转 -----------------------------------------------------------


@router.post("/{request_id}/submit", response_model=PaymentRequestOut, summary="提交审批（企微直连）")
def submit_request(request_id: int, db: DbSession, user: CurrentUser) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    _assert_status(item, {"draft", "rejected", "cancelled"}, "提交")
    if item.applicant_id != user.id and not getattr(user, "is_superuser", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="只有申请人本人可以提交本单"
        )
    if wecom_approval.enabled():
        # 企微原生审批：请款说明必填
        if not (item.payment_note or "").strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请款说明不能为空")
        if not item.amount_cny or item.amount_cny <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="金额必须大于 0")
        try:
            wecom_approval.submit(db, item)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"企微审批提交失败: {exc}") from exc
        item.status = "pending"
        item.current_node_name = "企微审批中"
        db.commit()
    else:
        # 未启用企微审批时回退旧工作流（保持老行为）
        _start_flow(db, item, user)
        db.commit()
        if item.status == "pending":
            wecom_notify.notify_submit_async(item.id)
    db.refresh(item)
    return _to_out(item)


@router.post("/{request_id}/approve", response_model=PaymentRequestOut, summary="审批通过")
def approve_request(request_id: int, db: DbSession, user: CurrentUser) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    _assert_status(item, {"pending"}, "审批")
    if wecom_approval.enabled() and item.wecom_sp_no:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="本单走企业微信审批，请在企微客户端审批")

    task = _my_pending_task(db, item, user)
    if item.wf_instance_id:
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="当前节点不由你审批，请到「财务 - 待我审批」处理你的待办",
            )
        workflow_engine.act(db, task.id, "approve", user)
    else:
        # 兜底：单据处于 pending 但没有流程实例（历史数据），仍按单级审批处理
        item.status = "approved"
        item.approved_by = user.id
        item.approved_by_name = getattr(user, "full_name", None) or user.username
        item.approved_at = datetime.now()
        from app.services import pool_chain
        try:
            pool_chain.create_voucher_for_request(db, item, user)
        except Exception:
            pass

    db.commit()
    wecom_notify.notify_review_result_async(item.id, "approved")
    db.refresh(item)
    return _to_out(item)


@router.post("/{request_id}/reject", response_model=PaymentRequestOut, summary="驳回")
def reject_request(
    request_id: int, payload: RejectPayload, db: DbSession, user: CurrentUser
) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    _assert_status(item, {"pending"}, "驳回")
    if wecom_approval.enabled() and item.wecom_sp_no:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="本单走企业微信审批，请在企微客户端驳回")

    task = _my_pending_task(db, item, user)
    if item.wf_instance_id:
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="当前节点不由你审批，请到「财务 - 待我审批」处理你的待办",
            )
        workflow_engine.act(db, task.id, "reject", user, payload.reason)
    else:
        item.status = "rejected"
        item.approved_by = user.id
        item.approved_by_name = getattr(user, "full_name", None) or user.username
        item.approved_at = datetime.now()
        item.reject_reason = payload.reason

    db.commit()
    wecom_notify.notify_review_result_async(item.id, "rejected")
    db.refresh(item)
    return _to_out(item)


@router.post("/{request_id}/sync-wecom", response_model=PaymentRequestOut, summary="同步企微审批状态（主动查兜底）")
def sync_wecom_status(request_id: int, db: DbSession, _: CurrentUser) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    if not item.wecom_sp_no:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="本单未提交企微审批")
    wecom_approval.sync_from_wecom(db, item)
    db.refresh(item)
    return _to_out(item)


@router.post("/{request_id}/withdraw", response_model=PaymentRequestOut, summary="撤回：引导去企微撤销")
def withdraw_request(request_id: int, db: DbSession, user: CurrentUser) -> PaymentRequestOut:
    """企微无撤销 API：本地不擅自改状态，引导申请人去企微客户端撤销，靠回调回写。"""
    item = _get_request(db, request_id)
    _assert_status(item, {"pending"}, "撤回")
    if item.applicant_id != user.id and not getattr(user, "is_superuser", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有申请人本人可以撤回")
    # 主动查一次：如果企微已经撤销/通过/驳回，直接同步，不再提示去撤销
    sp_status = wecom_approval.get_status(item.wecom_sp_no) if item.wecom_sp_no else None
    if sp_status and sp_status != wecom_approval.SP_RUNNING:
        wecom_approval.apply_status(db, item, sp_status, source="withdraw")
        db.commit()
        db.refresh(item)
        return _to_out(item)
    # 仍处于审批中：返回 409，带结构化提示，前端据此弹出引导
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "WECOM_STILL_RUNNING",
            "message": "企微审批仍在进行中。请到企业微信「我发起的 → 该审批单 → 撤销」手动撤销，撤销后状态会自动同步。",
        },
    )


@router.post("/{request_id}/cancel", response_model=PaymentRequestOut, summary="取消请款")
def cancel_request(request_id: int, db: DbSession, user: CurrentUser) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    _assert_status(item, {"draft", "pending", "approved"}, "取消")
    if wecom_approval.enabled() and item.wecom_sp_no and item.status == "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="审批中的单据请点「撤回」并到企微客户端撤销")
    if item.wf_instance_id and item.status == "pending":
        instance = workflow_engine.running_instance(db, "payment_request", item.id)
        if instance is not None:
            workflow_engine.cancel(db, instance, user, "申请人取消请款")
    item.status = "cancelled"
    item.current_node_name = None
    db.commit()
    db.refresh(item)
    return _to_out(item)


@router.post("/{request_id}/pay", response_model=PaymentRequestOut, summary="单笔付款")
def pay_request(
    request_id: int, payload: PayPayload, db: DbSession, user: CurrentUser
) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    _assert_status(item, {"approved"}, "付款")
    account = db.get(FinanceFundAccount, payload.account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="付款账户不存在")
    if not account.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="付款账户已停用")
    _apply_payment(
        db, item, account, payload.pay_time, payload.pay_method, payload.remark, user
    )
    db.commit()
    wecom_notify.notify_paid_async(item.id)
    db.refresh(item)
    return _to_out(item)


def _apply_payment(
    db,
    item: PaymentRequest,
    account: FinanceFundAccount,
    pay_time: datetime | None,
    pay_method: str | None,
    remark: str | None,
    user,
) -> None:
    """付款：写资金流水 + 回写单据，两步放在同一个事务里由调用方 commit。"""
    tx = PaymentTransaction(
        transaction_no=_gen_tx_no(db),
        direction=2,
        biz_type="payment_request",
        biz_id=item.id,
        biz_no=item.request_no,
        counterparty=item.payee,
        amount=item.amount,
        currency=item.currency,
        account_id=account.id,
        pay_method=pay_method or "转账",
        trans_time=pay_time or datetime.now(),
        operator_id=user.id,
        remark=remark or f"请款申请单 {item.request_no} 付款",
        extra={
            "request_no": item.request_no,
            "exchange_rate": str(item.exchange_rate),
            "amount_cny": str(item.amount_cny),
            "purpose": item.purpose,
        },
        idempotent_key=f"payment_request:{item.request_no}:2",
    )
    db.add(tx)
    db.flush()

    item.status = "paid"
    item.pay_account_id = account.id
    item.pay_account_name = account.account_name
    item.pay_method = pay_method or "转账"
    item.paid_at = pay_time or datetime.now()
    item.paid_by = user.id
    item.transaction_id = tx.id


# --- 附件 ---------------------------------------------------------------


@router.post(
    "/{request_id}/attachments",
    response_model=AttachmentOut,
    status_code=status.HTTP_201_CREATED,
    summary="上传附件（发票/合同等）",
)
def upload_attachment(
    request_id: int, db: DbSession, user: CurrentUser, file: UploadFile = File(...)
) -> AttachmentOut:
    item = _get_request(db, request_id)

    original = (file.filename or "attachment").strip() or "attachment"
    suffix = Path(original).suffix.lower()
    if suffix not in ALLOWED_EXT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型 {suffix or '（无扩展名）'}",
        )

    rel_dir = Path("payment_requests") / str(item.id)
    abs_dir = _upload_root() / rel_dir
    abs_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{suffix}"
    abs_path = abs_dir / stored_name

    size = 0
    with abs_path.open("wb") as out:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_FILE_SIZE:
                out.close()
                abs_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail="单个附件不能超过 20MB"
                )
            out.write(chunk)

    att = PaymentRequestAttachment(
        request_id=item.id,
        file_name=original,
        stored_path=str(rel_dir / stored_name),
        file_size=size,
        content_type=file.content_type,
        uploaded_by=user.id,
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    return AttachmentOut.model_validate(att)


@router.get("/attachments/{attachment_id}/download", summary="下载附件")
def download_attachment(attachment_id: int, db: DbSession, _: CurrentUser):
    att = db.get(PaymentRequestAttachment, attachment_id)
    if att is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    path = _upload_root() / att.stored_path
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    return FileResponse(
        path, filename=att.file_name, media_type=att.content_type or "application/octet-stream"
    )


@router.delete(
    "/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除附件",
)
def delete_attachment(attachment_id: int, db: DbSession, _: CurrentUser) -> Response:
    att = db.get(PaymentRequestAttachment, attachment_id)
    if att is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    item = db.get(PaymentRequest, att.request_id)
    if item is not None and item.status not in EDITABLE_STATUSES:
        label = STATUS_LABELS.get(item.status, item.status)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"当前状态为「{label}」，不能删除附件"
        )
    path = _upload_root() / att.stored_path
    if path.exists():
        path.unlink(missing_ok=True)
    db.delete(att)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 保证金/押金核销 -----------------------------------------------------


@router.post(
    "/{request_id}/settlements",
    response_model=PaymentRequestOut,
    summary="保证金/押金核销",
)
def settle_deposit(
    request_id: int,
    payload: DepositSettlementCreate,
    db: DbSession,
    user: CurrentUser,
) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    if item.settle_type != "deposit":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="只有保证金/押金性质的请款申请单才能核销",
        )
    _assert_status(item, {"paid"}, "核销")
    if payload.settle_way not in SETTLE_WAY_LABELS:
        raise HTTPException(status_code=400, detail="核销方式不合法")

    rate = Decimal(item.exchange_rate or 1)
    amount_cny = (Decimal(payload.amount) * rate).quantize(Decimal("0.01"))
    balance = (Decimal(item.amount_cny or 0) - Decimal(item.settled_cny or 0)).quantize(
        Decimal("0.01")
    )
    if amount_cny > balance + Decimal("0.005"):
        raise HTTPException(
            status_code=400, detail=f"待核销余额 ¥{balance}，本次核销 ¥{amount_cny} 超出"
        )

    db.add(
        PaymentRequestSettlement(
            request_id=item.id,
            settle_way=payload.settle_way,
            amount=payload.amount,
            amount_cny=amount_cny,
            settled_at=payload.settled_at or datetime.now(),
            ref_no=payload.ref_no,
            remark=payload.remark,
            created_by=user.id,
        )
    )
    item.settled_cny = (Decimal(item.settled_cny or 0) + amount_cny).quantize(Decimal("0.01"))
    db.commit()
    db.refresh(item)
    return _to_out(item)


@router.delete(
    "/{request_id}/settlements/{settlement_id}",
    response_model=PaymentRequestOut,
    summary="删除保证金核销记录",
)
def delete_settlement(
    request_id: int, settlement_id: int, db: DbSession, _: CurrentUser
) -> PaymentRequestOut:
    item = _get_request(db, request_id)
    row = db.get(PaymentRequestSettlement, settlement_id)
    if row is None or row.request_id != item.id:
        raise HTTPException(status_code=404, detail="核销记录不存在")
    item.settled_cny = (Decimal(item.settled_cny or 0) - Decimal(row.amount_cny or 0)).quantize(
        Decimal("0.01")
    )
    db.delete(row)
    db.commit()
    db.refresh(item)
    return _to_out(item)
