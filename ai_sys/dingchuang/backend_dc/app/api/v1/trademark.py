"""商标采集上报：预览(dry-run) → 用户确认 → 写入 basic_brands；另含手工 CRUD。"""

from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_, select

from app.api.deps import DbSession, SuperUser
from app.models.brand import Brand
from app.schemas.brand import TrademarkCreate, TrademarkOut, TrademarkSyncIn, TrademarkUpdate
from app.services.trademark_sync import preview_trademarks, sync_trademarks

router = APIRouter(prefix="/trademark", tags=["商标采集"])


def _out(b: Brand) -> dict:
    """模型 → 输出 dict，附临期天数 days_left。"""
    days = None
    if b.expiry_date:
        days = (b.expiry_date - date.today()).days
    d = TrademarkOut.model_validate(b).model_dump()
    d["days_left"] = days
    return d


@router.post("/sync", summary="商标上报：默认只预览，confirm=true 才写入（确认闸门）")
def sync_trademark(
    payload: TrademarkSyncIn,
    db: DbSession,
    _: SuperUser,
    confirm: bool = Query(False, description="false=仅预览不落库；true=用户确认后写入"),
) -> dict:
    rows = [r.model_dump() for r in payload.rows]
    if not confirm:
        return preview_trademarks(rows)
    return sync_trademarks(
        db, rows, payload.source or "zniao-plugin", payload.source_url, payload.collected_at
    )


@router.get("/list", summary="商标列表（筛选 + 本地分页 + 临期天数）")
def list_trademark(
    db: DbSession,
    _: SuperUser,
    jurisdiction: str | None = Query(None, description="法域 US/EU/UK/CA/CN"),
    status_text: str | None = Query(None, description="法律状态"),
    owner_name: str | None = Query(None, description="持有人（模糊）"),
    nice_classes: str | None = Query(None, description="尼斯大类（模糊）"),
    keyword: str | None = Query(None, description="商标名/申请号/注册号/持有人 模糊"),
    soon_days: int | None = Query(None, description="仅返回到期日 <= N 天内的记录"),
    limit: int = Query(500, ge=1, le=5000),
) -> dict:
    q = select(Brand)
    if jurisdiction:
        q = q.where(Brand.jurisdiction == jurisdiction.upper())
    if status_text:
        q = q.where(Brand.status_text == status_text)
    if owner_name:
        q = q.where(Brand.owner_name.like(f"%{owner_name}%"))
    if nice_classes:
        q = q.where(Brand.nice_classes.like(f"%{nice_classes}%"))
    if keyword:
        like = f"%{keyword}%"
        q = q.where(or_(
            Brand.name.like(like), Brand.application_no.like(like),
            Brand.registration_no.like(like), Brand.owner_name.like(like),
            Brand.wordmark.like(like),
        ))
    if soon_days is not None:
        deadline = date.today() + timedelta(days=soon_days)
        q = q.where(Brand.expiry_date.is_not(None), Brand.expiry_date <= deadline)
    items = db.scalars(q.order_by(Brand.id.desc()).limit(limit)).all()
    rows = [_out(b) for b in items]
    if soon_days is not None:
        rows = [r for r in rows if r["days_left"] is not None and r["days_left"] <= soon_days]
    return {"total": len(rows), "rows": rows}


@router.post("", response_model=dict, status_code=status.HTTP_201_CREATED, summary="手工新增商标（同键已存在则更新，幂等）")
def create_trademark(payload: TrademarkCreate, db: DbSession, _: SuperUser) -> dict:
    data = payload.model_dump()
    jur = str(data.get("jurisdiction") or "US").strip().upper()
    app_no = str(data.get("application_no") or "").strip()
    data["jurisdiction"] = jur
    data["application_no"] = app_no or None
    data["source"] = "manual"
    obj = None
    if app_no:
        obj = db.scalars(select(Brand).where(
            Brand.jurisdiction == jur, Brand.application_no == app_no
        )).first()
    created = obj is None
    if created:
        obj = Brand(**data)
        db.add(obj)
    else:
        for k, v in data.items():
            setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return {"id": obj.id, "jurisdiction": obj.jurisdiction,
            "application_no": obj.application_no, "name": obj.name, "created": created}


@router.patch("/{brand_id}", response_model=dict, summary="手工编辑商标")
def update_trademark(brand_id: int, payload: TrademarkUpdate, db: DbSession, _: SuperUser) -> dict:
    obj = db.get(Brand, brand_id)
    if obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商标不存在")
    data = payload.model_dump(exclude_unset=True)
    if "jurisdiction" in data and data["jurisdiction"]:
        data["jurisdiction"] = str(data["jurisdiction"]).upper()
    if "application_no" in data and data["application_no"]:
        new_no = str(data["application_no"]).strip()
        dup = db.scalars(select(Brand).where(
            Brand.jurisdiction == data.get("jurisdiction", obj.jurisdiction),
            Brand.application_no == new_no, Brand.id != brand_id,
        )).first()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该法域下申请号已存在")
        data["application_no"] = new_no
    for k, v in data.items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return {"id": obj.id, "name": obj.name, "application_no": obj.application_no}


@router.delete("/{brand_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除商标")
def delete_trademark(brand_id: int, db: DbSession, _: SuperUser) -> None:
    obj = db.get(Brand, brand_id)
    if obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商标不存在")
    db.delete(obj)
    db.commit()
