"""请款申请单事件 → 企业微信应用消息。

所有发送都在业务 db.commit() 之后，通过独立线程 + 独立 Session 执行；
失败只记 sys_wecom_notify_logs，不回滚业务、不阻塞接口。
"""

import logging
import threading
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import PaymentRequest, User, WfTask
from app.models.wecom import WecomNotifyLog, WecomUserBinding
from urllib.parse import quote

from app.services import wecom_client

logger = logging.getLogger(__name__)


def _money(value) -> str:
    return f"{float(value or 0):,.2f}"


def _login_link(request_no: str | None = None) -> str:
    """生成企微内点击即可免登的链接；未配置站点地址时返回空串。"""
    base = (settings.WECOM_WEB_BASE_URL or "").rstrip("/")
    if not base:
        return ""
    redirect = "/finance/payment-requests"
    if request_no:
        redirect += "?keyword=" + quote(request_no)
    return f"{base}/api/v1/auth/wecom/login?redirect={quote(redirect, safe='')}"


def _run_async(target, *args) -> None:
    def runner():
        db = SessionLocal()
        try:
            target(db, *args)
        except Exception:
            logger.exception("企微通知线程异常")
        finally:
            db.close()

    threading.Thread(target=runner, daemon=True).start()


def _resolve_userid(db: Session, erp_user_id: int | None) -> str | None:
    if not erp_user_id:
        return None
    binding = (
        db.query(WecomUserBinding)
        .filter(
            WecomUserBinding.erp_user_id == erp_user_id,
            WecomUserBinding.status == "active",
        )
        .first()
    )
    return binding.wecom_userid if binding else None


def _send(
    db: Session,
    biz_type: str,
    biz_id: int,
    event: str,
    erp_user_id: int | None,
    content: str,
) -> None:
    userid = _resolve_userid(db, erp_user_id)
    log = WecomNotifyLog(
        biz_type=biz_type,
        biz_id=biz_id,
        event=event,
        touser=userid or "",
        content=content[:2000],
        status="skipped",
    )
    db.add(log)

    if not settings.WECOM_NOTIFY_ENABLED:
        log.errmsg = "通知开关关闭"
        db.commit()
        return
    if not userid:
        log.errmsg = "ERP 用户未绑定企微成员"
        db.commit()
        return

    is_markdown = "](" in content
    payload = {
        "touser": userid,
        "msgtype": "markdown" if is_markdown else "text",
        "agentid": settings.WECOM_AGENT_ID,
        ("markdown" if is_markdown else "text"): {"content": content},
        "safe": 0,
        "enable_duplicate_check": 1,
        "duplicate_check_interval": 60,
    }
    try:
        result = wecom_client.api_post("/cgi-bin/message/send", payload)
        log.errcode = int(result.get("errcode") or 0)
        log.errmsg = result.get("errmsg") or ""
        log.msgid = result.get("msgid") or ""
        log.status = "success" if log.errcode == 0 else "failed"
    except Exception as exc:
        log.status = "failed"
        log.errmsg = str(exc)[:255]
    db.commit()


def _summary(item: PaymentRequest) -> str:
    return (
        f"请款申请单 {item.request_no}\n"
        f"用途：{item.purpose}\n"
        f"金额：{_money(item.amount)} {item.currency}（折人民币 {_money(item.amount_cny)}）\n"
        f"申请人：{item.applicant_name}　部门：{item.department or "-"}\n"
        f"收款方：{item.payee}"
    )


def _notify_submit(db: Session, request_id: int) -> None:
    item = db.get(PaymentRequest, request_id)
    if item is None or not item.wf_instance_id:
        return
    tasks = (
        db.query(WfTask)
        .filter(
            WfTask.instance_id == item.wf_instance_id,
            WfTask.status == "pending",
        )
        .all()
    )
    content = _summary(item) + f"\n当前节点：{item.current_node_name or "审批"}\n请到 ERP 处理。"
    link = _login_link(item.request_no)
    if link:
        content += f"\n\n[点击免登去审批]({link})"
    for task in tasks:
        _send(db, "payment_request", request_id, "submit", task.assignee_id, content)


def _notify_review_result(db: Session, request_id: int, event: str) -> None:
    item = db.get(PaymentRequest, request_id)
    if item is None:
        return
    if event == "approved":
        text = (
            f"请款申请单 {item.request_no} 已审批通过\n"
            f"审批人：{item.approved_by_name or "-"}\n"
            f"金额：{_money(item.amount_cny)} CNY\n已进入请款池，等待出纳付款。"
        )
    else:
        text = (
            f"请款申请单 {item.request_no} 已驳回\n"
            f"审批人：{item.approved_by_name or "-"}\n"
            f"原因：{item.reject_reason or "未填写"}\n请修改后重新提交。"
        )
    link = _login_link(item.request_no)
    if link:
        text += f"\n\n[点击免登查看详情]({link})"
    _send(db, "payment_request", request_id, event, item.applicant_id, text)


def _notify_paid(db: Session, request_id: int) -> None:
    item = db.get(PaymentRequest, request_id)
    if item is None:
        return
    text = (
        f"请款申请单 {item.request_no} 已付款\n"
        f"实付：{_money(item.amount_cny)} CNY\n"
        f"付款账户：{item.pay_account_name or "-"}\n"
        f"结算方式：{item.pay_method or "-"}\n"
        f"付款时间：{item.paid_at}\n"
        f"流水号：{item.transaction_id or "-"}"
    )
    link = _login_link(item.request_no)
    if link:
        text += f"\n\n[点击免登查看详情]({link})"
    recipients = {item.applicant_id}
    if item.paid_by:
        recipients.add(item.paid_by)
    for user_id in recipients:
        _send(db, "payment_request", request_id, "paid", user_id, text)


def notify_submit_async(request_id: int) -> None:
    _run_async(_notify_submit, request_id)


def notify_review_result_async(request_id: int, event: str) -> None:
    _run_async(_notify_review_result, request_id, event)


def notify_paid_async(request_id: int) -> None:
    _run_async(_notify_paid, request_id)
