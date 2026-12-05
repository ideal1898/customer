"""亚马逊 BSR 链接采集 API（浏览器插件入口）。

只保留插件在用的三个接口，全部围绕主表 `amz_bsr_link`（项目 × 站点口径）：

- `POST /login`：ERP 账号换长效 token；
- `POST /config`：站点 + 类目路径 + 链接直接 upsert 主表，可顺带绑新品项目；
- `GET /plugin/category-spec`：插件面板打开时回显这条类目在 ERP 的现状。

历史说明：原「待认领队列」表 `amz_browse_node_bsr` 已下线（写入方只剩审计记录、
ERP 侧没有任何页面读取），连带的 `POST /amazon-bsr-links` 入队接口、
列表/认领/忽略/删除接口一并移除。
"""

from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import DbSession, IngestUser
from app.core.config import settings
from app.core.security import create_access_token, verify_password
from app.models import User
from app.models.amz_project_node import NODE_LIST_TYPES, AmazonProjectNode
from app.models.new_product import NewProductProject
from app.schemas.amazon_bsr_link import (
    BsrCategorySpecOut,
    BsrConfigIn,
    BsrConfigItemResult,
    BsrConfigResult,
    BsrPluginLoginIn,
    BsrPluginLoginOut,
)
from app.services.sellersprite import MARKET_INFO

router = APIRouter(prefix="/amazon-bsr-links", tags=["亚马逊类目"])

# 域名 → 站点代码。MARKET_INFO 里 amazon.co.uk 同时挂了 UK 和 GB，
# 用 setdefault 保留先出现的 UK，避免同一域名两个代码。
# 其它模块（amazon_project_node）按域名反推站点码时复用这份映射。
HOST_TO_MARKET: dict[str, str] = {}
for _code, (_host, _currency) in MARKET_INFO.items():
    HOST_TO_MARKET.setdefault(_host, _code)



# ---------------- 插件入口 ----------------

@router.post(
    "/login",
    response_model=BsrPluginLoginOut,
    summary="插件登录：用 ERP 账号换长效 token",
)
def plugin_login(payload: BsrPluginLoginIn, db: DbSession) -> BsrPluginLoginOut:
    """插件没有浏览器登录态，用账号密码换一个长效 token。

    token 与 ERP 登录态同源（同一个 SECRET_KEY），有效期单独按
    BSR_PLUGIN_TOKEN_DAYS 签发，避免每天都要在插件里重新登录。
    """
    username = (payload.username or "").strip()
    user = db.query(User).filter(User.username == username).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号或密码不正确")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已被禁用")

    days = max(1, int(settings.BSR_PLUGIN_TOKEN_DAYS or 30))
    token = create_access_token(str(user.id), expires_delta=timedelta(days=days))
    return BsrPluginLoginOut(
        token=token,
        expires_in=days * 86400,
        username=user.username,
        display_name=user.full_name,
    )


def _project_path_of(db: Session, project: NewProductProject | None) -> str | None:
    """项目的展示路径：子级带上父级名，两级结构只有这一种拼法。"""
    if project is None:
        return None
    if project.parent_id:
        parent = db.get(NewProductProject, project.parent_id)
        if parent is not None and parent.id != project.id:
            return f"{parent.name} / {project.name}"
    return project.name


def _cat_levels(path: str | None) -> list[str]:
    return [p.strip() for p in (path or "").split(":") if p.strip()]


