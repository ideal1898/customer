"""汇率抓取与换算：亚马逊各站点币种 → USD / CNY。

数据源（服务器实测可用）：
- 主源：open.er-api.com，免费无 key，USD 基准，日更；
- 备源：jsDelivr 上的 fawazahmed0/currency-api。
两个源都只提供「1 USD = 多少目标币」，本模块统一换算成「1 单位币种 = 多少 USD / CNY」入库。
"""

from __future__ import annotations

import json
import urllib.request
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.models.fx import FxRate, FxSyncLog
from app.services.sellersprite import MARKET_INFO

SOURCE_PRIMARY = "open.er-api.com"
SOURCE_BACKUP = "jsdelivr:currency-api"
HTTP_TIMEOUT = 12
SCALE = Decimal("0.00000001")


def _http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "qiyuan-erp/1.0"})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:  # noqa: S310
        return json.loads(resp.read().decode("utf-8"))


def amazon_currencies() -> list[str]:
    """亚马逊站点涉及的全部币种（含 CNY 作为折算基准）。"""
    codes = {currency for _, currency in MARKET_INFO.values()}
    codes.add("CNY")
    return sorted(codes)


def currency_markets() -> dict[str, list[str]]:
    """币种 → 站点代码列表，供前端展示「该汇率覆盖哪些站点」。"""
    mapping: dict[str, list[str]] = {}
    for market, (_, currency) in MARKET_INFO.items():
        mapping.setdefault(currency, [])
        if market not in mapping[currency]:
            mapping[currency].append(market)
    for markets in mapping.values():
        markets.sort()
    mapping.setdefault("CNY", ["CN"])
    return mapping


def fetch_usd_rates() -> tuple[dict[str, Decimal], str, str]:
    """拉取「1 USD = 各币种」汇率，返回 (汇率, 来源, 源更新时间)。"""
    try:
        data = _http_json("https://open.er-api.com/v6/latest/USD")
        if data.get("result") != "success":
            raise RuntimeError(data.get("error-type") or "er-api 返回异常")
        rates = {str(k).upper(): Decimal(str(v)) for k, v in (data.get("rates") or {}).items()}
        if not rates:
            raise RuntimeError("er-api 未返回汇率")
        return rates, SOURCE_PRIMARY, str(data.get("time_last_update_utc") or "")
    except Exception as primary_error:  # noqa: BLE001 - 主源失败一律降级到备源
        data = _http_json(
            "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json"
        )
        rates = {
            str(k).upper(): Decimal(str(v)) for k, v in (data.get("usd") or {}).items()
        }
        if not rates:
            raise RuntimeError(f"汇率源均不可用：{primary_error}") from primary_error
        return rates, SOURCE_BACKUP, str(data.get("date") or "")


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(SCALE, rounding=ROUND_HALF_UP)


