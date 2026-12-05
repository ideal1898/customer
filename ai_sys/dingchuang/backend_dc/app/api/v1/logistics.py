import math
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, Response
from fastapi import status as http_status
from sqlalchemy import func, or_

from app.api.deps import CurrentUser, DbSession
from app.models import (
    SHIPMENT_STATUSES,
    FreightTemplate,
    FreightTemplateRule,
    LogisticsChannel,
    LogisticsProvider,
    LogisticsShipment,
)
from app.schemas.logistics import (
    ChannelCreate,
    ChannelOut,
    ChannelUpdate,
    FreightQuoteOut,
    FreightRuleIn,
    FreightTemplateCreate,
    FreightTemplateOut,
    FreightTemplateUpdate,
    ProviderCreate,
    ProviderOut,
    ProviderUpdate,
    ShipmentCreate,
    ShipmentOut,
    ShipmentPage,
    ShipmentUpdate,
)

providers_router = APIRouter(prefix="/logistics/providers", tags=["物流管理-物流商"])
channels_router = APIRouter(prefix="/logistics/channels", tags=["物流管理-物流渠道"])
shipments_router = APIRouter(prefix="/logistics/shipments", tags=["物流管理-物流单"])
freight_router = APIRouter(
    prefix="/logistics/freight-templates", tags=["物流管理-运费模板"]
)


# --- 公共序列化 ---------------------------------------------------------


def _provider_out(db, provider: LogisticsProvider) -> ProviderOut:
    data = ProviderOut.model_validate(provider)
    data.channel_count = (
        db.query(func.count(LogisticsChannel.id))
        .filter(LogisticsChannel.provider_id == provider.id)
        .scalar()
        or 0
    )
    return data


def _channel_out(channel: LogisticsChannel) -> ChannelOut:
    data = ChannelOut.model_validate(channel)
    data.provider_name = channel.provider.name if channel.provider else None
    return data


def _shipment_out(
    db, shipment: LogisticsShipment, channel: LogisticsChannel | None = None
) -> ShipmentOut:
    data = ShipmentOut.model_validate(shipment)
    data.status_name = SHIPMENT_STATUSES.get(shipment.status, "")
    if channel is None and shipment.channel_id:
        channel = db.get(LogisticsChannel, shipment.channel_id)
    if channel is not None:
        data.channel_name = channel.name
        data.provider_id = channel.provider_id
        data.provider_name = channel.provider.name if channel.provider else None
    elif shipment.provider_id:
        provider = db.get(LogisticsProvider, shipment.provider_id)
        data.provider_name = provider.name if provider else None
    return data


# --- 物流商 -------------------------------------------------------------


@providers_router.get("", response_model=list[ProviderOut], summary="物流商列表")
def list_providers(
    db: DbSession,
    _: CurrentUser,
    keyword: str | None = Query(default=None, description="名称/编码/联系人模糊搜索"),
    is_active: bool | None = Query(default=None),
) -> list[ProviderOut]:
    query = db.query(LogisticsProvider)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                LogisticsProvider.name.like(like),
                LogisticsProvider.code.like(like),
                LogisticsProvider.contact_name.like(like),
            )
        )
    if is_active is not None:
        query = query.filter(LogisticsProvider.is_active == is_active)
    providers = query.order_by(LogisticsProvider.id).all()
    counts = dict(
        db.query(LogisticsChannel.provider_id, func.count(LogisticsChannel.id))
        .group_by(LogisticsChannel.provider_id)
        .all()
    )
    result: list[ProviderOut] = []
    for provider in providers:
        data = ProviderOut.model_validate(provider)
        data.channel_count = counts.get(provider.id, 0)
        result.append(data)
    return result


@providers_router.get("/{provider_id}", response_model=ProviderOut, summary="物流商详情")
def get_provider(provider_id: int, db: DbSession, _: CurrentUser) -> ProviderOut:
    provider = db.get(LogisticsProvider, provider_id)
    if provider is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流商不存在")
    return _provider_out(db, provider)


