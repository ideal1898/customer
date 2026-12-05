"""新品开发 API：新品项目 / 新品关键词 / 国内产品库 / 评论分析 / 销量分析。

约定：
- 各列表接口都把 project_name 一起返回，前端不用再查一次项目；
- 国内产品库的尺寸是长宽高三个数值，size_text 由后端拼好给前端展示；
- 评论统计在接口里聚合，前端只渲染；
- 销量分析的 Url 由站点域名 + ASIN 拼出，不落库。
"""

from datetime import date
import hashlib
from pathlib import Path
import re
import uuid
from decimal import Decimal
from urllib.parse import urlparse

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, exists, func, or_, text
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, IngestUser
from app.api.v1.amazon_project_node import project_link_map
from app.core.config import settings
from app.core.markets import markets_for_region
from app.models import (
    AmazonFeeQuote,
    AmazonFeeTask,
    CompetitorPick,
    CompetitorSpec,
    DomesticProduct,
    NewProductKeyword,
    NewProductProject,
    NewProductProjectImage,
    NewProductReview,
    ProductSalesAnalysis,
    SellerspriteAsinCategory,
    SellerspriteProduct,
)
from app.models.new_product import (
    DOMESTIC_STATUS_CANDIDATE,
    PROJECT_LEVEL_CHILD,
    PROJECT_LEVEL_ROOT,
)
from app.models.product_source import (
    PLATFORM_1688,
    PLATFORM_LABELS,
    PLATFORM_UNKNOWN,
)
from app.schemas.product_source import ParseRequest, ParseResultOut
from app.services.product_link import LinkParseError, parse_link
from app.services.spec_extract import extractor_for
from app.schemas.tool_data import CategorySmallOption
from app.schemas.new_product import (
    DomesticPluginIngestIn,
    DomesticPluginIngestItem,
    DomesticPluginIngestItemResult,
    DomesticPluginIngestOut,
    CompetitorCategoryStat,
    CompetitorExtractPayload,
    CompetitorExtractResult,
    CompetitorFeeStatusStat,
    CompetitorMarketStat,
    CompetitorPage,
    CompetitorPickCreate,
    CompetitorPickRemove,
    CompetitorPickResult,
    CompetitorProductOut,
    CompetitorSpecOut,
    CompetitorSpecPayload,
    CompetitorSummary,
    DomesticProductCreate,
    DomesticProductOut,
    DomesticProductUpdate,
    KeywordCreate,
    KeywordOut,
    KeywordUpdate,
    PainTagStat,
    AsinIngestIn,
    AsinIngestItemResult,
    AsinIngestOut,
    AsinSpecLookupOut,
    PluginProjectOut,
    SpecPendingOut,
    SpecPendingPage,
    ProjectCreate,
    ProjectImageOut,
    ProjectImageUpdate,
    ProjectOut,
    ProjectReviewSummary,
    ProjectUpdate,
    ReviewCreate,
    ReviewOut,
    ReviewStats,
    ReviewUpdate,
    SalesAnalysisCreate,
    SalesAnalysisOut,
    SalesAnalysisUpdate,
)

project_router = APIRouter(prefix="/new-product-projects", tags=["新品开发"])
keyword_router = APIRouter(prefix="/new-product-keywords", tags=["新品开发"])
domestic_router = APIRouter(prefix="/domestic-products", tags=["新品开发"])
review_router = APIRouter(prefix="/new-product-reviews", tags=["新品开发"])
sales_router = APIRouter(prefix="/new-product-sales", tags=["新品开发"])
picks_router = APIRouter(prefix="/new-product-competitor-picks", tags=["新品开发"])
competitor_router = APIRouter(prefix="/new-product-competitors", tags=["新品开发"])

# 亚马逊站点 → 前台域名，用于拼商品 Url
AMAZON_DOMAINS = {
    "US": "www.amazon.com",
    "UK": "www.amazon.co.uk",
    "DE": "www.amazon.de",
    "FR": "www.amazon.fr",
    "IT": "www.amazon.it",
    "ES": "www.amazon.es",
    "JP": "www.amazon.co.jp",
    "CA": "www.amazon.ca",
    "MX": "www.amazon.com.mx",
    "AU": "www.amazon.com.au",
}

# 域名 → 站点：插件上报兜底解析用（key 统一不带 www./sellercentral. 前缀）
AMAZON_DOMAIN_TO_MARKET: dict[str, str] = {}
for _mkt, _dom in AMAZON_DOMAINS.items():
    AMAZON_DOMAIN_TO_MARKET[_dom.removeprefix("www.")] = _mkt
for _mkt, _dom in {
    "BR": "www.amazon.com.br", "SE": "www.amazon.se", "PL": "www.amazon.pl",
    "TR": "www.amazon.com.tr", "AE": "www.amazon.ae", "SA": "www.amazon.sa",
    "IN": "www.amazon.in", "SG": "www.amazon.sg", "BE": "www.amazon.com.be",
    "EG": "www.amazon.eg", "NL": "www.amazon.nl",
}.items():
    AMAZON_DOMAIN_TO_MARKET[_dom.removeprefix("www.")] = _mkt