def sync_rates(db: Session, on_date: date | None = None, trigger: str = "cron") -> dict:
    """抓取并写入指定日期的汇率；手工修正过的记录保留不动。"""
    target_date = on_date or date.today()
    try:
        usd_rates, source, source_updated = fetch_usd_rates()
        cny_per_usd = usd_rates.get("CNY")
        if not cny_per_usd or cny_per_usd <= 0:
            raise RuntimeError("汇率源缺少 CNY，无法换算人民币")
    except Exception as exc:  # noqa: BLE001 - 同步失败要落日志，不能抛出
        message = f"{trigger} 同步失败：{exc}"
        db.add(
            FxSyncLog(
                rate_date=target_date,
                status="failed",
                source="-",
                currency_count=0,
                message=message[:900],
            )
        )
        db.commit()
        return {
            "status": "failed",
            "rate_date": target_date.isoformat(),
            "count": 0,
            "message": message,
        }

    written = 0
    kept_manual = 0
    missing: list[str] = []

    for code in amazon_currencies():
        if code == "CNY":
            rate_to_usd = _quantize(Decimal(1) / cny_per_usd)
            rate_to_cny = Decimal(1)
        else:
            per_usd = usd_rates.get(code)
            if not per_usd or per_usd <= 0:
                missing.append(code)
                continue
            rate_to_usd = _quantize(Decimal(1) / per_usd)
            rate_to_cny = _quantize(cny_per_usd / per_usd)

        row = (
            db.query(FxRate)
            .filter(FxRate.currency == code, FxRate.rate_date == target_date)
            .one_or_none()
        )
        if row is not None and row.is_manual:
            kept_manual += 1
            continue
        if row is None:
            db.add(
                FxRate(
                    currency=code,
                    rate_date=target_date,
                    rate_to_cny=rate_to_cny,
                    rate_to_usd=rate_to_usd,
                    source=source,
                )
            )
        else:
            row.rate_to_cny = rate_to_cny
            row.rate_to_usd = rate_to_usd
            row.source = source
        written += 1

    status = "partial" if missing else "success"
    message = f"{trigger} 同步完成：来源 {source}"
    if source_updated:
        message += f"（源更新 {source_updated}）"
    message += f"，写入 {written} 个币种"
    if kept_manual:
        message += f"，保留手工记录 {kept_manual} 个"
    if missing:
        message += f"，源缺失 {','.join(missing)}"

    db.add(
        FxSyncLog(
            rate_date=target_date,
            status=status,
            source=source,
            currency_count=written,
            message=message[:900],
        )
    )
    db.commit()
    return {
        "status": status,
        "rate_date": target_date.isoformat(),
        "count": written,
        "kept_manual": kept_manual,
        "missing": missing,
        "source": source,
        "message": message,
    }


def latest_rate(db: Session, currency: str, on_date: date | None = None) -> FxRate | None:
    """取该币种在指定日期（含）之前最近一条汇率。"""
    query = db.query(FxRate).filter(FxRate.currency == currency.upper())
    if on_date is not None:
        query = query.filter(FxRate.rate_date <= on_date)
    return query.order_by(FxRate.rate_date.desc(), FxRate.id.desc()).first()


def convert_amount(
    db: Session,
    amount: Decimal,
    from_currency: str,
    to_currency: str,
    on_date: date | None = None,
) -> dict:
    """按人民币中间口径换算金额，返回汇率与折算结果。"""
    source = (from_currency or "CNY").upper()
    target = (to_currency or "CNY").upper()
    if source == target:
        return {
            "amount": float(amount),
            "from_currency": source,
            "to_currency": target,
            "rate": 1.0,
            "converted": float(amount),
            "rate_date": (on_date or date.today()).isoformat(),
        }

    def cny_value(code: str) -> tuple[Decimal, date]:
        if code == "CNY":
            return Decimal(1), on_date or date.today()
        row = latest_rate(db, code, on_date)
        if row is None:
            raise ValueError(f"缺少 {code} 的汇率数据，请先在汇率管理中同步")
        return row.rate_to_cny, row.rate_date

    from_cny, from_date = cny_value(source)
    to_cny, to_date = cny_value(target)
    rate = from_cny / to_cny
    return {
        "amount": float(amount),
        "from_currency": source,
        "to_currency": target,
        "rate": float(_quantize(rate)),
        "converted": float((amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "rate_date": min(from_date, to_date).isoformat(),
    }


def last_sync(db: Session) -> dict | None:
    row = db.query(FxSyncLog).order_by(FxSyncLog.id.desc()).first()
    if row is None:
        return None
    return {
        "id": row.id,
        "rate_date": row.rate_date.isoformat(),
        "status": row.status,
        "source": row.source,
        "currency_count": row.currency_count,
        "message": row.message,
        "created_at": row.created_at.strftime("%Y-%m-%d %H:%M:%S") if isinstance(row.created_at, datetime) else str(row.created_at),
    }
