"""易得客云号采集上报：预览(dry-run) → 用户确认 → 写入 basic_telnum。"""

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import DbSession, SuperUser
from app.schemas.telnum import TelnumCreate, TelnumSyncIn, TelnumUpdate
from app.models.telnum import Telnum
from app.services.telnum_sync import preview_telnums, sync_telnums

router = APIRouter(prefix="/telnum", tags=["易得客云号"])


@router.post("/sync", summary="云号上报：默认只预览，confirm=true 才写入（确认闸门）")
def sync_telnum(
    payload: TelnumSyncIn,
    db: DbSession,
    _: SuperUser,
    confirm: bool = Query(False, description="false=仅预览不落库；true=用户确认后写入"),
) -> dict:
    rows = [r.model_dump() for r in payload.rows]
    if not confirm:
        # 预览闸门：无论传什么，不确认一律不写库
        return preview_telnums(rows)
    result = sync_telnums(
        db, rows, payload.source or "zniao-plugin", payload.collected_by
    )
    return result


@router.get("/list", summary="云号列表（采集结果核对）")
def list_telnum(db: DbSession, _: SuperUser, limit: int = Query(200, ge=1, le=2000)) -> dict:
    from sqlalchemy import select
    from app.models.telnum import Telnum

    items = db.scalars(select(Telnum).order_by(Telnum.id.desc()).limit(limit)).all()
    return {
        "total": len(items),
        "rows": [
            {
                "id": t.id, "tel_no": t.tel_no, "team_remark": t.team_remark,
                "number_type": t.number_type, "status": t.status,
                "activate_status": t.activate_status, "days_left": t.days_left,
                "expire_date": str(t.expire_date) if t.expire_date else None,
                "auto_renew": t.auto_renew, "package_name": t.package_name,
                "source": t.source, "collected_by": t.collected_by,
                "created_at": str(t.created_at) if t.created_at else None,
                "updated_at": str(t.updated_at) if t.updated_at else None,
            }
            for t in items
        ],
    }


# ---- 基础资料「手机列表」手工 CRUD（与插件采集共用 basic_telnum）----

@router.post("", status_code=status.HTTP_201_CREATED, summary="新增或更新手机（号码已存在则更新，幂等）")
def create_telnum(payload: TelnumCreate, db: DbSession, _: SuperUser) -> dict:
    # 幂等口径：同一 tel_no 再次提交视为更新，不再报 409（用户 2026-11-25 明确）。
    # 与插件采集 /telnum/sync 的 upsert 语义一致，手工录入重复采不会失败。
    tel_no = payload.tel_no.strip()
    data = payload.model_dump()
    data["tel_no"] = tel_no
    data["source"] = "manual"
    obj = db.query(Telnum).filter(Telnum.tel_no == tel_no).first()
    created = obj is None
    if created:
        obj = Telnum(**data)
        db.add(obj)
    else:
        for key, value in data.items():
            setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return {"id": obj.id, "tel_no": obj.tel_no, "created": created}


@router.patch("/{telnum_id}", summary="手工编辑手机")
def update_telnum(telnum_id: int, payload: TelnumUpdate, db: DbSession, _: SuperUser) -> dict:
    obj = db.get(Telnum, telnum_id)
    if obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="云号不存在")
    data = payload.model_dump(exclude_unset=True)
    new_no = data.get("tel_no")
    if new_no:
        new_no = new_no.strip()
        dup = db.query(Telnum).filter(Telnum.tel_no == new_no, Telnum.id != telnum_id).first()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该云号号码已存在")
        data["tel_no"] = new_no
    for key, value in data.items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return {"id": obj.id, "tel_no": obj.tel_no}


@router.delete("/{telnum_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除手机")
def delete_telnum(telnum_id: int, db: DbSession, _: SuperUser) -> None:
    obj = db.get(Telnum, telnum_id)
    if obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="云号不存在")
    db.delete(obj)
    db.commit()