# 商品页 ASIN：/dp/ASIN 或 /gp/product/ASIN
_ASIN_IN_URL = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})(?=$|[/?#])", re.IGNORECASE)


def _parse_asin_page(raw_url: str | None) -> tuple[str, str] | None:
    """从商品页链接解析 (站点, ASIN)；不是商品页返回 None。"""
    if not raw_url:
        return None
    match = _ASIN_IN_URL.search(raw_url)
    if not match:
        return None
    asin = match.group(1).upper()
    host = ""
    try:
        host = urlparse(raw_url).hostname or ""
    except ValueError:
        return None
    host = (host or "").lower()
    if host.startswith("www."):
        host = host[4:]
    elif host.startswith("sellercentral."):
        host = host[len("sellercentral."):]
    market = AMAZON_DOMAIN_TO_MARKET.get(host, "")
    if not market:
        return None
    return market, asin


def _capacity_value(value: float | None) -> Decimal | None:
    """插件面板填的数值原样入库，不折算——选了什么单位就按什么单位存（capacity_unit 记单位）。"""
    if value is None:
        return None
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _upsert_asin_category(
    db, market: str, asin: str, category_id: int
) -> str | None:
    """把 ASIN 归集到指定新品项目，返回项目名；项目不存在返回 None。"""
    project = db.get(NewProductProject, category_id)
    if project is None:
        return None
    row = (
        db.query(SellerspriteAsinCategory)
        .filter(
            SellerspriteAsinCategory.market == market,
            SellerspriteAsinCategory.asin == asin,
        )
        .one_or_none()
    )
    if row is None:
        db.add(
            SellerspriteAsinCategory(
                market=market, asin=asin, category_id=category_id, source="manual"
            )
        )
    else:
        row.category_id = category_id
        row.source = "manual"
    return project.name


# --- 内部工具 -----------------------------------------------------------


def _num_text(value: Decimal | None) -> str | None:
    if value is None:
        return None
    text = format(Decimal(value), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _size_text(
    length: Decimal | None, width: Decimal | None, height: Decimal | None
) -> str | None:
    parts = [_num_text(v) for v in (length, width, height)]
    if not any(parts):
        return None
    return "×".join(p or "-" for p in parts) + " cm"


def _project_names(db: DbSession, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.query(NewProductProject.id, NewProductProject.name).filter(
        NewProductProject.id.in_(ids)
    )
    return {row[0]: row[1] for row in rows}


def _ensure_project(db: DbSession, project_id: int | None) -> None:
    if project_id is None:
        return
    if db.get(NewProductProject, project_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="所属新品项目不存在")


def _children_map(db: DbSession) -> dict[int, list[int]]:
    """父级项目 → 子级 id 列表，一次查全表避免逐条递归。"""
    grouped: dict[int, list[int]] = {}
    rows = db.query(NewProductProject.parent_id, NewProductProject.id).filter(
        NewProductProject.parent_id.isnot(None)
    )
    for parent_id, child_id in rows:
        grouped.setdefault(parent_id, []).append(child_id)
    return grouped


def resolve_scope(db: DbSession, project_id: int, include_children: bool) -> list[int]:
    """把「项目 + 是否含子级」解析成实际参与查询的项目 id 列表。"""
    if not include_children:
        return [project_id]
    return [project_id, *_children_map(db).get(project_id, [])]


def _dedupe(rows: list, key_fn) -> list:
    """父子并集去重：同一业务键只保留顺序上的第一条。

    父子之间录了同一条数据时，简单相加会把市场盘算成两倍，
    所以父级汇总一律走并集去重，不做 sum。
    """
    seen: set = set()
    out: list = []
    for row in rows:
        key = key_fn(row)
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def _validate_parent(
    db: DbSession, parent_id: int | None, self_id: int | None = None
) -> None:
    """父级校验：必须存在、不能是自己、必须是顶级（最多两级）。"""
    if parent_id is None:
        return
    if self_id is not None and parent_id == self_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="不能把项目自己设为父级"
        )
    parent = db.get(NewProductProject, parent_id)
    if parent is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="父级项目不存在")
    if parent.level != PROJECT_LEVEL_ROOT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="只支持两级结构，父级项目本身必须是顶级"
        )


def _project_out(
    item: NewProductProject,
    names: dict[int, str],
    child_counts: dict[int, int],
) -> ProjectOut:
    data = ProjectOut.model_validate(item)
    data.parent_name = names.get(item.parent_id) if item.parent_id else None
    data.child_count = child_counts.get(item.id, 0)
    data.has_children = data.child_count > 0
    return data


def _keyword_out(item: NewProductKeyword, names: dict[int, str]) -> KeywordOut:
    data = KeywordOut.model_validate(item)
    data.project_name = names.get(item.project_id) if item.project_id else None
    return data


def _domestic_out(item: DomesticProduct, names: dict[int, str]) -> DomesticProductOut:
    data = DomesticProductOut.model_validate(item)
    data.project_name = names.get(item.project_id) if item.project_id else None
    data.size_text = _size_text(item.length_cm, item.width_cm, item.height_cm)
    data.platform_label = PLATFORM_LABELS.get(item.source_platform or "")
    return data


def _review_out(item: NewProductReview, names: dict[int, str]) -> ReviewOut:
    data = ReviewOut.model_validate(item)
    data.project_name = names.get(item.project_id) if item.project_id else None
    return data


def _sales_url(asin: str | None, market: str) -> str | None:
    if not asin:
        return None
    domain = AMAZON_DOMAINS.get(market.upper(), AMAZON_DOMAINS["US"])
    return f"https://{domain}/dp/{asin}"


def _sales_out(item: ProductSalesAnalysis, names: dict[int, str]) -> SalesAnalysisOut:
    data = SalesAnalysisOut.model_validate(item)
    data.project_name = names.get(item.project_id) if item.project_id else None
    data.url = _sales_url(item.asin, item.market)
    return data


# --- 新品项目 -----------------------------------------------------------

PROJECT_IMAGE_REL_ROOT = "new_product_projects"
PROJECT_IMAGE_ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
PROJECT_IMAGE_MAX_BYTES = 10 * 1024 * 1024
PROJECT_IMAGE_MAX_COUNT = 20
PROJECT_IMAGE_DEFAULT_ROOT = "/home/ubuntu/sys_erp_files"


def _project_file_root() -> Path:
    root = Path(getattr(settings, "NEW_PRODUCT_FILE_ROOT", PROJECT_IMAGE_DEFAULT_ROOT))
    root.mkdir(parents=True, exist_ok=True)
    return root


def _project_image_root() -> Path:
    root = _project_file_root() / PROJECT_IMAGE_REL_ROOT
    root.mkdir(parents=True, exist_ok=True)
    return root


def _project_image_path(row: NewProductProjectImage) -> Path:
    return _project_file_root() / row.stored_path


def _get_child_project(db: DbSession, project_id: int) -> NewProductProject:
    project = db.get(NewProductProject, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="新品项目不存在")
    if project.parent_id is None:
        raise HTTPException(status_code=400, detail="仅子级项目可以上传图片")
    return project


@project_router.get("", response_model=list[ProjectOut], summary="新品项目列表")
def list_projects(
    db: DbSession,
    user: CurrentUser,
    keyword: str | None = Query(default=None, description="按名称模糊搜索"),
    status_filter: str | None = Query(default=None, alias="status"),
    parent_id: int | None = Query(default=None, description="只看某个父级下的子级"),
    level: int | None = Query(default=None, description="1 只看父级 / 2 只看子级"),
    skip: int = 0,
    limit: int = Query(default=500, le=1000),
) -> list[ProjectOut]:
    query = db.query(NewProductProject)
    if keyword:
        query = query.filter(NewProductProject.name.like(f"%{keyword}%"))
    if status_filter:
        query = query.filter(NewProductProject.status == status_filter)
    if parent_id is not None:
        query = query.filter(NewProductProject.parent_id == parent_id)
    if level is not None:
        query = query.filter(NewProductProject.level == level)
    rows = (
        query.order_by(NewProductProject.sort, NewProductProject.id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    ids = {r.id for r in rows} | {r.parent_id for r in rows if r.parent_id}
    names = _project_names(db, ids)
    child_counts = {pid: len(cids) for pid, cids in _children_map(db).items()}
    return [_project_out(row, names, child_counts) for row in rows]


@project_router.post(
    "", response_model=ProjectOut, status_code=status.HTTP_201_CREATED, summary="新增新品项目"
)
def create_project(payload: ProjectCreate, db: DbSession, user: CurrentUser) -> ProjectOut:
    _validate_parent(db, payload.parent_id)
    data = payload.model_dump()
    data["level"] = PROJECT_LEVEL_CHILD if payload.parent_id else PROJECT_LEVEL_ROOT
    # 父级不承载细分形态，sub_type 只对子级有意义
    if not payload.parent_id:
        data["sub_type"] = None
    project = NewProductProject(**data)
    db.add(project)
    db.commit()
    db.refresh(project)
    names = _project_names(db, {project.parent_id} if project.parent_id else set())
    return _project_out(project, names, {pid: len(c) for pid, c in _children_map(db).items()})


@project_router.get("/{project_id}", response_model=ProjectOut, summary="新品项目详情")
def get_project(project_id: int, db: DbSession, user: CurrentUser) -> ProjectOut:
    project = db.get(NewProductProject, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="新品项目不存在")
    names = _project_names(db, {project.parent_id} if project.parent_id else set())
    return _project_out(project, names, {pid: len(c) for pid, c in _children_map(db).items()})


@project_router.post(
    "/{project_id}/images",
    response_model=list[ProjectImageOut],
    status_code=status.HTTP_201_CREATED,
    summary="上传项目图片（仅子级，支持多张）",
)
def upload_project_images(
    project_id: int,
    db: DbSession,
    user: CurrentUser,
    files: list[UploadFile] = File(...),
) -> list[ProjectImageOut]:
    _get_child_project(db, project_id)
    existing_count = (
        db.query(NewProductProjectImage)
        .filter(NewProductProjectImage.project_id == project_id)
        .count()
    )
    if existing_count + len(files) > PROJECT_IMAGE_MAX_COUNT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"单个项目最多保留 {PROJECT_IMAGE_MAX_COUNT} 张图片",
        )
    has_cover = (
        db.query(NewProductProjectImage)
        .filter(
            NewProductProjectImage.project_id == project_id,
            NewProductProjectImage.is_cover.is_(True),
        )
        .first()
        is not None
    )

    written: list[Path] = []
    rows: list[NewProductProjectImage] = []
    try:
        for idx, upload in enumerate(files):
            original = (upload.filename or "image").strip() or "image"
            suffix = Path(original).suffix.lower()
            if suffix not in PROJECT_IMAGE_ALLOWED_EXT:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"不支持的图片类型 {suffix or '（无扩展名）'}",
                )
            rel_dir = Path(PROJECT_IMAGE_REL_ROOT) / str(project_id)
            abs_dir = _project_image_root() / str(project_id)
            abs_dir.mkdir(parents=True, exist_ok=True)
            stored_name = f"{uuid.uuid4().hex}{suffix}"
            abs_path = abs_dir / stored_name
            written.append(abs_path)

            size = 0
            with abs_path.open("wb") as out:
                while chunk := upload.file.read(1024 * 1024):
                    size += len(chunk)
                    if size > PROJECT_IMAGE_MAX_BYTES:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST, detail="单张图片不能超过 10MB"
                        )
                    out.write(chunk)

            row = NewProductProjectImage(
                project_id=project_id,
                file_name=original,
                stored_path=str(rel_dir / stored_name),
                file_size=size,
                content_type=upload.content_type,
                sort_order=existing_count + idx,
                is_cover=not has_cover and idx == 0,
                uploaded_by=user.id,
            )
            db.add(row)
            rows.append(row)
            if idx == 0:
                has_cover = True
        db.commit()
    except Exception:
        db.rollback()
        for path in written:
            path.unlink(missing_ok=True)
        raise

    for row in rows:
        db.refresh(row)
    return [ProjectImageOut.model_validate(row) for row in rows]


@project_router.get(
    "/{project_id}/images", response_model=list[ProjectImageOut], summary="项目图片列表"
)
def list_project_images(
    project_id: int, db: DbSession, user: CurrentUser
) -> list[ProjectImageOut]:
    project = db.get(NewProductProject, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="新品项目不存在")
    if project.parent_id is None:
        return []
    rows = (
        db.query(NewProductProjectImage)
        .filter(NewProductProjectImage.project_id == project_id)
        .order_by(
            NewProductProjectImage.is_cover.desc(),
            NewProductProjectImage.sort_order,
            NewProductProjectImage.id,
        )
        .all()
    )
    return [ProjectImageOut.model_validate(row) for row in rows]


@project_router.get("/images/{image_id}/download", summary="预览/下载项目图片")
def download_project_image(image_id: int, db: DbSession, user: CurrentUser):
    row = db.get(NewProductProjectImage, image_id)
    if row is None:
        raise HTTPException(status_code=404, detail="图片不存在")
    path = _project_image_path(row)
    if not path.exists():
        raise HTTPException(status_code=404, detail="图片文件已丢失")
    return FileResponse(path, media_type=row.content_type or "application/octet-stream")


@project_router.patch(
    "/images/{image_id}", response_model=ProjectImageOut, summary="设置封面或调整排序"
)
def update_project_image(
    image_id: int, payload: ProjectImageUpdate, db: DbSession, user: CurrentUser
) -> ProjectImageOut:
    row = db.get(NewProductProjectImage, image_id)
    if row is None:
        raise HTTPException(status_code=404, detail="图片不存在")
    if payload.is_cover is True:
        db.query(NewProductProjectImage).filter(
            NewProductProjectImage.project_id == row.project_id,
            NewProductProjectImage.id != row.id,
            NewProductProjectImage.is_cover.is_(True),
        ).update({NewProductProjectImage.is_cover: False}, synchronize_session=False)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return ProjectImageOut.model_validate(row)


@project_router.delete(
    "/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除项目图片"
)
def delete_project_image(image_id: int, db: DbSession, user: CurrentUser) -> None:
    row = db.get(NewProductProjectImage, image_id)
    if row is None:
        raise HTTPException(status_code=404, detail="图片不存在")
    path = _project_image_path(row)
    if path.exists():
        path.unlink(missing_ok=True)
    db.delete(row)
    db.commit()


@project_router.patch("/{project_id}", response_model=ProjectOut, summary="编辑新品项目")
def update_project(
    project_id: int, payload: ProjectUpdate, db: DbSession, user: CurrentUser
) -> ProjectOut:
    project = db.get(NewProductProject, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="新品项目不存在")
    data = payload.model_dump(exclude_unset=True)
    if "parent_id" in data:
        _validate_parent(db, data["parent_id"], project_id)
        child_ids = _children_map(db).get(project_id, [])
        if data["parent_id"] is not None and child_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="该项目下已有子级，不能再挂到其他项目下面",
            )
        data["level"] = PROJECT_LEVEL_CHILD if data["parent_id"] else PROJECT_LEVEL_ROOT
        if not data["parent_id"]:
            data["sub_type"] = None
    for key, value in data.items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    names = _project_names(db, {project.parent_id} if project.parent_id else set())
    return _project_out(project, names, {pid: len(c) for pid, c in _children_map(db).items()})


@project_router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除新品项目")
def delete_project(project_id: int, db: DbSession, user: CurrentUser) -> None:
    project = db.get(NewProductProject, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="新品项目不存在")
    # 父级不允许直接删：先把子级移走或删掉，避免子级变成孤儿
    child_ids = _children_map(db).get(project_id, [])
    if child_ids:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该项目下还有 {len(child_ids)} 个子级，请先删除或移出子级",
        )
    # 项目图片：先删磁盘文件，再删数据库记录
    images = (
        db.query(NewProductProjectImage)
        .filter(NewProductProjectImage.project_id == project_id)
        .all()
    )
    for img in images:
        path = _project_image_path(img)
        if path.exists():
            path.unlink(missing_ok=True)
    db.query(NewProductProjectImage).filter(
        NewProductProjectImage.project_id == project_id
    ).delete(synchronize_session=False)
    # 关联的调研数据一起删，避免留下孤儿记录
    db.query(NewProductKeyword).filter(NewProductKeyword.project_id == project_id).delete(
        synchronize_session=False
    )
    db.query(DomesticProduct).filter(DomesticProduct.project_id == project_id).delete(
        synchronize_session=False
    )
    db.query(NewProductReview).filter(NewProductReview.project_id == project_id).delete(
        synchronize_session=False
    )
    db.query(ProductSalesAnalysis).filter(ProductSalesAnalysis.project_id == project_id).delete(
        synchronize_session=False
    )
    db.delete(project)
    db.commit()


