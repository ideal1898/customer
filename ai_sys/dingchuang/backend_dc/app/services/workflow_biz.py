"""流程结果落地到业务单据。

引擎只管流程，审批结束时回调这里的 handler 改单据状态，避免引擎与业务模块互相 import。
新增业务类型时在这里注册一个 handler 即可。
"""

from datetime import datetime
from types import SimpleNamespace

from app.models.payment_request import PaymentRequest
from app.models.receivable import ReceiptOrder
from app.models.workflow import LOG_APPROVE, LOG_FINISH, LOG_REJECT, WfLog
from app.services import receipt_confirm


def _last_log(db, instance, *actions) -> WfLog | None:
    return (
        db.query(WfLog)
        .filter(WfLog.instance_id == instance.id, WfLog.action.in_(actions))
        .order_by(WfLog.id.desc())
        .first()
    )


class PaymentRequestHandler:
    """请款申请单：审批通过才进请款池（请款池只捞 approved，无需改动）。"""

    biz_type = "payment_request"

    def sync_node(self, db, instance) -> None:
        item = db.get(PaymentRequest, instance.biz_id)
        if item is not None:
            item.current_node_name = instance.current_node_name

    def on_approved(self, db, instance) -> None:
        item = db.get(PaymentRequest, instance.biz_id)
        if item is None:
            return
        last = _last_log(db, instance, LOG_APPROVE)
        item.status = "approved"
        item.current_node_name = None
        item.approved_at = datetime.now()
        if last is not None:
            item.approved_by = last.operator_id
            item.approved_by_name = last.operator_name
        db.flush()
        # 审批完成 → 生成记账凭证（幂等，未命中规则跳过）
        from app.services import pool_chain
        operator = SimpleNamespace(id=item.approved_by)
        try:
            pool_chain.create_voucher_for_request(db, item, operator)
        except Exception:
            pass

    def on_rejected(self, db, instance) -> None:
        item = db.get(PaymentRequest, instance.biz_id)
        if item is None:
            return
        last = _last_log(db, instance, LOG_REJECT)
        item.status = "rejected"
        item.current_node_name = None
        item.approved_at = datetime.now()
        if last is not None:
            item.approved_by = last.operator_id
            item.approved_by_name = last.operator_name
            item.reject_reason = last.comment
        db.flush()

    def on_cancelled(self, db, instance) -> None:
        item = db.get(PaymentRequest, instance.biz_id)
        if item is None:
            return
        item.status = "cancelled"
        item.current_node_name = None
        db.flush()


class ReceiptOrderHandler:
    """收款单：审批通过才真正核销应收并写资金流水。"""

    biz_type = "receipt_order"

    def sync_node(self, db, instance) -> None:
        item = db.get(ReceiptOrder, instance.biz_id)
        if item is not None:
            item.current_node_name = instance.current_node_name

    def on_approved(self, db, instance) -> None:
        item = db.get(ReceiptOrder, instance.biz_id)
        if item is None:
            return
        last = _last_log(db, instance, LOG_APPROVE)
        operator = SimpleNamespace(id=last.operator_id if last else None)
        item.current_node_name = None
        receipt_confirm.confirm_receipt(db, item, operator)
        db.flush()

    def on_rejected(self, db, instance) -> None:
        item = db.get(ReceiptOrder, instance.biz_id)
        if item is None:
            return
        last = _last_log(db, instance, LOG_REJECT)
        item.status = "rejected"
        item.current_node_name = None
        if last is not None:
            item.reject_reason = last.comment
        db.flush()

    def on_cancelled(self, db, instance) -> None:
        item = db.get(ReceiptOrder, instance.biz_id)
        if item is None:
            return
        item.status = "draft"
        item.current_node_name = None
        db.flush()


_HANDLERS = {
    PaymentRequestHandler.biz_type: PaymentRequestHandler(),
    ReceiptOrderHandler.biz_type: ReceiptOrderHandler(),
}


def get_handler(biz_type: str):
    return _HANDLERS.get(biz_type)


def sync_node(db, instance) -> None:
    handler = get_handler(instance.biz_type)
    if handler is not None and instance.status == "running":
        handler.sync_node(db, instance)
