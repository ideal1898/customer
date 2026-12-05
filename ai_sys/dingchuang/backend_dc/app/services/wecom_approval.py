"""请款申请单 → 企业微信原生审批：提交、状态同步、回调处理。

设计约定：
- 不再使用 ERP 自建工作流，请款申请单提交直接调企微 applyevent；
- 提交时把「请款说明 + 金额」等字段填入企微模板控件；
- 状态变更以企微为准：SpStatus 2→approved / 3→rejected / 4→cancelled；
- 双通道：企微回调主动推 + 进详情页/点同步时主动查 getapprovaldetail；
- 幂等 + 乱序保护：终态单据忽略后续回调，重复状态只写一次；
- 所有企微交互失败只记日志，不抛异常打断 ERP 业务（提交除外，提交失败要让用户知道）。
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import PaymentRequest
from app.services import wecom_client

logger = logging.getLogger(__name__)

# 企微审批模板控件 ID（模板：付款流程(起源电商使用)）
CTRL_SOURCE = "Text-1796276997990"       # 来源信息 Text 必填 → 请款池对应单据名称
CTRL_APPLICANT = "Text-1796277074307"    # 申请人 Text 必填
CTRL_DEPT = "Text-1796277086049"         # 申请部门 Text 必填
CTRL_NOTE = "item-1494249039034"         # 请款说明 Textarea 必填
CTRL_AMOUNT = "item-1494249104239"       # 费用金额 Money 必填
CTRL_DATE = "item-1494249113679"         # 发生日期 Date(day) 必填
CTRL_REQNO = "Text-1796277035709"        # ERP请款申请单号 Text 选填
CTRL_IS_PAID = "Selector-1796290846595"  # 是否已付款 Selector 单选 必填
OPT_PAID_YES = "option-1796290846595"
OPT_PAID_NO = "option-1796290846596"

# SpStatus 枚举
SP_RUNNING, SP_APPROVED, SP_REJECTED, SP_CANCELLED = "1", "2", "3", "4"
SP_APPROVED_THEN_CANCELLED, SP_DELETED, SP_PAID = "6", "7", "10"
TERMINAL_SP = {SP_APPROVED, SP_REJECTED, SP_CANCELLED, SP_APPROVED_THEN_CANCELLED, SP_DELETED, SP_PAID}


def enabled() -> bool:
    return bool(settings.WECOM_APPROVAL_ENABLED and settings.WECOM_APPROVAL_TEMPLATE_ID)


def _ts_day(d) -> str:
    """日期 → 当天 00:00:00 (UTC+8) 的 unix 时间戳字符串。"""
    from datetime import datetime as _dt, time as _time, timedelta
    if d is None:
        d = datetime.now().date()
    if isinstance(d, datetime):
        d = d.date()
    naive = _dt.combine(d, _time.min) - timedelta(hours=8)
    return str(int(naive.replace(tzinfo=timezone.utc).timestamp()))


def _creator_userid(db: Session, item: PaymentRequest) -> str:
    """从 ERP 用户 ↔ 企微成员绑定表取申请人的企微 userid。"""
    from app.models.wecom import WecomUserBinding
    binding = (
        db.query(WecomUserBinding)
        .filter(
            WecomUserBinding.erp_user_id == item.applicant_id,
            WecomUserBinding.status == "active",
        )
        .first()
    )
    if binding is None:
        raise ValueError(f"申请人 {item.applicant_name or item.applicant_id} 未绑定企微成员，无法提交审批")
    return binding.wecom_userid


def submit(db: Session, item: PaymentRequest) -> str:
    """提交请款申请单到企微审批，返回 sp_no。失败抛 ValueError / WecomError。"""
    if not enabled():
        raise ValueError("企微审批未配置（WECOM_APPROVAL_ENABLED / TEMPLATE_ID）")
    if not (item.payment_note or "").strip():
        raise ValueError("请款说明不能为空")

    creator = _creator_userid(db, item)
    source = (item.purpose or "").strip()  # 来源信息 = 请款池对应单据名称（生成单时 purpose=池事项 title）

    contents = [
        {"control": "Text", "id": CTRL_SOURCE, "value": {"text": source or "起源ERP请款申请单"}},
        {"control": "Text", "id": CTRL_APPLICANT, "value": {"text": item.applicant_name or ""}},
        {"control": "Text", "id": CTRL_DEPT, "value": {"text": item.department or ""}},
        {"control": "Textarea", "id": CTRL_NOTE, "value": {"text": item.payment_note.strip()}},
        {"control": "Money", "id": CTRL_AMOUNT, "value": {"new_money": str(item.amount_cny)}},
        {"control": "Date", "id": CTRL_DATE,
         "value": {"date": {"type": "day", "s_timestamp": _ts_day(item.apply_date or item.created_at)}}},
        {"control": "Text", "id": CTRL_REQNO, "value": {"text": item.request_no}},
        {"control": "Selector", "id": CTRL_IS_PAID,
         "value": {"selector": {"type": "single",
                                "options": [{"key": OPT_PAID_YES if item.is_paid else OPT_PAID_NO}]}}},
    ]
    payload = {
        "creator_userid": creator,
        "template_id": settings.WECOM_APPROVAL_TEMPLATE_ID,
        "use_template_approver": 1,  # 用后台模板配置的审批流程，支持条件审批
        "apply_data": {"contents": contents},
        "summary_list": [
            {"summary_info": [{"text": f"请款 {item.request_no}", "lang": "zh_CN"}]},
            {"summary_info": [{"text": f"¥{float(item.amount_cny or 0):,.2f}", "lang": "zh_CN"}]},
        ],
    }
    result = wecom_client.api_post("/cgi-bin/oa/applyevent", payload)
    sp_no = result.get("sp_no") or ""
    if not sp_no:
        raise ValueError("企微提交审批未返回 sp_no")
    item.wecom_sp_no = sp_no
    item.wecom_sp_status = SP_RUNNING
    item.submitted_at = datetime.now()
    return sp_no


def get_status(sp_no: str) -> str | None:
    """主动查企微审批状态，返回 sp_status 字符串；失败返回 None。"""
    if not sp_no:
        return None
    try:
        result = wecom_client.api_get("/cgi-bin/oa/getapprovaldetail", {"sp_no": sp_no})
        info = result.get("info") or {}
        return str(info.get("sp_status")) if info.get("sp_status") is not None else None
    except Exception:
        logger.exception("查询企微审批状态失败 sp_no=%s", sp_no)
        return None


def apply_status(db: Session, item: PaymentRequest, sp_status: str, source: str = "callback") -> bool:
    """把企微状态回写到请款申请单。返回是否发生了状态变更。

    幂等：状态未变则不动；乱序保护：终态单据不被中间态打回。
    """
    sp_status = str(sp_status)
    if item.wecom_sp_status == sp_status and item.status not in ("pending", "draft"):
        return False  # 重复回调
    if item.status in ("approved", "paid", "cancelled", "rejected"):
        # 终态保护：已通过/已付款/已取消/已驳回的单，不允许被 SpStatus=1 打回
        if sp_status == SP_RUNNING:
            logger.info("忽略中间态回调：单 %s 当前 %s，收到 SpStatus=1", item.request_no, item.status)
            return False
    item.wecom_sp_status = sp_status
    if sp_status == SP_APPROVED:
        if item.status in ("pending", "draft"):
            item.status = "approved"
            item.approved_at = datetime.now()
            item.current_node_name = None
            return True
    elif sp_status == SP_REJECTED:
        if item.status in ("pending", "draft"):
            item.status = "rejected"
            item.current_node_name = None
            return True
    elif sp_status == SP_CANCELLED:
        if item.status in ("pending", "draft"):
            item.status = "cancelled"
            item.current_node_name = None
            return True
    elif sp_status in (SP_APPROVED_THEN_CANCELLED, SP_DELETED, SP_PAID):
        # 这些状态和付款/凭证易冲突，只记镜像，不改 ERP 状态，交人工处理
        logger.warning("企微特殊状态 %s 单 %s，仅记镜像不改状态", sp_status, item.request_no)
    return False


def sync_from_wecom(db: Session, item: PaymentRequest) -> tuple[str | None, bool]:
    """主动查企微并回写；返回 (sp_status, 是否状态变更)。"""
    if not item.wecom_sp_no:
        return None, False
    sp_status = get_status(item.wecom_sp_no)
    if sp_status is None:
        return None, False
    changed = apply_status(db, item, sp_status, source="poll")
    if changed:
        db.commit()
        db.refresh(item)
    return sp_status, changed


def find_by_sp_no(db: Session, sp_no: str) -> PaymentRequest | None:
    return (
        db.query(PaymentRequest)
        .filter(PaymentRequest.wecom_sp_no == sp_no)
        .order_by(PaymentRequest.id.desc())
        .first()
    )