# --- 新品关键词 ---------------------------------------------------------


@keyword_router.get("", response_model=list[KeywordOut], summary="新品关键词列表")
def list_keywords(
    db: DbSession,
    user: CurrentUser,
    project_id: int | None = None,
    include_children: bool = Query(
        default=False, description="父级项目勾选后一并返回子级数据，按 关键词+站点 去重"
    ),
    keyword: str | None = None,
    market: str | None = None,
    skip: int = 0,
    limit: int = Query(default=500, le=2000),
) -> list[KeywordOut]:
    query = db.query(NewProductKeyword)
    merge = project_id is not None and include_children
    if project_id is not None:
        if merge:
            query = query.filter(
                NewProductKeyword.project_id.in_(resolve_scope(db, project_id, True))
            )
        else:
            query = query.filter(NewProductKeyword.project_id == project_id)
    if keyword:
        query = query.filter(NewProductKeyword.keyword.like(f"%{keyword}%"))
    if market:
        query = query.filter(NewProductKeyword.market == market)
    ordered = query.order_by(NewProductKeyword.id.desc())
    if merge:
        # 父子可能录了同一个关键词，按 关键词+站点 去重后再分页，避免总量翻倍
        rows = _dedupe(ordered.all(), lambda r: (r.keyword.strip().lower(), r.market))
        rows = rows[skip : skip + limit]
    else:
        rows = ordered.offset(skip).limit(limit).all()
    names = _project_names(db, {r.project_id for r in rows if r.project_id})
    return [_keyword_out(row, names) for row in rows]


@keyword_router.post(
    "", response_model=KeywordOut, status_code=status.HTTP_201_CREATED, summary="新增关键词"
)
def create_keyword(payload: KeywordCreate, db: DbSession, user: CurrentUser) -> KeywordOut:
    _ensure_project(db, payload.project_id)
    item = NewProductKeyword(**payload.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="该项目下已存在同站点同关键词"
        ) from None
    db.refresh(item)
    names = _project_names(db, {item.project_id} if item.project_id else set())
    return _keyword_out(item, names)


@keyword_router.patch("/{item_id}", response_model=KeywordOut, summary="编辑关键词")
def update_keyword(
    item_id: int, payload: KeywordUpdate, db: DbSession, user: CurrentUser
) -> KeywordOut:
    item = db.get(NewProductKeyword, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="关键词不存在")
    data = payload.model_dump(exclude_unset=True)
    if "project_id" in data:
        _ensure_project(db, data["project_id"])
    for key, value in data.items():
        setattr(item, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="该项目下已存在同站点同关键词"
        ) from None
    db.refresh(item)
    names = _project_names(db, {item.project_id} if item.project_id else set())
    return _keyword_out(item, names)


@keyword_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除关键词")
def delete_keyword(item_id: int, db: DbSession, user: CurrentUser) -> None:
    item = db.get(NewProductKeyword, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="关键词不存在")
    db.delete(item)
    db.commit()


# --- 国内产品库 ---------------------------------------------------------


def _domestic_source_conflict(
    db: DbSession, platform: str, item_id: str, exclude_id: int | None
) -> DomesticProduct | None:
    """同一条线上链接是否已被别的货源占用。"""
    query = db.query(DomesticProduct).filter(
        DomesticProduct.source_platform == platform,
        DomesticProduct.source_item_id == item_id,
    )
    if exclude_id is not None:
        query = query.filter(DomesticProduct.id != exclude_id)
    return query.first()


def _resolve_domestic_source(
    db: DbSession, url: str | None, exclude_id: int | None
) -> tuple[str | None, str | None]:
    """把商品链接解析成 (平台, 唯一值)。

    1688 / 京东能取到 offerId / skuId；淘宝、天猫、拼多多只识别平台，唯一值留空。
    解析不出来不报错，原始链接照样保存，等人工补。
    唯一值已被别的货源占用时抛 409，把占用方带出来。
    """
    text = (url or "").strip()
    if not text:
        return None, None
    try:
        parsed = parse_link(text)
    except LinkParseError:
        return None, None
    platform = None if parsed.platform == PLATFORM_UNKNOWN else parsed.platform
    if not parsed.item_id:
        return platform, None
    occupied = _domestic_source_conflict(db, parsed.platform, parsed.item_id, exclude_id)
    if occupied is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该链接已属于货源「{occupied.name}」，不能重复录入",
        )
    return parsed.platform, parsed.item_id


@domestic_router.post(
    "/parse-source",
    response_model=ParseResultOut,
    summary="解析货源商品链接（预览，不落库）",
)
def parse_domestic_source(
    payload: ParseRequest, db: DbSession, user: CurrentUser
) -> ParseResultOut:
    """粘贴预览：返回平台与唯一值，并查重当前货源库。

    payload.product_id 这里指 domestic_products.id，编辑时传当前货源，命中自己不算被占用。
    """
    try:
        parsed = parse_link(payload.text)
    except LinkParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    data = ParseResultOut(
        platform=parsed.platform,
        platform_label=parsed.platform_label,
        item_id=parsed.item_id,
        url=parsed.url,
        raw_text=parsed.raw_text,
        supported=parsed.supported,
        message=parsed.message,
    )
    if not parsed.item_id:
        return data

    occupied = _domestic_source_conflict(
        db, parsed.platform, parsed.item_id, payload.product_id
    )
    if occupied is not None:
        data.occupied_by_id = occupied.id
        data.occupied_by_name = occupied.name
    return data


def _plugin_spec_key(item: "DomesticPluginIngestItem", index: int) -> str:
    """规格标识：优先用长宽高拼（稳定可读），没有尺寸时退到规格文本哈希。

    用于拼 source_item_id，让同一链接的不同规格各有唯一值；
    重复推送时被 (platform, item_id) 唯一约束挡住，不会产生垃圾数据。
    """
    if (
        item.length_cm is not None
        and item.width_cm is not None
        and item.height_cm is not None
    ):
        def _tidy(value: Decimal) -> str:
            text = format(value.normalize(), "f")
            return text.rstrip("0").rstrip(".") if "." in text else text

        return f"{_tidy(item.length_cm)}x{_tidy(item.width_cm)}x{_tidy(item.height_cm)}"
    raw = (item.spec or f"item{index}").strip()
    return "s" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


@domestic_router.post(
    "/plugin-ingest",
    response_model=DomesticPluginIngestOut,
    summary="插件批量采集入库（按链接+规格幂等）",
)
def plugin_ingest_domestic(
    payload: DomesticPluginIngestIn, db: DbSession, _: IngestUser
) -> DomesticPluginIngestOut:
    """1688 插件专用：同一链接的多个规格一次写入，一个规格一条记录。

    source_item_id 规则：
    - 主规格用 offerId，与网页端手工录入口径一致；
    - 其余规格用 offerId#<规格标识>，靠唯一约束天然挡住重复推送。

    已存在就更新价格和尺寸，不存在才新建，所以同一规格重复推不会多出记录。
    """
    platform = PLATFORM_1688
    url = (payload.supplier_url or "").strip()[:500]
    created = 0
    updated = 0
    results: list[DomesticPluginIngestItemResult] = []
    has_primary = any(item.is_primary for item in payload.items)

    for index, item in enumerate(payload.items):
        is_primary = item.is_primary or (not has_primary and index == 0)
        item_id = (
            payload.offer_id
            if is_primary
            else f"{payload.offer_id}#{_plugin_spec_key(item, index)}"
        )
        # 多条记录同名会让产品库分不清，非主规格的名称带上规格文本
        name = item.name or (
            payload.name if is_primary else f"{payload.name} {item.spec or ''}".strip()
        )
        name = name[:160]

        row = _domestic_source_conflict(db, platform, item_id, None)
        if row is None:
            row = DomesticProduct(
                name=name,
                spec=item.spec or None,
                length_cm=item.length_cm,
                width_cm=item.width_cm,
                height_cm=item.height_cm,
                weight_g=item.weight_g,
                price=item.price,
                moq=payload.moq,
                supplier_name=payload.supplier_name,
                supplier_url=url or None,
                source_platform=platform,
                source_item_id=item_id,
                remark=payload.remark,
                status=DOMESTIC_STATUS_CANDIDATE,
            )
            db.add(row)
            created += 1
            action = "created"
        else:
            row.name = name
            row.spec = item.spec or row.spec
            row.length_cm = item.length_cm
            row.width_cm = item.width_cm
            row.height_cm = item.height_cm
            row.weight_g = item.weight_g
            row.price = item.price
            row.moq = payload.moq
            row.supplier_name = payload.supplier_name or row.supplier_name
            row.supplier_url = url or row.supplier_url
            row.remark = payload.remark or row.remark
            updated += 1
            action = "updated"
        db.flush()
        results.append(
            DomesticPluginIngestItemResult(
                id=row.id, spec=item.spec, source_item_id=item_id, action=action
            )
        )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="推送与现有货源冲突，请刷新后重试",
        ) from exc

    return DomesticPluginIngestOut(created=created, updated=updated, items=results)


@domestic_router.get("", response_model=list[DomesticProductOut], summary="国内产品库列表")
def list_domestic_products(
    db: DbSession,
    user: CurrentUser,
    project_id: int | None = None,
    include_children: bool = Query(
        default=False, description="父级项目勾选后一并返回子级货源（货源链接本身全局唯一，无需去重）"
    ),
    keyword: str | None = None,
    supplier_name: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    skip: int = 0,
    limit: int = Query(default=500, le=2000),
) -> list[DomesticProductOut]:
    query = db.query(DomesticProduct)
    if project_id is not None:
        if include_children:
            query = query.filter(
                DomesticProduct.project_id.in_(resolve_scope(db, project_id, True))
            )
        else:
            query = query.filter(DomesticProduct.project_id == project_id)
    if keyword:
        query = query.filter(
            or_(
                DomesticProduct.name.like(f"%{keyword}%"),
                DomesticProduct.spec.like(f"%{keyword}%"),
            )
        )
    if supplier_name:
        query = query.filter(DomesticProduct.supplier_name.like(f"%{supplier_name}%"))
    if status_filter:
        query = query.filter(DomesticProduct.status == status_filter)
    rows = query.order_by(DomesticProduct.id.desc()).offset(skip).limit(limit).all()
    names = _project_names(db, {r.project_id for r in rows if r.project_id})
    return [_domestic_out(row, names) for row in rows]


