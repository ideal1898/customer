"""亚马逊类目 API（按项目末级）：末级项目 × 站点 → 榜单链接。

为什么这么改（对照旧接口 /amazon-categories）：

- 旧口径按 (market, category_path) 平铺，路径是导入文件里的原始字符串：
  19 个站点 19 种语言、一个项目一个站点最多散成 6 条、还混进 JSON 脏串，
  线上实测链接 0 条，说明这个维度人维护不下去。
- 新口径以「末级项目」为主线（末级 = 没有子项目的项目），
  一个项目一个站点可以有多个类目：唯一键 (项目, 站点, 节点, 榜单类型)，
  类目身份靠 node_id，类目路径只作展示与下游匹配用。
- 旧口径（amz_browse_node）与插件待认领队列（amz_browse_node_bsr）均已下线，
  链接统一只读本表（amz_bsr_link），不再有新旧兜底逻辑。
"""

import time
from collections import Counter, defaultdict
from io import BytesIO
from urllib.parse import quote, urlparse

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import and_, func

from app.api.deps import CurrentUser, DbSession, IngestUser
from app.api.v1.amazon_category import parse_node, split_path
from app.models.amz_project_node import NODE_LIST_TYPE_BSR, AmazonProjectNode
from app.models.market_region import MarketRegion
from app.models.new_product import NewProductProject
from app.models.tool_data import SellerspriteAsinCategory, SellerspriteProduct
from app.schemas.amazon_project_node import (
    CategoryPathCandidate,
    ProjectAutoMatchIn,
    ProjectAutoMatchItem,
    ProjectAutoMatchResult,
    ProjectBrief,
    ProjectDetailOut,
    ProjectGroupOut,
    ProjectLeafStat,
    NodeLookupOut,
    NodeOwnerOut,
    ProjectNodeItem,
    ProjectNodeItemResult,
    ProjectNodeSaveIn,
    ProjectNodeSaveResult,
    ProjectSiteOut,
    ProjectSiteLinkOut,
    ProjectTreeOut,
    UnassignedOut,
    UnassignedRow,
    MarketsOut,
    MarketMetaOut,
)
from app.services.amazon_category_fetch import resolve as resolve_category_node
from app.services.sellersprite import build_market_home_url

router = APIRouter(prefix="/amazon-categories", tags=["亚马逊类目"])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# ---------------- 基础工具 ----------------

def is_dirty_path(path: str | None) -> bool:
    """卖家精灵偶发把单元格导出成 JSON 串，这种不是类目路径。"""
    return bool(path) and str(path).strip().startswith("{")


def _clean_path(path: str | None) -> str:
    return (path or "").strip()


def _latest_snapshot(db: DbSession):
    """每个 (站点, ASIN) 的最新快照日期，避免多次导入重复计数。"""
    product = SellerspriteProduct
    return (
        db.query(
            product.market.label("market"),
            product.asin.label("asin"),
            func.max(product.created_at).label("snap_date"),
        )
        .group_by(product.market, product.asin)
        .subquery()
    )


def _site_map(
    db: DbSession, project_ids: list[int] | None = None
) -> dict[tuple[int, str], dict]:
    """聚合「项目 × 站点」：ASIN 数、最佳 BSR、类目路径出现次数。"""
    product = SellerspriteProduct
    category = SellerspriteAsinCategory
    latest = _latest_snapshot(db)
    query = (
        db.query(
            category.category_id,
            category.market,
            product.category_path,
            product.category_small_bsr,
        )
        .join(product, and_(product.market == category.market, product.asin == category.asin))
        .join(
            latest,
            and_(
                latest.c.market == product.market,
                latest.c.asin == product.asin,
                latest.c.snap_date == product.created_at,
            ),
        )
        .filter(category.category_id.isnot(None))
    )
    if project_ids:
        query = query.filter(category.category_id.in_(project_ids))

    result: dict[tuple[int, str], dict] = {}
    for project_id, market, path, bsr in query.all():
        key = (project_id, market)
        cell = result.get(key)
        if cell is None:
            cell = result[key] = {"paths": Counter(), "asin": 0, "bsr": None}
        cell["asin"] += 1
        if bsr is not None and (cell["bsr"] is None or bsr < cell["bsr"]):
            cell["bsr"] = bsr
        path = _clean_path(path)
        if path:
            cell["paths"][path] += 1
    return result


