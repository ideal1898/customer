"""行政 - 办公/宿舍租金登记台账 API。

- 一张表 admin_rent_records，type 区分办公/宿舍；
- 月付按固定交租日自动推算下次交租日；
- 加入请款池：后端带出负责人/科目/收款信息，写入财务请款池 category=rent
  （租金请款申请单），财务勾选后生成请款申请单，审批通过按收款信息付款。
"""
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models import AccountingSubject
from app.models.admin_rent import (
    RENT_CYCLES,
    RENT_SUBJECT,
    RENT_TYPES,
    AdminRentRecord,
)
from app.models.payment_pool import PaymentPoolItem
from app.services import pool_chain

router = APIRouter(prefix="/admin-rent", tags=["行政-办公宿舍租金"])

Q2 = Decimal("0.01")


# ---------- schemas ----------
class RentIn(BaseModel):
    type: str = Field(default="office", description="office 办公 / dorm 宿舍")
    name: str = Field(min_length=1, max_length=128, description="名称")
    property_name: str = Field(min_length=1, max_length=128, description="物业名称")
    owner: str = Field(min_length=1, max_length=64, description="负责人")
    payee: str = Field(min_length=1, max_length=128, description="收款方（必填）")
    payee_account_no: str | None = Field(default=None, max_length=64, description="收款账号（选填）")
    payee_bank: str | None = Field(default=None, max_length=128, description="开户行/渠道（选填）")
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="租金")
    cycle: str = Field(default="month", description="付款周期")
    pay_day: int | None = Field(default=None, ge=1, le=28, description="月付固定交租日")
    next_pay_date: date | None = Field(default=None, description="下次交租日（季付等手填）")
    pay_status: str = Field(default="pending", description="pending 待交 / paid 已交")
    remark: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _check(self) -> "RentIn":
        if self.type not in RENT_TYPES:
            raise ValueError("类型只能是 office 或 dorm")
        if self.cycle not in RENT_CYCLES:
            raise ValueError("付款周期不合法")
        if self.cycle == "month" and self.pay_day is None:
            raise ValueError("月付必须填写每月固定交租日")
        if self.cycle != "month" and self.next_pay_date is None:
            raise ValueError("非月付必须填写下次交租日")
        return self


class RentUpdate(BaseModel):
    type: str | None = None
    name: str | None = Field(default=None, min_length=1, max_length=128)
    property_name: str | None = Field(default=None, min_length=1, max_length=128)
    owner: str | None = Field(default=None, min_length=1, max_length=64)
    payee: str | None = Field(default=None, min_length=1, max_length=128)
    payee_account_no: str | None = Field(default=None, max_length=64)
    payee_bank: str | None = Field(default=None, max_length=128)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    cycle: str | None = None
    pay_day: int | None = Field(default=None, ge=1, le=28)
    next_pay_date: date | None = None
    pay_status: str | None = None
    remark: str | None = Field(default=None, max_length=255)


class RentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    type_label: str | None = None
    name: str
    property_name: str
    owner: str
    payee: str
    payee_account_no: str | None = None
    payee_bank: str | None = None
    amount: Decimal
    cycle: str
    cycle_label: str | None = None
    pay_day: int | None = None
    next_pay_date: date | None = None
    pay_status: str
    subject_code: str | None = None
    subject_name: str | None = None
    pool_status: str = "none"
    pool_item_id: int | None = None
    request_no: str | None = None
    remark: str | None = None
    created_at: datetime | None = None


class AddToPoolIn(BaseModel):
    title: str = Field(min_length=1, max_length=255, description="事项/用途")
    payment_note: str = Field(min_length=1, description="请款说明（推企微审批必填）")
    apply_date: date | None = Field(default=None, description="申请日期")
    expect_pay_date: date | None = Field(default=None, description="期望付款日")
    remark: str | None = Field(default=None, max_length=255)


# ---------- helpers ----------
def _next_pay_date(day: int, today: date | None = None) -> date:
    """按每月固定日推算从今天起的下一个交租日（含今天）。"""
    today = today or date.today()
    d = date(today.year, today.month, day)
    if d < today:
        d = date(today.year + 1, 1, day) if today.month == 12 else date(today.year, today.month + 1, day)
    return d


def _to_out(db, rec: AdminRentRecord) -> RentOut:
    out = RentOut.model_validate(rec)
    from app.models.admin_rent import RENT_CYCLE_LABELS, RENT_TYPE_LABELS
    out.type_label = RENT_TYPE_LABELS.get(rec.type, rec.type)
    out.cycle_label = RENT_CYCLE_LABELS.get(rec.cycle, rec.cycle)
    if rec.pool_item_id:
        item = db.get(PaymentPoolItem, rec.pool_item_id)
        if item is not None:
            out.pool_status = item.status
            out.request_no = item.request_no
    return out


