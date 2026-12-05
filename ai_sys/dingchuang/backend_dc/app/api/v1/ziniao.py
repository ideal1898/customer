"""紫鸟浏览器源数据 API。

- 查询接口：读本地 api_ziniao_* 表（离线，不每次打紫鸟）
- 同步接口：打紫鸟接口拉数据 upsert 到本地表，写同步日志
- 权限：每个接口按 ziniao:<功能>:view / :sync 校验，超管放行
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text

from app.api.deps import CurrentUser, DbSession, require_permission
from app.models import (
    User,
    ZiniaoDevice,
    ZiniaoDevicePrice,
    ZiniaoStaff,
    ZiniaoStore,
    ZiniaoStoreUser,
    ZiniaoSyncLog,
    ZiniaoUserStore,
)
from app.services.ziniao_sync import API_NAMES, SYNC_FUNCS

router = APIRouter(prefix="/ziniao", tags=["源数据-紫鸟浏览器"])

MODEL_MAP = {
    "device": ZiniaoDevice,
    "price": ZiniaoDevicePrice,
    "store": ZiniaoStore,
    "store_user": ZiniaoStoreUser,
    "user_store": ZiniaoUserStore,
    "staff": ZiniaoStaff,
}

# ===== 平台分组（账号类三接口共用）=====
GROUP_ORDER = ["电商平台", "邮箱", "支付平台", "自定义平台"]
PLATFORM_GROUP_MAP = {
    "Shopify": "电商平台", "全球Shopify": "电商平台", "TikTok Shop": "电商平台",
    "美国-本土TikTok Shop": "电商平台", "亚马逊": "电商平台", "亚马逊前台": "电商平台",
    "outlook邮箱": "邮箱", "邮箱": "邮箱", "网易163邮箱": "邮箱",
    "PayPal": "支付平台", "美国PayPal": "支付平台", "worldfirst": "支付平台", "中国worldfirst": "支付平台",
    "自定义平台": "自定义平台", "其他": "自定义平台", "未分类": "自定义平台",
}
LEAF_ORDER = ["全球Shopify", "Shopify", "美国-本土TikTok Shop", "TikTok Shop", "亚马逊", "亚马逊前台",
              "outlook邮箱", "邮箱", "网易163邮箱", "美国PayPal", "PayPal", "中国worldfirst", "worldfirst",
              "自定义平台", "其他"]


def _norm_platform(v) -> str:
    if not v:
        return "未分类"
    s = str(v)
    if s.startswith("http://") or s.startswith("https://"):
        return "其他"
    return s


def _group_of(p: str) -> str:
    return PLATFORM_GROUP_MAP.get(p, "自定义平台")


def _sa_platform_cond(col, platform: str = "", group: str = ""):
    """SQLAlchemy 平台筛选条件（归一化逻辑与分组统计一致）。"""
    from sqlalchemy import or_
    def one(p: str):
        if p == "其他":
            return or_(col.like("http://%"), col.like("https://%"))
        if p == "未分类":
            return or_(col.is_(None), col == "")
        return col == p
    if platform:
        return one(platform)
    if group:
        parts = [one(p) for p, g in PLATFORM_GROUP_MAP.items() if g == group]
        return or_(*parts) if parts else None
    return None


def _sql_platform_cond(col: str, platform: str = "", group: str = "") -> str:
    """原生 SQL 平台筛选片段（值均来自后端固定映射，非用户输入）。"""
    def one(p: str) -> str:
        if p == "其他":
            return f"({col} LIKE 'http://%' OR {col} LIKE 'https://%')"
        if p == "未分类":
            return f"({col} IS NULL OR {col} = '')"
        return f"{col} = '{p}'"
    if platform:
        return one(platform)
    if group:
        parts = [one(p) for p, g in PLATFORM_GROUP_MAP.items() if g == group]
        return "(" + " OR ".join(parts) + ")" if parts else ""
    return ""


PLATFORM_COL_MAP = {"store": ZiniaoStore.platform, "user_store": ZiniaoUserStore.platform_name}


def _page(db, model, page: int, limit: int, keyword: str = "", kw_cols: list | None = None,
          extra_cond=None):
    q = select(model)
    if keyword and kw_cols:
        from sqlalchemy import or_
        q = q.where(or_(*[c.like(f"%{keyword}%") for c in kw_cols]))
    if extra_cond is not None:
        q = q.where(extra_cond)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(
        q.order_by(model.id.desc()).offset((page - 1) * limit).limit(limit)
    ).all()
    return total, rows


def _out(row) -> dict[str, Any]:
    data = {}
    for col in row.__table__.columns:
        v = getattr(row, col.name)
        if hasattr(v, "isoformat"):
            v = v.isoformat(sep=" ", timespec="seconds")
        elif hasattr(v, "as_tuple"):  # Decimal
            v = float(v)
        data[col.name] = v
    return data


def _list_endpoint(code: str, kw_model: str):
    """生成一个列表接口的 handler。"""
    model = MODEL_MAP[code]
    kw_cols_map = {
        "device": [ZiniaoDevice.ip, ZiniaoDevice.proxy_name],
        "price": [ZiniaoDevicePrice.proxy_id],
        "store": [ZiniaoStore.name, ZiniaoStore.username, ZiniaoStore.ip],
        "store_user": [ZiniaoStoreUser.username, ZiniaoStoreUser.store_id],
        "user_store": [ZiniaoUserStore.store_name, ZiniaoUserStore.store_id],
        "staff": [ZiniaoStaff.username, ZiniaoStaff.name, ZiniaoStaff.mobile],
    }

    def handler(
        db: DbSession,
        _: Annotated[User, Depends(require_permission(f"ziniao:{kw_model}:view"))],
        page: int = Query(1, ge=1),
        limit: int = Query(20, ge=1, le=200),
        keyword: str = Query("", description="关键词搜索"),
        platform: str = Query("", description="具体平台筛选"),
        group: str = Query("", description="父级分组筛选（电商平台/邮箱/支付平台/自定义平台）"),
    ) -> dict:
        extra = None
        if code in PLATFORM_COL_MAP and (platform or group):
            extra = _sa_platform_cond(PLATFORM_COL_MAP[code], platform, group)
        total, rows = _page(db, model, page, limit, keyword, kw_cols_map[code], extra)
        return {"total": total, "page": page, "limit": limit,
                "items": [_out(r) for r in rows]}

    return handler


def _store_user_view_handler(
    db: DbSession,
    _: Annotated[User, Depends(require_permission("ziniao:store_user:view"))],
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
    keyword: str = Query("", description="关键词搜索"),
    platform: str = Query("", description="具体平台筛选"),
    group: str = Query("", description="父级分组筛选"),
) -> dict:
    """账号授权用户列表：读关联视图，输出账号名称/平台/员工姓名等可读字段。"""
    view = "view_ziniao_store_users"
    conds = []
    params: dict = {}
    if keyword:
        conds.append("(store_name LIKE :kw OR platform LIKE :kw OR staff_name LIKE :kw"
                     " OR staff_username LIKE :kw OR platform_username LIKE :kw)")
        params["kw"] = f"%{keyword}%"
    pf = _sql_platform_cond("platform", platform, group)
    if pf:
        conds.append(pf)
    where = " WHERE " + " AND ".join(conds) if conds else ""
    total = db.scalar(text(f"SELECT COUNT(*) FROM {view}{where}"), params) or 0
    rows = db.execute(
        text(f"SELECT * FROM {view}{where} ORDER BY id DESC LIMIT :limit OFFSET :offset"),
        {**params, "limit": limit, "offset": (page - 1) * limit},
    ).mappings().all()
    items = []
    for row in rows:
        item = dict(row)
        item.pop("id", None)  # 排序用主键不外露
        for k, v in list(item.items()):
            if hasattr(v, "isoformat"):
                item[k] = v.isoformat(sep=" ", timespec="seconds")
        items.append(item)
    return {"total": total, "page": page, "limit": limit, "items": items}


def _price_list_handler(
    db: DbSession,
    _: Annotated[User, Depends(require_permission("ziniao:price:view"))],
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
    keyword: str = Query("", description="关键词搜索"),
) -> dict:
    """已购设备价格列表：关联设备表带出自动续费状态/到期时间，并返回全量价格统计。"""
    total, rows = _page(db, ZiniaoDevicePrice, page, limit, keyword, [ZiniaoDevicePrice.proxy_id])
    items = [_out(r) for r in rows]
    # 批量关联设备表：自动续费 / 到期时间
    if items:
        ids = [str(i.get("proxy_id") or "") for i in items if i.get("proxy_id")]
        dev_map: dict[str, dict] = {}
        if ids:
            for d in db.execute(
                select(ZiniaoDevice.proxy_id, ZiniaoDevice.is_renewal, ZiniaoDevice.expiry)
                .where(ZiniaoDevice.proxy_id.in_(ids))
            ).all():
                exp = d.expiry
                if hasattr(exp, "isoformat"):
                    exp = exp.isoformat(sep=" ", timespec="seconds")
                dev_map[str(d.proxy_id)] = {"is_renewal": d.is_renewal, "expiry": exp}
        for i in items:
            meta = dev_map.get(str(i.get("proxy_id") or ""), {})
            i["is_renewal"] = meta.get("is_renewal")
            i["expiry"] = meta.get("expiry")
    # 全量统计（不受分页/关键词影响）
    stat = db.execute(text(
        "SELECT COUNT(*) AS cnt, COALESCE(SUM(p.price),0) AS total_price, "
        "COALESCE(SUM(CASE WHEN d.is_renewal='1' THEN p.price ELSE 0 END),0) AS renew_price, "
        "COALESCE(SUM(CASE WHEN d.is_renewal='1' THEN 1 ELSE 0 END),0) AS renew_cnt "
        "FROM api_ziniao_device_prices p "
        "LEFT JOIN api_ziniao_devices d ON p.proxy_id=d.proxy_id"
    )).mappings().one()
    stats = {
        "count": int(stat["cnt"]),
        "total_price": round(float(stat["total_price"]), 2),
        "renew_price": round(float(stat["renew_price"]), 2),
        "renew_count": int(stat["renew_cnt"]),
    }
    stats["normal_price"] = round(stats["total_price"] - stats["renew_price"], 2)
    return {"total": total, "page": page, "limit": limit, "items": items, "stats": stats}


# 六个列表接口（读本地表 / 关联视图）
router.add_api_route("/devices", _list_endpoint("device", "device"), methods=["GET"], summary="设备列表")
router.add_api_route("/device-prices", _price_list_handler, methods=["GET"], summary="已购设备价格列表（关联续费+统计）")
router.add_api_route("/stores", _list_endpoint("store", "store"), methods=["GET"], summary="账号列表")
router.add_api_route("/store-users", _store_user_view_handler, methods=["GET"], summary="账号授权用户列表（关联视图）")
router.add_api_route("/user-stores", _list_endpoint("user_store", "user_store"), methods=["GET"], summary="用户店铺授权明细")
router.add_api_route("/staff", _list_endpoint("staff", "staff"), methods=["GET"], summary="员工列表")


# 平台分组来源：code -> (表名, 平台列名)
PLATFORM_SOURCE = {
    "store": ("api_ziniao_stores", "platform"),
    "store_user": ("view_ziniao_store_users", "platform"),
    "user_store": ("api_ziniao_user_stores", "platform_name"),
}


@router.get("/platform-groups", summary="平台分组统计（账号类三接口）")
def platform_groups(
    db: DbSession,
    _: Annotated[User, Depends(require_permission("ziniao:store:view"))],
) -> dict:
    """返回三个账号类接口的父级分组 + 子平台计数，供前端渲染两级侧边栏。"""
    result: dict[str, Any] = {}
    for code, (table, col) in PLATFORM_SOURCE.items():
        vals = db.execute(text(f"SELECT {col} FROM {table}")).scalars().all()
        leaves: dict[str, int] = {}
        for v in vals:
            p = _norm_platform(v)
            leaves[p] = leaves.get(p, 0) + 1
        groups = []
        for g in GROUP_ORDER:
            children = [(p, n) for p, n in leaves.items() if _group_of(p) == g]
            if not children:
                continue
            children.sort(key=lambda x: (
                LEAF_ORDER.index(x[0]) if x[0] in LEAF_ORDER else 999, -x[1], x[0]))
            groups.append({
                "name": g,
                "count": sum(n for _, n in children),
                "children": [{"name": p, "count": n} for p, n in children],
            })
        result[code] = {"total": len(vals), "groups": groups}
    return result


def _sync_endpoint(code: str, func_key: str):
    def handler(
        payload: dict[str, Any],
        db: DbSession,
        user: Annotated[User, Depends(require_permission(f"ziniao:{func_key}:sync"))],
    ) -> dict:
        result = SYNC_FUNCS[code](db, payload or {}, operator=user.username)
        return result

    return handler


# 六个同步接口（打紫鸟 + upsert）
router.add_api_route("/sync/devices", _sync_endpoint("device", "device"), methods=["POST"], summary="同步设备数据")
router.add_api_route("/sync/device-prices", _sync_endpoint("price", "price"), methods=["POST"], summary="同步已购设备价格")
router.add_api_route("/sync/stores", _sync_endpoint("store", "store"), methods=["POST"], summary="同步账号列表")
router.add_api_route("/sync/store-users", _sync_endpoint("store_user", "store_user"), methods=["POST"], summary="同步账号授权用户")
router.add_api_route("/sync/user-stores", _sync_endpoint("user_store", "user_store"), methods=["POST"], summary="同步用户店铺授权明细")
router.add_api_route("/sync/staff", _sync_endpoint("staff", "staff"), methods=["POST"], summary="同步员工数据")


@router.get("/meta", summary="接口元信息（侧边栏配置）")
def meta(_: CurrentUser) -> dict:
    """返回 6 个接口的展示配置，前端侧边栏动态渲染。"""
    return {
        "apis": [
            {"key": "device", "name": "紫鸟设备查询", "sub": "ERP-设备查询", "method": "POST"},
            {"key": "price", "name": "已购设备价格查询", "sub": "ERP-查询已购设备价格接口", "method": "POST"},
            {"key": "store", "name": "账号列表查询", "sub": "ERP-账号列表查询", "method": "POST"},
            {"key": "store_user", "name": "账号授权用户列表查询", "sub": "ERP-账号授权用户列表查询", "method": "POST"},
            {"key": "user_store", "name": "用户店铺授权明细", "sub": "ERP-用户的账号列表查询", "method": "POST"},
            {"key": "staff", "name": "员工查询", "sub": "ERP-员工查询", "method": "POST"},
        ],
        "api_names": API_NAMES,
    }


@router.get("/sync-logs", summary="同步日志")
def sync_logs(
    db: DbSession,
    _: Annotated[User, Depends(require_permission("ziniao:device:view"))],
    limit: int = Query(50, ge=1, le=200),
) -> dict:
    rows = db.scalars(
        select(ZiniaoSyncLog).order_by(ZiniaoSyncLog.id.desc()).limit(limit)
    ).all()
    return {"items": [_out(r) for r in rows]}
