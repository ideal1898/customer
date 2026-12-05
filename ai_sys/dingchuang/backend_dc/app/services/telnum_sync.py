"""易得客云号入库：紫鸟插件上报 → basic_telnum（号码粒度，幂等 upsert）。

写入原则：
- 业务唯一键 tel_no；同批内重复号码只保留最后一条（去重）
- 预览(dry_run=True)只返回将要写入的行，不落库；确认(dry_run=False)才 upsert
- 插件侧必须先采集→预览→用户人工确认→再带 confirm=true 调本接口，后端不替用户自动确认
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.telnum import Telnum


def _dedupe(rows: list[dict]) -> tuple[list[dict], int]:
    """按 tel_no 去重，保留最后一条；返回 (去重后列表, 重复数)。"""
    seen: dict[str, dict] = {}
    dup = 0
    for r in rows:
        key = (r.get("tel_no") or "").strip()
        if not key:
            continue
        if key in seen:
            dup += 1
        seen[key] = r
    return list(seen.values()), dup


def preview_telnums(rows: list[dict]) -> dict:
    """预览：去重 + 校验，返回将写入的行，不落库。"""
    clean, dup = _dedupe(rows)
    invalid = [r for r in rows if not (r.get("tel_no") or "").strip()]
    out = []
    for r in clean:
        out.append({
            "tel_no": r["tel_no"].strip(),
            "team_remark": r.get("team_remark"),
            "number_type": r.get("number_type"),
            "status": r.get("status"),
            "activate_status": r.get("activate_status"),
            "days_left": r.get("days_left"),
            "expire_date": str(r["expire_date"]) if r.get("expire_date") else None,
            "auto_renew": bool(r.get("auto_renew")),
            "package_name": r.get("package_name"),
        })
    return {
        "ok": True, "preview": True,
        "total": len(rows), "unique_count": len(out),
        "duplicate_count": dup, "invalid_count": len(invalid),
        "rows": out,
    }


def sync_telnums(db: Session, rows: list[dict], source: str, collected_by: str | None) -> dict:
    """确认写入：按 tel_no 幂等 upsert。"""
    clean, _ = _dedupe(rows)
    if not clean:
        return {"ok": True, "preview": False, "created": 0, "updated": 0, "total": 0}

    keys = [r["tel_no"].strip() for r in clean]
    existing = {t.tel_no: t for t in db.scalars(select(Telnum).where(Telnum.tel_no.in_(keys))).all()}

    created = 0
    updated = 0
    for r in clean:
        tel_no = r["tel_no"].strip()
        values = dict(
            team_remark=r.get("team_remark"),
            number_type=r.get("number_type"),
            status=r.get("status"),
            activate_status=r.get("activate_status"),
            days_left=r.get("days_left"),
            expire_date=r.get("expire_date"),
            auto_renew=bool(r.get("auto_renew")),
            package_name=r.get("package_name"),
            source=source,
            collected_by=collected_by,
        )
        obj = existing.get(tel_no)
        if obj is None:
            db.add(Telnum(tel_no=tel_no, **values))
            created += 1
        else:
            for k, v in values.items():
                setattr(obj, k, v)
            updated += 1
    db.commit()
    return {"ok": True, "preview": False, "created": created, "updated": updated, "total": len(clean)}
