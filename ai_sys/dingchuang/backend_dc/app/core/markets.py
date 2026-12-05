"""亚马逊站点区域分组：站点侧栏「区域 → 站点」两级筛选。

数据源统一到维表 amz_basic_market_region（站点 → 站点组）：
- 读表结果缓存 5 分钟（TTL + 线程锁），避免每个请求都查一次；
- 维表不可用或为空时回落到下方硬编码兜底，导入/筛选主链路不受影响；
- 将来新开站点直接 INSERT 维表即可，不用改代码。

区域参数兼容两种写法：
- 旧区域代码：NA / EU / ASIA / ME / OC（前端 src/api/toolData.ts 的
  SPR_REGIONS 沿用这套代码，作为兼容别名保留）；
- 维表区域名：北美站 / 欧洲站 / …（新接口直接传 region_name）。

注意：ASIA 这个旧代码在维表里对应日本站/新加坡站/印度站三个独立站点组，
展开时取三组站点的并集。
"""

import threading
import time

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.market_region import MarketRegion

# 旧区域代码 → 维表区域名（一个代码可对应多个站点组）
LEGACY_REGION_ALIASES: dict[str, tuple[str, ...]] = {
    "NA": ("北美站",),
    "EU": ("欧洲站",),
    "ASIA": ("日本站", "新加坡站", "印度站"),
    "ME": ("中东站",),
    "OC": ("澳洲站",),
}

LEGACY_REGION_LABELS: dict[str, str] = {
    "NA": "北美站点",
    "EU": "欧洲站点",
    "ASIA": "亚洲站点",
    "ME": "中东站点",
    "OC": "澳洲站点",
}

# 兜底：维表不可用/为空时使用（与 2026-11-12 维表初始数据一致）
_FALLBACK_REGION_MARKETS: dict[str, tuple[str, ...]] = {
    "北美站": ("US", "CA", "MX", "BR"),
    "欧洲站": ("UK", "DE", "FR", "IT", "ES", "NL", "SE", "PL", "TR"),
    "中东站": ("AE", "SA"),
    "日本站": ("JP",),
    "澳洲站": ("AU",),
    "印度站": ("IN",),
    "新加坡站": ("SG",),
}

_CACHE_TTL_SECONDS = 300
_cache_lock = threading.Lock()
_cache_loaded_at = 0.0
_cache_markets_by_region: dict[str, tuple[str, ...]] = {}


def _regions_from_db() -> dict[str, tuple[str, ...]] | None:
    """读维表 → {区域名: (market, ...)}；失败或为空返回 None（调用方走兜底）。"""
    session = SessionLocal()
    try:
        rows = session.execute(
            select(MarketRegion.market, MarketRegion.region_name)
            .where(MarketRegion.is_active.is_(True))
            .order_by(MarketRegion.region_name, MarketRegion.sort, MarketRegion.market)
        ).all()
    except Exception:
        return None
    finally:
        session.close()
    if not rows:
        return None
    grouped: dict[str, list[str]] = {}
    for market, region_name in rows:
        grouped.setdefault(region_name, []).append(market)
    return {name: tuple(markets) for name, markets in grouped.items()}


def _region_map() -> dict[str, tuple[str, ...]]:
    """带 TTL 缓存的区域映射；维表异常时回落硬编码（失败结果不缓存）。"""
    global _cache_loaded_at, _cache_markets_by_region
    with _cache_lock:
        now = time.monotonic()
        if _cache_markets_by_region and now - _cache_loaded_at < _CACHE_TTL_SECONDS:
            return _cache_markets_by_region
        loaded = _regions_from_db()
        if loaded is None:
            return dict(_FALLBACK_REGION_MARKETS)
        _cache_markets_by_region = loaded
        _cache_loaded_at = now
        return loaded


def markets_for_region(region: str | None) -> list[str] | None:
    """区域（旧代码或维表区域名）→ 站点列表；空或未知返回 None。"""
    if not region:
        return None
    key = region.strip().upper()
    region_map = _region_map()
    names = LEGACY_REGION_ALIASES.get(key, (region.strip(),))
    markets: list[str] = []
    for name in names:
        hit = region_map.get(name) or _FALLBACK_REGION_MARKETS.get(name)
        markets.extend(hit or ())
    return markets or None


def region_label(region: str | None) -> str | None:
    """区域 → 中文名，用于导出文件名等展示场景。"""
    if not region:
        return None
    key = region.strip().upper()
    if key in LEGACY_REGION_LABELS:
        return LEGACY_REGION_LABELS[key]
    return region.strip()  # 维表区域名本身就是中文