# ---------- CRUD ----------
@router.get("", response_model=list[RentOut], summary="租金台账列表")
def list_rents(db: DbSession, _: CurrentUser, type: str | None = None) -> list[RentOut]:
    q = db.query(AdminRentRecord)
    if type:
        q = q.filter(AdminRentRecord.type == type)
    rows = q.order_by(AdminRentRecord.id.desc()).all()
    return [_to_out(db, r) for r in rows]


@router.post("", response_model=RentOut, status_code=status.HTTP_201_CREATED, summary="新增租金登记")
def create_rent(payload: RentIn, db: DbSession, _: CurrentUser) -> RentOut:
    data = payload.model_dump()
    code, name = RENT_SUBJECT[data["type"]]
    data["subject_code"] = code
    data["subject_name"] = name
    if data["cycle"] == "month":
        data["next_pay_date"] = _next_pay_date(int(data["pay_day"]))
        data["pay_day"] = int(data["pay_day"])
    rec = AdminRentRecord(**data)
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _to_out(db, rec)


@router.patch("/{rent_id}", response_model=RentOut, summary="修改租金登记")
def update_rent(rent_id: int, payload: RentUpdate, db: DbSession, _: CurrentUser) -> RentOut:
    rec = db.get(AdminRentRecord, rent_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="租金登记不存在")
    data = payload.model_dump(exclude_unset=True)
    new_type = data.get("type", rec.type)
    if new_type in RENT_SUBJECT:
        code, name = RENT_SUBJECT[new_type]
        data["subject_code"] = code
        data["subject_name"] = name
    cycle = data.get("cycle", rec.cycle)
    if cycle == "month":
        day = data.get("pay_day", rec.pay_day)
        if day is None:
            raise HTTPException(status_code=400, detail="月付必须填写每月固定交租日")
        data["next_pay_date"] = _next_pay_date(int(day))
    for key, value in data.items():
        setattr(rec, key, value)
    db.commit()
    db.refresh(rec)
    return _to_out(db, rec)


@router.delete("/{rent_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除租金登记")
def delete_rent(rent_id: int, db: DbSession, _: CurrentUser):
    rec = db.get(AdminRentRecord, rent_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="租金登记不存在")
    if rec.pool_item_id:
        raise HTTPException(status_code=400, detail="该租金已加入请款池，不能删除")
    db.delete(rec)
    db.commit()


@router.post("/{rent_id}/add-to-pool", response_model=RentOut, summary="加入请款池（租金请款申请单）")
def add_to_pool(rent_id: int, payload: AddToPoolIn, db: DbSession, user: CurrentUser) -> RentOut:
    """把租金推入财务请款池 rent 分类：负责人→申请人、科目按 type 带出、收款信息带出。"""
    rec = db.get(AdminRentRecord, rent_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="租金登记不存在")
    if rec.pool_item_id:
        item = db.get(PaymentPoolItem, rec.pool_item_id)
        if item is not None:
            raise HTTPException(status_code=400, detail="该租金已加入请款池，请勿重复添加")

    subject = db.query(AccountingSubject).filter(AccountingSubject.code == rec.subject_code).first()
    amount = Decimal(rec.amount).quantize(Q2, rounding=ROUND_HALF_UP)
    apply_date = payload.apply_date or date.today()
    expect_pay_date = payload.expect_pay_date or rec.next_pay_date
    item = PaymentPoolItem(
        item_no=pool_chain.gen_pool_no(db, "rent", apply_date),
        title=payload.title,
        category="rent",
        apply_date=apply_date,
        source_type="request",
        entity="mainland",
        account_type="bank",
        amount=amount,
        currency="CNY",
        exchange_rate=Decimal("1"),
        amount_cny=amount,
        payee=rec.payee,
        payee_account_no=rec.payee_account_no,
        payee_bank=rec.payee_bank,
        expect_pay_date=expect_pay_date,
        applicant_name=rec.owner,
        department=None,
        subject_id=subject.id if subject else None,
        subject_code=rec.subject_code,
        subject_name=rec.subject_name,
        payment_note=payload.payment_note,
        settle_type="normal",
        remark=payload.remark,
        status="pending",
        created_by=user.id,
    )
    db.add(item)
    db.flush()
    rec.pool_item_id = item.id
    db.commit()
    db.refresh(rec)
    return _to_out(db, rec)
