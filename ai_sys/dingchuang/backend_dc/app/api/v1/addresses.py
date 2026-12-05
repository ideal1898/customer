"""地址基础资料 API：基础地址 + 地址使用记录。

沿用公司主体范式：SuperUser 权限、DbSession 依赖、CRUD + 引用校验。
使用记录只存 company_id / address_id / seq，展示字段由 JOIN 带出、详细信息实时拼接。
"""

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession, SuperUser
from app.models import AddressUsage, BasicAddress, Company, ServiceProvider
import app.services.address_match as address_match
from app.schemas.address_match import (
    AddressMatchCommitIn,
    AddressMatchCommitOut,
    AddressMatchPreviewIn,
    AddressMatchPreviewOut,
    TRIGGER_LABELS,
)
from app.schemas.address import (
    AddressUsageCreate,
    AddressUsageOut,
    AddressUsageUpdate,
    BasicAddressCreate,
    BasicAddressOut,
    BasicAddressUpdate,
    usage_out,
)

router = APIRouter(prefix="/addresses", tags=["地址基础资料"])


# ---------------------------------------------------------------- 基础地址


def _fill_provider_name(db, addresses: list[BasicAddress]) -> None:
    """批量把 service_provider_id 对应的服务商名称挂到临时属性，供 Out schema 带出。"""
    ids = {a.service_provider_id for a in addresses if a.service_provider_id}
    if not ids:
        for a in addresses:
            a.service_provider_name = a.agent
        return
    providers = {
        p.id: p.name
        for p in db.query(ServiceProvider).filter(ServiceProvider.id.in_(ids)).all()
    }
    for a in addresses:
        a.service_provider_name = providers.get(a.service_provider_id) or a.agent


def _provider_name_by_id(db, provider_id: int | None, fallback: str | None) -> str | None:
    if not provider_id:
        return fallback
    p = db.get(ServiceProvider, provider_id)
    return (p.name if p else None) or fallback


@router.get("", response_model=list[BasicAddressOut], summary="基础地址列表")
def list_addresses(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(500, ge=1, le=1000),
    country: str | None = Query(None, description="按国家筛选 mainland/hongkong"),
    keyword: str | None = Query(None, description="简称/服务商/城市/地区/地址 模糊搜索"),
) -> list[BasicAddress]:
    q = db.query(BasicAddress)
    if country:
        q = q.filter(BasicAddress.country == country)
    if keyword:
        like = f"%{keyword}%"
        q = q.filter(
            or_(
                BasicAddress.address_short.like(like),
                BasicAddress.agent.like(like),
                BasicAddress.city.like(like),
                BasicAddress.district.like(like),
                BasicAddress.address1.like(like),
                BasicAddress.address2.like(like),
                BasicAddress.address1_en.like(like),
                BasicAddress.address2_en.like(like),
            )
        )
    rows = q.order_by(BasicAddress.id).offset(skip).limit(limit).all()
    _fill_provider_name(db, rows)
    return rows


@router.post(
    "", response_model=BasicAddressOut, status_code=status.HTTP_201_CREATED, summary="新建基础地址"
)
def create_address(payload: BasicAddressCreate, db: DbSession, _: SuperUser) -> BasicAddress:
    short = payload.address_short.strip()
    if db.query(BasicAddress).filter(BasicAddress.address_short == short).first():
        raise HTTPException(status_code=409, detail="地址简称已存在")
    data = payload.model_dump()
    spid = data.get("service_provider_id")
    if spid and db.get(ServiceProvider, spid) is None:
        raise HTTPException(status_code=404, detail="服务商不存在")
    # 同步名称快照，兼容仍按 agent 展示/搜索的旧逻辑
    if spid:
        data["agent"] = db.get(ServiceProvider, spid).name
    obj = BasicAddress(**data)
    db.add(obj)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="地址简称已存在")
    db.refresh(obj)
    obj.service_provider_name = _provider_name_by_id(db, obj.service_provider_id, obj.agent)
    return obj


@router.get("/usages", response_model=list[AddressUsageOut], summary="地址使用记录列表")
def list_usages(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(500, ge=1, le=1000),
    company_id: int | None = Query(None),
    address_id: int | None = Query(None),
    usage_status: str | None = Query(None, alias="status", description="按状态筛选 active/invalid"),
    keyword: str | None = Query(None, description="公司名/地址简称/序号 模糊搜索"),
) -> list[AddressUsageOut]:
    """两次批量 IN 查询带出关联字段，避免逐条 N+1。"""
    q = db.query(AddressUsage)
    if company_id:
        q = q.filter(AddressUsage.company_id == company_id)
    if address_id:
        q = q.filter(AddressUsage.address_id == address_id)
    if usage_status:
        q = q.filter(AddressUsage.status == usage_status)
    rows = q.order_by(AddressUsage.id).offset(skip).limit(limit).all()
    if not rows:
        return []
    company_ids = {r.company_id for r in rows}
    address_ids = {r.address_id for r in rows}
    companies = {
        c.id: c for c in db.query(Company).filter(Company.id.in_(company_ids)).all()
    }
    addresses = {
        a.id: a for a in db.query(BasicAddress).filter(BasicAddress.id.in_(address_ids)).all()
    }
    out = [
        usage_out(r, companies.get(r.company_id), addresses.get(r.address_id)) for r in rows
    ]
    if keyword:
        like = keyword.lower()
        out = [
            o
            for o in out
            if like in (o.company_name or "").lower()
            or like in (o.address_short or "").lower()
            or like in (o.seq or "").lower()
        ]
    return out