def _candidates(cell: dict) -> list[tuple[str, int]]:
    return sorted(cell["paths"].items(), key=lambda kv: (-kv[1], kv[0]))


def _main_path(cell: dict) -> str | None:
    """参考路径：ASIN 最多的那条非脏路径。"""
    for path, _ in _candidates(cell):
        if not is_dirty_path(path):
            return path
    return None


def _market_of_url(url: str) -> str | None:
    """从榜单链接域名反推站点码（amazon.ca → CA）；非亚马逊域名返回 None。"""
    # 延迟导入：避免把 bsr_link 路由模块的整条依赖链提到本模块加载期
    from app.api.v1.amazon_bsr_link import HOST_TO_MARKET

    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return None
    if host.startswith("www."):
        host = host[4:]
    return HOST_TO_MARKET.get(host)


def _effective_market(url: str, market: str | None) -> str:
    """落库站点以链接域名为准（amazon.ca → CA）；域名认不出时才用请求里传的站点。"""
    return _market_of_url(url) or (market or "").strip().upper()


def _project_children(db: DbSession) -> tuple[dict[int, NewProductProject], dict[int, list[int]]]:
    projects = (
        db.query(NewProductProject)
        .order_by(NewProductProject.sort, NewProductProject.id)
        .all()
    )
    by_id = {p.id: p for p in projects}
    children: dict[int, list[int]] = defaultdict(list)
    for project in projects:
        if project.parent_id and project.parent_id in by_id:
            children[project.parent_id].append(project.id)
    return by_id, children


def _all_leaf_ids(by_id, children) -> list[int]:
    """所有没有子项目的节点（递归，兼容以后做三级）。"""
    leaves: list[int] = []
    for pid in by_id:
        if not children.get(pid):
            leaves.append(pid)
    return leaves


def _descendant_leaves(pid: int, children: dict[int, list[int]]) -> list[int]:
    if not children.get(pid):
        return [pid]
    out: list[int] = []
    for child in children[pid]:
        out.extend(_descendant_leaves(child, children))
    return out


def _link_map(
    db: DbSession, list_type: str = NODE_LIST_TYPE_BSR
) -> dict[tuple[int, str], list[AmazonProjectNode]]:
    """(项目, 站点) → 该类目下的多条链接（一个站点可以有多个类目）。"""
    rows = db.query(AmazonProjectNode).filter(AmazonProjectNode.list_type == list_type).all()
    out: dict[tuple[int, str], list[AmazonProjectNode]] = {}
    for row in sorted(rows, key=lambda r: r.id):
        out.setdefault((row.project_id, row.market), []).append(row)
    return out


def _primary_link(
    rows: list[AmazonProjectNode] | None, main_path: str | None = None
) -> AmazonProjectNode | None:
    """站点下多条类目时挑一条作门面：优先路径与 ASIN 众数同名，其次最早建的。"""
    if not rows:
        return None
    leaf = split_path(main_path)[-1].strip().lower() if main_path else ""
    if leaf:
        for row in rows:
            row_leaf = split_path(row.category_path or "")[-1].strip().lower()
            if row_leaf and row_leaf == leaf:
                return row
    for row in rows:
        if row.url:
            return row
    return rows[0]


def project_link_map(
    db: DbSession, pairs: list[tuple[int | None, str | None]]
) -> dict[tuple[int, str], list[tuple[str, str]]]:
    """批量取 (项目, 站点) → [(类目路径, 榜单链接)]，供商品查询等下游回填。

    一个项目在一个站点可以有多个类目，所以返回列表，由 pick_category_link 按
    ASIN 自己的类目路径挑一条。
    """
    keys = {(pid, market) for pid, market in pairs if pid and market}
    if not keys:
        return {}
    project_ids = {pid for pid, _ in keys}
    rows = (
        db.query(AmazonProjectNode)
        .filter(AmazonProjectNode.project_id.in_(project_ids))
        .all()
    )
    out: dict[tuple[int, str], list[tuple[str, str]]] = {}
    # 精准类目优先：下游按 ASIN 路径挑不到时，兜底拿到的就是精准类目那条
    for row in sorted(rows, key=lambda r: (0 if r.is_precise else 1, r.id)):
        key = (row.project_id, row.market)
        if row.url and key in keys:
            out.setdefault(key, []).append((row.category_path or "", row.url))
    return out