@providers_router.post(
    "", response_model=ProviderOut, status_code=http_status.HTTP_201_CREATED, summary="创建物流商"
)
def create_provider(payload: ProviderCreate, db: DbSession, _: CurrentUser) -> ProviderOut:
    exists = db.query(LogisticsProvider).filter(LogisticsProvider.name == payload.name).first()
    if exists:
        raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail="物流商名称已存在")
    provider = LogisticsProvider(**payload.model_dump())
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return _provider_out(db, provider)


@providers_router.patch("/{provider_id}", response_model=ProviderOut, summary="更新物流商")
def update_provider(
    provider_id: int, payload: ProviderUpdate, db: DbSession, _: CurrentUser
) -> ProviderOut:
    provider = db.get(LogisticsProvider, provider_id)
    if provider is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流商不存在")
    data = payload.model_dump(exclude_unset=True)
    new_name = data.get("name")
    if new_name and new_name != provider.name:
        exists = db.query(LogisticsProvider).filter(LogisticsProvider.name == new_name).first()
        if exists:
            raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail="物流商名称已存在")
    for key, value in data.items():
        setattr(provider, key, value)
    db.commit()
    db.refresh(provider)
    return _provider_out(db, provider)


@providers_router.delete(
    "/{provider_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除物流商"
)
def delete_provider(provider_id: int, db: DbSession, _: CurrentUser) -> Response:
    provider = db.get(LogisticsProvider, provider_id)
    if provider is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流商不存在")
    channel_count = (
        db.query(func.count(LogisticsChannel.id))
        .filter(LogisticsChannel.provider_id == provider_id)
        .scalar()
        or 0
    )
    if channel_count:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=f"该物流商下还有 {channel_count} 个物流渠道，请先删除或改挂渠道",
        )
    db.delete(provider)
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


# --- 物流渠道 -----------------------------------------------------------


@channels_router.get("", response_model=list[ChannelOut], summary="物流渠道列表")
def list_channels(
    db: DbSession,
    _: CurrentUser,
    keyword: str | None = Query(default=None, description="渠道名称/编码模糊搜索"),
    provider_id: int | None = Query(default=None),
    is_active: bool | None = Query(default=None),
) -> list[ChannelOut]:
    query = db.query(LogisticsChannel)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(LogisticsChannel.name.like(like), LogisticsChannel.code.like(like))
        )
    if provider_id is not None:
        query = query.filter(LogisticsChannel.provider_id == provider_id)
    if is_active is not None:
        query = query.filter(LogisticsChannel.is_active == is_active)
    channels = query.order_by(LogisticsChannel.provider_id, LogisticsChannel.id).all()
    return [_channel_out(channel) for channel in channels]


@channels_router.get("/{channel_id}", response_model=ChannelOut, summary="物流渠道详情")
def get_channel(channel_id: int, db: DbSession, _: CurrentUser) -> ChannelOut:
    channel = db.get(LogisticsChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流渠道不存在")
    return _channel_out(channel)


@channels_router.post(
    "", response_model=ChannelOut, status_code=http_status.HTTP_201_CREATED, summary="创建物流渠道"
)
def create_channel(payload: ChannelCreate, db: DbSession, _: CurrentUser) -> ChannelOut:
    if db.get(LogisticsProvider, payload.provider_id) is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="所选物流商不存在")
    exists = (
        db.query(LogisticsChannel)
        .filter(
            LogisticsChannel.provider_id == payload.provider_id,
            LogisticsChannel.name == payload.name,
        )
        .first()
    )
    if exists:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT, detail="同一物流商下已存在同名渠道"
        )
    channel = LogisticsChannel(**payload.model_dump())
    db.add(channel)
    db.commit()
    db.refresh(channel)
    return _channel_out(channel)


@channels_router.patch("/{channel_id}", response_model=ChannelOut, summary="更新物流渠道")
def update_channel(
    channel_id: int, payload: ChannelUpdate, db: DbSession, _: CurrentUser
) -> ChannelOut:
    channel = db.get(LogisticsChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流渠道不存在")
    data = payload.model_dump(exclude_unset=True)
    provider_id = data.get("provider_id", channel.provider_id)
    if "provider_id" in data and db.get(LogisticsProvider, provider_id) is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="所选物流商不存在")
    new_name = data.get("name", channel.name)
    exists = (
        db.query(LogisticsChannel)
        .filter(
            LogisticsChannel.provider_id == provider_id,
            LogisticsChannel.name == new_name,
            LogisticsChannel.id != channel_id,
        )
        .first()
    )
    if exists:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT, detail="同一物流商下已存在同名渠道"
        )
    for key, value in data.items():
        setattr(channel, key, value)
    db.commit()
    db.refresh(channel)
    return _channel_out(channel)