@domestic_router.post(
    "",
    response_model=DomesticProductOut,
    status_code=status.HTTP_201_CREATED,
    summary="新增国内产品",
)
def create_domestic_product(
    payload: DomesticProductCreate, db: DbSession, user: CurrentUser
) -> DomesticProductOut:
    _ensure_project(db, payload.project_id)
    data = payload.model_dump()
    platform, source_item_id = _resolve_domestic_source(db, data.get("supplier_url"), None)
    item = DomesticProduct(**data, source_platform=platform, source_item_id=source_item_id)
    db.add(item)
    db.commit()
    db.refresh(item)
    names = _project_names(db, {item.project_id} if item.project_id else set())
    return _domestic_out(item, names)


@domestic_router.patch("/{item_id}", response_model=DomesticProductOut, summary="编辑国内产品")
def update_domestic_product(
    item_id: int, payload: DomesticProductUpdate, db: DbSession, user: CurrentUser
) -> DomesticProductOut:
    item = db.get(DomesticProduct, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="国内产品不存在")
    data = payload.model_dump(exclude_unset=True)
    if "project_id" in data:
        _ensure_project(db, data["project_id"])
    if "supplier_url" in data:
        # 链接变了就重新解析唯一值；清空链接则把平台/唯一值一并清掉
        platform, source_item_id = _resolve_domestic_source(
            db, data["supplier_url"], item.id
        )
        item.source_platform = platform
        item.source_item_id = source_item_id
    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    names = _project_names(db, {item.project_id} if item.project_id else set())
    return _domestic_out(item, names)


@domestic_router.delete(
    "/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除国内产品"
)
def delete_domestic_product(item_id: int, db: DbSession, user: CurrentUser) -> None:
    item = db.get(DomesticProduct, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="国内产品不存在")
    db.delete(item)
    db.commit()


# --- 评论分析 -----------------------------------------------------------


@review_router.get("/stats", response_model=ReviewStats, summary="评论聚合统计")
def review_stats(
    db: DbSession,
    user: CurrentUser,
    project_id: int | None = None,
    include_children: bool = Query(
        default=False, description="父级项目勾选后统计时包含子级评论，按 ASIN+内容 去重"
    ),
    asin: str | None = None,
    unassigned: bool = False,
) -> ReviewStats:
    query = db.query(NewProductReview)
    if unassigned:
        query = query.filter(NewProductReview.project_id.is_(None))
    merge = project_id is not None and include_children
    if project_id is not None:
        if merge:
            query = query.filter(
                NewProductReview.project_id.in_(resolve_scope(db, project_id, True))
            )
        else:
            query = query.filter(NewProductReview.project_id == project_id)
    if asin:
        query = query.filter(NewProductReview.asin == asin)
    rows = query.all()
    if merge:
        rows = _dedupe(rows, lambda r: (r.asin or "", (r.content or "").strip()[:200]))

    total = len(rows)
    positive = sum(1 for r in rows if r.sentiment == "positive")
    neutral = sum(1 for r in rows if r.sentiment == "neutral")
    negative = sum(1 for r in rows if r.sentiment == "negative")
    avg_rating = round(sum(r.rating for r in rows) / total, 2) if total else 0.0

    tag_counter: dict[str, int] = {}
    for row in rows:
        if row.pain_tag:
            tag_counter[row.pain_tag] = tag_counter.get(row.pain_tag, 0) + 1
    pain_tags = [
        PainTagStat(tag=tag, count=count)
        for tag, count in sorted(tag_counter.items(), key=lambda kv: kv[1], reverse=True)
    ]

    return ReviewStats(
        total=total,
        avg_rating=avg_rating,
        positive=positive,
        neutral=neutral,
        negative=negative,
        positive_rate=round(positive / total * 100, 1) if total else 0.0,
        pain_tags=pain_tags,
    )


@review_router.get(
    "/summary", response_model=list[ProjectReviewSummary], summary="按新品聚合的评论分析"
)
def review_summary(
    db: DbSession,
    user: CurrentUser,
    keyword: str | None = Query(default=None, description="按新品名称模糊搜索"),
) -> list[ProjectReviewSummary]:
    """一行一个新品：带出该新品下全部评论的评分/情感/痛点聚合。

    列出所有新品（含 0 评论的），方便看出哪些品还没采数据；
    未挂项目的评论单独归为「未归档」一行。
    """
    project_query = db.query(NewProductProject)
    if keyword:
        project_query = project_query.filter(NewProductProject.name.like(f"%{keyword}%"))
    # 有子级的父级不在这一行展示：评论都挂在子级，父级单独成行只会显示 0 条
    parent_ids = set(_children_map(db).keys())
    projects = [p for p in project_query.all() if p.id not in parent_ids]

    rows = db.query(NewProductReview).all()

    grouped: dict[int | None, list[NewProductReview]] = {}
    for row in rows:
        grouped.setdefault(row.project_id, []).append(row)

    def build(project_id: int | None, name: str | None) -> ProjectReviewSummary:
        items = grouped.get(project_id, [])
        total = len(items)
        positive = sum(1 for r in items if r.sentiment == "positive")
        neutral = sum(1 for r in items if r.sentiment == "neutral")
        negative = sum(1 for r in items if r.sentiment == "negative")
        tag_counter: dict[str, int] = {}
        for item in items:
            if item.pain_tag:
                tag_counter[item.pain_tag] = tag_counter.get(item.pain_tag, 0) + 1
        pain_tags = [
            PainTagStat(tag=tag, count=count)
            for tag, count in sorted(tag_counter.items(), key=lambda kv: kv[1], reverse=True)
        ]
        asins = {item.asin for item in items if item.asin}
        dates = [item.review_date for item in items if item.review_date]
        return ProjectReviewSummary(
            project_id=project_id,
            project_name=name,
            total=total,
            avg_rating=round(sum(r.rating for r in items) / total, 2) if total else 0.0,
            positive=positive,
            neutral=neutral,
            negative=negative,
            positive_rate=round(positive / total * 100, 1) if total else 0.0,
            asin_count=len(asins),
            pain_tags=pain_tags,
            last_review_date=max(dates) if dates else None,
        )

    result = [build(p.id, p.name) for p in projects]
    if not keyword and grouped.get(None):
        result.append(build(None, None))
    result.sort(key=lambda r: (r.total, r.project_id or 0), reverse=True)
    return result


@review_router.get("", response_model=list[ReviewOut], summary="评论列表")
def list_reviews(
    db: DbSession,
    user: CurrentUser,
    project_id: int | None = None,
    include_children: bool = Query(
        default=False, description="父级项目勾选后一并返回子级评论，按 ASIN+评论内容 去重"
    ),
    asin: str | None = None,
    sentiment: str | None = None,
    pain_tag: str | None = None,
    unassigned: bool = False,
    skip: int = 0,
    limit: int = Query(default=500, le=2000),
) -> list[ReviewOut]:
    query = db.query(NewProductReview)
    if unassigned:
        query = query.filter(NewProductReview.project_id.is_(None))
    merge = project_id is not None and include_children
    if project_id is not None:
        if merge:
            query = query.filter(
                NewProductReview.project_id.in_(resolve_scope(db, project_id, True))
            )
        else:
            query = query.filter(NewProductReview.project_id == project_id)
    if asin:
        query = query.filter(NewProductReview.asin == asin)
    if sentiment:
        query = query.filter(NewProductReview.sentiment == sentiment)
    if pain_tag:
        query = query.filter(NewProductReview.pain_tag == pain_tag)
    ordered = query.order_by(NewProductReview.id.desc())
    if merge:
        # 父子重复采集同一个 ASIN 的评论时，按 ASIN+内容去重，避免统计翻倍
        rows = _dedupe(
            ordered.all(),
            lambda r: (r.asin or "", (r.content or "").strip()[:200]),
        )
        rows = rows[skip : skip + limit]
    else:
        rows = ordered.offset(skip).limit(limit).all()
    names = _project_names(db, {r.project_id for r in rows if r.project_id})
    return [_review_out(row, names) for row in rows]