def pick_category_link(
    options: list[tuple[str, str]] | None, asin_path: str | None
) -> str | None:
    """按 ASIN 的类目路径挑榜单链接：末级同名 → 路径后缀包含 → 站点第一条（主类目）。"""
    if not options:
        return None
    leaf_parts = split_path(asin_path or "")
    leaf = leaf_parts[-1].strip().lower() if leaf_parts else ""
    if leaf:
        for path, url in options:
            path_parts = split_path(path)
            if path_parts and path_parts[-1].strip().lower() == leaf:
                return url
        norm = (asin_path or "").strip().lower()
        for path, url in options:
            candidate = (path or "").strip().lower()
            if candidate and (norm.endswith(candidate) or candidate.endswith(norm)):
                return url
    return options[0][1]


def _unassigned_count(db: DbSession) -> int:
    product = SellerspriteProduct
    category = SellerspriteAsinCategory
    latest = _latest_snapshot(db)
    return (
        db.query(func.count())
        .select_from(product)
        .join(
            latest,
            and_(
                latest.c.market == product.market,
                latest.c.asin == product.asin,
                latest.c.snap_date == product.created_at,
            ),
        )
        .outerjoin(
            category,
            and_(category.market == product.market, category.asin == product.asin),
        )
        .filter(category.id.is_(None))
        .scalar()
        or 0
    )


# ---------------- 项目树 ----------------

@router.get("/markets", response_model=MarketsOut, summary="站点维表：站组 + 国家中文名（供过滤页签）")
def market_meta(db: DbSession, user: CurrentUser) -> MarketsOut:
    """组间顺序按各组最小 id（与维表初始数据灌入顺序一致），组内按 sort。"""
    group_order = {
        name: idx
        for idx, (name,) in enumerate(
            db.query(MarketRegion.region_name)
            .filter(MarketRegion.is_active.is_(True))
            .group_by(MarketRegion.region_name)
            .order_by(func.min(MarketRegion.id))
            .all()
        )
    }
    rows = (
        db.query(MarketRegion)
        .filter(MarketRegion.is_active.is_(True))
        .order_by(MarketRegion.market)
        .all()
    )
    regions: list[str] = []
    metas: list[MarketMetaOut] = []
    for r in sorted(
        rows,
        key=lambda r: (group_order.get(r.region_name, 99), r.sort, r.market),
    ):
        if r.region_name not in regions:
            regions.append(r.region_name)
        metas.append(
            MarketMetaOut(
                market=r.market,
                country_cn=r.country_cn,
                region_name=r.region_name,
                currency=r.currency,
                home_url=build_market_home_url(r.market),
                sort=r.sort,
            )
        )
    return MarketsOut(regions=regions, markets=metas)


@router.get("/tree", response_model=ProjectTreeOut, summary="项目树 + 末级项目链接进度")
def project_tree(db: DbSession, user: CurrentUser) -> ProjectTreeOut:
    by_id, children = _project_children(db)
    leaves = _all_leaf_ids(by_id, children)
    site_map = _site_map(db, leaves)
    links = _link_map(db)

    stats: dict[int, ProjectLeafStat] = {}
    for pid in leaves:
        project = by_id[pid]
        markets = {market for (proj, market) in site_map if proj == pid}
        asin_total = 0
        path_total = 0
        for market in markets:
            cell = site_map[(pid, market)]
            asin_total += cell["asin"]
            path_total += len(cell["paths"])
        filled = sum(
            1
            for market in markets
            if any(row.url for row in links.get((pid, market), []))
        )
        filled_markets = [
            market
            for market in markets
            if any(row.url for row in links.get((pid, market), []))
        ]
        stats[pid] = ProjectLeafStat(
            id=pid,
            name=project.name,
            status=project.status,
            site_count=len(markets),
            filled_count=filled,
            asin_count=asin_total,
            path_count=path_total,
            markets=sorted(markets),
            filled_markets=sorted(filled_markets),
        )

    groups: list[ProjectGroupOut] = []
    for project in by_id.values():
        if project.parent_id and project.parent_id in by_id:
            continue
        group_leaves = [
            stats[pid] for pid in _descendant_leaves(project.id, children) if pid in stats
        ]
        group_markets = {m for leaf in group_leaves for m in leaf.markets}
        group_filled = {m for leaf in group_leaves for m in leaf.filled_markets}
        groups.append(
            ProjectGroupOut(
                id=project.id,
                name=project.name,
                status=project.status,
                leaves=group_leaves,
                site_count=sum(leaf.site_count for leaf in group_leaves),
                filled_count=sum(leaf.filled_count for leaf in group_leaves),
                asin_count=sum(leaf.asin_count for leaf in group_leaves),
                markets=sorted(group_markets),
                filled_markets=sorted(group_filled),
            )
        )

    return ProjectTreeOut(
        leaf_total=len(stats),
        site_total=sum(s.site_count for s in stats.values()),
        filled_total=sum(s.filled_count for s in stats.values()),
        asin_total=sum(s.asin_count for s in stats.values()),
        unassigned_asin=_unassigned_count(db),
        groups=groups,
    )


