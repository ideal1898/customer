"""企业微信 API 客户端：access_token 缓存 + GET/POST 统一错误处理。

不依赖第三方 HTTP 库，使用标准库 urllib，避免给 1.9G 内存的服务器增加依赖。
"""

import json
import threading
import time
import urllib.parse
import urllib.request
from typing import Any

from app.core.config import settings


class WecomError(Exception):
    """企微接口返回 errcode 非 0，或网络请求失败。"""


_lock = threading.Lock()
_token_cache: dict[str, Any] = {"token": "", "expires_at": 0.0}


def _request(url: str, payload: dict | None = None) -> dict:
    data = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=settings.WECOM_TIMEOUT) as resp:
            body = resp.read().decode("utf-8")
    except Exception as exc:
        raise WecomError(f"企微接口请求失败: {exc}") from exc
    try:
        result = json.loads(body)
    except ValueError as exc:
        raise WecomError(f"企微接口返回非 JSON: {body[:200]}") from exc
    if result.get("errcode") not in (0, None):
        raise WecomError(
            f"企微接口错误 errcode={result.get('errcode')} errmsg={result.get('errmsg')}"
        )
    return result


def access_token() -> str:
    """取 access_token，进程内缓存，过期前 60 秒主动刷新。"""
    now = time.time()
    with _lock:
        if _token_cache["token"] and _token_cache["expires_at"] > now + 60:
            return _token_cache["token"]

    query = urllib.parse.urlencode(
        {"corpid": settings.WECOM_CORP_ID, "corpsecret": settings.WECOM_SECRET}
    )
    result = _request(f"{settings.WECOM_API_BASE}/cgi-bin/gettoken?{query}")
    token = result.get("access_token") or ""
    if not token:
        raise WecomError("企微 gettoken 未返回 access_token")
    expires_in = int(result.get("expires_in") or 7200)
    with _lock:
        _token_cache["token"] = token
        _token_cache["expires_at"] = time.time() + expires_in
    return token


def api_get(path: str, params: dict | None = None) -> dict:
    query = urllib.parse.urlencode(params or {})
    url = f"{settings.WECOM_API_BASE}{path}?access_token={access_token()}"
    if query:
        url += f"&{query}"
    return _request(url)


def api_post(path: str, payload: dict) -> dict:
    url = f"{settings.WECOM_API_BASE}{path}?access_token={access_token()}"
    return _request(url, payload)


def configured() -> bool:
    return bool(settings.WECOM_CORP_ID and settings.WECOM_SECRET and settings.WECOM_AGENT_ID)
