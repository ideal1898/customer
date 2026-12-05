"""商标入库：紫鸟插件上报 → basic_brands（法域+申请号粒度，幂等 upsert）。

写入原则（与云号 telnum_sync 同构）：
- 业务唯一键 (jurisdiction, application_no)；同批内重复键只保留最后一条（去重）
- 预览(preview)只返回将要写入的行，不落库；确认(sync)才 upsert
- 插件侧必须先采集→预览→人工确认→再带 confirm=true 调 API，后端不替用户自动确认
- 图形商标（如 UKIPO）name 为空会被判无效，插件须人工录入名称后再上报
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.brand import Brand, JURISDICTIONS

# 上报时可写的字段（不含 id / 手工字段 code/sort/status/remark / 服务器时间字段）
UPDATABLE = (
    "office", "name", "application_no", "registration_no", "wordmark", "mark_type",
    "mark_literal", "vienna_code", "basis", "application_reference", "nice_classes",
    "goods_services", "status_text", "status_live", "status_date", "case_status",
    "tm5_status", "owner_name", "owner_name_raw", "owner_id", "owner_country",
    "owner_address", "owner_entity_type", "owners_json", "agent_name", "agent_id",
    "agent_address", "agent_email", "filing_date", "registration_date",
    "publication_date", "expiry_date", "logo_url",
)


def _key(r: dict) -> tuple[str, str]:
    jur = str(r.get("jurisdiction") or "").strip().upper()
    app_no = str(r.get("application_no") or "").strip()
    return jur, app_no


def _dedupe(rows: list[dict]) -> tuple[list[dict], int]:
    """按 (jurisdiction, application_no) 去重，保留最后一条；返回 (列表, 重复数)。"""
    seen: dict[tuple[str, str], dict] = {}
    invalid_rows: list[dict] = []
    dup = 0
    for r in rows:
        key = _key(r)
        if not key[0] or not key[1]:
            invalid_rows.append(r)  # 保留无效行供校验统计，不参与去重
            continue
        if key in seen:
            dup += 1
        seen[key] = r
    return list(seen.values()) + invalid_rows, dup


def _invalid(rows: list[dict]) -> list[dict]:
    """无效行：法域不在白名单 / 申请号为空 / 名称为空（图形商标须人工录入）。"""
    bad = []
    for r in rows:
        jur, app_no = _key(r)
        name = str(r.get("name") or "").strip()
        if jur not in JURISDICTIONS or not app_no or not name:
            bad.append({
                "jurisdiction": jur, "application_no": app_no, "name": name,
                "reason": (
                    "法域不在 US/EU/UK/CA/CN" if jur not in JURISDICTIONS
                    else "申请号为空" if not app_no
                    else "商标名称为空（图形商标须人工录入名称）"
                ),
            })
    return bad


def _out_row(r: dict) -> dict:
    jur, app_no = _key(r)
    return {
        "jurisdiction": jur, "application_no": app_no,
        "name": str(r.get("name") or "").strip(),
        "office": r.get("office"), "wordmark": r.get("wordmark"),
        "nice_classes": r.get("nice_classes"), "status_text": r.get("status_text"),
        "owner_name": r.get("owner_name"), "owner_country": r.get("owner_country"),
        "owner_address": r.get("owner_address"),
        "filing_date": str(r["filing_date"]) if r.get("filing_date") else None,
        "registration_date": str(r["registration_date"]) if r.get("registration_date") else None,
        "publication_date": str(r["publication_date"]) if r.get("publication_date") else None,
        "expiry_date": str(r["expiry_date"]) if r.get("expiry_date") else None,
    }


def preview_trademarks(rows: list[dict]) -> dict:
    """预览：去重 + 校验，返回将写入的行，不落库。"""
    clean, dup = _dedupe(rows)
    bad = _invalid(clean)
    good = [r for r in clean if _key(r) not in {
        (b["jurisdiction"], b["application_no"]) for b in bad
    }]
    return {
        "ok": True, "preview": True,
        "total": len(rows), "unique_count": len(good),
        "duplicate_count": dup, "invalid_count": len(bad),
        "rows": [_out_row(r) for r in good],
        "invalid_rows": bad,
    }


def sync_trademarks(db: Session, rows: list[dict], source: str, source_url: str | None,
                    collected_at) -> dict:
    """确认写入：按 (jurisdiction, application_no) 幂等 upsert。"""
    clean, _ = _dedupe(rows)
    good = [r for r in clean if not _invalid([r])]
    if not good:
        return {"ok": True, "preview": False, "created": 0, "updated": 0, "total": 0}

    keys = [_key(r) for r in good]
    jur_list = [k[0] for k in keys]
    app_list = [k[1] for k in keys]
    existing = {
        (b.jurisdiction, b.application_no): b
        for b in db.scalars(
            select(Brand).where(Brand.jurisdiction.in_(jur_list), Brand.application_no.in_(app_list))
        ).all()
    }

    created = 0
    updated = 0
    for r in good:
        jur, app_no = _key(r)
        values = {k: r.get(k) for k in UPDATABLE}
        values["jurisdiction"] = jur
        values["application_no"] = app_no
        values["name"] = str(r.get("name") or "").strip()
        values["source"] = source
        values["source_url"] = source_url
        values["collected_at"] = collected_at
        obj = existing.get((jur, app_no))
        if obj is None:
            db.add(Brand(**values))
            created += 1
        else:
            for k, v in values.items():
                setattr(obj, k, v)
            updated += 1
    db.commit()
    return {"ok": True, "preview": False, "created": created, "updated": updated, "total": len(good)}
