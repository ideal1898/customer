import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models import FinanceFundAccount, FinanceCreditCard, FinanceExpenseType, FinanceFundAccountType, PaymentTransaction
from app.schemas.finance import (
    CreditCardCreate,
    FundAccountTypeCreate,
    ExpenseTypeCreate,
    FundAccountTypeOut,
    ExpenseTypeOut,
    FundAccountTypeUpdate,
    ExpenseTypeUpdate,
    CreditCardOut,
    CreditCardUpdate,
    FinanceFundAccountCreate,
    FinanceFundAccountOut,
    FinanceFundAccountUpdate,
    PaymentTransactionBatchCreate,
    PaymentTransactionCreate,
    PaymentTransactionOut,
    PaymentTransactionPage,
    TransactionSummaryOut,
)

fund_accounts_router = APIRouter(prefix="/finance/fund-accounts", tags=["财务管理-资金账号"])
transactions_router = APIRouter(
    prefix="/finance/payment-transactions", tags=["财务管理-收付款异动"]
)


# --- 资金账号 ---------------------------------------------------------


def _account_balances(db, account_ids: list[int]) -> dict[int, Decimal]:
    """按账户汇总有效异动：余额 = 期初 + 收款合计 - 付款合计。"""
    if not account_ids:
        return {}
    rows = (
        db.query(
            PaymentTransaction.account_id,
            PaymentTransaction.direction,
            func.coalesce(func.sum(PaymentTransaction.amount), 0),
        )
        .filter(
            PaymentTransaction.status == 1,
            PaymentTransaction.account_id.in_(account_ids),
        )
        .group_by(PaymentTransaction.account_id, PaymentTransaction.direction)
        .all()
    )
    delta: dict[int, Decimal] = {}
    for account_id, direction, total in rows:
        if account_id is None:
            continue
        delta.setdefault(account_id, Decimal("0"))
        if direction == 1:
            delta[account_id] += total
        else:
            delta[account_id] -= total
    return delta


@fund_accounts_router.get("", response_model=list[FinanceFundAccountOut], summary="账户列表（含实时余额）")
def list_fund_accounts(db: DbSession, _: CurrentUser) -> list[FinanceFundAccountOut]:
    accounts = db.query(FinanceFundAccount).order_by(FinanceFundAccount.id).all()
    balances = _account_balances(db, [a.id for a in accounts])
    result = []
    for account in accounts:
        item = FinanceFundAccountOut.model_validate(account)
        item.balance = account.initial_balance + balances.get(account.id, Decimal("0"))
        result.append(item)
    return result


@fund_accounts_router.get("/{account_id}", response_model=FinanceFundAccountOut, summary="账户详情")
def get_fund_account(account_id: int, db: DbSession, _: CurrentUser) -> FinanceFundAccount:
    account = db.get(FinanceFundAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账户不存在")
    return account


@fund_accounts_router.post(
    "",
    response_model=FinanceFundAccountOut,
    status_code=status.HTTP_201_CREATED,
    summary="创建账户",
)
def create_fund_account(payload: FinanceFundAccountCreate, db: DbSession, _: CurrentUser) -> FinanceFundAccount:
    exists = db.query(FinanceFundAccount).filter(FinanceFundAccount.account_name == payload.account_name).first()
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="账户名称已存在")
    account = FinanceFundAccount(**payload.model_dump())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


@fund_accounts_router.patch("/{account_id}", response_model=FinanceFundAccountOut, summary="更新账户")
def update_fund_account(
    account_id: int, payload: FinanceFundAccountUpdate, db: DbSession, _: CurrentUser
) -> FinanceFundAccount:
    account = db.get(FinanceFundAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账户不存在")
    data = payload.model_dump(exclude_unset=True)
    new_name = data.get("account_name")
    if new_name and new_name != account.account_name:
        exists = (
            db.query(FinanceFundAccount).filter(FinanceFundAccount.account_name == new_name).first()
        )
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="账户名称已存在")
    for key, value in data.items():
        setattr(account, key, value)
    db.commit()
    db.refresh(account)
    return account


