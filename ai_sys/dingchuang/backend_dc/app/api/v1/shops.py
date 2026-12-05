from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_

from app.api.deps import DbSession, SuperUser
from app.models import ACCOUNT_TYPES, Company, Shop, ShopSite, User
from app.core.shop_code import (
    ShopCodeConflictError,
    ShopCodeRuleMissingError,
    generate_shop_code,
)
from app.services.merchant_token_sync import (
    MerchantTokenSyncError,
    sync_shop_merchant_tokens,
)
from app.schemas.shop import (
    ShopCreate,
    ShopOut,
    ShopSiteCreate,
    ShopSiteOut,
    ShopSiteUpdate,
    ShopUpdate,
    MerchantTokenSyncIn,
)

router = APIRouter(prefix="/shops", tags=["店铺管理"])


def _validate_company_id(db: DbSession, company_id: int | None) -> None:
    """店铺只存公司主体 ID；ID 必须指向存在的公司主体。"""
    if company_id is not None and db.get(Company, company_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="公司主体不存在"
        )


def _attach_company_name(db: DbSession, shops: list[Shop]) -> list[Shop]:
    """给响应补上公司主体名称，避免前端自行维护 ID→名称映射。"""
    ids = {shop.company_id for shop in shops if shop.company_id is not None}
    if not ids:
        return shops
    names = {
        company.id: company.company_name
        for company in db.query(Company).filter(Company.id.in_(ids)).all()
    }
    for shop in shops:
        # 动态属性仅供 ShopOut 序列化，不落库
        shop.company_name = names.get(shop.company_id)  # type: ignore[attr-defined]
    return shops


@router.get("", response_model=list[ShopOut], summary="店铺列表（含站点）")
def list_shops(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    platform: str | None = Query(None, description="按平台筛选"),
    keyword: str | None = Query(None, description="店铺名称/公司主体/卖家标识 模糊搜索"),
) -> list[Shop]:
    query = db.query(Shop)
    if platform:
        query = query.filter(Shop.platform == platform)
    if keyword:
        like = f"%{keyword}%"
        company_ids = db.query(Company.id).filter(
            or_(
                Company.company_name.like(like),
                Company.company_name_en.like(like),
                Company.credit_code.like(like),
            )
        )
        query = query.filter(
            or_(
                Shop.shop_name.like(like),
                Shop.company.like(like),
                Shop.company_id.in_(company_ids),
                Shop.seller_id.like(like),
                Shop.address.like(like),
                Shop.phone.like(like),
                Shop.card_holder.like(like),
            )
        )
    shops = query.order_by(Shop.id).offset(skip).limit(limit).all()
    return _attach_company_name(db, shops)


@router.post("", response_model=ShopOut, status_code=status.HTTP_201_CREATED, summary="创建店铺")
def create_shop(payload: ShopCreate, db: DbSession, _: SuperUser) -> Shop:
    if db.query(Shop).filter(Shop.shop_name == payload.shop_name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="店铺名称已存在")
    if payload.owner_id is not None and db.get(User, payload.owner_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="负责人不存在")
    _validate_company_id(db, payload.company_id)
    if payload.account_type not in ACCOUNT_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="账号类型无效")

    # ---- 按平台规则生成业务主表 ID shop_code --------------------------------
    try:
        code = generate_shop_code(payload.platform, payload.shop_name)
    except ShopCodeRuleMissingError as exc:
        raise HTTPException(status_code=422, detail=exc.as_detail()) from exc
    if payload.shop_code and payload.shop_code != code:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "SHOP_CODE_MISMATCH",
                "message": f"按 {payload.platform} 规则应生成 {code!r}，与传入的 shop_code {payload.shop_code!r} 不一致",
                "expected": code,
            },
        )
    if db.query(Shop).filter(Shop.shop_code == code).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=ShopCodeConflictError(code).as_detail(),
        )
    # --------------------------------------------------------------------------

    shop = Shop(
        shop_name=payload.shop_name,
        shop_code=code,
        platform=payload.platform,
        company_id=payload.company_id,
        # 一旦绑定 ID，历史文本不再写入，避免两份数据不一致
        company=None if payload.company_id is not None else payload.company,
        seller_id=payload.seller_id,
        address=payload.address,
        credit_card=payload.credit_card,
        phone=payload.phone,
        card_holder=payload.card_holder,
        owner_id=payload.owner_id,
        account_type=payload.account_type,
        status=payload.status,
        remark=payload.remark,
    )
    seen_sites: set[str] = set()
    for item in payload.sites:
        if item.site in seen_sites:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=f"站点 {item.site} 重复"
            )
        seen_sites.add(item.site)
        shop.sites.append(ShopSite(**item.model_dump()))

    db.add(shop)
    db.commit()
    db.refresh(shop)
    return _attach_company_name(db, [shop])[0]


