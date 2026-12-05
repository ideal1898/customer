"""亚马逊 FBA 费用采集任务队列 API。

供两方使用：
- ERP 前端：勾选 ASIN 入队(POST /batch)、看队列(GET)、失败重试(POST /retry)
- 浏览器插件：领取(POST /claim)、回写(POST /{id}/result)、停止释放(POST /release)
"""

import uuid
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession, IngestUser
from app.models.amazon_fee_quote import AmazonFeeQuote
from app.models.amazon_fee_task import LEASE_MINUTES, AmazonFeeTask
from app.schemas.amazon_fee_task import (
    TaskBatchIn,
    TaskBatchResult,
    TaskBatchSkipped,
    TaskClaimIn,
    TaskOut,
    TaskPage,
    TaskRecollectIn,
    TaskReleaseIn,
    TaskReleaseResult,
    TaskResultIn,
    TaskRetryIn,
    TaskRetryResult,
    TaskSiteStat,
    TaskSummary,
)
from app.schemas.amazon_fee_quote import FeeQuoteIn, FeeQuoteOut
from app.services.amz_fee import upsert_quote

router = APIRouter(prefix="/amazon-fee-tasks", tags=["亚马逊费用采集任务"])

# 同一自然日一个 (站点, ASIN) 最多采集次数：1 次正常 + 1 次强制
MAX_DAILY_CAPTURES = 2

# 确定性失败：重试多少次都不会成功，/retry 直接跳过。
# 【无结果】由插件 v1.14.24 写入 —— 目标商城页面明确提示「未找到商品」，
# 说明该 ASIN 在这个商城没有 FBA 报价（不是限流、不是脚本故障）。
NO_RETRY_MARKERS = ("【无结果】",)

# 除确定性失败外，同一任务最多重排这么多次，防止队列被永久空转占满。
# 偶发失败（超时 / 切档）一般 1~2 次就能恢复，10 次足够宽。
MAX_RETRY_ATTEMPTS = 10


def _retry_skip_reason(row: AmazonFeeTask) -> str:
    """返回不该重排的原因；可重排时返回空串。"""
    reason = row.fail_reason or ""
    if any(marker in reason for marker in NO_RETRY_MARKERS):
        return "商城无此商品/无 FBA 报价"
    if (row.attempts or 0) >= MAX_RETRY_ATTEMPTS:
        return f"已尝试 {row.attempts} 次（上限 {MAX_RETRY_ATTEMPTS}）"
    return ""


def _recycle_expired(db) -> int:
    """把租约超时的 running 退回 pending，返回回收条数。"""
    deadline = datetime.now() - timedelta(minutes=LEASE_MINUTES)
    rows = (
        db.query(AmazonFeeTask)
        .filter(AmazonFeeTask.status == "running", AmazonFeeTask.lease_at < deadline)
        .all()
    )
    for row in rows:
        row.status = "pending"
        row.lease_at = None
    return len(rows)


def _today_start() -> datetime:
    return datetime.combine(date.today(), time.min)


def _queue_state(
    db, sites: set[str]
) -> tuple[set[tuple[str, str]], dict[tuple[str, str], int], set[tuple[str, str]]]:
    """今天这批站点的采集状态。

    返回 (今日已采到数据的键, 今日成功采集次数, 已在队列中的键)。
    次数只统计 status=done —— 失败不计，当天失败了还能再补一次。
    """
    since = _today_start()
    captured = {
        (site, asin)
        for site, asin in db.query(AmazonFeeQuote.site, AmazonFeeQuote.asin)
        .filter(AmazonFeeQuote.site.in_(sites), AmazonFeeQuote.last_captured_at >= since)
        .distinct()
    }
    counts = {
        (site, asin): int(number)
        for site, asin, number in db.query(
            AmazonFeeTask.site, AmazonFeeTask.asin, func.count(AmazonFeeTask.id)
        )
        .filter(
            AmazonFeeTask.site.in_(sites),
            AmazonFeeTask.status == "done",
            AmazonFeeTask.finished_at >= since,
        )
        .group_by(AmazonFeeTask.site, AmazonFeeTask.asin)
        .all()
    }
    queued = {
        (site, asin)
        for site, asin in db.query(AmazonFeeTask.site, AmazonFeeTask.asin).filter(
            AmazonFeeTask.status.in_(("pending", "running")),
            AmazonFeeTask.site.in_(sites),
        )
    }
    return captured, counts, queued


