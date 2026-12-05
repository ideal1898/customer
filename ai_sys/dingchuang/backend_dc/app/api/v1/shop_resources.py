"""店铺关联资源 API：店铺下的信用卡 / 手机号。

关联表：basic_shop_credit_cards / basic_shop_phones
主表：  finance_credit_cards / basic_telnum（均不改动，不关联店铺）
紫鸟环境暂不建表，前端仅保留展示样式。
"""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import DbSession, SuperUser
from app.models import (
    FinanceCreditCard,
    Shop,
    ShopCreditCard,
    ShopPhone,
    Telnum,
)
from app.schemas.shop_resource import (
    ShopCreditCardCreate,
    ShopCreditCardOut,
    ShopCreditCardUpdate,
    ShopPhoneCreate,
    ShopPhoneOut,
    ShopPhoneUpdate,
)

router = APIRouter(prefix="/shops", tags=["店铺管理-关联资源"])


def _get_shop_or_404(db: DbSession, shop_id: int) -> Shop:
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=404, detail="店铺不存在")
    return shop


# ---- 信用卡 -------------------------------------------------------------


@router.get(
    "/{shop_id}/credit-cards",
    response_model=list[ShopCreditCardOut],
    summary="店铺信用卡列表",
)
def list_shop_credit_cards(shop_id: int, db: DbSession, _: SuperUser):
    _get_shop_or_404(db, shop_id)
    rows = db.execute(
        select(ShopCreditCard, FinanceCreditCard)
        .join(FinanceCreditCard, ShopCreditCard.card_id == FinanceCreditCard.id)
        .where(ShopCreditCard.shop_id == shop_id)
        .order_by(ShopCreditCard.id)
    ).all()
    out = []
    for link, card in rows:
        out.append(
            ShopCreditCardOut(
                link_id=link.id,
                card_id=card.id,
                card_name=card.card_name,
                card_no=card.card_no,
                bank_name=card.bank_name,
                owner_entity=card.owner_entity,
                account_nature=card.account_nature,
                is_active=card.is_active,
                remark=card.remark,
                link_remark=link.remark,
                created_at=link.created_at,
            )
        )
    return out


@router.post(
    "/{shop_id}/credit-cards",
    response_model=ShopCreditCardOut,
    status_code=status.HTTP_201_CREATED,
    summary="给店铺关联信用卡",
)
def add_shop_credit_card(shop_id: int, payload: ShopCreditCardCreate, db: DbSession, _: SuperUser):
    _get_shop_or_404(db, shop_id)
    card = db.get(FinanceCreditCard, payload.card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="信用卡不存在")
    exists = db.execute(
        select(ShopCreditCard).where(
            ShopCreditCard.shop_id == shop_id, ShopCreditCard.card_id == payload.card_id
        )
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="该信用卡已关联到此店铺")
    link = ShopCreditCard(shop_id=shop_id, card_id=payload.card_id, remark=payload.remark)
    db.add(link)
    db.commit()
    db.refresh(link)
    return ShopCreditCardOut(
        link_id=link.id,
        card_id=card.id,
        card_name=card.card_name,
        card_no=card.card_no,
        bank_name=card.bank_name,
        owner_entity=card.owner_entity,
        account_nature=card.account_nature,
        is_active=card.is_active,
        remark=card.remark,
        link_remark=link.remark,
        created_at=link.created_at,
    )


@router.patch(
    "/{shop_id}/credit-cards/{link_id}",
    response_model=ShopCreditCardOut,
    summary="更新店铺信用卡关联备注",
)
def update_shop_credit_card(
    shop_id: int, link_id: int, payload: ShopCreditCardUpdate, db: DbSession, _: SuperUser
):
    link = db.get(ShopCreditCard, link_id)
    if link is None or link.shop_id != shop_id:
        raise HTTPException(status_code=404, detail="关联记录不存在")
    if payload.remark is not None:
        link.remark = payload.remark
    db.commit()
    card = db.get(FinanceCreditCard, link.card_id)
    return ShopCreditCardOut(
        link_id=link.id,
        card_id=card.id,
        card_name=card.card_name,
        card_no=card.card_no,
        bank_name=card.bank_name,
        owner_entity=card.owner_entity,
        account_nature=card.account_nature,
        is_active=card.is_active,
        remark=card.remark,
        link_remark=link.remark,
        created_at=link.created_at,
    )