# ---------------- 项目详情（站点明细） ----------------

def _build_sites(
    db: DbSession,
    project_id: int,
    children: dict[int, list[int]],
    site_map: dict[tuple[int, str], dict],
    links: dict[tuple[int, str], AmazonProjectNode],
) -> list[ProjectSiteOut]:
    """末级项目直接用；父级项目把子级的站点合并（ASIN 相加、BSR 取最小）。"""
    targets = _descendant_leaves(project_id, children)
    merged: dict[str, dict] = {}
    for pid in targets:
        for (proj, market), cell in site_map.items():
            if proj != pid:
                continue
            bucket = merged.setdefault(market, {"paths": Counter(), "asin": 0, "bsr": None})
            bucket["asin"] += cell["asin"]
            if cell["bsr"] is not None and (
                bucket["bsr"] is None or cell["bsr"] < bucket["bsr"]
            ):
                bucket["bsr"] = cell["bsr"]
            bucket["paths"].update(cell["paths"])

    sites: list[ProjectSiteOut] = []

    # 插件采集过、但项目下还没有 ASIN 快照的站点也要列出来，
    # 否则刚采完的新项目/新站点在详情页里看不到自己填的链接。
    for (proj, market), _rows in links.items():
        if proj != project_id or market in merged:
            continue
        merged[market] = {"paths": Counter(), "asin": 0, "bsr": None}

    for market, cell in merged.items():
        candidates = _candidates(cell)
        main = _main_path(cell)
        rows = links.get((project_id, market), [])
        # 父级项目本身不存链接，取末级里任一有链接的做展示（只读参考）
        if not rows and len(targets) > 1:
            for pid in targets:
                if links.get((pid, market)):
                    rows = links[(pid, market)]
                    break
        link = _primary_link(rows, main)
        # 插件采到的现场路径优先，没采过才用 ASIN 众数
        shown_path = (link.category_path if link and link.category_path else main)
        levels = split_path(shown_path) if shown_path else []
        sites.append(
            ProjectSiteOut(
                market=market,
                category_path=shown_path,
                levels=levels,
                category_small=(
                    (link.category_name if link and link.category_name else None)
                    or (levels[-1] if levels else None)
                ),
                category_name=link.category_name if link else None,
                path_source=link.path_source if link else None,
                asin_count=cell["asin"],
                best_bsr=cell["bsr"],
                candidates=[
                    CategoryPathCandidate(path=path, asin_count=count, dirty=is_dirty_path(path))
                    for path, count in candidates
                ],
                url=link.url if link else None,
                node_id=link.node_id if link else None,
                updated_at=link.updated_at if link else None,
                updated_by=link.updated_by if link else None,
                links=[
                    ProjectSiteLinkOut(
                        node_id=row.node_id,
                        url=row.url,
                        category_name=row.category_name,
                        category_path=row.category_path,
                        path_source=row.path_source,
                        path_lang=row.path_lang,
                        is_precise=bool(row.is_precise),
                        updated_at=row.updated_at,
                        updated_by=row.updated_by,
                    )
                    for row in rows
                    if row.url
                ],
                link_count=sum(1 for row in rows if row.url),
            )
        )
    sites.sort(key=lambda s: (-s.asin_count, s.market))
    return sites


