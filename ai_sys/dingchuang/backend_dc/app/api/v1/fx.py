from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models.fx import FxRate, FxSyncLog
from app.schemas.fx import FxRateOut, FxRateUpdate, FxSyncResult
from app.services.fx_rates import (
    convert_amount,
    currency_markets,
    last_sync,
    sync_rates,
)

router = APIRouter(prefix="/finance/fx", tags=["财务管理-汇率管理"])


def _to_out(row: FxRate, markets: dict[str, list[str]]) -> FxRateOut:
    return FxRateOut(
        id=row.id,
        currency=row.currency,
        rate_date=row.rate_date,
        rate_to_cny=float(row.rate_to_cny),
        rate_to_usd=float(row.rate_to_usd),
        source=row.source,
        is_manual=row.is_manual,
        remark=row.remark,
        markets=markets.get(row.currency, []),
    )


@router.get("/rates", summary="汇率列表")
def list_rates(
    db: DbSession,
    _: CurrentUser,
    rate_date: date | None = Query(default=None, description="指定日期，空则取最近一个有数据的日期"),
    base: str = Query(default="USD", description="展示基准币种：USD/CNY"),
) -> dict:
    markets = currency_markets()
    latest_date = rate_date or db.query(func.max(FxRate.rate_date)).scalar()
    rows: list[FxRateOut] = []
    if latest_date is not None:
        records = (
            db.query(FxRate)
            .filter(FxRate.rate_date == latest_date)
            .order_by(FxRate.currency)
            .all()
        )
        rows = [_to_out(row, markets) for row in records]
    return {
        "rate_date": latest_date,
        "base": (base or "USD").upper(),
        "rows": [row.model_dump(mode="json") for row in rows],
        "last_sync": last_sync(db),
    }


@router.post("/sync", summary="立即同步汇率", response_model=FxSyncResult)
def sync_now(db: DbSession, _: CurrentUser) -> FxSyncResult:
    result = sync_rates(db, on_date=date.today(), trigger="manual")
    if result["status"] == "failed":
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=result["message"]
        )
    return FxSyncResult(**result)


@router.get("/sync-logs", summary="同步日志")
def list_sync_logs(
    db: DbSession,
    _: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict]:
    records = db.query(FxSyncLog).order_by(FxSyncLog.id.desc()).limit(limit).all()
    return [
        {
            "id": row.id,
            "rate_date": row.rate_date.isoformat(),
            "status": row.status,
            "source": row.source,
            "currency_count": row.currency_count,
            "message": row.message,
            "created_at": row.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if row.created_at
            else None,
        }
        for row in records
    ]


@router.get("/convert", summary="金额换算")
def convert(
    db: DbSession,
    _: CurrentUser,
    amount: Decimal = Query(gt=0),
    from_currency: str = Query(alias="from"),
    to_currency: str = Query(alias="to"),
    rate_date: date | None = Query(default=None),
) -> dict:
    try:
        return convert_amount(db, amount, from_currency, to_currency, rate_date)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@router.put("/rates/{rate_id}", summary="手工修正汇率", response_model=FxRateOut)
def update_rate(
    rate_id: int,
    payload: FxRateUpdate,
    db: DbSession,
    _: CurrentUser,
) -> FxRateOut:
    row = db.get(FxRate, rate_id)
    if row is None:
        raise HTTPException(status_code=404, detail="汇率记录不存在")

    row.rate_to_cny = payload.rate_to_cny
    if payload.rate_to_usd is not None:
        row.rate_to_usd = payload.rate_to_usd
    elif row.currency != "CNY":
        # 未给美元汇率时按当天 CNY 记录反推，保证两列口径自洽
        cny_row = (
            db.query(FxRate)
            .filter(FxRate.currency == "CNY", FxRate.rate_date == row.rate_date)
            .one_or_none()
        )
        if cny_row is not None and cny_row.rate_to_usd:
            row.rate_to_usd = (payload.rate_to_cny * cny_row.rate_to_usd).quantize(
                Decimal("0.00000001")
            )
    row.is_manual = True
    row.source = "manual"
    if payload.remark is not None:
        row.remark = payload.remark
    db.commit()
    db.refresh(row)
    return _to_out(row, currency_markets())