@fund_accounts_router.delete(
    "/{account_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除账户"
)
def delete_fund_account(account_id: int, db: DbSession, _: CurrentUser) -> Response:
    """已有资金流水的账户不允许删除，避免台账丢关联，只能改为停用。"""
    account = db.get(FinanceFundAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账户不存在")
    used = (
        db.query(func.count(PaymentTransaction.id))
        .filter(PaymentTransaction.account_id == account_id)
        .scalar()
        or 0
    )
    if used:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该账户已有 {used} 条资金流水，不能删除，请改为停用",
        )
    db.delete(account)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 收付款异动明细 -----------------------------------------------------


def _gen_transaction_no() -> str:
    return f"PT{datetime.now():%Y%m%d%H%M%S}{uuid.uuid4().hex[:6].upper()}"


def _validate_fund_account(db, account_id: int | None) -> None:
    if account_id is not None and db.get(FinanceFundAccount, account_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="资金账号不存在")


def _build_idempotent_key(payload: PaymentTransactionCreate) -> str:
    if payload.idempotent_key:
        return payload.idempotent_key
    return f"{payload.biz_type}:{payload.biz_no}:{payload.direction}"


@transactions_router.post(
    "",
    response_model=PaymentTransactionOut,
    summary="写入一条异动（幂等，供各付款流程调用）",
)
def create_transaction(
    payload: PaymentTransactionCreate, db: DbSession, user: CurrentUser, response: Response
) -> PaymentTransaction:
    _validate_fund_account(db, payload.account_id)
    key = _build_idempotent_key(payload)

    existing = db.query(PaymentTransaction).filter(PaymentTransaction.idempotent_key == key).first()
    if existing is not None:
        # 幂等命中：返回已有记录，不报错也不重复记账
        response.status_code = status.HTTP_200_OK
        return existing

    transaction = PaymentTransaction(
        transaction_no=_gen_transaction_no(),
        direction=payload.direction,
        biz_type=payload.biz_type,
        biz_id=payload.biz_id,
        biz_no=payload.biz_no,
        counterparty=payload.counterparty,
        counterparty_id=payload.counterparty_id,
        amount=payload.amount,
        currency=payload.currency,
        account_id=payload.account_id,
        pay_method=payload.pay_method,
        trans_time=payload.trans_time or datetime.now(),
        operator_id=user.id,
        remark=payload.remark,
        extra=payload.extra,
        idempotent_key=key,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    response.status_code = status.HTTP_201_CREATED
    return transaction


@transactions_router.post(
    "/batch",
    response_model=list[PaymentTransactionOut],
    summary="批量写入异动（幂等，一个业务动作产生多条时使用）",
)
def create_transactions_batch(
    payload: PaymentTransactionBatchCreate, db: DbSession, user: CurrentUser
) -> list[PaymentTransaction]:
    keys = [_build_idempotent_key(item) for item in payload.items]
    for item in payload.items:
        _validate_fund_account(db, item.account_id)

    existing_map = {
        t.idempotent_key: t
        for t in db.query(PaymentTransaction).filter(PaymentTransaction.idempotent_key.in_(keys)).all()
    }

    result: list[PaymentTransaction] = []
    for item, key in zip(payload.items, keys):
        if key in existing_map:
            result.append(existing_map[key])
            continue
        transaction = PaymentTransaction(
            transaction_no=_gen_transaction_no(),
            direction=item.direction,
            biz_type=item.biz_type,
            biz_id=item.biz_id,
            biz_no=item.biz_no,
            counterparty=item.counterparty,
            counterparty_id=item.counterparty_id,
            amount=item.amount,
            currency=item.currency,
            account_id=item.account_id,
            pay_method=item.pay_method,
            trans_time=item.trans_time or datetime.now(),
            operator_id=user.id,
            remark=item.remark,
            extra=item.extra,
            idempotent_key=key,
        )
        db.add(transaction)
        result.append(transaction)
    db.commit()
    for t in result:
        db.refresh(t)
    return result


@transactions_router.get("", response_model=PaymentTransactionPage, summary="异动明细分页查询")
def list_transactions(
    db: DbSession,
    _: CurrentUser,
    direction: int | None = Query(default=None, ge=1, le=2),
    biz_type: str | None = None,
    biz_no: str | None = None,
    account_id: int | None = None,
    status_filter: int | None = Query(default=None, alias="status", ge=0, le=1),
    counterparty: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> PaymentTransactionPage:
    query = db.query(PaymentTransaction)
    if direction is not None:
        query = query.filter(PaymentTransaction.direction == direction)
    if biz_type:
        query = query.filter(PaymentTransaction.biz_type == biz_type)
    if biz_no:
        query = query.filter(PaymentTransaction.biz_no.like(f"%{biz_no}%"))
    if account_id is not None:
        query = query.filter(PaymentTransaction.account_id == account_id)
    if status_filter is not None:
        query = query.filter(PaymentTransaction.status == status_filter)
    if counterparty:
        query = query.filter(PaymentTransaction.counterparty.like(f"%{counterparty}%"))
    if start_time is not None:
        query = query.filter(PaymentTransaction.trans_time >= start_time)
    if end_time is not None:
        query = query.filter(PaymentTransaction.trans_time < end_time)

    total = query.count()
    items = (
        query.order_by(PaymentTransaction.trans_time.desc(), PaymentTransaction.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return PaymentTransactionPage(total=total, items=items)


@transactions_router.get("/summary", response_model=list[TransactionSummaryOut], summary="异动汇总")
def summarize_transactions(
    db: DbSession,
    _: CurrentUser,
    group_by: str = Query(default="biz_type", pattern="^(day|biz_type|account)$"),
    direction: int | None = Query(default=None, ge=1, le=2),
    biz_type: str | None = None,
    account_id: int | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
) -> list[TransactionSummaryOut]:
    group_columns = {
        "day": func.date(PaymentTransaction.trans_time),
        "biz_type": PaymentTransaction.biz_type,
        "account": PaymentTransaction.account_id,
    }
    group_col = group_columns[group_by]

    query = db.query(
        group_col.label("group_key"),
        PaymentTransaction.direction,
        func.coalesce(func.sum(PaymentTransaction.amount), 0).label("total_amount"),
        func.count().label("count"),
    ).filter(PaymentTransaction.status == 1)
    if direction is not None:
        query = query.filter(PaymentTransaction.direction == direction)
    if biz_type:
        query = query.filter(PaymentTransaction.biz_type == biz_type)
    if account_id is not None:
        query = query.filter(PaymentTransaction.account_id == account_id)
    if start_time is not None:
        query = query.filter(PaymentTransaction.trans_time >= start_time)
    if end_time is not None:
        query = query.filter(PaymentTransaction.trans_time < end_time)

    rows = query.group_by(group_col, PaymentTransaction.direction).all()
    return [
        TransactionSummaryOut(
            group_key=str(row.group_key),
            direction=row.direction,
            total_amount=row.total_amount,
            count=row.count,
        )
        for row in rows
    ]


@transactions_router.put("/{transaction_id}/cancel", response_model=PaymentTransactionOut, summary="作废异动")
def cancel_transaction(
    transaction_id: int, db: DbSession, _: CurrentUser
) -> PaymentTransaction:
    transaction = db.get(PaymentTransaction, transaction_id)
    if transaction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="异动记录不存在")
    if transaction.status == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该记录已作废")
    transaction.status = 0
    db.commit()
    db.refresh(transaction)
    return transaction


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


# --- 资金账号类型 ---------------------------------------------------------

fund_account_types_router = APIRouter(prefix="/finance/fund-account-types", tags=["财务管理-资金账号类型"])


@fund_account_types_router.get("", response_model=list[FundAccountTypeOut], summary="资金账号类型列表")
def list_fund_account_types(db: DbSession, _: CurrentUser) -> list[FinanceFundAccountType]:
    return db.query(FinanceFundAccountType).order_by(FinanceFundAccountType.id).all()


@fund_account_types_router.post(
    "",
    response_model=FundAccountTypeOut,
    status_code=status.HTTP_201_CREATED,
    summary="创建资金账号类型",
)
def create_fund_account_type(payload: FundAccountTypeCreate, db: DbSession, _: CurrentUser) -> FinanceFundAccountType:
    name = payload.name.strip()
    exists = db.query(FinanceFundAccountType).filter(FinanceFundAccountType.name == name).first()
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="类型名称已存在")
    item = FinanceFundAccountType(name=name, is_active=payload.is_active, remark=payload.remark)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@fund_account_types_router.patch("/{type_id}", response_model=FundAccountTypeOut, summary="更新资金账号类型")
def update_fund_account_type(
    type_id: int, payload: FundAccountTypeUpdate, db: DbSession, _: CurrentUser
) -> FinanceFundAccountType:
    item = db.get(FinanceFundAccountType, type_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="类型不存在")
    data = payload.model_dump(exclude_unset=True)
    new_name = data.get("name")
    if new_name:
        new_name = new_name.strip()
        exists = db.query(FinanceFundAccountType).filter(
            FinanceFundAccountType.name == new_name, FinanceFundAccountType.id != type_id
        ).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="类型名称已存在")
        data["name"] = new_name
    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@fund_account_types_router.delete(
    "/{type_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除资金账号类型"
)
def delete_fund_account_type(type_id: int, db: DbSession, _: CurrentUser) -> Response:
    item = db.get(FinanceFundAccountType, type_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="类型不存在")
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 费用类型 -----------------------------------------------------------

expense_types_router = APIRouter(prefix="/finance/expense-types", tags=["财务管理-费用类型"])


@expense_types_router.get("", response_model=list[ExpenseTypeOut], summary="费用类型列表")
def list_expense_types(db: DbSession, _: CurrentUser) -> list[FinanceExpenseType]:
    return db.query(FinanceExpenseType).order_by(FinanceExpenseType.id).all()


@expense_types_router.get("/{type_id}", response_model=ExpenseTypeOut, summary="费用类型详情")
def get_expense_type(type_id: int, db: DbSession, _: CurrentUser) -> FinanceExpenseType:
    item = db.get(FinanceExpenseType, type_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="费用类型不存在")
    return item


@expense_types_router.post(
    "",
    response_model=ExpenseTypeOut,
    status_code=status.HTTP_201_CREATED,
    summary="创建费用类型",
)
def create_expense_type(payload: ExpenseTypeCreate, db: DbSession, _: CurrentUser) -> FinanceExpenseType:
    exists = (
        db.query(FinanceExpenseType).filter(FinanceExpenseType.name == payload.name).first()
    )
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="费用类型已存在")
    item = FinanceExpenseType(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@expense_types_router.patch("/{type_id}", response_model=ExpenseTypeOut, summary="更新费用类型")
def update_expense_type(
    type_id: int, payload: ExpenseTypeUpdate, db: DbSession, _: CurrentUser
) -> FinanceExpenseType:
    item = db.get(FinanceExpenseType, type_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="费用类型不存在")
    data = payload.model_dump(exclude_unset=True)
    new_name = data.get("name")
    if new_name and new_name != item.name:
        exists = (
            db.query(FinanceExpenseType).filter(FinanceExpenseType.name == new_name).first()
        )
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="费用类型已存在")
    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@expense_types_router.delete(
    "/{type_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除费用类型"
)
def delete_expense_type(type_id: int, db: DbSession, _: CurrentUser) -> Response:
    item = db.get(FinanceExpenseType, type_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="费用类型不存在")
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