@router.get("/{shop_id}", response_model=ShopOut, summary="店铺详情")
def get_shop(shop_id: int, db: DbSession, _: SuperUser) -> Shop:
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="店铺不存在")
    return _attach_company_name(db, [shop])[0]


@router.patch("/{shop_id}", response_model=ShopOut, summary="更新店铺")
def update_shop(shop_id: int, payload: ShopUpdate, db: DbSession, _: SuperUser) -> Shop:
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="店铺不存在")

    data = payload.model_dump(exclude_unset=True)
    if "account_type" in data and data["account_type"] is not None:
        if data["account_type"] not in ACCOUNT_TYPES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="账号类型无效")
    new_name = data.get("shop_name")
    if new_name and new_name != shop.shop_name:
        if db.query(Shop).filter(Shop.shop_name == new_name).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="店铺名称已存在")
    if "owner_id" in data and data["owner_id"] is not None:
        if db.get(User, data["owner_id"]) is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="负责人不存在")
    if "company_id" in data:
        _validate_company_id(db, data["company_id"])
        if data["company_id"] is not None:
            data["company"] = None  # 绑定 ID 后清掉历史自由文本

    for key, value in data.items():
        setattr(shop, key, value)
    db.commit()
    db.refresh(shop)
    return _attach_company_name(db, [shop])[0]


@router.delete("/{shop_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除店铺")
def delete_shop(shop_id: int, db: DbSession, _: SuperUser) -> None:
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="店铺不存在")
    db.delete(shop)
    db.commit()


# --- 站点子表 -----------------------------------------------------------


def _get_shop_or_404(db: DbSession, shop_id: int) -> Shop:
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="店铺不存在")
    return shop


@router.post(
    "/{shop_id}/sites",
    response_model=ShopSiteOut,
    status_code=status.HTTP_201_CREATED,
    summary="添加站点",
)
def create_site(shop_id: int, payload: ShopSiteCreate, db: DbSession, _: SuperUser) -> ShopSite:
    shop = _get_shop_or_404(db, shop_id)
    exists = (
        db.query(ShopSite)
        .filter(ShopSite.shop_id == shop_id, ShopSite.site == payload.site)
        .first()
    )
    if exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"站点 {payload.site} 已存在"
        )
    site = ShopSite(shop_id=shop.id, **payload.model_dump())
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


@router.patch(
    "/{shop_id}/sites/{site_id}", response_model=ShopSiteOut, summary="更新站点"
)
def update_site(
    shop_id: int, site_id: int, payload: ShopSiteUpdate, db: DbSession, _: SuperUser
) -> ShopSite:
    _get_shop_or_404(db, shop_id)
    site = db.get(ShopSite, site_id)
    if site is None or site.shop_id != shop_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="站点不存在")

    data = payload.model_dump(exclude_unset=True)
    new_site = data.get("site")
    if new_site and new_site != site.site:
        dup = (
            db.query(ShopSite)
            .filter(ShopSite.shop_id == shop_id, ShopSite.site == new_site)
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=f"站点 {new_site} 已存在"
            )

    for key, value in data.items():
        setattr(site, key, value)
    db.commit()
    db.refresh(site)
    return site


@router.delete(
    "/{shop_id}/sites/{site_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除站点"
)
def delete_site(shop_id: int, site_id: int, db: DbSession, _: SuperUser) -> None:
    _get_shop_or_404(db, shop_id)
    site = db.get(ShopSite, site_id)
    if site is None or site.shop_id != shop_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="站点不存在")
    db.delete(site)
    db.commit()

@router.post(
    "/{shop_id}/merchant-tokens/sync",
    summary="同步卖家记号（紫鸟插件上报，确认后写入）",
)
def sync_merchant_tokens(
    shop_id: int, payload: MerchantTokenSyncIn, db: DbSession, _: SuperUser
) -> dict:
    # 卖家号按大站点整组 upsert；冲突区域须带人工裁决证据，否则 422
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="店铺不存在")
    try:
        result = sync_shop_merchant_tokens(
            db, shop_id, [r.model_dump() for r in payload.regions]
        )
    except MerchantTokenSyncError as exc:
        raise HTTPException(status_code=422, detail=exc.as_detail()) from exc
    return {"ok": True, "shop_id": shop_id, **result}
