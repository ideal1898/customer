"""企业微信 OAuth 免登：构造授权链接、code 换 userid、签发 ERP JWT。

流程：
  1. 通知卡片里的链接指向本服务 /auth/wecom/login?redirect=<前端路径>
  2. 该接口 302 到企微 authorize（snsapi_base 静默授权）
  3. 企微带 code + state 回调 /auth/wecom/callback
  4. 用 code 换 userid → 查 sys_wecom_user_bindings → 找到 ERP 用户 → 签 JWT
  5. 302 回前端 /wecom/callback?token=...&redirect=...，前端落地页存 token 后跳转

安全：
  - state 用 HMAC 签名，绑定 redirect 白名单路径 + 过期时间，防开放重定向/CSRF。
  - 只有已启用且已绑定的 ERP 用户才能免登；未绑定返回可读错误页。
"""

import base64
import hashlib
import hmac
import json
import time
import urllib.parse
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token
from app.models import User
from app.models.wecom import WecomUserBinding
from app.services import wecom_client

STATE_TTL_SECONDS = 300
# 只允许跳到站内相对路径，杜绝开放重定向
_SAFE_REDIRECT_PREFIXES = ("/",)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _sign(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    body = _b64url(raw)
    sig = _b64url(hmac.new(settings.SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def _verify(state: str) -> dict[str, Any]:
    try:
        body, sig = state.split(".", 1)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="无效的授权状态") from exc
    expected = _b64url(
        hmac.new(settings.SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig, expected):
        raise HTTPException(status_code=400, detail="授权状态校验失败")
    try:
        payload = json.loads(_b64url_decode(body))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="授权状态解析失败") from exc
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=400, detail="授权链接已过期，请重新打开")
    return payload


def _safe_redirect(path: str | None) -> str:
    path = (path or "/dashboard").strip()
    if not path.startswith(_SAFE_REDIRECT_PREFIXES) or path.startswith("//") or "\\" in path:
        return "/dashboard"
    return path


def authorize_url(redirect: str | None = None) -> str:
    """构造企微 OAuth 授权链接（snsapi_base 静默授权）。"""
    if not wecom_client.configured():
        raise HTTPException(status_code=503, detail="企微未配置")
    target = _safe_redirect(redirect)
    state = _sign({"r": target, "exp": int(time.time()) + STATE_TTL_SECONDS, "nonce": _b64url(b"erp")})
    callback = f"{settings.WECOM_WEB_BASE_URL.rstrip('/')}/api/v1/auth/wecom/callback"
    query = urllib.parse.urlencode(
        {
            "appid": settings.WECOM_CORP_ID,
            "redirect_uri": callback,
            "response_type": "code",
            "scope": "snsapi_base",
            "agentid": settings.WECOM_AGENT_ID,
            "state": state,
        }
    )
    return f"https://open.weixin.qq.com/connect/oauth2/authorize?{query}#wechat_redirect"


def resolve_code(db: Session, code: str, state: str) -> User:
    """code 换 userid，再映射到 ERP 用户。"""
    payload = _verify(state)
    result = wecom_client.api_get("/cgi-bin/user/getuserinfo", {"code": code})
    userid = result.get("UserId") or result.get("userid")
    if not userid:
        raise HTTPException(status_code=401, detail="无法获取企微身份，请在企业微信内打开")

    device_id = result.get("DeviceId")
    binding = (
        db.query(WecomUserBinding)
        .filter(
            WecomUserBinding.wecom_userid == userid,
            WecomUserBinding.status == "active",
        )
        .first()
    )
    if binding is None:
        raise HTTPException(
            status_code=403,
            detail=f"企微成员 {userid} 未绑定 ERP 用户，请先在「设置-企业微信」完成绑定",
        )
    user = db.get(User, binding.erp_user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="绑定的 ERP 用户不存在或已禁用")
    # 设备 ID 仅用于日志参考，当前不落库
    _ = device_id
    return user


def issue_token(user: User) -> str:
    return create_access_token(str(user.id))


def callback_landing_url(token: str, redirect: str | None) -> str:
    """拼接前端回调落地页 URL（用 hash 传 token，避免服务端日志泄露）。"""
    target = _safe_redirect(redirect)
    base = settings.WECOM_WEB_BASE_URL.rstrip("/")
    frag = urllib.parse.urlencode({"token": token, "redirect": target})
    return f"{base}/wecom/callback#{frag}"