@router.delete(
    "/{shop_id}/credit-cards/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="解除店铺信用卡关联",
)
def remove_shop_credit_card(shop_id: int, link_id: int, db: DbSession, _: SuperUser):
    link = db.get(ShopCreditCard, link_id)
    if link is None or link.shop_id != shop_id:
        raise HTTPException(status_code=404, detail="关联记录不存在")
    db.delete(link)
    db.commit()


# ---- 手机号 -------------------------------------------------------------


@router.get("/{shop_id}/phones", response_model=list[ShopPhoneOut], summary="店铺手机号列表")
def list_shop_phones(shop_id: int, db: DbSession, _: SuperUser):
    _get_shop_or_404(db, shop_id)
    rows = db.execute(
        select(ShopPhone, Telnum)
        .join(Telnum, ShopPhone.telnum_id == Telnum.id)
        .where(ShopPhone.shop_id == shop_id)
        .order_by(ShopPhone.id)
    ).all()
    out = []
    for link, t in rows:
        out.append(
            ShopPhoneOut(
                link_id=link.id,
                telnum_id=t.id,
                tel_no=t.tel_no,
                team_remark=t.team_remark,
                number_type=t.number_type,
                status=t.status,
                activate_status=t.activate_status,
                days_left=t.days_left,
                expire_date=t.expire_date.isoformat() if t.expire_date else None,
                auto_renew=t.auto_renew,
                package_name=t.package_name,
                source=t.source,
                collected_by=t.collected_by,
                remark=t.remark if hasattr(t, "remark") else None,
                link_remark=link.remark,
                created_at=link.created_at,
            )
        )
    return out


@router.post(
    "/{shop_id}/phones",
    response_model=ShopPhoneOut,
    status_code=status.HTTP_201_CREATED,
    summary="给店铺关联手机号",
)
def add_shop_phone(shop_id: int, payload: ShopPhoneCreate, db: DbSession, _: SuperUser):
    _get_shop_or_404(db, shop_id)
    t = db.get(Telnum, payload.telnum_id)
    if t is None:
        raise HTTPException(status_code=404, detail="手机号不存在")
    exists = db.execute(
        select(ShopPhone).where(ShopPhone.shop_id == shop_id, ShopPhone.telnum_id == payload.telnum_id)
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="该手机号已关联到此店铺")
    link = ShopPhone(shop_id=shop_id, telnum_id=payload.telnum_id, remark=payload.remark)
    db.add(link)
    db.commit()
    db.refresh(link)
    return ShopPhoneOut(
        link_id=link.id,
        telnum_id=t.id,
        tel_no=t.tel_no,
        team_remark=t.team_remark,
        number_type=t.number_type,
        status=t.status,
        activate_status=t.activate_status,
        days_left=t.days_left,
        expire_date=t.expire_date.isoformat() if t.expire_date else None,
        auto_renew=t.auto_renew,
        package_name=t.package_name,
        source=t.source,
        collected_by=t.collected_by,
        remark=t.remark if hasattr(t, "remark") else None,
        link_remark=link.remark,
        created_at=link.created_at,
    )


@router.patch(
    "/{shop_id}/phones/{link_id}",
    response_model=ShopPhoneOut,
    summary="更新店铺手机号关联备注",
)
def update_shop_phone(
    shop_id: int, link_id: int, payload: ShopPhoneUpdate, db: DbSession, _: SuperUser
):
    link = db.get(ShopPhone, link_id)
    if link is None or link.shop_id != shop_id:
        raise HTTPException(status_code=404, detail="关联记录不存在")
    if payload.remark is not None:
        link.remark = payload.remark
    db.commit()
    t = db.get(Telnum, link.telnum_id)
    return ShopPhoneOut(
        link_id=link.id,
        telnum_id=t.id,
        tel_no=t.tel_no,
        team_remark=t.team_remark,
        number_type=t.number_type,
        status=t.status,
        activate_status=t.activate_status,
        days_left=t.days_left,
        expire_date=t.expire_date.isoformat() if t.expire_date else None,
        auto_renew=t.auto_renew,
        package_name=t.package_name,
        source=t.source,
        collected_by=t.collected_by,
        remark=t.remark if hasattr(t, "remark") else None,
        link_remark=link.remark,
        created_at=link.created_at,
    )


@router.delete(
    "/{shop_id}/phones/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="解除店铺手机号关联",
)
def remove_shop_phone(shop_id: int, link_id: int, db: DbSession, _: SuperUser):
    link = db.get(ShopPhone, link_id)
    if link is None or link.shop_id != shop_id:
        raise HTTPException(status_code=404, detail="关联记录不存在")
    db.delete(link)
    db.commit()