def _enqueue(db, items, *, source: str, force: bool, actor: str | None) -> TaskBatchResult:
    """批量入队。

    force=False：今日已采到数据的直接跳过（竞品库勾选走这条）。
    force=True ：放宽到每日上限，用于「已采集费用」页的强制再采。
    """
    batch_id = f"B{datetime.now():%Y%m%d%H%M%S}{uuid.uuid4().hex[:4].upper()}"
    sites = {item.site for item in items}
    captured, counts, queued = _queue_state(db, sites)

    skipped: list[TaskBatchSkipped] = []
    seen: set[tuple[str, str]] = set()
    created = 0

    for item in items:
        key = (item.site, item.asin)
        if key in queued:
            skipped.append(TaskBatchSkipped(site=item.site, asin=item.asin, reason="已在队列中"))
            continue
        if key in seen:
            skipped.append(TaskBatchSkipped(site=item.site, asin=item.asin, reason="重复勾选"))
            continue
        if force:
            used = counts.get(key, 0)
            if used >= MAX_DAILY_CAPTURES:
                skipped.append(
                    TaskBatchSkipped(
                        site=item.site,
                        asin=item.asin,
                        reason=f"今日已采集 {used} 次，明天再试",
                    )
                )
                continue
        elif key in captured:
            skipped.append(TaskBatchSkipped(site=item.site, asin=item.asin, reason="今日已采集"))
            continue

        seen.add(key)
        db.add(
            AmazonFeeTask(
                site=item.site,
                asin=item.asin,
                status="pending",
                batch_id=batch_id,
                source=source,
                created_by=actor,
            )
        )
        created += 1

    db.commit()
    msg = f"已加入采集队列 {created} 条"
    if skipped:
        msg += f"，跳过 {len(skipped)} 条"
    return TaskBatchResult(batch_id=batch_id, created=created, skipped=skipped, message=msg)


@router.post("/batch", response_model=TaskBatchResult, summary="勾选 ASIN 入队")
def create_batch(payload: TaskBatchIn, db: DbSession, user: CurrentUser):
    return _enqueue(
        db,
        payload.items,
        source=payload.source,
        force=False,
        actor=user.username if user else None,
    )


@router.post("/recollect", response_model=TaskBatchResult, summary="强制再采一次")
def recollect(payload: TaskRecollectIn, db: DbSession, user: CurrentUser):
    """「已采集费用」页专用：今天采过但数据不准，再采一次。

    同一自然日同一个 ASIN 最多两次（1 次正常 + 1 次强制），失败不计次数。
    """
    return _enqueue(
        db,
        payload.items,
        source="force",
        force=True,
        actor=user.username if user else None,
    )


@router.post("/claim", response_model=list[TaskOut], summary="插件领取待采集任务")
def claim(payload: TaskClaimIn, db: DbSession, actor: IngestUser):
    recycled = _recycle_expired(db)
    if recycled:
        db.commit()

    q = db.query(AmazonFeeTask).filter(AmazonFeeTask.status == "pending")
    if payload.site:
        q = q.filter(AmazonFeeTask.site == payload.site)
    # 先按国家分组、再按入队顺序：同一国家的任务一定连在一起领
    tasks = (
        q.order_by(AmazonFeeTask.site.asc(), AmazonFeeTask.id.asc())
        .limit(payload.limit)
        .with_for_update(skip_locked=True)
        .all()
    )

    now = datetime.now()
    for task in tasks:
        task.status = "running"
        task.attempts = (task.attempts or 0) + 1
        task.lease_at = now
        task.fail_reason = None
    db.commit()
    return [TaskOut.model_validate(t) for t in tasks]