@router.get(
    "/projects/{project_id}",
    response_model=ProjectDetailOut,
    summary="某个项目的站点明细（含类目路径候选）",
)
def project_detail(project_id: int, db: DbSession, user: CurrentUser) -> ProjectDetailOut:
    by_id, children = _project_children(db)
    project = by_id.get(project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="项目不存在")

    targets = _descendant_leaves(project_id, children)
    site_map = _site_map(db, targets)
    links = _link_map(db)
    sites = _build_sites(db, project_id, children, site_map, links)
    parent = by_id.get(project.parent_id) if project.parent_id else None

    return ProjectDetailOut(
        project=ProjectBrief(
            id=project.id,
            name=project.name,
            parent_id=project.parent_id,
            parent_name=parent.name if parent else None,
            status=project.status,
            is_leaf=not children.get(project_id),
        ),
        site_count=len(sites),
        filled_count=sum(1 for s in sites if s.link_count),
        link_count=sum(s.link_count for s in sites),
        asin_count=sum(s.asin_count for s in sites),
        candidate_count=sum(len(s.candidates) for s in sites),
        sites=sites,
    )


# ---------------- 保存链接 ----------------

@router.put("/project-nodes", response_model=ProjectNodeSaveResult, summary="保存项目榜单链接")
def save_project_nodes(
    payload: ProjectNodeSaveIn, db: DbSession, user: IngestUser
) -> ProjectNodeSaveResult:
    """保存末级项目 × 站点的榜单链接。

    网页端只传 url；浏览器插件还会带上从榜单页读到的 node_id / 类目名 / 类目路径，
    这些字段优先于「ASIN 众数」推断，重复提交同一份内容返回 unchanged。
    """
    result = ProjectNodeSaveResult()
    who = (user.full_name or user.username) if user else "插件采集"
    by_id, children = _project_children(db)

    project_ids = {item.project_id for item in payload.items if item.project_id}
    site_map = _site_map(db, sorted(project_ids)) if project_ids else {}

    def _fail(index: int, item: ProjectNodeItem, market: str, reason: str) -> None:
        result.errors.append(f"第 {index} 行：{reason}")
        result.items.append(
            ProjectNodeItemResult(
                project_id=item.project_id,
                market=market,
                list_type=(item.list_type or NODE_LIST_TYPE_BSR).strip().lower(),
                status="invalid",
                reason=reason,
            )
        )

    # 同一批里可能重复传同一个 (项目, 站点, 节点)：先按请求内缓存去重，避免撞唯一键
    wanted: set[tuple[int, str, str, str]] = set()
    for item in payload.items:
        item_url = (item.url or "").strip()
        if not item.project_id or not (item_url or item.market):
            continue
        wanted.add(
            (
                item.project_id,
                _effective_market(item_url, item.market),
                (item.node_id or "").strip() or (parse_node(item_url) or ""),
                (item.list_type or NODE_LIST_TYPE_BSR).strip().lower(),
            )
        )
    cache: dict[tuple[int, str, str, str], AmazonProjectNode] = {}
    if project_ids:
        for row in (
            db.query(AmazonProjectNode)
            .filter(AmazonProjectNode.project_id.in_(project_ids))
            .all()
        ):
            key = (row.project_id, row.market, row.node_id, row.list_type)
            if key in wanted:
                cache[key] = row

    for index, item in enumerate(payload.items, start=1):
        url = (item.url or "").strip()
        # 站点认链接不认参数：插件把 amazon.ca 的链接传成 US 也一律记 CA
        market = _effective_market(url, item.market)
        # 类目身份靠 node：同一项目同一站点可以有多个类目
        node = (item.node_id or "").strip() or (parse_node(url) or "")
        project_id = item.project_id
        if not project_id or not market:
            _fail(index, item, market, "项目或站点为空")
            continue
        if not node:
            _fail(index, item, market, "链接里解析不出类目节点（node），无法区分是哪个类目")
            continue
        project = by_id.get(project_id)
        if project is None:
            _fail(index, item, market, f"项目 {project_id} 不存在")
            continue
        if children.get(project_id):
            _fail(index, item, market, f"{project.name} 不是末级项目，不能挂链接")
            continue
        list_type = (item.list_type or NODE_LIST_TYPE_BSR).strip().lower()
        if list_type != NODE_LIST_TYPE_BSR:
            _fail(index, item, market, "暂只支持 bsr 榜单")
            continue

        key = (project_id, market, node, list_type)
        existing = cache.get(key)
        if not url:
            if existing is not None:
                db.delete(existing)
                del cache[key]
                result.cleared += 1
                result.items.append(
                    ProjectNodeItemResult(
                        project_id=project_id,
                        market=market,
                        list_type=list_type,
                        status="cleared",
                    )
                )
            continue
        if not url.lower().startswith(("http://", "https://")):
            _fail(index, item, market, "链接必须以 http:// 或 https:// 开头")
            continue
        cell = site_map.get((project_id, market))
        main_path = _main_path(cell) if cell else None

        # 插件读到的现场值优先；没带路径时不能被快照众数覆盖掉已采到的路径
        in_path = (item.category_path or "").strip()
        kept_path = (existing.category_path or "").strip() if existing else ""
        if in_path:
            new_path = in_path
        elif kept_path:
            new_path = kept_path
        else:
            new_path = main_path or None
        new_name = (item.category_name or "").strip() or (
            split_path(new_path)[-1] if new_path else None
        )
        new_source = (item.path_source or "").strip() or (
            "manual" if in_path else (existing.path_source if existing else None)
        )
        new_lang = (item.path_lang or "").strip() or (existing.path_lang if existing else None)

        if existing is None:
            existing = AmazonProjectNode(
                project_id=project_id, market=market, node_id=node, list_type=list_type
            )
            db.add(existing)
            cache[key] = existing
            result.saved += 1
            status_text = "created"
        else:
            changed = (
                existing.url != url
                or existing.category_path != new_path
                or existing.category_name != new_name
                or (
                    item.is_precise is not None
                    and bool(existing.is_precise) != bool(item.is_precise)
                )
            )
            status_text = "updated" if changed else "unchanged"
            if changed:
                result.saved += 1

        existing.url = url
        existing.category_path = new_path
        existing.category_name = new_name
        existing.path_source = new_source
        existing.path_lang = new_lang
        # 精准类目：不传（None）表示保持原值，避免只改链接时把已标的「是」冲掉
        if item.is_precise is not None:
            existing.is_precise = bool(item.is_precise)
        existing.updated_by = who

        result.items.append(
            ProjectNodeItemResult(
                project_id=project_id,
                market=market,
                list_type=list_type,
                status=status_text,
                category_name=new_name,
                category_path=new_path,
                path_levels=len(split_path(new_path)) if new_path else 0,
                node_id=node,
                url=url,
                is_precise=bool(existing.is_precise),
            )
        )

    db.commit()
    return result