@router.post(
    "/usages",
    response_model=AddressUsageOut,
    status_code=status.HTTP_201_CREATED,
    summary="新建地址使用记录",
)
def create_usage(payload: AddressUsageCreate, db: DbSession, _: SuperUser) -> AddressUsageOut:
    if db.get(Company, payload.company_id) is None:
        raise HTTPException(status_code=404, detail="公司主体不存在")
    if db.get(BasicAddress, payload.address_id) is None:
        raise HTTPException(status_code=404, detail="基础地址不存在")
    data = payload.model_dump()
    # 失效记录不能作为默认；设为默认时自动生效、并取消同公司其它默认
    is_default = bool(data.get("is_default"))
    if data.get("status") == "invalid":
        is_default = False
    if is_default:
        db.query(AddressUsage).filter(
            AddressUsage.company_id == payload.company_id,
            AddressUsage.is_default.is_(True),
        ).update({"is_default": False}, synchronize_session="fetch")
        data["status"] = "active"
    data["is_default"] = is_default
    obj = AddressUsage(**data)
    db.add(obj)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="保存失败")
    db.refresh(obj)
    return usage_out(
        obj, db.get(Company, obj.company_id), db.get(BasicAddress, obj.address_id)
    )


@router.patch("/usages/{usage_id}", response_model=AddressUsageOut, summary="更新地址使用记录")
def update_usage(
    usage_id: int, payload: AddressUsageUpdate, db: DbSession, _: SuperUser
) -> AddressUsageOut:
    obj = db.get(AddressUsage, usage_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="使用记录不存在")
    data = payload.model_dump(exclude_unset=True)
    if "company_id" in data and data["company_id"]:
        if db.get(Company, data["company_id"]) is None:
            raise HTTPException(status_code=404, detail="公司主体不存在")
    if "address_id" in data and data["address_id"]:
        if db.get(BasicAddress, data["address_id"]) is None:
            raise HTTPException(status_code=404, detail="基础地址不存在")
    # 失效时自动取消默认；设为默认时自动生效并清掉同公司其它默认
    if data.get("status") == "invalid":
        data["is_default"] = False
    if data.get("is_default") is True:
        data["status"] = "active"
        db.query(AddressUsage).filter(
            AddressUsage.company_id == obj.company_id,
            AddressUsage.id != obj.id,
            AddressUsage.is_default.is_(True),
        ).update({"is_default": False}, synchronize_session="fetch")
    for k, v in data.items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return usage_out(
        obj, db.get(Company, obj.company_id), db.get(BasicAddress, obj.address_id)
    )


@router.delete("/usages/{usage_id}", status_code=204, summary="删除地址使用记录")
def delete_usage(usage_id: int, db: DbSession, _: SuperUser) -> None:
    obj = db.get(AddressUsage, usage_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="使用记录不存在")
    db.delete(obj)
    db.commit()


# ---------------------------------------------------------------- 自动匹配
# 预览只读、绝不写库；只有用户在弹窗确认后调用 commit 才写入使用记录。

@router.post(
    "/auto-match/preview",
    response_model=AddressMatchPreviewOut,
    summary="自动匹配预览（只读，不写库）",
)
def preview_auto_match(
    payload: AddressMatchPreviewIn, db: DbSession, _: SuperUser
) -> dict:
    """按触发来源扫描公司主体，给出基础地址建议。此接口绝不写 basic_address_usages。"""
    used_company_ids = {row[0] for row in db.query(AddressUsage.company_id).all()}
    q = db.query(Company)
    if payload.company_ids:
        q = q.filter(Company.id.in_(payload.company_ids))
    companies = q.order_by(Company.id).all()
    all_addresses = db.query(BasicAddress).order_by(BasicAddress.id).all()

    suggestions = []
    for c in companies:
        # 批量补跑默认跳过已有使用记录的公司，避免重复生成
        if (
            not payload.company_ids
            and not payload.include_existing
            and c.id in used_company_ids
        ):
            continue
        if not (c.registered_address or "").strip():
            continue
        suggestions.append(
            address_match.build_suggestion(
                c,
                all_addresses,
                has_usage=c.id in used_company_ids,
                threshold=payload.threshold,
            )
        )

    trigger = payload.trigger if payload.trigger in TRIGGER_LABELS else "manual"
    return {
        "trigger": trigger,
        "trigger_label": TRIGGER_LABELS[trigger],
        "threshold": payload.threshold,
        "total": len(suggestions),
        "suggestions": suggestions,
    }


