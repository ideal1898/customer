"""紫鸟浏览器开放平台 API 客户端。

统一处理：Bearer 鉴权、默认 companyId、超时、网关/业务错误码、响应解包。
所有接口都是 POST + JSON，网关成功码 code="0"，数据在 data 内。
"""

from __future__ import annotations

from typing import Any

import json
import urllib.error
import urllib.request

from app.core.config import settings


class ZiniaoApiError(Exception):
    """紫鸟接口调用失败（鉴权/IP/权限/业务错误）。"""

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.code = code


class ZiniaoClient:
    def __init__(self, timeout: int | None = None):
        self.base = settings.ZINIAO_API_BASE_URL.rstrip("/")
        self.key = settings.ZINIAO_API_KEY
        self.company_id = settings.ZINIAO_COMPANY_ID
        self.timeout = timeout or settings.ZINIAO_TIMEOUT

    def _headers(self) -> dict[str, str]:
        if not self.key:
            raise ZiniaoApiError("服务器未配置 ZINIAO_API_KEY")
        return {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        }

    def call(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        """调用接口并返回网关 data 原始对象；失败抛 ZiniaoApiError。"""
        body = dict(payload)
        body.setdefault("companyId", int(self.company_id) if self.company_id.isdigit() else self.company_id)
        url = f"{self.base}/{path.lstrip(chr(47))}"
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=raw, headers=self._headers(), method="POST")  # noqa: S310
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310
                text = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise ZiniaoApiError(f"紫鸟接口 HTTP {exc.code}", str(exc.code)) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ZiniaoApiError(f"紫鸟接口网络错误: {exc}", "network") from exc

        try:
            result = json.loads(text)
        except ValueError as exc:
            raise ZiniaoApiError("紫鸟接口返回非 JSON", "bad_json") from exc

        code = str(result.get("code", ""))
        if code != "0":
            msg = result.get("sub_msg") or result.get("msg") or "未知错误"
            raise ZiniaoApiError(str(msg), code or None)
        data = result.get("data")
        if not isinstance(data, dict):
            raise ZiniaoApiError("紫鸟接口返回数据格式异常", "bad_data")
        # 业务层 ret/status 也判一次
        if data.get("ret") not in (None, 0, "0") and data.get("status") not in (None, "success"):
            raise ZiniaoApiError(str(data.get("msg") or "业务处理失败"), str(data.get("ret")))
        return data

    def list_records(self, path: str, payload: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
        """列表型接口：返回 (记录列表, 总数)。"""
        data = self.call(path, payload)
        rows = data.get("data")
        if not isinstance(rows, list):
            rows = []
        count = data.get("count", len(rows))
        try:
            count = int(count)
        except (TypeError, ValueError):
            count = len(rows)
        return rows, count

    # --- 六个业务接口 ---
    def devices(self, page: int = 1, limit: int = 10, ip_addr: str = "") -> tuple[list[dict], int]:
        payload: dict[str, Any] = {"page": page, "limit": limit}
        if ip_addr:
            payload["ipAddr"] = ip_addr
        return self.list_records("superbrowser/rest/v1/erp/ip/page", payload)

    def device_price(self, proxy_id: str | int) -> dict[str, Any]:
        data = self.call(
            "superbrowser/rest/v1/erp/proxy/purchased_package_info",
            {"proxyId": int(proxy_id) if str(proxy_id).isdigit() else proxy_id},
        )
        return data

    def stores(self, page: int = 1, limit: int = 20, **filters: Any) -> tuple[list[dict], int]:
        payload: dict[str, Any] = {"page": page, "limit": limit}
        for key in ("storeName", "ip", "storeId"):
            if filters.get(key):
                payload[key] = filters[key]
        return self.list_records("superbrowser/rest/v1/erp/store/list", payload)

    def store_users(self, store_ids: list[str] | str, page: int = 1, limit: int = 10) -> tuple[list[dict], int]:
        if isinstance(store_ids, str):
            ids = [x.strip() for x in store_ids.split(",") if x.strip()]
        else:
            ids = list(store_ids)
        ids = [int(x) if str(x).isdigit() else x for x in ids]
        return self.list_records(
            "superbrowser/rest/v1/erp/store/user/list",
            {"storeIdList": ids, "page": page, "limit": limit},
        )

    def user_stores(self, user_id: str | int, page: int = 1, limit: int = 10, store_name: str = "") -> tuple[list[dict], int]:
        payload: dict[str, Any] = {
            "userId": int(user_id) if str(user_id).isdigit() else user_id,
            "page": page,
            "limit": limit,
        }
        if store_name:
            payload["storeName"] = store_name
        return self.list_records("superbrowser/rest/v1/erp/store/list/by/user", payload)

    def staff(self, page: int = 1, limit: int = 10, **filters: Any) -> tuple[list[dict], int]:
        payload: dict[str, Any] = {"page": page, "limit": limit}
        for key in ("username", "name"):
            if filters.get(key):
                payload[key] = filters[key]
        if filters.get("level") not in (None, ""):
            payload["level"] = filters["level"]
        return self.list_records("superbrowser/rest/v1/erp/staff/list", payload)