# ---------------- 插件回显 ----------------

@router.get(
    "/plugin/node-lookup",
    response_model=NodeLookupOut,
    summary="按站点 + 节点 id 反查已挂项目（插件面板回显用）",
)
def plugin_node_lookup(
    db: DbSession,
    user: IngestUser,
    market: str = Query(description="站点代码 US/UK/DE…"),
    node_id: str = Query(description="亚马逊类目节点 id"),
) -> NodeLookupOut:
    mkt = (market or "").strip().upper()
    nid = (node_id or "").strip()
    out = NodeLookupOut(found=False, market=mkt, node_id=nid)
    if not mkt or not nid:
        return out

    rows = (
        db.query(AmazonProjectNode)
        .filter(AmazonProjectNode.market == mkt, AmazonProjectNode.node_id == nid)
        .all()
    )
    if not rows:
        return out

    by_id, _children = _project_children(db)
    for row in rows:
        project = by_id.get(row.project_id)
        if project is None:
            continue
        parent = by_id.get(project.parent_id) if project.parent_id else None
        out.owners.append(
            NodeOwnerOut(
                project_id=row.project_id,
                project_path=f"{parent.name} / {project.name}" if parent else project.name,
                url=row.url,
                category_path=row.category_path,
                category_name=row.category_name,
                is_precise=bool(row.is_precise),
                updated_at=row.updated_at,
            )
        )
    out.found = bool(out.owners)
    return out


# ---------------- 自动匹配 ----------------