@review_router.post(
    "", response_model=ReviewOut, status_code=status.HTTP_201_CREATED, summary="新增评论"
)
def create_review(payload: ReviewCreate, db: DbSession, user: CurrentUser) -> ReviewOut:
    _ensure_project(db, payload.project_id)
    item = NewProductReview(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    names = _project_names(db, {item.project_id} if item.project_id else set())
    return _review_out(item, names)


@review_router.patch("/{item_id}", response_model=ReviewOut, summary="编辑评论")
def update_review(
    item_id: int, payload: ReviewUpdate, db: DbSession, user: CurrentUser
) -> ReviewOut:
    item = db.get(NewProductReview, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="评论不存在")
    data = payload.model_dump(exclude_unset=True)
    if "project_id" in data:
        _ensure_project(db, data["project_id"])
    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    names = _project_names(db, {item.project_id} if item.project_id else set())
    return _review_out(item, names)


@review_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除评论")
def delete_review(item_id: int, db: DbSession, user: CurrentUser) -> None:
    item = db.get(NewProductReview, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="评论不存在")
    db.delete(item)
    db.commit()


# --- 销量分析 -----------------------------------------------------------


@sales_router.get("", response_model=list[SalesAnalysisOut], summary="销量分析列表")
def list_sales(
    db: DbSession,
    user: CurrentUser,
    project_id: int | None = None,
    include_children: bool = Query(
        default=False, description="父级项目勾选后一并返回子级销量，按 ASIN+站点 去重取最新"
    ),
    asin: str | None = None,
    market: str | None = None,
    skip: int = 0,
    limit: int = Query(default=500, le=2000),
) -> list[SalesAnalysisOut]:
    query = db.query(ProductSalesAnalysis)
    merge = project_id is not None and include_children
    if project_id is not None:
        if merge:
            query = query.filter(
                ProductSalesAnalysis.project_id.in_(resolve_scope(db, project_id, True))
            )
        else:
            query = query.filter(ProductSalesAnalysis.project_id == project_id)
    if asin:
        query = query.filter(ProductSalesAnalysis.asin.like(f"%{asin}%"))
    if market:
        query = query.filter(ProductSalesAnalysis.market == market)
    ordered = query.order_by(ProductSalesAnalysis.id.desc())
    if merge:
        # 同一 ASIN 在父子下各存一条时只算一条，否则销量会重复计入
        rows = _dedupe(ordered.all(), lambda r: (r.asin, r.market))
        rows = rows[skip : skip + limit]
    else:
        rows = ordered.offset(skip).limit(limit).all()
    names = _project_names(db, {r.project_id for r in rows if r.project_id})
    return [_sales_out(row, names) for row in rows]


@sales_router.post(
    "", response_model=SalesAnalysisOut, status_code=status.HTTP_201_CREATED, summary="新增销量记录"
)
def create_sales(
    payload: SalesAnalysisCreate, db: DbSession, user: CurrentUser
) -> SalesAnalysisOut:
    _ensure_project(db, payload.project_id)
    item = ProductSalesAnalysis(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    names = _project_names(db, {item.project_id} if item.project_id else set())
    return _sales_out(item, names)


@sales_router.patch("/{item_id}", response_model=SalesAnalysisOut, summary="编辑销量记录")
def update_sales(
    item_id: int, payload: SalesAnalysisUpdate, db: DbSession, user: CurrentUser
) -> SalesAnalysisOut:
    item = db.get(ProductSalesAnalysis, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="销量记录不存在")
    data = payload.model_dump(exclude_unset=True)
    if "project_id" in data:
        _ensure_project(db, data["project_id"])
    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    names = _project_names(db, {item.project_id} if item.project_id else set())
    return _sales_out(item, names)


@sales_router.delete(
    "/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除销量记录"
)
def delete_sales(item_id: int, db: DbSession, user: CurrentUser) -> None:
    item = db.get(ProductSalesAnalysis, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="销量记录不存在")
    db.delete(item)
    db.commit()


# --- 品类ASIN库 ---------------------------------------------------------
# 数据来源：工具数据导入 → 商品查询（sellersprite_products），不另建表。
# 口径：
# - 只收「已分类」的 ASIN：sellersprite_asin_categories.category_id 非空且分类名非空，
#   分类即「新品项目」，与商品查询里的产品分类是同一套数据；
# - 商品查询按天快照，品类ASIN库是资产视图，同一 (站点, ASIN) 只取最新一天那条快照；
# - 在商品查询里改分类会实时反映到这里，清除分类即从品类ASIN库消失。

COMPETITOR_SORTABLE = {
    "created_at": SellerspriteProduct.created_at,
    "price": SellerspriteProduct.price,
    "monthly_sales": SellerspriteProduct.monthly_sales,
    "monthly_revenue": SellerspriteProduct.monthly_revenue,
    "child_sales": SellerspriteProduct.child_sales,
    "rating": SellerspriteProduct.rating,
    "rating_count": SellerspriteProduct.rating_count,
    "category_large_bsr": SellerspriteProduct.category_large_bsr,
    "category_small_bsr": SellerspriteProduct.category_small_bsr,
    "listed_days": SellerspriteProduct.listed_days,
    "seller_count": SellerspriteProduct.seller_count,
}


def _latest_snapshot(db: DbSession):
    """每个 (站点, ASIN) 的最新导入日期。"""
    return (
        db.query(
            SellerspriteProduct.market.label("market"),
            SellerspriteProduct.asin.label("asin"),
            func.max(SellerspriteProduct.created_at).label("batch_date"),
        )
        .group_by(SellerspriteProduct.market, SellerspriteProduct.asin)
        .subquery()
    )


def _market_latest_batch(db: DbSession):
    """每个站点最近一次导入的日期（站点维度，不是 ASIN 维度）。"""
    return (
        db.query(
            SellerspriteProduct.market.label("market"),
            func.max(SellerspriteProduct.created_at).label("batch_date"),
        )
        .group_by(SellerspriteProduct.market)
        .subquery()
    )


def _market_batch_dates(db: DbSession) -> dict[str, date]:
    """{站点: 最近一次导入日期}，用于标注每条 ASIN 是否属于最新批次。"""
    rows = (
        db.query(SellerspriteProduct.market, func.max(SellerspriteProduct.created_at))
        .group_by(SellerspriteProduct.market)
        .all()
    )
    return {row[0]: row[1] for row in rows}


def _competitor_query(db: DbSession):
    """品类ASIN库基础查询：最新快照 + 已分类（内连接天然过滤掉未分类）。"""
    latest = _latest_snapshot(db)
    return (
        db.query(
            SellerspriteProduct,
            SellerspriteAsinCategory.category_id,
            NewProductProject.name.label("category_name"),
            CompetitorSpec,
            CompetitorPick,
        )
        .join(
            latest,
            and_(
                SellerspriteProduct.market == latest.c.market,
                SellerspriteProduct.asin == latest.c.asin,
                SellerspriteProduct.created_at == latest.c.batch_date,
            ),
        )
        .join(
            SellerspriteAsinCategory,
            and_(
                SellerspriteAsinCategory.market == SellerspriteProduct.market,
                SellerspriteAsinCategory.asin == SellerspriteProduct.asin,
            ),
        )
        .join(
            NewProductProject,
            NewProductProject.id == SellerspriteAsinCategory.category_id,
        )
        .outerjoin(
            CompetitorSpec,
            and_(
                CompetitorSpec.market == SellerspriteProduct.market,
                CompetitorSpec.asin == SellerspriteProduct.asin,
            ),
        )
        .outerjoin(
            CompetitorPick,
            and_(
                CompetitorPick.market == SellerspriteProduct.market,
                CompetitorPick.asin == SellerspriteProduct.asin,
            ),
        )
        .filter(NewProductProject.name.isnot(None), NewProductProject.name != "")
    )


def _fee_status_conditions():
    """FBA 费用采集状态判定条件（基于 站点+ASIN，与品类库 ASIN 级粒度一致）。

    四类互斥，均以「费用表无数据」为大前提：
    - never      从未提交：任务表无记录
    - done_no_fee 任务成功但费用表仍空（异常）
    - failed     采集失败/取消：有任务、无成功记录、有 failed/canceled
    - pending    采集中：有 pending 任务、无 done/failed/canceled（费用表仍空）
    """
    market_col = SellerspriteProduct.market
    asin_col = SellerspriteProduct.asin
    fee_exists = exists().where(
        and_(AmazonFeeQuote.site == market_col, AmazonFeeQuote.asin == asin_col)
    )
    task_exists = exists().where(
        and_(AmazonFeeTask.site == market_col, AmazonFeeTask.asin == asin_col)
    )
    task_done = exists().where(
        and_(
            AmazonFeeTask.site == market_col,
            AmazonFeeTask.asin == asin_col,
            AmazonFeeTask.status == "done",
        )
    )
    task_failed = exists().where(
        and_(
            AmazonFeeTask.site == market_col,
            AmazonFeeTask.asin == asin_col,
            AmazonFeeTask.status.in_(["failed", "canceled"]),
        )
    )
    task_pending = exists().where(
        and_(
            AmazonFeeTask.site == market_col,
            AmazonFeeTask.asin == asin_col,
            AmazonFeeTask.status == "pending",
        )
    )
    return {
        "has_fee": fee_exists,
        "missing": ~fee_exists,
        "never": and_(~fee_exists, ~task_exists),
        "done_no_fee": and_(~fee_exists, task_done),
        "failed": and_(~fee_exists, ~task_done, task_failed),
        "pending": and_(~fee_exists, ~task_done, ~task_failed, task_pending),
    }


def _apply_fee_status(query, fee_status: str | None):
    """按 FBA 费用采集状态过滤品类ASIN库查询；无效值视为不过滤。"""
    if not fee_status:
        return query
    cond = _fee_status_conditions().get(fee_status)
    return query.filter(cond) if cond is not None else query


def _filter_site(query, column, market: str | None, region: str | None):
    """站点 / 区域筛选：站点优先，否则按区域展开成 IN（区域不落库）。"""
    if market:
        return query.filter(column == market)
    if region:
        codes = markets_for_region(region)
        if not codes:
            raise HTTPException(status_code=400, detail=f"未知站点区域：{region}")
        return query.filter(column.in_(codes))
    return query


def _fmt_cm(value: Decimal | None) -> str | None:
    """尺寸数字去掉无意义的尾随零：20.00 → 20，0.50 → 0.5。"""
    if value is None:
        return None
    return format(Decimal(value).normalize(), "f")


# 规格视图的原始列（不含派生列）：接口从视图只读这些列，派生值仍由 _spec_out 现算。
# 之所以不读视图的派生列，是因为 MySQL ROUND 与 Python round 在 .xxx5 边界差 0.001，
# 以 Python 为准才能保证页面显示与改造前一致（详见视图 SQL 头部说明）。
_SPEC_VIEW_RAW_COLS = (
    "id, market, asin, length_cm, width_cm, height_cm, weight_g, qty_per_set, "
    "airfryer_qt, airfryer_qt2, capacity_raw, capacity_source, capacity_unit, "
    "source, collected_by, page_title, color, price, price_raw, currency, "
    "rating, review_count, dimensions, shape, remark, updated_by_name, created_at, updated_at"
)


def _spec_row_to_obj(row) -> CompetitorSpec:
    """把规格视图的一行原始列转成瞬态 CompetitorSpec，供 _spec_out 复用派生计算。"""
    return CompetitorSpec(**dict(row))


def _spec_out(spec: CompetitorSpec | None) -> CompetitorSpecOut | None:
    """把子表记录转成带派生值的返回对象；没维护过返回 None。"""
    if spec is None:
        return None
    out = CompetitorSpecOut.model_validate(spec)
    if spec.length_cm is not None and spec.width_cm is not None and spec.height_cm is not None:
        volume = Decimal(spec.length_cm) * Decimal(spec.width_cm) * Decimal(spec.height_cm)
        out.size_text = (
            f"{_fmt_cm(spec.length_cm)}×{_fmt_cm(spec.width_cm)}×{_fmt_cm(spec.height_cm)} cm"
        )
        out.volume_cm3 = round(float(volume), 2)
        # 空运计费口径：长×宽×高(cm) ÷ 6000 = 体积重(kg)
        out.volumetric_weight_kg = round(float(volume) / 6000, 3)
    if spec.weight_g is not None and spec.qty_per_set:
        out.set_weight_g = round(float(Decimal(spec.weight_g) * spec.qty_per_set), 2)
    return out


@competitor_router.get("", response_model=CompetitorPage, summary="品类ASIN库列表")
def list_competitors(
    db: DbSession,
    user: CurrentUser,
    market: str | None = None,
    region: str | None = Query(default=None, description="站点区域，如 NA / EU（站点优先于区域）"),
    keyword: str | None = None,
    brand: str | None = None,
    category_small: str | None = None,
    uncategorized_small: bool = Query(default=False, description="只看没有小类目的商品"),
    category_id: int | None = Query(default=None, description="产品分类（新品项目 id）"),
    picked: bool = Query(default=False, description="只看已加入竞品库的 ASIN"),
    latest_only: bool = Query(
        default=False,
        description="只看该站点最新批次（隐藏已掉出最新文件的 ASIN，默认全部展示并标注）",
    ),
    fee_status: str | None = Query(
        default=None,
        description="FBA费用采集状态：has_fee/missing/never/failed/done_no_fee/pending，为空=全部",
    ),
    order_by: str = "category_small_bsr",
    order: str = "asc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
) -> CompetitorPage:
    # ---- 过滤参数交给存储过程 pro_page_asin_catinv；区域/分类子级先在 Python 展开 ----
    # 区域映射（markets_for_region）与分类父子（resolve_scope）是带维表/兜底的业务逻辑，
    # 刻意留在 Python，只把展开结果（站点列表 / 分类 id 列表）传给过程，避免两套口径漂移。
    markets_csv: str | None = None
    if not market and region:
        codes = markets_for_region(region)
        if not codes:
            raise HTTPException(status_code=400, detail=f"未知站点区域：{region}")
        markets_csv = ",".join(codes)
    category_ids_csv: str | None = None
    if category_id is not None:
        # 选父级等于「连同子级一起看」：父级自己不挂 ASIN，不带子级会查出一片空白
        category_ids_csv = ",".join(str(x) for x in resolve_scope(db, category_id, True))

    call_sql = text(
        "CALL pro_page_asin_catinv("
        ":market, :markets, :keyword, :brand, :category_small, :uncategorized_small, "
        ":category_ids, :picked, :latest_only, :fee_status, :order_by, :order, :page, :page_size)"
    )
    params = {
        "market": market or None,
        "markets": markets_csv,
        "keyword": keyword.strip() if keyword else None,
        "brand": brand or None,
        "category_small": category_small or None,
        "uncategorized_small": int(bool(uncategorized_small)),
        "category_ids": category_ids_csv,
        "picked": int(bool(picked)),
        "latest_only": int(bool(latest_only)),
        "fee_status": fee_status or None,
        # 排序字段白名单由过程内部 CASE 兜底，非法值自动回落 category_small_bsr
        "order_by": order_by,
        "order": order,
        "page": page,
        "page_size": page_size,
    }
    rows = db.execute(call_sql, params).mappings().all()
    if rows:
        total = rows[0]["total"]
    else:
        # 翻页越界（空页）：窗口函数无行可带 total，回退到第 1 页取总数
        first = db.execute(call_sql, dict(params, page=1)).mappings().all()
        total = first[0]["total"] if first else 0

    # ---- 后处理（不进存储过程）：spec 自维护规格 / 榜单链接 / 最新批次标注 ----
    # 规格数据源走视图 view_page_asin_catinv_spec（只读原始列），派生值仍由 _spec_out
    # 在 Python 现算，保证与改造前显示一致；链接拼接/批次标注仍留 Python。
    spec_map: dict[tuple[str, str], CompetitorSpec] = {}
    if rows:
        conds = " OR ".join(
            ["(market = :m%d AND asin = :a%d)" % (i, i) for i in range(len(rows))]
        )
        params_spec = {}
        for i, r in enumerate(rows):
            params_spec[f"m{i}"] = r["market"]
            params_spec[f"a{i}"] = r["asin"]
        spec_rows = db.execute(
            text(
                f"SELECT {_SPEC_VIEW_RAW_COLS} FROM view_page_asin_catinv_spec WHERE {conds}"
            ),
            params_spec,
        ).mappings().all()
        spec_map = {(s["market"], s["asin"]): _spec_row_to_obj(s) for s in spec_rows}

    market_dates = _market_batch_dates(db)
    project_links = project_link_map(
        db, [(r["category_id"], r["market"]) for r in rows]
    )
    items: list[CompetitorProductOut] = []
    for r in rows:
        data = dict(r)
        data.pop("total", None)
        data.pop("pick_created_at", None)
        data.pop("pick_remark", None)
        data.pop("pick_by_name", None)
        item = CompetitorProductOut.model_validate(data)
        item.category_small_url = project_links.get((r["category_id"], r["market"]))
        item.spec = _spec_out(spec_map.get((r["market"], r["asin"])))
        # 该站点最新批次日期 + 本条是否属于最新批次（False = 已掉出最新文件）
        latest_date = market_dates.get(r["market"])
        item.market_batch_date = latest_date
        item.in_latest_batch = bool(latest_date and r["created_at"] == latest_date)
        if r["pick_created_at"] is not None:
            item.picked = True
            item.picked_at = r["pick_created_at"]
            item.pick_remark = r["pick_remark"]
            item.pick_by_name = r["pick_by_name"]
        items.append(item)

    return CompetitorPage(items=items, total=total, page=page, page_size=page_size)


@competitor_router.get("/summary", response_model=CompetitorSummary, summary="品类ASIN库分类/站点统计")
def competitor_summary(
    db: DbSession,
    user: CurrentUser,
    market: str | None = None,
    region: str | None = None,
    picked: bool = Query(default=False, description="只统计已加入竞品库的 ASIN"),
    category_id: int | None = Query(default=None, description="产品分类（新品项目 id），与列表同口径"),
    fee_status: str | None = Query(
        default=None, description="FBA 费用采集状态，与列表同口径；用于站点/分类页签统计联动"
    ),
) -> CompetitorSummary:
    base = _competitor_query(db)
    if picked:
        base = base.filter(CompetitorPick.id.isnot(None))

    def _with_category(q):
        if category_id is not None:
            return q.filter(
                SellerspriteAsinCategory.category_id.in_(resolve_scope(db, category_id, True))
            )
        return q

    # 三套统计各自独立口径（分面统计：每个页签按「其他已选条件」计数，不统计自身维度）
    # 1) 费用页签 / total / stale / 小类目：跟随站点 + 分类，忽略费用状态自身
    fee_base = _with_category(_filter_site(base, SellerspriteProduct.market, market, region))
    sub = fee_base.with_entities(
        SellerspriteProduct.market.label("market"),
        SellerspriteProduct.category_small.label("category_small"),
        SellerspriteAsinCategory.category_id.label("category_id"),
        NewProductProject.name.label("category_name"),
    ).subquery()
    # 2) 站点页签：跟随分类 + 费用状态，忽略站点自身（选中站点后侧栏仍显示全部站点，
    #    但数字随分类/费用状态联动）
    market_base = _apply_fee_status(_with_category(base), fee_status)
    all_market_sub = market_base.with_entities(
        SellerspriteProduct.market.label("market")
    ).subquery()
    # 3) 分类树：跟随站点 + 费用状态，忽略分类自身（点分类后侧栏树不收缩）
    cat_base = _apply_fee_status(
        _filter_site(base, SellerspriteProduct.market, market, region), fee_status
    )
    cat_tree_sub = cat_base.with_entities(
        SellerspriteProduct.market.label("market"),
        SellerspriteProduct.category_small.label("category_small"),
        SellerspriteAsinCategory.category_id.label("category_id"),
        NewProductProject.name.label("category_name"),
    ).subquery()

    total = db.query(func.count()).select_from(sub).scalar() or 0

    # 掉出最新批次的 ASIN 数（展示的是它最后出现那天的数据）
    latest = _market_latest_batch(db)
    stale_total = (
        fee_base.with_entities(func.count(SellerspriteProduct.id))
        .join(latest, latest.c.market == SellerspriteProduct.market)
        .filter(SellerspriteProduct.created_at != latest.c.batch_date)
        .order_by(None)
        .scalar()
        or 0
    )
    # FBA 费用采集状态角标：四类互斥，合计 = missing（基于站点+分类范围，不统计费用状态自身）
    fee_conds = _fee_status_conditions()
    fee_counts = {
        key: (
            fee_base.filter(cond)
            .with_entities(func.count(SellerspriteProduct.id))
            .order_by(None)
            .scalar()
            or 0
        )
        for key, cond in (
            ("never", fee_conds["never"]),
            ("failed", fee_conds["failed"]),
            ("done_no_fee", fee_conds["done_no_fee"]),
            ("pending", fee_conds["pending"]),
        )
    }
    fee_status_stat = CompetitorFeeStatusStat(
        never=int(fee_counts["never"]),
        failed=int(fee_counts["failed"]),
        done_no_fee=int(fee_counts["done_no_fee"]),
        pending=int(fee_counts["pending"]),
        total=int(
            fee_counts["never"]
            + fee_counts["failed"]
            + fee_counts["done_no_fee"]
            + fee_counts["pending"]
        ),
    )

    # 分类树跟随站点+费用状态统计（不受 category_id 过滤），点分类后侧栏结构保持不变
    cat_rows = (
        db.query(cat_tree_sub.c.category_id, cat_tree_sub.c.category_name, func.count())
        .group_by(cat_tree_sub.c.category_id, cat_tree_sub.c.category_name)
        .order_by(func.count().desc(), cat_tree_sub.c.category_name)
        .all()
    )
    # 站点分布跟随分类+费用状态统计（不受站点自身过滤），选中站点后侧栏仍列出全部站点
    market_rows = (
        db.query(all_market_sub.c.market, func.count())
        .group_by(all_market_sub.c.market)
        .order_by(all_market_sub.c.market)
        .all()
    )
    # 侧栏按父子两级展示：cat_rows 只有真正挂了 ASIN 的分类（都在子级），
    # 这里把父级补成一行汇总，视觉上才能看出「硅胶盘 → 双耳结构 / 空气炸锅」
    projects = {row.id: row for row in db.query(NewProductProject).all()}
    children = _children_map(db)
    stats: dict[int, CompetitorCategoryStat] = {}
    for cat_id, cat_name, count in cat_rows:
        cat_id = int(cat_id) if cat_id is not None else None
        if cat_id is None:
            continue
        project = projects.get(cat_id)
        stats[cat_id] = CompetitorCategoryStat(
            category_id=cat_id,
            category_name=cat_name or (project.name if project else ""),
            count=int(count),
            parent_id=project.parent_id if project else None,
            level=(project.level or 1) if project else 1,
            has_children=bool(children.get(cat_id)),
        )

    # 父级汇总：只有两级，子级有数据就给父级累加一行
    for child_id, stat in list(stats.items()):
        parent_id = stat.parent_id
        if parent_id is None:
            continue
        parent = projects.get(parent_id)
        if parent is None:
            continue
        target = stats.get(parent_id)
        if target is None:
            target = CompetitorCategoryStat(
                category_id=parent_id,
                category_name=parent.name,
                count=0,
                parent_id=parent.parent_id,
                level=parent.level or 1,
                has_children=True,
            )
            stats[parent_id] = target
        target.count += stat.count

    # 排序：父级按数量降序，子级紧跟父级
    def _by_count(item: CompetitorCategoryStat):
        return (-item.count, item.category_name)

    roots = sorted([item for item in stats.values() if item.parent_id is None], key=_by_count)
    ordered: list[CompetitorCategoryStat] = []
    for root in roots:
        ordered.append(root)
        ordered.extend(
            sorted(
                [item for item in stats.values() if item.parent_id == root.category_id],
                key=_by_count,
            )
        )

    # 小类目分布：跟随当前站点/区域（与分类统计同口径）
    small_rows = (
        db.query(sub.c.category_small, func.count())
        .group_by(sub.c.category_small)
        .order_by(func.count().desc())
        .all()
    )
    category_small_options = [
        CategorySmallOption(name=row[0], count=int(row[1])) for row in small_rows if row[0]
    ]
    uncategorized_small_count = sum(int(row[1]) for row in small_rows if not row[0])

    return CompetitorSummary(
        total=int(total),
        category_small_options=category_small_options,
        uncategorized_small_count=int(uncategorized_small_count),
        stale_total=int(stale_total),
        fee_status=fee_status_stat,
        categories=ordered,
        markets=[
            CompetitorMarketStat(market=row[0], count=int(row[1])) for row in market_rows
        ],
    )


# --- ASIN 自维护规格（子表 competitor_specs） ----------------------------
# 快照表每天导入会换行，手工维护的长宽高/重量/套装件数必须落在独立子表，
# 唯一键是「站点 + ASIN」，PUT 覆盖式保存，留空的字段即清空。


@competitor_router.get(
    "/{market}/{asin}/spec", response_model=CompetitorSpecOut | None, summary="ASIN 规格详情"
)
def get_competitor_spec(
    market: str, asin: str, db: DbSession, user: CurrentUser
) -> CompetitorSpecOut | None:
    # 规格详情走视图，只取原始列；派生值由 _spec_out 现算（口径与列表一致）
    row = db.execute(
        text(
            f"SELECT {_SPEC_VIEW_RAW_COLS} FROM view_page_asin_catinv_spec "
            "WHERE market = :m AND asin = :a LIMIT 1"
        ),
        {"m": market.strip().upper(), "a": asin.strip().upper()},
    ).mappings().first()
    return _spec_out(_spec_row_to_obj(row) if row is not None else None)


@competitor_router.put(
    "/{market}/{asin}/spec", response_model=CompetitorSpecOut, summary="保存 ASIN 规格"
)
def upsert_competitor_spec(
    market: str,
    asin: str,
    payload: CompetitorSpecPayload,
    db: DbSession,
    user: CurrentUser,
) -> CompetitorSpecOut:
    market_code = market.strip().upper()
    asin_code = asin.strip().upper()
    if not asin_code:
        raise HTTPException(status_code=422, detail="ASIN 不能为空")
    spec = (
        db.query(CompetitorSpec)
        .filter(CompetitorSpec.market == market_code, CompetitorSpec.asin == asin_code)
        .one_or_none()
    )
    if spec is None:
        spec = CompetitorSpec(market=market_code, asin=asin_code)
        db.add(spec)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(spec, field, value)
    spec.updated_by_name = user.full_name or user.username
    try:
        db.commit()
    except IntegrityError:
        # 并发下两个人同时新建：回滚后提示重试，不覆盖对方数据
        db.rollback()
        raise HTTPException(status_code=409, detail="该 ASIN 规格刚被其他人创建，请刷新后重试")
    db.refresh(spec)
    result = _spec_out(spec)
    if result is None:  # 理论上不会发生，兜底避免返回 None
        raise HTTPException(status_code=500, detail="规格保存后读取失败")
    return result


@competitor_router.delete("/{market}/{asin}/spec", summary="清除 ASIN 规格")
def delete_competitor_spec(
    market: str, asin: str, db: DbSession, user: CurrentUser
) -> None:
    spec = (
        db.query(CompetitorSpec)
        .filter(
            CompetitorSpec.market == market.strip().upper(),
            CompetitorSpec.asin == asin.strip().upper(),
        )
        .one_or_none()
    )
    if spec is None:
        return
    db.delete(spec)
    db.commit()


# --- 硅胶盘容量采集（紫鸟插件上报 ASIN+站点） ----------------------------
# 插件在亚马逊商品页右键采集，ASIN+站点落 amz_asin_spec。
# 容量由人在插件面板里填（填了才带 qt/qt2 上来），落库即手工值，允许覆盖；
# 没带容量的只补缺行，来源信息（source/collected_by/page_title）空着才填。


@competitor_router.post(
    "/plugin/asin-ingest",
    response_model=AsinIngestOut,
    summary="插件上报采集的 ASIN（硅胶盘容量采集）",
)
def plugin_asin_ingest(
    payload: AsinIngestIn, db: DbSession, user: IngestUser
) -> AsinIngestOut:
    who = ""
    if user is not None:
        who = (user.full_name or user.username or "").strip()[:64]
    elif payload.collected_by:
        who = payload.collected_by.strip()[:64]

    results: list[AsinIngestItemResult] = []
    saved = refreshed = invalid = 0
    seen: set[tuple[str, str]] = set()

    for item in payload.items[:100]:
        market = (item.market or "").strip().upper()
        asin = (item.asin or "").strip().upper()
        if not (market and asin):
            parsed = _parse_asin_page(item.url)
            if parsed:
                market = market or parsed[0]
                asin = asin or parsed[1]

        if not market or not asin or not re.fullmatch(r"[A-Z0-9]{10}", asin):
            invalid += 1
            results.append(
                AsinIngestItemResult(
                    asin=asin or None,
                    market=market or None,
                    status="invalid",
                    reason="无法从链接解析出 ASIN 和站点",
                )
            )
            continue

        key = (market, asin)
        if key in seen:
            refreshed += 1
            results.append(AsinIngestItemResult(asin=asin, market=market, status="refreshed"))
            continue
        seen.add(key)

        row = (
            db.query(CompetitorSpec)
            .filter(CompetitorSpec.market == market, CompetitorSpec.asin == asin)
            .one_or_none()
        )
        if row is None:
            row = CompetitorSpec(
                market=market,
                asin=asin,
                source=(payload.source or "zniao-plugin").strip()[:32],
                collected_by=who or None,
                page_title=(item.title or "").strip()[:300] or None,
            )
            db.add(row)
            saved += 1
            status = "saved"
        else:
            # 已存在：只补空着的来源信息，容量等业务字段一律不动
            if not row.source:
                row.source = (payload.source or "zniao-plugin").strip()[:32]
            if not row.collected_by and who:
                row.collected_by = who
            if not row.page_title and item.title:
                row.page_title = item.title.strip()[:300] or None
            refreshed += 1
            status = "refreshed"

        # 插件面板里填了容量就一并写入（这就是手工值，允许覆盖旧值）；没填不动
        # 单位跟着面板选择走：选什么存什么（qt / l / inch），记进 capacity_unit
        unit = (item.unit or "qt").strip().lower() or "qt"
        qt = _capacity_value(item.qt)
        qt2 = _capacity_value(item.qt2)
        if qt is not None:
            row.airfryer_qt = qt
        if qt2 is not None:
            row.airfryer_qt2 = qt2
        if qt is not None or qt2 is not None:
            row.capacity_unit = unit[:4]
            row.capacity_source = "manual"

        # 面板里填了颜色就写入（明确维护，允许覆盖旧值）；没填不动
        if item.color is not None and item.color.strip():
            row.color = item.color.strip()[:32]

        # 商品事实字段（单价/评分/评论数/尺寸/形状）：填了就覆盖为最新采集值
        if item.price is not None:
            row.price = Decimal(str(item.price))
        if item.price_raw:
            row.price_raw = item.price_raw.strip()[:16]
        if item.currency is not None and item.currency.strip():
            row.currency = item.currency.strip().upper()[:8]
        if item.rating is not None:
            row.rating = Decimal(str(item.rating))
        if item.review_count is not None:
            row.review_count = item.review_count
        if item.dimensions is not None and item.dimensions.strip():
            row.dimensions = item.dimensions.strip()[:64]
        if item.shape is not None and item.shape.strip():
            row.shape = item.shape.strip()[:32]

        # 面板里选了归集项目就写 amz_asin_category（人的明确选择，覆盖旧归集）
        if item.category_id:
            _upsert_asin_category(db, market, asin, item.category_id)

        results.append(AsinIngestItemResult(asin=asin, market=market, status=status))

    db.commit()
    return AsinIngestOut(saved=saved, refreshed=refreshed, invalid=invalid, items=results)


@competitor_router.get(
    "/plugin/asin-spec",
    response_model=AsinSpecLookupOut,
    summary="插件回显：按 ASIN+站点查已存的内胆容量",
)
def plugin_asin_spec(
    market: str, asin: str, db: DbSession, user: IngestUser
) -> AsinSpecLookupOut:
    market_code = market.strip().upper()
    asin_code = asin.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{10}", asin_code):
        raise HTTPException(status_code=422, detail="ASIN 格式不对")

    spec = (
        db.query(CompetitorSpec)
        .filter(CompetitorSpec.market == market_code, CompetitorSpec.asin == asin_code)
        .one_or_none()
    )

    # 标题优先用卖家精灵最新快照，快照外（插件现采的）退回插件记的页面标题
    snap_title = (
        db.query(SellerspriteProduct.title)
        .filter(
            SellerspriteProduct.market == market_code,
            SellerspriteProduct.asin == asin_code,
        )
        .order_by(SellerspriteProduct.created_at.desc())
        .limit(1)
        .scalar()
    )
    title = (snap_title or (spec.page_title if spec else None) or None)

    # 已归集的项目（两级：父名 / 子名）
    cat_row = (
        db.query(SellerspriteAsinCategory.category_id)
        .filter(
            SellerspriteAsinCategory.market == market_code,
            SellerspriteAsinCategory.asin == asin_code,
        )
        .one_or_none()
    )
    category_id = cat_row[0] if cat_row else None
    category_name = None
    if category_id:
        project = db.get(NewProductProject, category_id)
        if project is not None:
            parent = db.get(NewProductProject, project.parent_id) if project.parent_id else None
            category_name = f"{parent.name} / {project.name}" if parent else project.name

    return AsinSpecLookupOut(
        market=market_code,
        asin=asin_code,
        exists=spec is not None,
        qt=float(spec.airfryer_qt) if spec is not None and spec.airfryer_qt is not None else None,
        qt2=float(spec.airfryer_qt2) if spec is not None and spec.airfryer_qt2 is not None else None,
        unit=(spec.capacity_unit or "qt") if spec is not None else None,
        color=(spec.color if spec is not None else None),
        price=float(spec.price) if spec is not None and spec.price is not None else None,
        price_raw=(spec.price_raw if spec is not None else None),
        currency=(spec.currency if spec is not None else None),
        rating=float(spec.rating) if spec is not None and spec.rating is not None else None,
        review_count=(spec.review_count if spec is not None else None),
        dimensions=(spec.dimensions if spec is not None else None),
        shape=(spec.shape if spec is not None else None),
        title=title,
        category_id=category_id,
        category_name=category_name,
    )


@competitor_router.get(
    "/plugin/projects",
    response_model=list[PluginProjectOut],
    summary="插件用：可归集的新品项目（两级平铺）",
)
def plugin_projects(db: DbSession, user: IngestUser) -> list[PluginProjectOut]:
    rows = (
        db.query(NewProductProject)
        .order_by(NewProductProject.sort, NewProductProject.id)
        .all()
    )
    parents = {row.id: row.name for row in rows if row.parent_id is None}
    out: list[PluginProjectOut] = []
    for row in rows:
        if row.parent_id is None:
            out.append(
                PluginProjectOut(id=row.id, name=row.name, level=1, parent_id=None, path=row.name)
            )
        else:
            parent_name = parents.get(row.parent_id, "")
            path = f"{parent_name} / {row.name}" if parent_name else row.name
            out.append(
                PluginProjectOut(
                    id=row.id,
                    name=row.name,
                    level=2,
                    parent_id=row.parent_id,
                    path=path,
                )
            )
    return out


@competitor_router.get(
    "/spec-pending-capacity",
    response_model=SpecPendingPage,
    summary="内胆容量待维护列表（硅胶盘容量采集）",
)
def spec_pending_capacity(
    db: DbSession,
    user: CurrentUser,
    limit: int = Query(default=200, ge=1, le=1000),
) -> SpecPendingPage:
    # 每个快照 ASIN 的最新标题（同一 ASIN 每天导一批，取 created_at 最大那行）
    snap_max = (
        db.query(
            SellerspriteProduct.market.label("market"),
            SellerspriteProduct.asin.label("asin"),
            func.max(SellerspriteProduct.created_at).label("max_created"),
        )
        .group_by(SellerspriteProduct.market, SellerspriteProduct.asin)
        .subquery()
    )
    snap_rows = (
        db.query(
            SellerspriteProduct.market,
            SellerspriteProduct.asin,
            SellerspriteProduct.title,
        )
        .join(
            snap_max,
            and_(
                SellerspriteProduct.market == snap_max.c.market,
                SellerspriteProduct.asin == snap_max.c.asin,
                SellerspriteProduct.created_at == snap_max.c.max_created,
            ),
        )
        .all()
    )
    snap_titles = {(market, asin): title for market, asin, title in snap_rows}

    specs = (
        db.query(CompetitorSpec)
        .filter(CompetitorSpec.airfryer_qt.is_(None))
        .order_by(CompetitorSpec.created_at.desc(), CompetitorSpec.id.desc())
        .limit(limit)
        .all()
    )

    items: list[SpecPendingOut] = []
    for spec in specs:
        base = _spec_out(spec)
        if base is None:
            continue
        key = (spec.market, spec.asin)
        items.append(
            SpecPendingOut(
                **base.model_dump(),
                in_snapshot=key in snap_titles,
                title=snap_titles.get(key) or spec.page_title,
                collected_by=spec.collected_by,
                collected_at=spec.created_at,
            )
        )

    total = (
        db.query(func.count(CompetitorSpec.id))
        .filter(CompetitorSpec.airfryer_qt.is_(None))
        .scalar()
        or 0
    )

    return SpecPendingPage(total=total, items=items)


# --- 竞品名单（从品类ASIN库勾选加入） ------------------------------------
# --- 标题提取容量（按分类配置规则，目前开放「硅胶盘-空气炸锅」「硅胶盘-双耳结构」）-----------
# 提取结果写进 competitor_specs，source=regex；手工改过的行默认不覆盖。


@competitor_router.post(
    "/extract-specs",
    response_model=CompetitorExtractResult,
    summary="按分类批量从标题提取容量",
)
def extract_competitor_specs(
    payload: CompetitorExtractPayload, db: DbSession, user: CurrentUser
) -> CompetitorExtractResult:
    project = db.get(NewProductProject, payload.category_id)
    if project is None:
        raise HTTPException(status_code=404, detail="产品分类不存在")
    extractor = extractor_for(project.name)
    if extractor is None:
        raise HTTPException(
            status_code=400, detail=f"分类「{project.name}」还没有配置标题提取规则"
        )

    latest = _latest_snapshot(db)
    rows = (
        db.query(
            SellerspriteProduct.market,
            SellerspriteProduct.asin,
            SellerspriteProduct.title,
        )
        .join(
            latest,
            and_(
                SellerspriteProduct.market == latest.c.market,
                SellerspriteProduct.asin == latest.c.asin,
                SellerspriteProduct.created_at == latest.c.batch_date,
            ),
        )
        .join(
            SellerspriteAsinCategory,
            and_(
                SellerspriteAsinCategory.market == SellerspriteProduct.market,
                SellerspriteAsinCategory.asin == SellerspriteProduct.asin,
            ),
        )
        .filter(SellerspriteAsinCategory.category_id == payload.category_id)
        .all()
    )

    # 同一 ASIN 理论上只有一行最新快照，去重兜底避免重复计算
    items: dict[tuple[str, str], str | None] = {}
    for market, asin, title in rows:
        items.setdefault((market, asin), title)

    markets = {market for market, _ in items}
    asins = {asin for _, asin in items}
    specs = {}
    if markets and asins:
        for spec in (
            db.query(CompetitorSpec)
            .filter(CompetitorSpec.market.in_(markets), CompetitorSpec.asin.in_(asins))
            .all()
        ):
            specs[(spec.market, spec.asin)] = spec

    filled = skipped = missed = 0
    for (market, asin), title in items.items():
        spec = specs.get((market, asin))
        if (
            spec is not None
            and spec.capacity_source == "manual"
            and spec.airfryer_qt is not None
            and not payload.overwrite
        ):
            skipped += 1
            continue
        hit = extractor(title or "")
        if hit.qt is None:
            missed += 1
            continue
        if spec is None:
            spec = CompetitorSpec(market=market, asin=asin)
            db.add(spec)
            specs[(market, asin)] = spec
        spec.airfryer_qt = hit.qt
        spec.capacity_raw = hit.raw
        spec.capacity_source = "regex"
        spec.capacity_unit = hit.unit
        spec.updated_by_name = user.full_name or user.username
        filled += 1

    db.commit()
    return CompetitorExtractResult(
        total=len(items),
        filled=filled,
        skipped=skipped,
        missed=missed,
        category_name=project.name,
    )


@competitor_router.post(
    "/{market}/{asin}/extract-spec",
    response_model=CompetitorSpecOut,
    summary="按标题提取单个 ASIN 的容量",
)
def extract_competitor_spec(
    market: str,
    asin: str,
    db: DbSession,
    user: CurrentUser,
    overwrite: bool = Query(default=False, description="覆盖手工填写的容量"),
) -> CompetitorSpecOut:
    market_code = market.strip().upper()
    asin_code = asin.strip().upper()
    title = (
        db.query(SellerspriteProduct.title)
        .filter(
            SellerspriteProduct.market == market_code,
            SellerspriteProduct.asin == asin_code,
        )
        .order_by(SellerspriteProduct.created_at.desc())
        .limit(1)
        .scalar()
    )
    if title is None:
        raise HTTPException(status_code=404, detail="该 ASIN 还没有标题数据")

    category_name = (
        db.query(NewProductProject.name)
        .join(
            SellerspriteAsinCategory,
            SellerspriteAsinCategory.category_id == NewProductProject.id,
        )
        .filter(
            SellerspriteAsinCategory.market == market_code,
            SellerspriteAsinCategory.asin == asin_code,
        )
        .limit(1)
        .scalar()
    )
    extractor = extractor_for(category_name)
    if extractor is None:
        raise HTTPException(
            status_code=400,
            detail=f"分类「{category_name or '未分类'}」还没有配置标题提取规则",
        )

    hit = extractor(title)
    if hit.qt is None:
        raise HTTPException(status_code=422, detail="标题里没找到容量，未写入")

    spec = (
        db.query(CompetitorSpec)
        .filter(CompetitorSpec.market == market_code, CompetitorSpec.asin == asin_code)
        .one_or_none()
    )
    if (
        spec is not None
        and spec.capacity_source == "manual"
        and spec.airfryer_qt is not None
        and not overwrite
    ):
        raise HTTPException(status_code=409, detail="该 ASIN 容量是手工填写的，如需覆盖请勾选覆盖")
    if spec is None:
        spec = CompetitorSpec(market=market_code, asin=asin_code)
        db.add(spec)
    spec.airfryer_qt = hit.qt
    spec.capacity_raw = hit.raw
    spec.capacity_source = "regex"
    spec.capacity_unit = hit.unit
    spec.updated_by_name = user.full_name or user.username
    db.commit()
    db.refresh(spec)
    result = _spec_out(spec)
    if result is None:
        raise HTTPException(status_code=500, detail="容量保存后读取失败")
    return result


# competitor_picks 只记勾选关系，按「站点 + ASIN」唯一：
# 重复加入幂等跳过；ASIN 的销售/规格数据仍从最新快照与规格子表 join 出来。


@picks_router.post("", response_model=CompetitorPickResult, summary="批量加入竞品库")
def add_picks(payload: CompetitorPickCreate, db: DbSession, user: CurrentUser) -> CompetitorPickResult:
    changed = skipped = 0
    for item in payload.items:
        market_code = item.market.strip().upper()
        asin_code = item.asin.strip().upper()
        if not asin_code:
            skipped += 1
            continue
        exists = (
            db.query(CompetitorPick)
            .filter(CompetitorPick.market == market_code, CompetitorPick.asin == asin_code)
            .one_or_none()
        )
        if exists is not None:
            skipped += 1
            continue
        db.add(
            CompetitorPick(
                market=market_code,
                asin=asin_code,
                remark=item.remark,
                created_by_name=user.full_name or user.username,
            )
        )
        changed += 1
    db.commit()
    return CompetitorPickResult(changed=changed, skipped=skipped)


@picks_router.post("/batch-remove", response_model=CompetitorPickResult, summary="批量移出竞品库")
def batch_remove_picks(
    payload: CompetitorPickRemove, db: DbSession, user: CurrentUser
) -> CompetitorPickResult:
    changed = skipped = 0
    for item in payload.items:
        row = (
            db.query(CompetitorPick)
            .filter(
                CompetitorPick.market == item.market.strip().upper(),
                CompetitorPick.asin == item.asin.strip().upper(),
            )
            .one_or_none()
        )
        if row is None:
            skipped += 1
            continue
        db.delete(row)
        changed += 1
    db.commit()
    return CompetitorPickResult(changed=changed, skipped=skipped)


@picks_router.delete("/{market}/{asin}", response_model=CompetitorPickResult, summary="移出竞品库（单个）")
def remove_pick(
    market: str, asin: str, db: DbSession, user: CurrentUser
) -> CompetitorPickResult:
    row = (
        db.query(CompetitorPick)
        .filter(
            CompetitorPick.market == market.strip().upper(),
            CompetitorPick.asin == asin.strip().upper(),
        )
        .one_or_none()
    )
    if row is None:
        return CompetitorPickResult(changed=0, skipped=1)
    db.delete(row)
    db.commit()
    return CompetitorPickResult(changed=1, skipped=0)