@router.post("/{task_id}/result", summary="插件回写采集结果")
def submit_result(task_id: int, payload: TaskResultIn, db: DbSession, actor: IngestUser):
    task = db.get(AmazonFeeTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")

    now = datetime.now()
    task.lease_at = None

    # 兼容两种写法：quotes（双档一次提交）与 quote（单档）
    quotes_in: list[FeeQuoteIn] = list(payload.quotes or [])
    if payload.quote is not None:
        quotes_in.append(payload.quote)

    # 以队列里的 site/asin 为准，防止插件手上拿的是老任务
    for qi in quotes_in:
        qi.site = task.site
        qi.asin = task.asin

    seasons = [q.season_code for q in quotes_in]
    if len(seasons) != len(set(seasons)):
        raise HTTPException(status_code=422, detail="同一个任务提交了两条相同淡旺季档位的数据")

    # 逐档入库：某档失败不影响已采到的档（换季重算常有一档取不到值）
    saved: list[FeeQuoteOut] = []
    upsert_state = ""
    upsert_error = ""
    for qi in quotes_in:
        try:
            upsert_state, quote = upsert_quote(db, qi)
            saved.append(FeeQuoteOut.model_validate(quote))
        except ValueError as exc:
            upsert_error = str(exc)[:200]
            break

    if not payload.ok:
        task.status = "failed"
        task.finished_at = now
        task.fail_reason = (payload.error or "采集失败")[:200]
        db.commit()
        return {
            "ok": False,
            "task": TaskOut.model_validate(task).model_dump(),
            "saved": [q.model_dump(mode="json") for q in saved],
        }

    if upsert_error:
        task.status = "failed"
        task.finished_at = now
        task.fail_reason = upsert_error
        db.commit()
        return {
            "ok": False,
            "error": upsert_error,
            "saved": [q.model_dump(mode="json") for q in saved],
        }

    if not saved:
        raise HTTPException(status_code=422, detail="成功回写必须带 quote / quotes 数据")

    task.status = "done"
    task.quote_id = saved[-1].id
    task.finished_at = now
    task.fail_reason = None
    db.commit()
    return {
        "ok": True,
        "status": upsert_state,
        "quote": saved[-1].model_dump(mode="json"),
        "quotes": [q.model_dump(mode="json") for q in saved],
        "seasons": seasons,
    }


@router.post("/retry", response_model=TaskRetryResult, summary="失败任务重新入队")
def retry(payload: TaskRetryIn, db: DbSession, user: CurrentUser):
    q = db.query(AmazonFeeTask)
    if payload.all_failed:
        q = q.filter(AmazonFeeTask.status == "failed")
    else:
        if not payload.task_ids and not payload.batch_id:
            raise HTTPException(status_code=422, detail="请指定 task_ids / batch_id，或置 all_failed=true")
        if payload.task_ids:
            q = q.filter(AmazonFeeTask.id.in_(payload.task_ids))
        if payload.batch_id:
            q = q.filter(AmazonFeeTask.batch_id == payload.batch_id, AmazonFeeTask.status == "failed")

    rows = q.all()
    if not rows:
        return TaskRetryResult(reset=0, message="没有需要重试的任务")

    # 无 FBA 报价 / 已重试太多次的任务跳过，不再放回队列空转。
    # 跳过原因通过 message 返回，ERP 前端「重试失败任务」的提示里能直接看到。
    reset_rows: list[AmazonFeeTask] = []
    skipped: dict[str, int] = {}
    for row in rows:
        why = _retry_skip_reason(row)
        if why:
            skipped[why] = skipped.get(why, 0) + 1
            continue
        row.status = "pending"
        row.fail_reason = None
        row.lease_at = None
        row.finished_at = None
        row.source = "retry"
        reset_rows.append(row)
    db.commit()

    detail = "；".join(f"{why} {n} 条" for why, n in skipped.items())
    if not reset_rows:
        return TaskRetryResult(reset=0, message=f"全部跳过，不可重试（{detail}）")
    msg = f"已重排 {len(reset_rows)} 条"
    if skipped:
        msg += f"；跳过 {sum(skipped.values())} 条（{detail}）"
    return TaskRetryResult(reset=len(reset_rows), message=msg)


@router.post("/release", response_model=TaskReleaseResult, summary="插件停止时释放手上的任务")
def release(payload: TaskReleaseIn, db: DbSession, actor: IngestUser):
    q = db.query(AmazonFeeTask).filter(AmazonFeeTask.status == "running")
    if payload.task_ids:
        q = q.filter(AmazonFeeTask.id.in_(payload.task_ids))
    if payload.site:
        q = q.filter(AmazonFeeTask.site == payload.site.upper())

    rows = q.all()
    for row in rows:
        row.status = "pending"
        row.lease_at = None
    db.commit()
    return TaskReleaseResult(released=len(rows))


@router.get("/summary", response_model=TaskSummary, summary="队列统计（按状态与站点）")
def summary(db: DbSession, user: CurrentUser):
    stat: TaskSummary = TaskSummary()
    rows = (
        db.query(AmazonFeeTask.site, AmazonFeeTask.status, func.count(AmazonFeeTask.id))
        .group_by(AmazonFeeTask.site, AmazonFeeTask.status)
        .all()
    )
    # 只累加 schema 已声明的状态，避免库里出现新状态时整个统计接口 500
    known = set(TaskSummary.model_fields) - {"sites"}
    by_site: dict[str, TaskSiteStat] = {}
    for site, status, count in rows:
        if status not in known:
            continue
        setattr(stat, status, getattr(stat, status) + count)
        item = by_site.setdefault(site, TaskSiteStat(site=site))
        setattr(item, status, count)
    stat.sites = sorted(by_site.values(), key=lambda s: s.site)
    return stat


@router.get("", response_model=TaskPage, summary="采集队列列表（分页）")
def list_tasks(
    db: DbSession,
    user: CurrentUser,
    status: str | None = Query(default=None, description="pending/running/done/failed/canceled，可逗号分隔多个，如 pending,running；空=全部"),
    site: str | None = Query(default=None),
    keyword: str | None = Query(default=None, description="ASIN 模糊匹配"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
):
    _recycle_expired(db)
    db.commit()

    q = db.query(AmazonFeeTask)
    if status:
        # 支持逗号分隔多状态（如 pending,running），采集队列页签只看待采/进行中
        codes = [s.strip() for s in status.split(",") if s.strip()]
        if len(codes) == 1:
            q = q.filter(AmazonFeeTask.status == codes[0])
        elif codes:
            q = q.filter(AmazonFeeTask.status.in_(codes))
    if site:
        q = q.filter(AmazonFeeTask.site == site.upper())
    if keyword:
        kw = f"%{keyword.strip().upper()}%"
        q = q.filter(func.upper(AmazonFeeTask.asin).like(kw))

    total = q.count()
    rows = (
        q.order_by(AmazonFeeTask.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return TaskPage(total=total, items=[TaskOut.model_validate(r) for r in rows])