@router.post(
    "/project-auto-match",
    response_model=ProjectAutoMatchResult,
    summary="按项目自动匹配榜单链接",
)
def project_auto_match(
    payload: ProjectAutoMatchIn, db: DbSession, user: CurrentUser
) -> ProjectAutoMatchResult:
    """按「项目 → 参考路径」逐层跟随 Best Sellers 类目树，末级命中才落库。"""
    by_id, children = _project_children(db)
    if payload.project_id is not None:
        if payload.project_id not in by_id:
            raise HTTPException(status_code=404, detail="项目不存在")
        target_projects = _descendant_leaves(payload.project_id, children)
    else:
        target_projects = _all_leaf_ids(by_id, children)

    site_map = _site_map(db, target_projects)
    links = _link_map(db)
    who = user.full_name or user.username
    result = ProjectAutoMatchResult()
    blocked: set[str] = set()
    deadline = time.time() + 110  # 单次请求留出余量，没跑完的下次再点

    ordered = sorted(
        ((pid, market) for (pid, market) in site_map.keys() if pid in target_projects),
        key=lambda key: -site_map[key]["asin"],
    )

    for project_id, market in ordered:
        if payload.market and market != payload.market.strip().upper():
            continue
        rows = links.get((project_id, market), [])
        if payload.only_unfilled and any(row.url for row in rows):
            continue
        project_name = by_id[project_id].name
        cell = site_map[(project_id, market)]
        path = _main_path(cell)
        if not path:
            result.items.append(
                ProjectAutoMatchItem(
                    project_id=project_id,
                    project_name=project_name,
                    market=market,
                    status="nopath",
                    reason="该项目在该站点没有可用的类目路径（只有脏数据或没路径）",
                )
            )
            continue
        levels = split_path(path)
        if not levels:
            result.items.append(
                ProjectAutoMatchItem(
                    project_id=project_id,
                    project_name=project_name,
                    market=market,
                    category_path=path,
                    status="nopath",
                    reason="参考路径拆不出层级",
                )
            )
            continue
        if result.tried >= payload.limit:
            result.items.append(
                ProjectAutoMatchItem(
                    project_id=project_id,
                    project_name=project_name,
                    market=market,
                    category_path=path,
                    status="skipped",
                    levels_total=len(levels),
                    reason="超出本次尝试上限，再点一次继续",
                )
            )
            continue
        if market in blocked:
            result.items.append(
                ProjectAutoMatchItem(
                    project_id=project_id,
                    project_name=project_name,
                    market=market,
                    category_path=path,
                    status="blocked",
                    levels_total=len(levels),
                    reason="该站点本轮被亚马逊拦截",
                )
            )
            continue
        if time.time() > deadline:
            result.items.append(
                ProjectAutoMatchItem(
                    project_id=project_id,
                    project_name=project_name,
                    market=market,
                    category_path=path,
                    status="skipped",
                    levels_total=len(levels),
                    reason="本次超时，请再点一次",
                )
            )
            continue

        result.tried += 1
        outcome = resolve_category_node(market, levels)
        if outcome["status"] == "blocked":
            blocked.add(market)
            result.items.append(
                ProjectAutoMatchItem(
                    project_id=project_id,
                    project_name=project_name,
                    market=market,
                    category_path=path,
                    status="blocked",
                    levels_total=len(levels),
                    reason="亚马逊返回拦截页，隔 20-30 分钟再试或手动补",
                )
            )
            continue
        if outcome["status"] != "ok":
            result.items.append(
                ProjectAutoMatchItem(
                    project_id=project_id,
                    project_name=project_name,
                    market=market,
                    category_path=path,
                    status="missed",
                    levels_total=len(levels),
                    reason="站点域名未知",
                )
            )
            continue

        best = outcome["best"]
        if not best:
            miss_reason = "类目树里没有对上层级"
            for step in outcome["trace"]:
                if step.get("result") == "miss":
                    miss_reason = "第 %d 层「%s」在亚马逊类目树里找不到" % (
                        step["level"] + 1,
                        step["segment"],
                    )
                    break
            result.missed += 1
            result.items.append(
                ProjectAutoMatchItem(
                    project_id=project_id,
                    project_name=project_name,
                    market=market,
                    category_path=path,
                    status="missed",
                    levels_total=len(levels),
                    reason=miss_reason,
                )
            )
            continue

        hit = ProjectAutoMatchItem(
            project_id=project_id,
            project_name=project_name,
            market=market,
            category_path=path,
            status="matched" if best["level"] == len(levels) - 1 else "partial",
            node_id=best["node"],
            url=best["url"],
            matched_name=best["name"],
            matched_level=best["level"] + 1,
            levels_total=len(levels),
        )
        if hit.status == "matched":
            row = next((r for r in rows if r.node_id == best["node"]), None)
            if row is None:
                row = AmazonProjectNode(
                    project_id=project_id,
                    market=market,
                    node_id=best["node"],
                    list_type=NODE_LIST_TYPE_BSR,
                )
                db.add(row)
                rows.append(row)
                links[(project_id, market)] = rows
            row.url = best["url"]
            row.category_path = path
            row.updated_by = who
            result.matched += 1
        else:
            hit.reason = "只匹配到第 %d 层，末级未命中" % (best["level"] + 1)
            result.partial += 1
        result.items.append(hit)

    db.commit()
    result.blocked_markets = sorted(blocked)
    return result