@router.post(
    "/config",
    response_model=BsrConfigResult,
    summary="插件直接写入类目链接主表（站点 + 末级类目/全路径 + 新品项目）",
)
def config_links(payload: BsrConfigIn, db: DbSession, actor: IngestUser) -> BsrConfigResult:
    """插件把「站点 + 类目 → 榜单链接」直接写进 amz_bsr_link。

    - 按 (项目, 站点, 榜单类型) upsert，重复提交只刷新，不产生重复行；
    - 路径允许留空：只填末级类目时按「末级类目」当路径归档，path_source 记 name-only，
      之后补全路径时按 node_id 找回同一行改路径，不会多出一行；
    - project_id 只在 bind_project=true 时改写（插件面板带了项目下拉才传 true），
      老流程（popup 只写路径）不会误清掉已有归属；
    - 没绑到末级项目的链接不再入任何队列，直接返回 pending 提示。
    """
    result = BsrConfigResult()
    who = ""
    if actor is not None:
        who = (actor.full_name or actor.username or "").strip()[:64]
    who = who or ""

    for item in payload.items:
        market = (item.market or "").strip().upper()
        levels = _cat_levels(item.category_path)
        name = (item.category_name or "").strip()[:120]
        if not levels and name:
            levels = [name]
        path = ":".join(levels)
        url = (item.url or "").strip()[:500]
        list_type = (item.list_type or "bsr").strip().lower()
        if list_type not in NODE_LIST_TYPES:
            list_type = "bsr"

        if market not in MARKET_INFO or not path or not url:
            result.invalid += 1
            result.items.append(
                BsrConfigItemResult(
                    market=market,
                    category_path=path,
                    status="invalid",
                    reason="站点、末级类目、链接三者不能为空，且站点必须是已知站点",
                )
            )
            continue

        node_id = (item.node_id or "").strip()[:32] or None

        project: NewProductProject | None = None
        if item.project_id:
            project = db.get(NewProductProject, int(item.project_id))
            if project is None:
                result.invalid += 1
                result.items.append(
                    BsrConfigItemResult(
                        market=market,
                        category_path=path,
                        status="invalid",
                        node_id=node_id,
                        reason=f"新品项目 #{item.project_id} 不存在或已删除",
                    )
                )
                continue
        project_path = _project_path_of(db, project)

        # 项目归属：面板带 project_id 优先；没带时按 站点+节点 从主表找回既有归属
        main_project_id = project.id if project is not None else None
        if main_project_id is None and node_id:
            prev = (
                db.query(AmazonProjectNode)
                .filter(
                    AmazonProjectNode.market == market,
                    AmazonProjectNode.node_id == node_id,
                )
                .first()
            )
            if prev is not None:
                main_project_id = prev.project_id

        main_project = (
            db.get(NewProductProject, int(main_project_id)) if main_project_id else None
        )
        # 新口径只允许末级项目挂链接，父级跳过主表写入
        has_children = (
            main_project is not None
            and db.query(NewProductProject.id)
            .filter(NewProductProject.parent_id == main_project.id)
            .first()
            is not None
        )

        pn = None
        if main_project is not None and not has_children:
            pn = (
                db.query(AmazonProjectNode)
                .filter(
                    AmazonProjectNode.project_id == main_project.id,
                    AmazonProjectNode.market == market,
                    AmazonProjectNode.list_type == list_type,
                )
                .one_or_none()
            )
            if pn is None:
                pn = AmazonProjectNode(
                    project_id=main_project.id,
                    market=market,
                    list_type=list_type,
                    url=url,
                )
                db.add(pn)
                status_ = "created"
                result.created += 1
            elif pn.url == url and (pn.node_id or None) == node_id:
                status_ = "unchanged"
                result.unchanged += 1
            else:
                status_ = "updated"
                result.updated += 1
            pn.url = url
            pn.node_id = node_id
            pn.category_path = path or None
            pn.category_name = (name or (levels[-1] if levels else ""))[:255] or None
            pn.path_source = (item.path_source or "").strip()[:16] or pn.path_source
            pn.path_lang = (item.path_lang or "").strip()[:8] or pn.path_lang
            # 精准类目：插件明确选了才改，不传保持原值
            if item.is_precise is not None:
                pn.is_precise = bool(item.is_precise)
            pn.updated_by = who or "插件采集"
        else:
            # 没绑定末级项目：主表挂不了，队列已下线，只回提示
            status_ = "pending"

        result.items.append(
            BsrConfigItemResult(
                market=market,
                category_path=path,
                status=status_,
                node_id=node_id,
                project_id=main_project_id if pn is not None else None,
                project_path=_project_path_of(db, main_project if pn is not None else None),
                path_levels=len(levels),
                is_precise=bool(pn.is_precise) if pn is not None else False,
                reason=None if pn is not None else "未绑定末级项目，链接未落库（待认领队列已下线）",
            )
        )

    db.commit()
    return result


@router.get(
    "/plugin/category-spec",
    response_model=BsrCategorySpecOut,
    summary="插件回显：这条类目在 ERP 里是否已有、挂在哪个项目",
)
def plugin_category_spec(
    db: DbSession,
    actor: IngestUser,
    market: str = Query(description="站点代码"),
    category_path: str | None = Query(default=None, description="类目路径（冒号分隔）"),
    node_id: str | None = Query(default=None, description="节点 id，路径不确定时按它找"),
) -> BsrCategorySpecOut:
    code = (market or "").strip().upper()
    path = ":".join(_cat_levels(category_path))
    node = (node_id or "").strip()[:32]
    out = BsrCategorySpecOut(found=False, market=code)

    if code not in MARKET_INFO:
        return out

    row = None
    if node:
        row = (
            db.query(AmazonProjectNode)
            .filter(
                AmazonProjectNode.market == code,
                AmazonProjectNode.node_id == node,
            )
            .first()
        )
    if row is None and path:
        row = (
            db.query(AmazonProjectNode)
            .filter(
                AmazonProjectNode.market == code,
                AmazonProjectNode.category_path == path,
            )
            .first()
        )
    if row is None:
        return out

    project = db.get(NewProductProject, row.project_id) if row.project_id else None
    out.found = True
    out.category_path = row.category_path
    out.category_name = row.category_name
    out.node_id = row.node_id
    out.url = row.url
    out.path_source = row.path_source
    out.path_lang = row.path_lang
    out.path_levels = len(_cat_levels(row.category_path))
    out.project_id = row.project_id
    out.project_path = _project_path_of(db, project)
    out.is_precise = bool(row.is_precise)
    out.updated_at = row.updated_at
    return out
