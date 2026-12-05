"""核销明细：请款申请单 × 请款池 / OA 审批 / 记账凭证。

设计要点：
- 自动核销只走三条确定性关联，不做金额/申请人/日期的模糊匹配：
  1) 请款池 → 请款申请单：PoolItem.request_id == PaymentRequest.id（生成请款申请单时写入）；
  2) OA 审批 → 请款申请单：PaymentRequest.wecom_sp_no 非空且 wecom_sp_status=2(approved)，
     来源即请款申请单自身的审批镜像（OA 审批单不落库）；
  3) 记账凭证 → 请款申请单：Voucher.source_no == request_no 且 status=posted，金额取 total_debit。
- 核销额 = min(请款申请单未核销额, 来源单据未核销额)，差额留作未核销余额。
- 反核销不物理删除，追加 status=冲销 的反向记录，双方金额按有效流水重算。
- 回写字段由 init_db 的 ADDED_COLUMNS 补列，读写均用 SQLAlchemy 动态属性，
  不侵入既有模型定义（避免改动大文件）。
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import or_, text

from app.api.deps import CurrentUser, DbSession
from app.models.finance_v2 import Voucher
from app.models.payment_pool import PaymentPoolItem
from app.models.payment_request import PaymentRequest
from app.models.writeoff import (
    WRITEOFF_SRC_LABELS,
    WRITEOFF_SRC_TYPES,
)
from app.schemas.writeoff import (
    AutoWriteoffResult,
    CashFlowManualPayload,
    CashFlowOut,
    CashFlowPaymentPayload,
    CashFlowReversePayload,
    CashFlowSummary,
    CashFlowBatchUpdatePayload,
    CashFlowToPoolPayload,
    CashFlowToPoolResult,
    CashFlowUpdatePayload,
    PoolItemResult,
    ManualWriteoffPayload,
    ReverseWriteoffPayload,
    WriteoffDetailCreate,
    WriteoffDetailOut,
    WriteoffOverview,
)

router = APIRouter(prefix="/finance/writeoff", tags=["财务管理-核销明细"])
cash_router = APIRouter(prefix="/finance/cash-flow", tags=["财务管理-资金流水"])

ZERO = Decimal("0")
CASH_ACCOUNT = "现金及银行存款"
SP_APPROVED = "2"

# 回写字段名（由 ADDED_COLUMNS 补列）
REQ_WO_AMT = "write_off_amount"
REQ_WO_STATUS = "write_off_status"
SRC_WO_AMT = "write_off_amount"
SRC_WO_STATUS = "write_off_status"


def _d(v: Any) -> Decimal:
    if v is None:
        return ZERO
    return Decimal(str(v))


def _status(done: Decimal, total: Decimal) -> str:
    if total <= ZERO:
        return "none"
    if done >= total - Decimal("0.01"):
        return "done"
    if done > ZERO:
        return "partial"
    return "none"


def _writeoff_no(db, when: date) -> str:
    prefix = f"HX-{when:%Y%m%d}-"
    row = db.execute(
        text("SELECT COUNT(*) FROM finance_writeoff_detail WHERE writeoff_no LIKE :p"),
        {"p": prefix + "%"},
    ).scalar()
    return prefix + str(int(row or 0) + 1).zfill(4)


def _flow_no(db, when: date) -> str:
    prefix = f"LS-{when:%Y%m%d}-"
    row = db.execute(
        text("SELECT COUNT(*) FROM finance_cash_flow WHERE flow_no LIKE :p"),
        {"p": prefix + "%"},
    ).scalar()
    return prefix + str(int(row or 0) + 1).zfill(4)


def _set_attr(db, table: str, pk: int, values: dict[str, Any]) -> None:
    """按主键更新回写字段（表已补列，列名固定由本模块定义）。"""
    if not values:
        return
    sets = ", ".join(f"`{k}` = :v_{k}" for k in values)
    params = {f"v_{k}": v for k, v in values.items()}
    params["pk"] = pk
    db.execute(text(f"UPDATE `{table}` SET {sets} WHERE id = :pk"), params)


def _req_done(db, req_id: int, tab: str | None = None) -> Decimal:
    sql = """
        SELECT COALESCE(SUM(CASE WHEN status='有效' THEN amount ELSE -amount END), 0)
        FROM finance_writeoff_detail WHERE req_id = :rid
    """
    params: dict[str, Any] = {"rid": req_id}
    if tab:
        sql += " AND src_type = :tab"
        params["tab"] = tab
    return _d(db.execute(text(sql), params).scalar())


def _src_done(db, src_type: str, src_id: int) -> Decimal:
    row = db.execute(
        text("""
            SELECT COALESCE(SUM(CASE WHEN status='有效' THEN amount ELSE -amount END), 0)
            FROM finance_writeoff_detail
            WHERE src_type = :st AND src_id = :sid
        """),
        {"st": src_type, "sid": src_id},
    ).scalar()
    return _d(row)


def _paid_amount(db, req_id: int) -> Decimal:
    row = db.execute(
        text("""
            SELECT COALESCE(SUM(CASE WHEN status='有效' AND direction='out' THEN amount END), 0)
            FROM finance_cash_flow WHERE req_id = :rid
        """),
        {"rid": req_id},
    ).scalar()
    return _d(row)


def _sync_req(db, req: PaymentRequest) -> None:
    done = _req_done(db, req.id)
    total = _d(req.amount_cny)
    paid = _paid_amount(db, req.id)
    _set_attr(db, "finance_payment_requests", req.id, {
        REQ_WO_AMT: float(done),
        "remaining_amount": float(max(ZERO, total - done)),
        REQ_WO_STATUS: _status(done, total),
        "paid_amount": float(paid),
        "paid_status": _status(paid, total),
    })


def _sync_src(db, src_type: str, src_id: int, total: Decimal) -> None:
    table = {
        "pool": "finance_payment_pool_items",
        "voucher": "finance_vouchers",
    }.get(src_type)
    if not table:
        return  # OA 来源为请款申请单自身，不单独回写
    done = _src_done(db, src_type, src_id)
    _set_attr(db, table, src_id, {
        SRC_WO_AMT: float(done),
        SRC_WO_STATUS: _status(done, total),
    })


def _src_total(src_type: str, obj: Any) -> Decimal:
    if src_type == "pool":
        return _d(obj.amount_cny)
    if src_type == "voucher":
        return _d(obj.total_debit)
    return _d(obj.amount_cny)  # oa：请款申请单自身


# ---------------- 概览 ----------------


@router.get("/overview", response_model=WriteoffOverview, summary="核销明细：按 Tab 返回双栏数据与明细")
def overview(
    db: DbSession,
    _: CurrentUser,
    tab: str = Query(default="pool", description="pool / oa / voucher"),
):
    if tab not in WRITEOFF_SRC_TYPES:
        raise HTTPException(status_code=400, detail=f"不支持的核销类型：{tab}")

    requests = db.query(PaymentRequest).order_by(PaymentRequest.id.desc()).all()
    req_rows: list[dict[str, Any]] = []
    for r in requests:
        total = _d(r.amount_cny)
        done = _req_done(db, r.id, tab)
        req_rows.append({
            "id": r.id,
            "no": r.request_no,
            "applicant": r.applicant_name,
            "purpose": r.purpose,
            "cur": r.currency,
            "amount": float(_d(r.amount)),
            "rate": float(_d(r.exchange_rate)),
            "cny": float(total),
            "date": r.apply_date.isoformat() if r.apply_date else None,
            "poolNo": r.pool_no,
            "spNo": r.wecom_sp_no,
            "spStatus": r.wecom_sp_status,
            "status": r.status,
            "paid": float(_paid_amount(db, r.id)),
            "woDone": float(done),
            "woRemain": float(max(ZERO, total - done)),
            "woStatus": _status(done, total),
        })

    src_rows: list[dict[str, Any]] = []
    if tab == "pool":
        for s in db.query(PaymentPoolItem).order_by(PaymentPoolItem.id.desc()).all():
            total = _src_total("pool", s)
            done = _src_done(db, "pool", s.id)
            src_rows.append({
                "id": s.id, "no": s.item_no, "title": s.title,
                "cat": s.category, "applicant": s.applicant_name,
                "date": s.apply_date.isoformat() if s.apply_date else None,
                "cur": s.currency, "amount": float(_d(s.amount)),
                "rate": float(_d(s.exchange_rate)), "cny": float(total),
                "requestNo": s.request_no, "status": s.status,
                "woDone": float(done), "woRemain": float(max(ZERO, total - done)),
                "woStatus": _status(done, total),
            })
    elif tab == "voucher":
        for s in db.query(Voucher).order_by(Voucher.id.desc()).all():
            total = _src_total("voucher", s)
            done = _src_done(db, "voucher", s.id)
            src_rows.append({
                "id": s.id, "no": s.voucher_no, "title": s.summary,
                "cat": s.source_type, "date": s.voucher_date.isoformat() if s.voucher_date else None,
                "cur": s.currency, "amount": float(total), "cny": float(total),
                "sourceNo": s.source_no, "status": s.status,
                "woDone": float(done), "woRemain": float(max(ZERO, total - done)),
                "woStatus": _status(done, total),
            })
    else:  # oa：来源为请款申请单自身的审批镜像
        for r in requests:
            if not r.wecom_sp_no:
                continue
            total = _d(r.amount_cny)
            done = _src_done(db, "oa", r.id)
            src_rows.append({
                "id": r.id, "no": r.wecom_sp_no, "title": r.purpose,
                "applicant": r.applicant_name,
                "date": r.apply_date.isoformat() if r.apply_date else None,
                "cur": r.currency, "amount": float(_d(r.amount)),
                "cny": float(total), "status": r.wecom_sp_status,
                "woDone": float(done), "woRemain": float(max(ZERO, total - done)),
                "woStatus": _status(done, total),
            })

    details = (
        db.execute(
            text("SELECT * FROM finance_writeoff_detail WHERE src_type = :tab ORDER BY id DESC"),
            {"tab": tab},
        )
        .mappings()
        .all()
    )
    detail_rows = [
        {
            "id": int(d["id"]), "writeoff_no": d["writeoff_no"],
            "req_id": int(d["req_id"]), "req_no": d["req_no"],
            "src_type": d["src_type"], "src_id": int(d["src_id"]), "src_no": d["src_no"],
            "amount": float(_d(d["amount"])), "source": d["source"],
            "basis": d["basis"], "status": d["status"],
            "reversal_of": d["reversal_of"], "remark": d["remark"],
            "created_by_name": d["created_by_name"],
            "created_at": d["created_at"].isoformat() if d.get("created_at") else None,
        }
        for d in details
    ]

    effective = [d for d in detail_rows if d["status"] == "有效"]
    done_amt = sum((d["amount"] for d in effective), ZERO)
    remain_amt = sum((Decimal(str(r["woRemain"])) for r in req_rows), ZERO)
    total_amt = sum((Decimal(str(r["cny"])) for r in req_rows), ZERO)
    pct = round(float(done_amt / total_amt * 100), 1) if total_amt > ZERO else 0.0

    return WriteoffOverview(
        tab=tab, requests=req_rows, sources=src_rows, details=detail_rows,
        stats={
            "detailCount": len(effective),
            "doneAmount": float(done_amt),
            "remainAmount": float(remain_amt),
            "completionRate": pct,
            "autoCount": sum(1 for d in effective if d["source"] == "关联自动"),
            "manualCount": sum(1 for d in effective if d["source"] == "人工指定"),
            "partialCount": sum(1 for r in req_rows if r["woStatus"] == "partial"),
        },
    )


# ---------------- 自动核销 ----------------


@router.post("/auto", response_model=AutoWriteoffResult, summary="一键自动核销（三条确定性关联）")
def auto_writeoff(
    db: DbSession,
    user: CurrentUser,
    tab: str = Query(default="pool", description="pool / oa / voucher"),
):
    if tab not in WRITEOFF_SRC_TYPES:
        raise HTTPException(status_code=400, detail=f"不支持的核销类型：{tab}")

    requests = db.query(PaymentRequest).order_by(PaymentRequest.id).all()
    matched = 0
    total_amount = ZERO
    hit_reqs: list[int] = []
    messages: list[str] = []
    today = date.today()

    try:
        for r in requests:
            req_remain = _d(r.amount_cny) - _req_done(db, r.id, tab)
            if req_remain <= Decimal("0.01"):
                continue

            pairs: list[tuple[str, int, str, Decimal, str]] = []
            if tab == "pool":
                for s in db.query(PaymentPoolItem).filter(PaymentPoolItem.request_id == r.id).all():
                    s_remain = _src_total("pool", s) - _src_done(db, "pool", s.id)
                    if s_remain > Decimal("0.01"):
                        diff = abs(_src_total("pool", s) - _d(r.amount_cny))
                        basis = "PoolItem.request_id 关联（生成请款申请单时写入）"
                        if diff > Decimal("0.01"):
                            basis += f"，金额差 ¥{diff:,.2f} 形成未核销余额"
                        pairs.append(("pool", s.id, s.item_no, s_remain, basis))
            elif tab == "oa":
                if r.wecom_sp_no and str(r.wecom_sp_status or "") == SP_APPROVED:
                    s_remain = _d(r.amount_cny) - _src_done(db, "oa", r.id)
                    if s_remain > Decimal("0.01"):
                        pairs.append(("oa", r.id, r.wecom_sp_no, s_remain,
                                      "wecom_sp_no 关联 + OA 审批通过（审批回调时写入）"))
            else:  # voucher
                for s in db.query(Voucher).filter(
                    Voucher.source_no == r.request_no, Voucher.status == "posted"
                ).all():
                    s_remain = _src_total("voucher", s) - _src_done(db, "voucher", s.id)
                    if s_remain > Decimal("0.01"):
                        diff = abs(_d(s.total_debit) - _d(r.amount_cny))
                        basis = "Voucher.source_no 关联 + 已过账（生成凭证时写入）"
                        if diff > Decimal("0.01"):
                            basis += f"，金额差 ¥{diff:,.2f} 形成未核销余额"
                        pairs.append(("voucher", s.id, s.voucher_no, s_remain, basis))

            for src_type, src_id, src_no, s_remain, basis in pairs:
                if req_remain <= Decimal("0.01"):
                    break
                amount = min(req_remain, s_remain)
                if amount <= Decimal("0.01"):
                    continue
                db.execute(
                    text("""
                        INSERT INTO finance_writeoff_detail
                        (writeoff_no, req_id, req_no, src_type, src_id, src_no, amount,
                         source, basis, status, created_by, created_by_name, created_at)
                        VALUES (:no, :rid, :rno, :st, :sid, :sno, :amt,
                                '关联自动', :basis, '有效', :uid, :uname, NOW())
                    """),
                    {
                        "no": _writeoff_no(db, today), "rid": r.id, "rno": r.request_no,
                        "st": src_type, "sid": src_id, "sno": src_no,
                        "amt": float(amount), "basis": basis,
                        "uid": user.id, "uname": user.full_name or user.username,
                    },
                )
                req_remain -= amount
                total_amount += amount
                matched += 1
                if r.id not in hit_reqs:
                    hit_reqs.append(r.id)

        # 回写双方状态
        for r in requests:
            _sync_req(db, r)
        for s in db.query(PaymentPoolItem).all():
            _sync_src(db, "pool", s.id, _src_total("pool", s))
        for s in db.query(Voucher).all():
            _sync_src(db, "voucher", s.id, _src_total("voucher", s))
        db.commit()
    except Exception:
        db.rollback()
        raise

    messages.append(f"{WRITEOFF_SRC_LABELS[tab]}：命中 {matched} 笔，核销 ¥{total_amount:,.2f}")
    if not matched:
        messages.append("没有命中关联，请手动指定核销")
    return AutoWriteoffResult(
        matched=matched, amount=total_amount, hit_reqs=hit_reqs, messages=messages
    )


# ---------------- 手动核销 ----------------


@router.post("/manual", response_model=list[WriteoffDetailOut], summary="手动指定核销（支持一对多/多对一/拆分）")
def manual_writeoff(payload: ManualWriteoffPayload, db: DbSession, user: CurrentUser):
    today = date.today()
    created: list[int] = []
    try:
        for item in payload.items:
            req = db.get(PaymentRequest, item.req_id)
            if req is None:
                raise HTTPException(status_code=404, detail=f"请款申请单 {item.req_id} 不存在")
            req_total = _d(req.amount_cny)
            req_remain = req_total - _req_done(db, req.id)
            src_remain: Decimal
            if item.src_type == "pool":
                src = db.get(PaymentPoolItem, item.src_id)
                if src is None:
                    raise HTTPException(status_code=404, detail=f"请款池单据 {item.src_id} 不存在")
                src_no, src_total = src.item_no, _src_total("pool", src)
                src_remain = src_total - _src_done(db, "pool", src.id)
            elif item.src_type == "voucher":
                src = db.get(Voucher, item.src_id)
                if src is None:
                    raise HTTPException(status_code=404, detail=f"记账凭证 {item.src_id} 不存在")
                src_no, src_total = src.voucher_no, _src_total("voucher", src)
                src_remain = src_total - _src_done(db, "voucher", src.id)
            elif item.src_type == "oa":
                src = db.get(PaymentRequest, item.src_id)
                if src is None or not src.wecom_sp_no:
                    raise HTTPException(status_code=404, detail=f"OA 审批镜像 {item.src_id} 不存在")
                src_no, src_total = src.wecom_sp_no, _src_total("oa", src)
                src_remain = src_total - _src_done(db, "oa", src.id)
            else:
                raise HTTPException(status_code=400, detail=f"不支持的来源类型：{item.src_type}")

            cap = min(req_remain, src_remain)
            if item.amount > cap + Decimal("0.01"):
                raise HTTPException(
                    status_code=400,
                    detail=f"{req.request_no} 可核销上限 ¥{cap:,.2f}，本次 ¥{item.amount:,.2f} 超额",
                )
            db.execute(
                text("""
                    INSERT INTO finance_writeoff_detail
                    (writeoff_no, req_id, req_no, src_type, src_id, src_no, amount,
                     source, basis, status, remark, created_by, created_by_name, created_at)
                    VALUES (:no, :rid, :rno, :st, :sid, :sno, :amt,
                            :source, :basis, '有效', :remark, :uid, :uname, NOW())
                """),
                {
                    "no": _writeoff_no(db, today), "rid": req.id, "rno": req.request_no,
                    "st": item.src_type, "sid": item.src_id, "sno": src_no,
                    "amt": float(item.amount), "source": payload.source,
                    "basis": payload.basis or "人工指定核销",
                    "remark": payload.remark, "uid": user.id,
                    "uname": user.full_name or user.username,
                },
            )
            created.append(req.id)

        for rid in set(created):
            _sync_req(db, db.get(PaymentRequest, rid))
        # 回写所有涉及来源
        for item in payload.items:
            if item.src_type == "pool":
                s = db.get(PaymentPoolItem, item.src_id)
                _sync_src(db, "pool", s.id, _src_total("pool", s))
            elif item.src_type == "voucher":
                s = db.get(Voucher, item.src_id)
                _sync_src(db, "voucher", s.id, _src_total("voucher", s))
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    rows = db.execute(
        text("SELECT * FROM finance_writeoff_detail WHERE status='有效' ORDER BY id DESC LIMIT :n"),
        {"n": len(payload.items)},
    ).mappings().all()
    return [
        WriteoffDetailOut(
            id=int(d["id"]), writeoff_no=d["writeoff_no"], req_id=int(d["req_id"]),
            req_no=d["req_no"], src_type=d["src_type"], src_id=int(d["src_id"]),
            src_no=d["src_no"], amount=_d(d["amount"]), source=d["source"],
            basis=d["basis"], status=d["status"], reversal_of=d["reversal_of"],
            remark=d["remark"], created_by_name=d["created_by_name"],
            created_at=d["created_at"],
        )
        for d in rows
    ]


# ---------------- 反核销 ----------------


@router.post("/{detail_id}/reverse", response_model=WriteoffDetailOut, summary="反核销（追加冲销流水）")
def reverse_writeoff(detail_id: int, payload: ReverseWriteoffPayload, db: DbSession, user: CurrentUser):
    row = db.execute(
        text("SELECT * FROM finance_writeoff_detail WHERE id = :id"), {"id": detail_id}
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="核销明细不存在")
    if row["status"] == "冲销":
        raise HTTPException(status_code=400, detail="该明细已反核销")
    # 检查是否已被冲销过
    already = db.execute(
        text("SELECT COUNT(*) FROM finance_writeoff_detail WHERE reversal_of = :id AND status='冲销'"),
        {"id": detail_id},
    ).scalar()
    if already:
        raise HTTPException(status_code=400, detail="该明细已反核销")

    try:
        db.execute(
            text("""
                INSERT INTO finance_writeoff_detail
                (writeoff_no, req_id, req_no, src_type, src_id, src_no, amount,
                 source, basis, status, reversal_of, remark, created_by, created_by_name, created_at)
                VALUES (:no, :rid, :rno, :st, :sid, :sno, :amt,
                        :source, :basis, '冲销', :rev, :remark, :uid, :uname, NOW())
            """),
            {
                "no": _writeoff_no(db, date.today()), "rid": row["req_id"], "rno": row["req_no"],
                "st": row["src_type"], "sid": row["src_id"], "sno": row["src_no"],
                "amt": float(_d(row["amount"])), "source": row["source"],
                "basis": row["basis"], "rev": detail_id, "remark": payload.remark,
                "uid": user.id, "uname": user.full_name or user.username,
            },
        )
        req = db.get(PaymentRequest, row["req_id"])
        if req:
            _sync_req(db, req)
        if row["src_type"] == "pool":
            s = db.get(PaymentPoolItem, row["src_id"])
            if s:
                _sync_src(db, "pool", s.id, _src_total("pool", s))
        elif row["src_type"] == "voucher":
            s = db.get(Voucher, row["src_id"])
            if s:
                _sync_src(db, "voucher", s.id, _src_total("voucher", s))
        db.commit()
    except Exception:
        db.rollback()
        raise

    new_row = db.execute(
        text("SELECT * FROM finance_writeoff_detail ORDER BY id DESC LIMIT 1")
    ).mappings().first()
    return WriteoffDetailOut(
        id=int(new_row["id"]), writeoff_no=new_row["writeoff_no"],
        req_id=int(new_row["req_id"]), req_no=new_row["req_no"],
        src_type=new_row["src_type"], src_id=int(new_row["src_id"]),
        src_no=new_row["src_no"], amount=_d(new_row["amount"]),
        source=new_row["source"], basis=new_row["basis"], status=new_row["status"],
        reversal_of=new_row["reversal_of"], remark=new_row["remark"],
        created_by_name=new_row["created_by_name"], created_at=new_row["created_at"],
    )


# ---------------- 资金流水 ----------------


@cash_router.get("/overview", response_model=dict, summary="资金流水：流水列表 + 请款申请单付款状态 + 账户余额")
def cash_overview(db: DbSession, _: CurrentUser):
    rows = db.execute(text("SELECT * FROM finance_cash_flow ORDER BY trans_date DESC, id DESC")).mappings().all()
    flows = [
        {
            "id": int(d["id"]), "flow_no": d["flow_no"], "direction": d["direction"],
            "account": d["account"], "req_id": d["req_id"], "req_no": d["req_no"],
            "amount": float(_d(d["amount"])), "summary": d["summary"],
            "trans_date": d["trans_date"].isoformat() if d["trans_date"] else None,
            "status": d["status"], "reversal_of": d["reversal_of"], "source": d["source"],
            "created_by_name": d["created_by_name"],
            "account_id": d["account_id"] if "account_id" in d.keys() else None,
            "pool_item_id": d["pool_item_id"] if "pool_item_id" in d.keys() else None,
        }
        for d in rows
    ]

    requests = []
    for r in db.query(PaymentRequest).order_by(PaymentRequest.id.desc()).all():
        total = _d(r.amount_cny)
        paid = _paid_amount(db, r.id)
        _detail_rows = db.execute(
            text("""
                SELECT flow_no, trans_date, account, amount, summary, status
                FROM finance_cash_flow
                WHERE req_id = :rid AND status = '有效' AND direction = 'out'
                ORDER BY trans_date, id
            """),
            {"rid": r.id},
        ).mappings().all()
        details = [
            {
                "no": d["flow_no"],
                "date": d["trans_date"].isoformat() if hasattr(d["trans_date"], "isoformat") else str(d["trans_date"]),
                "account": d["account"],
                "amount": float(_d(d["amount"])),
                "summary": d["summary"] or "",
            }
            for d in _detail_rows
        ]
        requests.append({
            "id": r.id, "no": r.request_no, "applicant": r.applicant_name,
            "purpose": r.purpose, "cny": float(total), "paid": float(paid),
            "unpaid": float(max(ZERO, total - paid)), "payStatus": _status(paid, total),
            "woStatus": _status(_req_done(db, r.id), total),
            "details": details,
        })

    effective = [d for d in flows if d["status"] == "有效"]
    total_in = sum((_d(d["amount"]) for d in effective if d["direction"] == "in"), ZERO)
    total_out = sum((_d(d["amount"]) for d in effective if d["direction"] == "out"), ZERO)
    opening = ZERO  # 期初余额由财务在 .env 配置 CASH_FLOW_OPENING_BALANCE 后生效
    try:
        from app.core.config import settings
        opening = _d(getattr(settings, "CASH_FLOW_OPENING_BALANCE", ZERO))
    except Exception:
        pass

    return {
        "flows": flows,
        "requests": requests,
        "summary": {
            "account": CASH_ACCOUNT,
            "opening_balance": float(opening),
            "balance": float(opening + total_in - total_out),
            "total_in": float(total_in),
            "total_out": float(total_out),
            "flow_count": len(effective),
            "paid_requests": sum(1 for r in requests if r["payStatus"] == "done"),
        },
    }


@cash_router.post("/payment", response_model=list[CashFlowOut], summary="登记付款（关联请款申请单）")
def register_payment(payload: CashFlowPaymentPayload, db: DbSession, user: CurrentUser):
    reqs = [db.get(PaymentRequest, rid) for rid in payload.req_ids]
    if any(r is None for r in reqs):
        raise HTTPException(status_code=404, detail="请款申请单不存在")
    cap = sum((_d(r.amount_cny) - _paid_amount(db, r.id) for r in reqs if r), ZERO)
    if payload.amount > cap + Decimal("0.01"):
        raise HTTPException(status_code=400, detail=f"付款金额超出未付余额上限 ¥{cap:,.2f}")

    today = date.today()
    created_ids: list[int] = []
    left = payload.amount
    try:
        for r in reqs:
            if left <= Decimal("0.01"):
                break
            r_left = _d(r.amount_cny) - _paid_amount(db, r.id)
            if r_left <= Decimal("0.01"):
                continue
            amount = min(left, r_left)
            db.execute(
                text("""
                    INSERT INTO finance_cash_flow
                    (flow_no, direction, account, req_id, req_no, amount, summary,
                     trans_date, status, source, created_by, created_by_name, created_at)
                    VALUES (:no, 'out', :acc, :rid, :rno, :amt, :summary,
                            :tdate, '有效', '登记付款', :uid, :uname, NOW())
                """),
                {
                    "no": _flow_no(db, today), "acc": CASH_ACCOUNT, "rid": r.id,
                    "rno": r.request_no, "amt": float(amount),
                    "summary": payload.summary or r.purpose,
                    "tdate": today.isoformat(), "uid": user.id,
                    "uname": user.full_name or user.username,
                },
            )
            left -= amount
        for r in reqs:
            _sync_req(db, r)
        db.commit()
    except Exception:
        db.rollback()
        raise

    rows = db.execute(
        text("SELECT * FROM finance_cash_flow ORDER BY id DESC LIMIT :n"),
        {"n": len(payload.req_ids)},
    ).mappings().all()
    return [
        CashFlowOut(
            id=int(d["id"]), flow_no=d["flow_no"], direction=d["direction"],
            account=d["account"], req_id=d["req_id"], req_no=d["req_no"],
            amount=_d(d["amount"]), summary=d["summary"], trans_date=d["trans_date"],
            status=d["status"], reversal_of=d["reversal_of"], source=d["source"],
            created_by_name=d["created_by_name"], created_at=d["created_at"],
        )
        for d in rows
    ]


@cash_router.post("/manual", response_model=CashFlowOut, summary="手工新增资金流水（收入/支出）")
def manual_cash_flow(payload: CashFlowManualPayload, db: DbSession, user: CurrentUser):
    if payload.direction not in ("in", "out"):
        raise HTTPException(status_code=400, detail="方向只能是 in 或 out")
    trans_date = payload.trans_date or date.today()
    req = None
    if payload.req_id:
        req = db.get(PaymentRequest, payload.req_id)
        if req is None:
            raise HTTPException(status_code=404, detail="请款申请单不存在")
    acct_name = CASH_ACCOUNT
    if payload.account_id is not None:
        acct = db.execute(
            text("SELECT account_name FROM finance_fund_accounts WHERE id = :id AND is_active = 1"),
            {"id": payload.account_id},
        ).mappings().first()
        if acct is None:
            raise HTTPException(status_code=404, detail="资金账号不存在或已停用")
        acct_name = acct["account_name"]
    try:
        db.execute(
            text("""
                INSERT INTO finance_cash_flow
                (flow_no, direction, account, account_id, req_id, req_no, amount, summary,
                 trans_date, status, source, created_by, created_by_name, created_at)
                VALUES (:no, :dir, :acc, :aid, :rid, :rno, :amt, :summary,
                        :tdate, '有效', '手工新增', :uid, :uname, NOW())
            """),
            {
                "no": _flow_no(db, trans_date), "dir": payload.direction, "acc": acct_name,
                "aid": payload.account_id,
                "rid": req.id if req else None, "rno": req.request_no if req else None,
                "amt": float(payload.amount), "summary": payload.summary,
                "tdate": trans_date.isoformat(), "uid": user.id,
                "uname": user.full_name or user.username,
            },
        )
        if req:
            _sync_req(db, req)
        db.commit()
    except Exception:
        db.rollback()
        raise

    row = db.execute(text("SELECT * FROM finance_cash_flow ORDER BY id DESC LIMIT 1")).mappings().first()
    return CashFlowOut(
        id=int(row["id"]), flow_no=row["flow_no"], direction=row["direction"],
        account=row["account"], req_id=row["req_id"], req_no=row["req_no"],
        amount=_d(row["amount"]), summary=row["summary"], trans_date=row["trans_date"],
        status=row["status"], reversal_of=row["reversal_of"], source=row["source"],
        created_by_name=row["created_by_name"], created_at=row["created_at"],
    )




@cash_router.post("/batch-update", response_model=dict, summary="批量修改资金流水交易日期/资金账号")
def batch_update_cash_flow(payload: CashFlowBatchUpdatePayload, db: DbSession, user: CurrentUser):
    """仅允许修改有效、未入池、未生成请款单的流水；账号ID会同时更新 account 文本。"""
    if payload.trans_date is None and payload.account_id is None:
        raise HTTPException(status_code=400, detail="交易日期和资金账号至少填一项")
    acct_name = None
    if payload.account_id is not None:
        row = db.execute(
            text("SELECT account_name FROM finance_fund_accounts WHERE id = :id AND is_active = 1"),
            {"id": payload.account_id},
        ).mappings().first()
        if row is None:
            raise HTTPException(status_code=404, detail="资金账号不存在或已停用")
        acct_name = row["account_name"]

    ids = list(dict.fromkeys(payload.ids))
    marks = ",".join(f":id{i}" for i in range(len(ids)))
    params = {f"id{i}": v for i, v in enumerate(ids)}
    rows = db.execute(
        text(f"SELECT * FROM finance_cash_flow WHERE id IN ({marks}) AND status='有效'"), params
    ).mappings().all()
    skipped = []
    allowed = []
    have = {int(r["id"]) for r in rows}
    for fid in ids:
        if fid not in have:
            skipped.append({"id": fid, "reason": "流水不存在或非有效状态"})
    for r in rows:
        if ("pool_item_id" in r.keys() and r["pool_item_id"]) or r["req_id"]:
            skipped.append({"id": int(r["id"]), "reason": "已入池或已生成请款单，不能修改"})
        else:
            allowed.append(int(r["id"]))

    updated = 0
    if allowed:
        marks2 = ",".join(f":id{i}" for i in range(len(allowed)))
        p2 = {f"id{i}": v for i, v in enumerate(allowed)}
        sets = []
        if payload.trans_date is not None:
            sets.append("trans_date = :td")
            p2["td"] = payload.trans_date.isoformat()
        if payload.account_id is not None:
            sets.append("account_id = :aid")
            sets.append("account = :aname")
            p2["aid"] = payload.account_id
            p2["aname"] = acct_name
        p2["now"] = datetime.now()
        sets.append("updated_at = :now")
        db.execute(
            text(f"UPDATE finance_cash_flow SET {', '.join(sets)} WHERE id IN ({marks2})"), p2
        )
        updated = len(allowed)
    db.commit()
    return {"updated": updated, "skipped": skipped}


@cash_router.post("/to-pool", response_model=CashFlowToPoolResult, summary="资金流水批量生成请款池项（待生成）")
def cash_flow_to_pool(payload: CashFlowToPoolPayload, db: DbSession, user: CurrentUser):
    """把勾选流水转成请款池项(pending)，并回写流水的 pool_item_id 标记「已入池」。"""
    from app.services.pool_chain import gen_pool_no
    from app.models.payment_pool import PaymentPoolItem

    apply_date = payload.apply_date or date.today()
    result = CashFlowToPoolResult()
    ids = [it.flow_id for it in payload.items]
    marks = ",".join(f":id{i}" for i in range(len(ids))) if ids else "NULL"
    params = {f"id{i}": v for i, v in enumerate(ids)}
    rows = db.execute(text(f"SELECT * FROM finance_cash_flow WHERE id IN ({marks})"), params).mappings().all()
    by_id = {int(r["id"]): r for r in rows}
    used_seq: dict[str, int] = {}

    try:
        for it in payload.items:
            r = by_id.get(it.flow_id)
            if r is None:
                result.skipped.append(PoolItemResult(flow_id=it.flow_id, ok=False, message="流水不存在"))
                continue
            if r["status"] != "有效":
                result.skipped.append(PoolItemResult(flow_id=it.flow_id, ok=False, message="流水非有效状态"))
                continue
            if r["req_id"] or ("pool_item_id" in r.keys() and r["pool_item_id"]):
                result.skipped.append(PoolItemResult(flow_id=it.flow_id, ok=False, message="已入池或已生成请款单"))
                continue
            if not it.subject_code and not it.subject_name:
                result.skipped.append(PoolItemResult(flow_id=it.flow_id, ok=False, message="未指定会计科目"))
                continue

            item_no = gen_pool_no(db, it.category, apply_date)
            used_seq[it.category] = used_seq.get(it.category, 0) + 1
            item = PaymentPoolItem(
                item_no=item_no,
                title=r["summary"] or "资金流水转入",
                applicant_name=user.full_name or user.username,
                subject_code=it.subject_code,
                subject_name=it.subject_name,
                amount=_d(r["amount"]),
                currency="CNY",
                exchange_rate=Decimal("1"),
                amount_cny=_d(r["amount"]),
                payee=r["summary"] or "资金流水转入",
                expect_pay_date=r["trans_date"],
                settle_type="normal",
                status="pending",
                category=it.category,
                apply_date=apply_date,
                product_cat=it.product_cat,
                source_type="cash_flow",
                entity="mainland",
                pay_account_id=it.pay_account_id,
                created_by=user.id,
                remark=f"由资金流水 {r['flow_no']} 转入",
            )
            db.add(item)
            db.flush()
            db.execute(
                text("UPDATE finance_cash_flow SET pool_item_id = :pid, updated_at = NOW() WHERE id = :fid"),
                {"pid": item.id, "fid": it.flow_id},
            )
            result.created.append(PoolItemResult(flow_id=it.flow_id, item_no=item_no, ok=True, message="已生成池项"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result


@cash_router.get("/pool-accounts", response_model=list[dict], summary="资金流水可用资金账号（真实账户）")
def cash_pool_accounts(db: DbSession, _: CurrentUser):
    rows = db.execute(
        text("SELECT id, account_name, account_type, account_nature, owner_entity FROM finance_fund_accounts WHERE is_active=1 ORDER BY owner_entity, id")
    ).mappings().all()
    return [{"id": int(r["id"]), "name": r["account_name"], "type": r["account_type"], "nature": r["account_nature"], "owner_entity": r["owner_entity"] or ""} for r in rows]


@cash_router.get("/subjects", response_model=list[dict], summary="资金流水可选会计科目（启用的末级科目）")
def cash_subjects(db: DbSession, _: CurrentUser):
    rows = db.execute(
        text("SELECT id, code, name FROM finance_accounting_subjects WHERE is_active=1 AND is_leaf=1 ORDER BY code")
    ).mappings().all()
    return [{"id": int(r["id"]), "code": r["code"], "name": r["name"], "label": f"{r['code']} {r['name']}"} for r in rows]


@cash_router.patch("/{flow_id}", response_model=CashFlowOut, summary="编辑资金流水（方向/金额/摘要/交易日期/资金账号）")
def update_cash_flow(flow_id: int, payload: CashFlowUpdatePayload, db: DbSession, user: CurrentUser):
    """编辑有效流水；已关联请款申请单的流水同步重算其付款状态。红冲流水不可编辑。"""
    if payload.direction not in ("in", "out"):
        raise HTTPException(status_code=400, detail="方向只能是 in 或 out")

    row = db.execute(
        text("SELECT * FROM finance_cash_flow WHERE id = :id"), {"id": flow_id}
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="资金流水不存在")
    if row["status"] != "有效":
        raise HTTPException(status_code=400, detail="仅有效流水可编辑，红冲流水不可编辑")

    acct_name = None
    if payload.account_id is not None:
        acct = db.execute(
            text("SELECT account_name FROM finance_fund_accounts WHERE id = :id AND is_active = 1"),
            {"id": payload.account_id},
        ).mappings().first()
        if acct is None:
            raise HTTPException(status_code=404, detail="资金账号不存在或已停用")
        acct_name = acct["account_name"]

    try:
        sets = [
            "direction = :dir", "amount = :amt", "summary = :summary",
            "trans_date = :td", "account_id = :aid", "account = :acc", "updated_at = :now",
        ]
        params = {
            "dir": payload.direction, "amt": float(payload.amount),
            "summary": payload.summary, "td": payload.trans_date.isoformat(),
            "aid": payload.account_id,
            "acc": acct_name if acct_name is not None else CASH_ACCOUNT,
            "now": datetime.now(), "id": flow_id,
        }
        db.execute(
            text(f"UPDATE finance_cash_flow SET {', '.join(sets)} WHERE id = :id"), params
        )
        if row["req_id"]:
            req = db.get(PaymentRequest, row["req_id"])
            if req:
                _sync_req(db, req)
        db.commit()
    except Exception:
        db.rollback()
        raise

    new_row = db.execute(
        text("SELECT * FROM finance_cash_flow WHERE id = :id"), {"id": flow_id}
    ).mappings().first()
    return CashFlowOut(
        id=int(new_row["id"]), flow_no=new_row["flow_no"], direction=new_row["direction"],
        account=new_row["account"], req_id=new_row["req_id"], req_no=new_row["req_no"],
        amount=_d(new_row["amount"]), summary=new_row["summary"], trans_date=new_row["trans_date"],
        status=new_row["status"], reversal_of=new_row["reversal_of"], source=new_row["source"],
        created_by_name=new_row["created_by_name"], created_at=new_row["created_at"],
    )


@cash_router.post("/{flow_id}/reverse", response_model=CashFlowOut, summary="红冲资金流水")
def reverse_cash_flow(flow_id: int, payload: CashFlowReversePayload, db: DbSession, user: CurrentUser):
    row = db.execute(
        text("SELECT * FROM finance_cash_flow WHERE id = :id"), {"id": flow_id}
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="资金流水不存在")
    if row["status"] == "红冲":
        raise HTTPException(status_code=400, detail="该流水已红冲")
    already = db.execute(
        text("SELECT COUNT(*) FROM finance_cash_flow WHERE reversal_of = :id AND status='红冲'"),
        {"id": flow_id},
    ).scalar()
    if already:
        raise HTTPException(status_code=400, detail="该流水已红冲")

    try:
        db.execute(
            text("""
                INSERT INTO finance_cash_flow
                (flow_no, direction, account, req_id, req_no, amount, summary,
                 trans_date, status, reversal_of, source, created_by, created_by_name, created_at)
                VALUES (:no, :dir, :acc, :rid, :rno, :amt, :summary,
                        :tdate, '红冲', :rev, :source, :uid, :uname, NOW())
            """),
            {
                "no": _flow_no(db, date.today()), "dir": row["direction"], "acc": row["account"],
                "rid": row["req_id"], "rno": row["req_no"], "amt": float(_d(row["amount"])),
                "summary": (payload.remark or "红冲") + " · " + row["summary"],
                "tdate": date.today().isoformat(), "rev": flow_id, "source": row["source"],
                "uid": user.id, "uname": user.full_name or user.username,
            },
        )
        if row["req_id"]:
            req = db.get(PaymentRequest, row["req_id"])
            if req:
                _sync_req(db, req)
        db.commit()
    except Exception:
        db.rollback()
        raise

    new_row = db.execute(text("SELECT * FROM finance_cash_flow ORDER BY id DESC LIMIT 1")).mappings().first()
    return CashFlowOut(
        id=int(new_row["id"]), flow_no=new_row["flow_no"], direction=new_row["direction"],
        account=new_row["account"], req_id=new_row["req_id"], req_no=new_row["req_no"],
        amount=_d(new_row["amount"]), summary=new_row["summary"], trans_date=new_row["trans_date"],
        status=new_row["status"], reversal_of=new_row["reversal_of"], source=new_row["source"],
        created_by_name=new_row["created_by_name"], created_at=new_row["created_at"],
    )


@cash_router.delete("/{flow_id}", status_code=204, summary="删除资金流水（仅未入池未生成请款单的有效流水）")
def delete_cash_flow(flow_id: int, db: DbSession, user: CurrentUser):
    """物理删除流水。仅允许删除有效、未入池、未生成请款单的流水，避免余额/付款状态孤儿数据。"""
    row = db.execute(
        text("SELECT * FROM finance_cash_flow WHERE id = :id"), {"id": flow_id}
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="资金流水不存在")
    if row["status"] != "有效":
        raise HTTPException(status_code=400, detail="仅有效流水可删除，红冲流水不可删除")
    if row["req_id"]:
        raise HTTPException(status_code=400, detail="已生成请款申请单的流水不可删除")
    if "pool_item_id" in row.keys() and row["pool_item_id"]:
        raise HTTPException(status_code=400, detail="已入池的流水不可删除")

    try:
        db.execute(text("DELETE FROM finance_cash_flow WHERE id = :id"), {"id": flow_id})
        db.commit()
    except Exception:
        db.rollback()
        raise
    return Response(status_code=status.HTTP_204_NO_CONTENT)