# ---------------- 导出 ----------------

@router.get("/projects-export", summary="导出项目榜单链接维护表（xlsx）")
def export_projects(
    db: DbSession,
    user: CurrentUser,
    project_id: int | None = None,
    only_unfilled: bool = Query(default=False),
) -> Response:
    by_id, children = _project_children(db)
    if project_id is not None:
        if project_id not in by_id:
            raise HTTPException(status_code=404, detail="项目不存在")
        targets = _descendant_leaves(project_id, children)
    else:
        targets = _all_leaf_ids(by_id, children)

    site_map = _site_map(db, targets)
    links = _link_map(db)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "项目类目链接"
    headers = [
        "末级项目",
        "父级品类",
        "站点",
        "类目路径",
        "ASIN数",
        "最佳小类BSR",
        "节点 id",
        "榜单链接（填这里）",
        "维护人",
    ]
    widths = [26, 20, 10, 66, 10, 14, 14, 52, 12]
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="4472C4")
    for col, (title, width) in enumerate(zip(headers, widths), start=1):
        cell = sheet.cell(row=1, column=col, value=title)
        cell.font = head_font
        cell.fill = head_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        sheet.column_dimensions[get_column_letter(col)].width = width

    line = 2
    for pid in sorted(targets, key=lambda x: x):
        project = by_id[pid]
        parent = by_id.get(project.parent_id) if project.parent_id else None
        sites = _build_sites(db, pid, children, site_map, links)
        for site in sites:
            if only_unfilled and site.links:
                continue
            # 一个站点有多个类目就导出多行；没采过的站点留一行空链接方便填
            rows = site.links or [None]
            for one in rows:
                sheet.cell(row=line, column=1, value=project.name)
                sheet.cell(row=line, column=2, value=parent.name if parent else "")
                sheet.cell(row=line, column=3, value=site.market)
                sheet.cell(
                    row=line,
                    column=4,
                    value=(one.category_path if one else None) or site.category_path or "",
                )
                sheet.cell(row=line, column=5, value=site.asin_count)
                sheet.cell(row=line, column=6, value=site.best_bsr)
                sheet.cell(row=line, column=7, value=one.url if one else "")
                sheet.cell(row=line, column=8, value=one.node_id if one else "")
                sheet.cell(row=line, column=9, value=(one.updated_by if one else None) or "")
                line += 1
    sheet.freeze_panes = "A2"

    buffer = BytesIO()
    workbook.save(buffer)
    filename = "项目类目链接.xlsx"
    return Response(
        content=buffer.getvalue(),
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"
        },
    )


# ---------------- 未归集 ----------------

@router.get("/unassigned", response_model=UnassignedOut, summary="没有归到项目的 ASIN（按类目路径聚合）")
def unassigned(db: DbSession, user: CurrentUser, limit: int = Query(default=300, ge=1, le=2000)) -> UnassignedOut:
    product = SellerspriteProduct
    category = SellerspriteAsinCategory
    latest = _latest_snapshot(db)
    rows = (
        db.query(
            product.market,
            product.category_path,
            func.count().label("asin_count"),
        )
        .join(
            latest,
            and_(
                latest.c.market == product.market,
                latest.c.asin == product.asin,
                latest.c.snap_date == product.created_at,
            ),
        )
        .outerjoin(
            category,
            and_(category.market == product.market, category.asin == product.asin),
        )
        .filter(category.id.is_(None))
        .group_by(product.market, product.category_path)
        .order_by(func.count().desc())
        .limit(limit)
        .all()
    )
    total = _unassigned_count(db)
    return UnassignedOut(
        total=total,
        rows=[
            UnassignedRow(
                market=row.market,
                category_path=_clean_path(row.category_path) or "（无类目路径）",
                asin_count=row.asin_count,
                dirty=is_dirty_path(row.category_path),
            )
            for row in rows
        ],
    )
