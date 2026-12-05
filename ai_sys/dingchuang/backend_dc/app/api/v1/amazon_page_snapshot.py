"""亚马逊卖家后台页面 HTML 快照 API。

- 插件入口 POST /amazon-page-snapshots：插件账号 token（或固定密钥兜底）
  鉴权，接收浏览器插件提取的整页 HTML，按 (url, content_hash) 去重入库。
- 列表/详情接口供后续分析使用，普通登录态即可。
"""

import hashlib

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, IngestUser
from app.models import User
from app.models.amazon_page_snapshot import AmazonPageSnapshot
from app.schemas.amazon_page_snapshot import (
    MAX_HTML_CHARS,
    PageSnapshotIn,
    PageSnapshotIngestResult,
    PageSnapshotOut,
)

router = APIRouter(prefix="/amazon-page-snapshots", tags=["亚马逊页面快照"])


def _content_hash(html: str) -> str:
    return hashlib.sha256(html.encode("utf-8", errors="replace")).hexdigest()[:64]


@router.post(
    "",
    response_model=PageSnapshotIngestResult,
    summary="插件提交页面 HTML 快照（自动去重）",
)
def ingest_snapshot(
    payload: PageSnapshotIn,
    db: DbSession,
    actor: IngestUser,
) -> PageSnapshotIngestResult:
    if len(payload.html) > MAX_HTML_CHARS:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"HTML 超过 {MAX_HTML_CHARS} 字符上限",
        )

    chash = _content_hash(payload.html)
    exists = (
        db.query(AmazonPageSnapshot)
        .filter(
            AmazonPageSnapshot.url == payload.url,
            AmazonPageSnapshot.content_hash == chash,
        )
        .first()
    )
    if exists:
        return PageSnapshotIngestResult(
            status="duplicate",
            message="ERP 里已有相同快照",
            snapshot=PageSnapshotOut.model_validate(exists),
        )

    row = AmazonPageSnapshot(
        url=payload.url,
        title=payload.title,
        page_type=payload.page_type,
        content_hash=chash,
        html=payload.html,
        content_size=len(payload.html),
        source="zniao-plugin",
        collected_by=payload.collected_by or None,
        collected_by_user_id=actor.id if actor else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return PageSnapshotIngestResult(
        status="saved",
        message="已保存",
        snapshot=PageSnapshotOut.model_validate(row),
    )


@router.get(
    "",
    response_model=list[PageSnapshotOut],
    summary="快照列表（不含 HTML 正文）",
)
def list_snapshots(
    db: DbSession,
    user: CurrentUser,
    page_type: str | None = Query(default=None),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
):
    q = db.query(AmazonPageSnapshot)
    if page_type:
        q = q.filter(AmazonPageSnapshot.page_type == page_type)
    return q.order_by(AmazonPageSnapshot.id.desc()).offset(offset).limit(limit).all()


@router.get(
    "/{snap_id}",
    response_model=PageSnapshotOut,
    summary="快照详情（不含 HTML 正文）",
)
def get_snapshot(snap_id: int, db: DbSession, user: CurrentUser):
    row = db.get(AmazonPageSnapshot, snap_id)
    if not row:
        raise HTTPException(status_code=404, detail="快照不存在")
    return PageSnapshotOut.model_validate(row)