@router.post(
    "/auto-match/commit",
    response_model=AddressMatchCommitOut,
    status_code=status.HTTP_201_CREATED,
    summary="确认后批量写入地址使用记录",
)
def commit_auto_match(payload: AddressMatchCommitIn, db: DbSession, _: SuperUser) -> dict:
    """只有前端弹窗点「确认写入」才调用：二次校验 + 国家一致性 + 幂等去重 + 单事务。"""
    objs: list[AddressUsage] = []
    skipped_company_ids: list[int] = []
    seen: set[tuple[int, int, str]] = set()
    # 同一公司若尚无默认记录，本次写入的首条自动设为默认（与 demo 规则一致）
    defaulted_company_ids: set[int] = set()
    for cid in {i.company_id for i in payload.items}:
        if db.query(AddressUsage.id).filter(
            AddressUsage.company_id == cid,
            AddressUsage.is_default.is_(True),
        ).first():
            defaulted_company_ids.add(cid)

    for item in payload.items:
        key = (item.company_id, item.address_id, item.seq or "")
        if key in seen:
            continue
        seen.add(key)

        company = db.get(Company, item.company_id)
        address = db.get(BasicAddress, item.address_id)
        if company is None:
            raise HTTPException(status_code=404, detail=f"公司主体 {item.company_id} 不存在")
        if address is None:
            raise HTTPException(status_code=404, detail=f"基础地址 {item.address_id} 不存在")
        if address.country != company.region:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"公司「{company.company_name}」注册地区与基础地址"
                    f"「{address.address_short}」国家不一致"
                ),
            )

        dup = (
            db.query(AddressUsage.id)
            .filter(
                AddressUsage.company_id == item.company_id,
                AddressUsage.address_id == item.address_id,
                func.coalesce(AddressUsage.seq, "") == (item.seq or ""),
            )
            .first()
        )
        if dup:
            skipped_company_ids.append(item.company_id)
            continue

        is_def = item.company_id not in defaulted_company_ids
        if is_def:
            defaulted_company_ids.add(item.company_id)
        objs.append(
            AddressUsage(
                company_id=item.company_id,
                address_id=item.address_id,
                seq=item.seq or None,
                is_default=is_def,
                status="active",
            )
        )

    try:
        db.add_all(objs)
        db.flush()
        usage_ids = [o.id for o in objs]
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="写入地址使用记录失败")

    return {
        "created": len(objs),
        "skipped": len(skipped_company_ids),
        "usage_ids": usage_ids,
        "skipped_company_ids": skipped_company_ids,
    }


@router.get("/{address_id}", response_model=BasicAddressOut, summary="基础地址详情")
def get_address(address_id: int, db: DbSession, _: SuperUser) -> BasicAddress:
    obj = db.get(BasicAddress, address_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="基础地址不存在")
    obj.service_provider_name = _provider_name_by_id(db, obj.service_provider_id, obj.agent)
    return obj


@router.patch("/{address_id}", response_model=BasicAddressOut, summary="更新基础地址")
def update_address(
    address_id: int, payload: BasicAddressUpdate, db: DbSession, _: SuperUser
) -> BasicAddress:
    obj = db.get(BasicAddress, address_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="基础地址不存在")
    data = payload.model_dump(exclude_unset=True)
    new_short = data.get("address_short")
    if new_short and new_short.strip() != obj.address_short:
        dup = (
            db.query(BasicAddress)
            .filter(BasicAddress.address_short == new_short.strip(), BasicAddress.id != address_id)
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail="地址简称已存在")
    if "service_provider_id" in data:
        spid = data["service_provider_id"]
        if spid and db.get(ServiceProvider, spid) is None:
            raise HTTPException(status_code=404, detail="服务商不存在")
        # 同步名称快照
        data["agent"] = _provider_name_by_id(db, spid, None) if spid else None
    for k, v in data.items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    obj.service_provider_name = _provider_name_by_id(db, obj.service_provider_id, obj.agent)
    return obj


@router.delete("/{address_id}", status_code=204, summary="删除基础地址")
def delete_address(address_id: int, db: DbSession, _: SuperUser) -> None:
    obj = db.get(BasicAddress, address_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="基础地址不存在")
    ref = (
        db.query(func.count(AddressUsage.id))
        .filter(AddressUsage.address_id == address_id)
        .scalar()
        or 0
    )
    if ref:
        raise HTTPException(
            status_code=409,
            detail=f"该基础地址已被 {ref} 条使用记录引用，请先删除这些记录后再删除",
        )
    db.delete(obj)
    db.commit()
