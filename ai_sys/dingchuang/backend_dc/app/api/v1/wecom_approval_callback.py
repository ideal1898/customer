"""企业微信审批状态变化回调：URL 验证 + 事件接收（免登录）。

企微服务器直接调用，不携带 ERP JWT，故本路由不声明 CurrentUser；
安全性由企微的 msg_signature 签名 + AES 解密保证。
"""

import logging

from fastapi import APIRouter, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.api.deps import DbSession
from app.services import wecom_approval, wecom_callback_crypto
from app.services.wecom_callback_crypto import CallbackError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["企业微信-审批回调"])


@router.get("/wecom/approval-callback", summary="企微审批回调 URL 验证")
async def verify_callback(request: Request):
    q = request.query_params
    try:
        echo = wecom_callback_crypto.verify_url_echo(
            q.get("msg_signature", ""), q.get("timestamp", ""),
            q.get("nonce", ""), q.get("echostr", ""),
        )
    except CallbackError as exc:
        logger.warning("企微回调 URL 验证失败: %s", exc)
        return PlainTextResponse("verify failed", status_code=status.HTTP_400_BAD_REQUEST)
    return PlainTextResponse(echo)


@router.post("/wecom/approval-callback", summary="企微审批状态变化回调")
async def approval_callback(request: Request, db: DbSession):
    q = request.query_params
    body = await request.body()
    try:
        payload = wecom_callback_crypto.decrypt_verbose(
            q.get("msg_signature", ""), q.get("timestamp", ""), q.get("nonce", ""), body
        )
    except CallbackError as exc:
        logger.warning("企微回调解密/验签失败: %s", exc)
        return PlainTextResponse("fail", status_code=status.HTTP_400_BAD_REQUEST)

    event = (payload.get("Event") or "").lower()
    if "sys_approval_change" not in event:
        return PlainTextResponse("success")

    # 官方推荐 SpNoStr（部分审批单不返回 SpNo），两者都做兼容
    sp_no = payload.get("SpNo") or payload.get("SpNoStr") or ""
    sp_status = payload.get("SpStatus") or ""
    item = wecom_approval.find_by_sp_no(db, sp_no)
    if item is None:
        logger.warning("企微回调 sp_no=%s 未找到对应请款申请单", sp_no)
        return PlainTextResponse("success")  # 幂等：找不到也要回 success，避免企微重试风暴

    try:
        changed = wecom_approval.apply_status(db, item, sp_status, source="callback")
        if changed:
            db.commit()
            logger.info("企微回调已回写：单 %s SpStatus=%s → status=%s", item.request_no, sp_status, item.status)
    except Exception:
        db.rollback()
        logger.exception("企微回调处理异常 sp_no=%s", sp_no)
        return PlainTextResponse("fail", status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
    return PlainTextResponse("success")