@channels_router.delete(
    "/{channel_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除物流渠道"
)
def delete_channel(channel_id: int, db: DbSession, _: CurrentUser) -> Response:
    channel = db.get(LogisticsChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流渠道不存在")
    shipment_count = (
        db.query(func.count(LogisticsShipment.id))
        .filter(LogisticsShipment.channel_id == channel_id)
        .scalar()
        or 0
    )
    if shipment_count:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=f"该渠道已被 {shipment_count} 张物流单引用，无法删除，建议改为停用",
        )
    db.delete(channel)
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


# --- 物流单 -------------------------------------------------------------


def _next_shipment_no(db) -> str:
    prefix = f"WL{datetime.now():%Y%m%d}"
    last = (
        db.query(func.max(LogisticsShipment.shipment_no))
        .filter(LogisticsShipment.shipment_no.like(f"{prefix}%"))
        .scalar()
    )
    seq = 1
    if last and len(last) > len(prefix):
        try:
            seq = int(last[len(prefix):]) + 1
        except ValueError:
            seq = 1
    return f"{prefix}{seq:04d}"


@shipments_router.get("", response_model=ShipmentPage, summary="物流单分页列表")
def list_shipments(
    db: DbSession,
    _: CurrentUser,
    keyword: str | None = Query(default=None, description="物流单号/运单号/关联单号/收件人"),
    status: int | None = Query(default=None, ge=0, le=5),
    provider_id: int | None = Query(default=None),
    channel_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> ShipmentPage:
    query = db.query(LogisticsShipment)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                LogisticsShipment.shipment_no.like(like),
                LogisticsShipment.tracking_no.like(like),
                LogisticsShipment.ref_no.like(like),
                LogisticsShipment.receiver_name.like(like),
            )
        )
    if status is not None:
        query = query.filter(LogisticsShipment.status == status)
    if channel_id is not None:
        query = query.filter(LogisticsShipment.channel_id == channel_id)
    if provider_id is not None:
        query = query.filter(LogisticsShipment.provider_id == provider_id)

    total = query.count()
    rows = (
        query.order_by(LogisticsShipment.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    channel_ids = {row.channel_id for row in rows if row.channel_id}
    channels = {
        channel.id: channel
        for channel in (
            db.query(LogisticsChannel).filter(LogisticsChannel.id.in_(channel_ids)).all()
            if channel_ids
            else []
        )
    }
    return ShipmentPage(
        total=total,
        items=[_shipment_out(db, row, channels.get(row.channel_id)) for row in rows],
    )


@shipments_router.get("/stats", summary="物流单状态统计")
def shipment_stats(db: DbSession, _: CurrentUser) -> list[dict]:
    rows = (
        db.query(LogisticsShipment.status, func.count(LogisticsShipment.id))
        .group_by(LogisticsShipment.status)
        .all()
    )
    counts = {status: count for status, count in rows}
    return [
        {"status": code, "status_name": name, "count": counts.get(code, 0)}
        for code, name in SHIPMENT_STATUSES.items()
    ]


@shipments_router.get("/{shipment_id}", response_model=ShipmentOut, summary="物流单详情")
def get_shipment(shipment_id: int, db: DbSession, _: CurrentUser) -> ShipmentOut:
    shipment = db.get(LogisticsShipment, shipment_id)
    if shipment is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流单不存在")
    channel = db.get(LogisticsChannel, shipment.channel_id) if shipment.channel_id else None
    return _shipment_out(db, shipment, channel)


@shipments_router.post(
    "", response_model=ShipmentOut, status_code=http_status.HTTP_201_CREATED, summary="创建物流单"
)
def create_shipment(payload: ShipmentCreate, db: DbSession, _: CurrentUser) -> ShipmentOut:
    data = payload.model_dump()
    channel = None
    if payload.channel_id is not None:
        channel = db.get(LogisticsChannel, payload.channel_id)
        if channel is None:
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="所选物流渠道不存在")
        if data.get("provider_id") is None:
            data["provider_id"] = channel.provider_id
    if payload.status >= 2 and data.get("ship_time") is None:
        data["ship_time"] = datetime.now()
    shipment = LogisticsShipment(shipment_no=_next_shipment_no(db), **data)
    db.add(shipment)
    db.commit()
    db.refresh(shipment)
    return _shipment_out(db, shipment, channel)


@shipments_router.patch("/{shipment_id}", response_model=ShipmentOut, summary="更新物流单")
def update_shipment(
    shipment_id: int, payload: ShipmentUpdate, db: DbSession, _: CurrentUser
) -> ShipmentOut:
    shipment = db.get(LogisticsShipment, shipment_id)
    if shipment is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流单不存在")
    data = payload.model_dump(exclude_unset=True)
    if "channel_id" in data and data["channel_id"] is not None:
        channel = db.get(LogisticsChannel, data["channel_id"])
        if channel is None:
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="所选物流渠道不存在")
        if "provider_id" not in data:
            data["provider_id"] = channel.provider_id
    if data.get("status") is not None and data["status"] >= 2 and shipment.ship_time is None:
        data["ship_time"] = datetime.now()
    for key, value in data.items():
        setattr(shipment, key, value)
    db.commit()
    db.refresh(shipment)
    channel = db.get(LogisticsChannel, shipment.channel_id) if shipment.channel_id else None
    return _shipment_out(db, shipment, channel)


