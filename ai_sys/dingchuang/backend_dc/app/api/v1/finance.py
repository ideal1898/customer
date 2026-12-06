"""财务 API：信用卡信息 CRUD（从起源 ERP 完整复刻）。"""

from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import CurrentUser, DbSession
from app.models import FinanceCreditCard
from app.schemas.finance import CreditCardCreate, CreditCardOut, CreditCardUpdate


# --- 信用卡信息 ---------------------------------------------------------

credit_cards_router = APIRouter(prefix="/finance/credit-cards", tags=["财务管理-信用卡信息"])


@credit_cards_router.get("", response_model=list[CreditCardOut], summary="信用卡列表")
def list_credit_cards(db: DbSession, _: CurrentUser) -> list[FinanceCreditCard]:
    return db.query(FinanceCreditCard).order_by(FinanceCreditCard.id).all()


@credit_cards_router.get("/{card_id}", response_model=CreditCardOut, summary="信用卡详情")
def get_credit_card(card_id: int, db: DbSession, _: CurrentUser) -> FinanceCreditCard:
    card = db.get(FinanceCreditCard, card_id)
    if card is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="信用卡不存在")
    return card


@credit_cards_router.post(
    "",
    response_model=CreditCardOut,
    status_code=status.HTTP_201_CREATED,
    summary="创建信用卡",
)
def create_credit_card(payload: CreditCardCreate, db: DbSession, _: CurrentUser) -> FinanceCreditCard:
    card = FinanceCreditCard(**payload.model_dump())
    db.add(card)
    db.commit()
    db.refresh(card)
    return card


@credit_cards_router.patch("/{card_id}", response_model=CreditCardOut, summary="更新信用卡")
def update_credit_card(
    card_id: int, payload: CreditCardUpdate, db: DbSession, _: CurrentUser
) -> FinanceCreditCard:
    card = db.get(FinanceCreditCard, card_id)
    if card is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="信用卡不存在")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(card, key, value)
    db.commit()
    db.refresh(card)
    return card


@credit_cards_router.delete(
    "/{card_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除信用卡"
)
def delete_credit_card(card_id: int, db: DbSession, _: CurrentUser) -> Response:
    card = db.get(FinanceCreditCard, card_id)
    if card is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="信用卡不存在")
    db.delete(card)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
