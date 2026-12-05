"""紫鸟源数据同步：拉接口 → 按业务唯一键 upsert → 写同步日志。

upsert 策略：存在则更新（含 synced_at），不存在则插入；重复同步不产生重复行。
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ZiniaoDevice,
    ZiniaoDevicePrice,
    ZiniaoStaff,
    ZiniaoStore,
    ZiniaoStoreUser,
    ZiniaoSyncLog,
    ZiniaoUserStore,
)
from app.services.ziniao_client import ZiniaoApiError, ZiniaoClient

API_NAMES = {
    "device": "紫鸟设备查询",
    "price": "已购设备价格查询",
    "store": "账号列表查询",
    "store_user": "账号授权用户列表查询",
    "user_store": "用户店铺授权明细",
    "staff": "员工查询",
}


def _s(value: Any) -> str | None:
    """字段统一转字符串（紫鸟数字/字符串混用）。"""
    if value is None:
        return None
    return str(value)


def _dec(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _upsert_many(
    db: Session,
    model: type,
    key_fields: list[str],
    rows: list[dict[str, Any]],
    field_map: dict[str, Callable[[dict[str, Any]], Any]],
) -> tuple[int, int]:
    created = updated = 0
    now = datetime.now()
    for raw in rows:
        values = {col: fn(raw) for col, fn in field_map.items()}
        key_cond = [getattr(model, k) == values[k] for k in key_fields]
        obj = db.execute(select(model).where(*key_cond)).scalar_one_or_none()
        if obj is None:
            obj = model(**values, synced_at=now)
            db.add(obj)
            created += 1
        else:
            for col, val in values.items():
                setattr(obj, col, val)
            obj.synced_at = now
            updated += 1
        db.flush()
    db.commit()
    return created, updated


def _log(db: Session, code: str, params: dict, total: int, created: int,
         updated: int, status: str, error: str | None, operator: str | None) -> None:
    db.add(ZiniaoSyncLog(
        api_code=code,
        api_name=API_NAMES.get(code, code),
        params=json.dumps(params, ensure_ascii=False) if params else None,
        total=total, created=created, updated=updated,
        status=status, error_msg=str(error)[:1000] if error else None,
        operator=operator,
    ))
    db.commit()


def _run_list_sync(
    db: Session, code: str, params: dict,
    fetch: Callable[[], tuple[list[dict], int]],
    model: type, key_fields: list[str],
    field_map: dict[str, Callable[[dict], Any]],
    operator: str | None,
) -> dict[str, Any]:
    client_note = ""
    try:
        rows, total = fetch()
    except ZiniaoApiError as exc:
        _log(db, code, params, 0, 0, 0, "fail", f"{exc} (code={exc.code})", operator)
        return {"ok": False, "error": str(exc), "code": exc.code}
    created, updated = _upsert_many(db, model, key_fields, rows or [], field_map)
    _log(db, code, params, total, created, updated, "success", None, operator)
    return {"ok": True, "total": total, "created": created, "updated": updated,
            "rows": len(rows or [])}


def _run_batch_sync(
    db: Session, code: str, params: dict, targets: list[str],
    fetch_one: Callable[[str], tuple[list[dict], int]],
    model: type, key_fields: list[str],
    field_map_fn: Callable[[str], dict[str, Callable[[dict], Any]]],
    operator: str | None,
    interval: float = 0.3,
) -> dict[str, Any]:
    """逐个目标调用接口 → upsert → 汇总（单个目标失败不中断后续）。

    用于紫鸟接口强制要求筛选参数、无法一次拉全的场景（如账号授权用户、用户店铺明细）。
    """
    import time
    created = updated = failed = 0
    total = 0
    errors: list[str] = []
    for idx, target in enumerate(targets):
        try:
            rows, page_total = fetch_one(target)
        except ZiniaoApiError as exc:
            failed += 1
            errors.append(f"{target}: {exc} (code={exc.code})")
            continue
        except Exception as exc:
            failed += 1
            errors.append(f"{target}: {exc}")
            continue
        total += page_total or 0
        c1, c2 = _upsert_many(db, model, key_fields, rows or [], field_map_fn(target))
        created += c1
        updated += c2
        if idx < len(targets) - 1:
            time.sleep(interval)
    err_text = "；".join(errors[:10]) or None
    status = "success" if failed == 0 else ("partial" if (created or updated) else "fail")
    _log(db, code, params, total, created, updated, status, err_text, operator)
    result = {
        "ok": bool(created or updated), "total": total,
        "created": created, "updated": updated, "failed": failed,
        "batch": True, "targets": len(targets),
    }
    if errors:
        result["errors"] = errors[:10]
    if not result["ok"]:
        result["error"] = err_text or "同步失败"
    return result


def _run_paged_sync(
    db: Session, code: str, params: dict,
    fetch_page: Callable[[int, int], tuple[list[dict], int]],
    model: type, key_fields: list[str],
    field_map: dict[str, Callable[[dict], Any]],
    operator: str | None,
    page_size: int = 100, max_pages: int = 100,
) -> dict[str, Any]:
    """循环翻页拉全量 → 一次性 upsert（单页失败记录后跳过，不中断后续页）。

    用于紫鸟列表接口本身支持分页、但需要客户端自动翻页才能取全的场景（如账号列表）。
    """
    import time
    page = 1
    all_rows: list[dict] = []
    server_total = 0
    failed_pages: list[int] = []
    while page <= max_pages:
        try:
            rows, page_total = fetch_page(page, page_size)
        except ZiniaoApiError as exc:
            failed_pages.append(page)
            _log(db, code, params, server_total, 0, 0, "partial",
                 f"page {page}: {exc} (code={exc.code})", operator)
            page += 1
            continue
        except Exception as exc:
            failed_pages.append(page)
            _log(db, code, params, server_total, 0, 0, "partial",
                 f"page {page}: {exc}", operator)
            page += 1
            continue
        server_total = page_total or 0
        rows = rows or []
        all_rows.extend(rows)
        if not rows or len(all_rows) >= server_total:
            break
        page += 1
        time.sleep(0.2)
    created, updated = _upsert_many(db, model, key_fields, all_rows, field_map)
    status = "success" if not failed_pages else "partial"
    err_text = f"失败页: {failed_pages}" if failed_pages else None
    _log(db, code, params, server_total, created, updated, status, err_text, operator)
    result = {
        "ok": bool(created or updated), "total": server_total,
        "created": created, "updated": updated, "rows": len(all_rows),
        "pages": page,
    }
    if failed_pages:
        result["failed_pages"] = failed_pages
        result["error"] = err_text
    return result


def sync_devices(db: Session, params: dict, operator: str | None = None) -> dict:
    # 同步设备：自动翻页拉全量，不再受前端 page/limit 限制。
    c = ZiniaoClient()
    ip_addr = params.get("ipAddr") or ""
    fm = {
        "proxy_id": lambda r: _s(r.get("id")),
        "ip": lambda r: _s(r.get("ip")),
        "proxy_name": lambda r: _s(r.get("proxyName")),
        "proxy_type": lambda r: _s(r.get("proxyType")),
        "ptype": lambda r: _s(r.get("ptype")),
        "port": lambda r: int(r["port"]) if str(r.get("port") or "").isdigit() else None,
        "region_cloud_id": lambda r: _s(r.get("regionCloudId")),
        "delflag": lambda r: _s(r.get("delflag")),
        "is_renewal": lambda r: _s(r.get("isRenewal")),
        "expiry": lambda r: _s(r.get("expiry")),
        "create_time": lambda r: _s(r.get("createtime")),
    }
    return _run_paged_sync(db, "device", params,
                           lambda page, size: c.devices(page, size, ip_addr),
                           ZiniaoDevice, ["proxy_id"], fm, operator)


def sync_device_prices(db: Session, params: dict, operator: str | None = None) -> dict:
    """同步已购设备价格。

    - 传 proxyId：只同步该设备。
    - proxyId 留空：遍历本地已同步的全部「云平台设备」(proxy_type=1)，逐台查价格并 upsert。
      单台失败不中断，最后汇总成功/失败条数。紫鸟接口强制要求 proxyId，批量只能逐台调用。
    """
    import time
    c = ZiniaoClient()
    proxy_id = str(params.get("proxyId") or "").strip()

    # 设备名称映射：从本地设备表带出（紫鸟价格接口不返回名称）
    name_map = {
        str(r.proxy_id): r.proxy_name
        for r in db.execute(select(ZiniaoDevice)).scalars().all()
    }

    if proxy_id:
        targets = [(proxy_id, name_map.get(proxy_id))]
    else:
        cloud = [
            (str(r.proxy_id), r.proxy_name)
            for r in db.execute(
                select(ZiniaoDevice).where(ZiniaoDevice.proxy_type == "1")
            ).scalars().all()
        ]
        if not cloud:
            return {"ok": False, "error": "本地没有云平台设备，请先同步「紫鸟设备查询」"}
        targets = cloud

    created = updated = failed = 0
    errors: list[str] = []
    now = datetime.now()
    for idx, (pid_target, pname) in enumerate(targets):
        try:
            data = c.device_price(pid_target)
        except ZiniaoApiError as exc:
            failed += 1
            errors.append(f"{pid_target}: {exc} (code={exc.code})")
            continue
        except Exception as exc:  # 单台异常不影响其它设备
            failed += 1
            errors.append(f"{pid_target}: {exc}")
            continue
        pid = _s(data.get("proxyId")) or pid_target
        pkg = _s(data.get("regionCloudId")) or ""
        values = {
            "proxy_id": pid,
            "proxy_name": pname or name_map.get(pid),
            "region_cloud_id": pkg,
            "price": _dec(data.get("price")),
            "status": "正常",
        }
        exists = db.execute(select(ZiniaoDevicePrice).where(
            ZiniaoDevicePrice.proxy_id == pid, ZiniaoDevicePrice.region_cloud_id == pkg,
        )).scalar_one_or_none()
        if exists is None:
            db.add(ZiniaoDevicePrice(**values, synced_at=now))
            created += 1
        else:
            for k, v in values.items():
                setattr(exists, k, v)
            exists.synced_at = now
            updated += 1
        db.flush()
        # 批量时逐台之间稍作间隔，避免触发紫鸟限流（最后一台不等待）
        if not proxy_id and idx < len(targets) - 1:
            time.sleep(0.3)
    db.commit()

    err_text = "；".join(errors[:10]) or None
    status = "success" if failed == 0 else ("partial" if (created or updated) else "fail")
    _log(db, "price", params, len(targets), created, updated, status, err_text, operator)
    result = {
        "ok": bool(created or updated), "total": len(targets),
        "created": created, "updated": updated, "failed": failed,
    }
    if not proxy_id:
        result["batch"] = True
    if errors:
        result["errors"] = errors[:10]
    if not result["ok"]:
        result["error"] = err_text or "同步失败"
    return result


def sync_stores(db: Session, params: dict, operator: str | None = None) -> dict:
    """同步账号列表：自动翻页拉全量，不再受前端 page/limit 限制。"""
    c = ZiniaoClient()
    filters = {k: params.get(k) for k in ("storeName", "ip", "storeId")}
    fm = {
        "store_id": lambda r: _s(r.get("id")),
        "name": lambda r: _s(r.get("name")),
        "username": lambda r: _s(r.get("username")),
        "platform": lambda r: _s(r.get("platform")),
        "site_name": lambda r: _s(r.get("siteName")),
        "ip": lambda r: _s(r.get("ip")),
        "proxy_id": lambda r: _s(r.get("proxyId")),
        "package_name": lambda r: _s(r.get("packageName")),
        "enterprise_name": lambda r: _s(r.get("enterpriseName")),
        "lastusetime": lambda r: _s(r.get("lastusetime")),
        "createtime": lambda r: _s(r.get("createtime")),
    }
    return _run_paged_sync(db, "store", params,
                           lambda page, size: c.stores(page, size, **filters),
                           ZiniaoStore, ["store_id"], fm, operator)


def sync_store_users(db: Session, params: dict, operator: str | None = None) -> dict:
    """同步账号授权用户列表。

    - 传 storeIdList：只同步指定账号（原行为）。
    - 留空：从本地已同步的账号表取全部 store_id，逐个查授权用户并 upsert。
      紫鸟接口强制要求 storeIdList，批量只能逐个调用；单个失败不中断。
    """
    c = ZiniaoClient()
    raw = params.get("storeIdList") or params.get("storeIds") or ""
    if isinstance(raw, str):
        ids = [x.strip() for x in raw.split(",") if x.strip()]
    else:
        ids = [str(x).strip() for x in raw if str(x).strip()]

    fm = {
        "store_id": lambda r: _s(r.get("storeId")),
        "user_id": lambda r: _s(r.get("userId")),
        "username": lambda r: _s(r.get("username")),
    }
    if ids:
        p = {"page": int(params.get("page") or 1), "limit": int(params.get("limit") or 10)}
        return _run_list_sync(db, "store_user", params,
                              lambda: c.store_users(ids, p["page"], p["limit"]),
                              ZiniaoStoreUser, ["store_id", "user_id"], fm, operator)

    # 留空 → 从本地账号表取全部 store_id
    targets = [
        str(r.store_id) for r in db.execute(select(ZiniaoStore)).scalars().all()
        if r.store_id is not None
    ]
    if not targets:
        return {"ok": False, "error": "本地没有账号数据，请先同步「账号列表查询」"}
    return _run_batch_sync(
        db, "store_user", params, targets,
        lambda sid: c.store_users([sid], 1, 200),
        ZiniaoStoreUser, ["store_id", "user_id"],
        lambda sid: fm, operator,
    )


def sync_user_stores(db: Session, params: dict, operator: str | None = None) -> dict:
    """同步用户店铺授权明细。

    - 传 userId：只同步指定用户（原行为）。
    - 留空：从本地已同步的员工表取全部 user_id，逐个查授权店铺并 upsert。
      紫鸟接口强制要求 userId，批量只能逐个调用；单个失败不中断。
    """
    c = ZiniaoClient()
    uid = str(params.get("userId") or "").strip()
    store_name = params.get("storeName") or ""

    def make_fm(u: str) -> dict[str, Callable[[dict], Any]]:
        return {
            "user_id": lambda r: _s(u),
            "store_id": lambda r: _s(r.get("storeId")),
            "store_name": lambda r: _s(r.get("storeName")),
            "proxy_id": lambda r: _s(r.get("proxyId")),
            "ip_expiry_time": lambda r: _s(r.get("ipExpiryTime")),
            "platform_name": lambda r: _s(r.get("platformName")),
            "enterprise_name": lambda r: _s(r.get("enterpriseName")),
        }

    if uid:
        p = {"page": int(params.get("page") or 1), "limit": int(params.get("limit") or 10)}
        return _run_list_sync(db, "user_store", params,
                              lambda: c.user_stores(uid, p["page"], p["limit"], store_name),
                              ZiniaoUserStore, ["user_id", "store_id"], make_fm(uid), operator)

    # 留空 → 从本地员工表取全部 user_id
    targets = [
        str(r.user_id) for r in db.execute(select(ZiniaoStaff)).scalars().all()
        if r.user_id is not None
    ]
    if not targets:
        return {"ok": False, "error": "本地没有员工数据，请先同步「员工查询」"}
    return _run_batch_sync(
        db, "user_store", params, targets,
        lambda u: c.user_stores(u, 1, 200, store_name),
        ZiniaoUserStore, ["user_id", "store_id"], make_fm, operator,
    )


def sync_staff(db: Session, params: dict, operator: str | None = None) -> dict:
    c = ZiniaoClient()
    p = {"page": int(params.get("page") or 1), "limit": int(params.get("limit") or 10)}
    filters = {k: params.get(k) for k in ("username", "name", "level")}
    fm = {
        "user_id": lambda r: _s(r.get("userId")),
        "username": lambda r: _s(r.get("username")),
        "name": lambda r: _s(r.get("name")),
        "level": lambda r: _s(r.get("level")),
        "mobile": lambda r: _s(r.get("mobile")),
        "auth_phone": lambda r: _s(r.get("authPhone")),
        "delflag": lambda r: _s(r.get("delflag")),
    }
    return _run_list_sync(db, "staff", params,
                          lambda: c.staff(p["page"], p["limit"], **filters),
                          ZiniaoStaff, ["user_id"], fm, operator)


SYNC_FUNCS = {
    "device": sync_devices,
    "price": sync_device_prices,
    "store": sync_stores,
    "store_user": sync_store_users,
    "user_store": sync_user_stores,
    "staff": sync_staff,
}