@shipments_router.put("/{shipment_id}/status", response_model=ShipmentOut, summary="更新物流状态")
def update_shipment_status(
    shipment_id: int,
    db: DbSession,
    _: CurrentUser,
    status: int = Query(..., ge=0, le=5, description="0=已取消 1=待发货 2=已发货 3=运输中 4=已签收 5=异常"),
) -> ShipmentOut:
    shipment = db.get(LogisticsShipment, shipment_id)
    if shipment is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流单不存在")
    shipment.status = status
    if status >= 2 and shipment.ship_time is None:
        shipment.ship_time = datetime.now()
    db.commit()
    db.refresh(shipment)
    channel = db.get(LogisticsChannel, shipment.channel_id) if shipment.channel_id else None
    return _shipment_out(db, shipment, channel)


@shipments_router.delete(
    "/{shipment_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除物流单"
)
def delete_shipment(shipment_id: int, db: DbSession, _: CurrentUser) -> Response:
    shipment = db.get(LogisticsShipment, shipment_id)
    if shipment is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="物流单不存在")
    db.delete(shipment)
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


# --- 运费模板 -----------------------------------------------------------


def _apply_rules(db, template: FreightTemplate, rules: list[FreightRuleIn]) -> None:
    template.rules.clear()
    db.flush()
    for index, rule in enumerate(rules):
        payload = rule.model_dump()
        payload["sort"] = payload.get("sort") or index + 1
        template.rules.append(FreightTemplateRule(**payload))


@freight_router.get("", response_model=list[FreightTemplateOut], summary="运费模板列表")
def list_freight_templates(db: DbSession, _: CurrentUser) -> list[FreightTemplateOut]:
    templates = db.query(FreightTemplate).order_by(FreightTemplate.id).all()
    channels = {
        channel.id: channel for channel in db.query(LogisticsChannel).all()
    }
    result: list[FreightTemplateOut] = []
    for template in templates:
        data = FreightTemplateOut.model_validate(template)
        if template.channel_id and template.channel_id in channels:
            channel = channels[template.channel_id]
            data.channel_name = channel.name
            if data.provider_name is None and channel.provider:
                data.provider_name = channel.provider.name
        elif template.provider_id:
            provider = db.get(LogisticsProvider, template.provider_id)
            data.provider_name = provider.name if provider else None
        result.append(data)
    return result


@freight_router.get("/{template_id}", response_model=FreightTemplateOut, summary="运费模板详情")
def get_freight_template(template_id: int, db: DbSession, _: CurrentUser) -> FreightTemplateOut:
    template = db.get(FreightTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="运费模板不存在")
    data = FreightTemplateOut.model_validate(template)
    if template.channel_id:
        channel = db.get(LogisticsChannel, template.channel_id)
        if channel is not None:
            data.channel_name = channel.name
            data.provider_name = channel.provider.name if channel.provider else None
    elif template.provider_id:
        provider = db.get(LogisticsProvider, template.provider_id)
        data.provider_name = provider.name if provider else None
    return data


@freight_router.post(
    "",
    response_model=FreightTemplateOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="创建运费模板",
)
def create_freight_template(
    payload: FreightTemplateCreate, db: DbSession, _: CurrentUser
) -> FreightTemplateOut:
    exists = db.query(FreightTemplate).filter(FreightTemplate.name == payload.name).first()
    if exists:
        raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail="模板名称已存在")
    data = payload.model_dump(exclude={"rules"})
    template = FreightTemplate(**data)
    _apply_rules(db, template, payload.rules)
    db.add(template)
    db.commit()
    db.refresh(template)
    return get_freight_template(template.id, db, _)


@freight_router.patch("/{template_id}", response_model=FreightTemplateOut, summary="更新运费模板")
def update_freight_template(
    template_id: int, payload: FreightTemplateUpdate, db: DbSession, _: CurrentUser
) -> FreightTemplateOut:
    template = db.get(FreightTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="运费模板不存在")
    data = payload.model_dump(exclude_unset=True, exclude={"rules"})
    new_name = data.get("name")
    if new_name and new_name != template.name:
        exists = db.query(FreightTemplate).filter(FreightTemplate.name == new_name).first()
        if exists:
            raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail="模板名称已存在")
    for key, value in data.items():
        setattr(template, key, value)
    if payload.rules is not None:
        _apply_rules(db, template, payload.rules)
    db.commit()
    db.refresh(template)
    return get_freight_template(template_id, db, _)


@freight_router.delete(
    "/{template_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除运费模板"
)
def delete_freight_template(template_id: int, db: DbSession, _: CurrentUser) -> Response:
    template = db.get(FreightTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="运费模板不存在")
    db.delete(template)
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


def _match_rule(template: FreightTemplate, value: Decimal) -> FreightTemplateRule | None:
    for rule in template.rules:
        lower = Decimal(rule.min_value or 0)
        upper = rule.max_value
        if value < lower:
            continue
        if upper is not None and value > Decimal(upper):
            continue
        return rule
    return None


@freight_router.get("/{template_id}/quote", response_model=FreightQuoteOut, summary="运费试算")
def quote_freight(
    template_id: int,
    db: DbSession,
    _: CurrentUser,
    value: Decimal = Query(..., ge=0, description="计费值：重量(kg)/体积重/件数"),
) -> FreightQuoteOut:
    template = db.get(FreightTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="运费模板不存在")
    rule = _match_rule(template, value)
    if rule is None:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="该计费值不在模板的任何计费区间内，请检查模板规则",
        )

    first_value = Decimal(rule.first_value or 0)
    step_value = Decimal(rule.step_value or 0)
    step_price = Decimal(rule.step_price or 0)
    first_price = Decimal(rule.first_price or 0)
    registration_fee = Decimal(rule.registration_fee or 0)
    min_charge = Decimal(rule.min_charge or 0)

    over = value - first_value
    step_count = 0
    if over > 0 and step_value > 0:
        step_count = int(math.ceil(float(over / step_value)))
    step_amount = (Decimal(step_count) * step_price).quantize(Decimal("0.01"))
    subtotal = first_price + step_amount + registration_fee
    freight = max(subtotal, min_charge).quantize(Decimal("0.01"))

    detail = (
        f"{template.charge_mode}={value}{template.charge_unit}，"
        f"命中区间[{rule.min_value}~{rule.max_value if rule.max_value is not None else '∞'}]，"
        f"首{rule.first_value}{template.charge_unit} {first_price}，"
        f"续{rule.step_value}{template.charge_unit}×{step_count}={step_amount}，"
        f"挂号费 {registration_fee}，最低收费 {min_charge}"
    )
    return FreightQuoteOut(
        template_id=template.id,
        template_name=template.name,
        charge_value=value,
        matched_rule_id=rule.id,
        first_price=first_price,
        step_count=step_count,
        step_amount=step_amount,
        registration_fee=registration_fee,
        min_charge=min_charge,
        freight=freight,
        currency=template.currency,
        detail=detail,
    )
