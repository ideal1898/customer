from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession, SuperUser
from app.models import AddressUsage, Company, Shop
from app.schemas.company import CompanyCreate, CompanyOut, CompanyUpdate, CompanyUpsertOut

router = APIRouter(prefix="/companies", tags=["公司主体"])

# 这些字段在 upsert 更新时跳过：
# - status：人工启用/停用状态不该被重新导入 PDF 重置
# - source_doc_imported_at：由服务端写入，不接受客户端传入
UPSERT_SKIP_KEYS = frozenset({"status", "source_doc_imported_at"})


def _upsert_result(company: Company, action: str) -> CompanyUpsertOut:
    # 先按 CompanyOut 序列化 ORM 对象，再补 action（action 不在模型上，
    # 直接 model_validate(orm) 会因缺字段报 ValidationError）。
    return CompanyUpsertOut(**CompanyOut.model_validate(company).model_dump(), action=action)


@router.get("", response_model=list[CompanyOut], summary="公司主体列表")
def list_companies(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    region: str | None = Query(None, description="按注册地区筛选 mainland/hongkong"),
    keyword: str | None = Query(
        None, description="公司名称/公司简称/英文名称/信用代码/注册编号 模糊搜索"
    ),
) -> list[Company]:
    query = db.query(Company)
    if region:
        query = query.filter(Company.region == region)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(
                Company.company_name.like(like),
                Company.short_name.like(like),
                Company.company_name_en.like(like),
                Company.credit_code.like(like),
            )
        )
    return (
        query.order_by(Company.region, Company.id).offset(skip).limit(limit).all()
    )


@router.post("", response_model=CompanyOut, status_code=status.HTTP_201_CREATED, summary="创建公司主体")
def create_company(payload: CompanyCreate, db: DbSession, _: SuperUser) -> Company:
    if db.query(Company).filter(Company.company_name == payload.company_name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="公司名称已存在")
    if (
        payload.credit_code
        and db.query(Company).filter(Company.credit_code == payload.credit_code).first()
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="该信用代码/注册编号已存在"
        )

    company = Company(**payload.model_dump())
    db.add(company)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="公司名称或信用代码/注册编号已存在"
        )
    db.refresh(company)
    return company


@router.post("/upsert", response_model=CompanyUpsertOut, summary="按公司注册编号导入/更新公司主体")
def upsert_company(payload: CompanyCreate, db: DbSession, _: SuperUser) -> CompanyUpsertOut:
    """PDF 导入专用：以 credit_code 为业务唯一键，存在则更新、不存在则新建。

    物理主键始终是自增 id，不会被改写；这样重新导入（如 BR 换证）不会产生重复行，
    也不会撞 company_name 唯一约束。更新时跳过空值，避免本次未解析到的字段
    把上一次已存的值或人工补录值清掉。
    """
    code = (payload.credit_code or "").strip()
    name = payload.company_name.strip()

    company = None
    if code:
        company = db.query(Company).filter(Company.credit_code == code).first()
    if company is None:
        # 兼容早期未填编号、或公司编号变更的历史数据
        company = db.query(Company).filter(Company.company_name == name).first()

    data = payload.model_dump(exclude_unset=True)

    if company is not None:
        # 若本次导入的公司名与库中另一条记录重名，拒绝更新，避免撞 uq_company_name
        new_name = data.get("company_name")
        if new_name and new_name != company.company_name:
            dup = (
                db.query(Company)
                .filter(Company.company_name == new_name, Company.id != company.id)
                .first()
            )
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT, detail="公司名称已存在"
                )
        for key, value in data.items():
            if key in UPSERT_SKIP_KEYS:
                continue
            if value is None or (isinstance(value, str) and not value.strip()):
                continue  # 空值不覆盖已有数据
            setattr(company, key, value)
        company.source_doc_imported_at = datetime.now()
        action = "updated"
    else:
        company = Company(**payload.model_dump())
        company.source_doc_imported_at = datetime.now()
        db.add(company)
        action = "created"

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="公司名称或信用代码/注册编号已存在（与其他记录冲突）",
        )
    db.refresh(company)
    return _upsert_result(company, action)


@router.get("/region-counts", summary="按注册地区统计公司主体数量")
def region_counts(db: DbSession, _: SuperUser) -> dict[str, int]:
    """侧边栏数量徽标：按全量数据统计，避免列表 limit/筛选导致计数失真。

    必须注册在 /{company_id} 之前，否则 "region-counts" 会被路径参数当成 int
    解析而返回 422。
    """
    rows = db.query(Company.region, func.count(Company.id)).group_by(Company.region).all()
    counts = {str(region): int(n) for region, n in rows}
    counts["total"] = sum(counts.values())
    return counts


@router.get("/{company_id}", response_model=CompanyOut, summary="公司主体详情")
def get_company(company_id: int, db: DbSession, _: SuperUser) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公司主体不存在")
    return company


@router.patch("/{company_id}", response_model=CompanyOut, summary="更新公司主体")
def update_company(
    company_id: int, payload: CompanyUpdate, db: DbSession, _: SuperUser
) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公司主体不存在")

    data = payload.model_dump(exclude_unset=True)
    new_name = data.get("company_name")
    if new_name and new_name != company.company_name:
        if db.query(Company).filter(Company.company_name == new_name).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="公司名称已存在")
    new_code = data.get("credit_code")
    if new_code and new_code != company.credit_code:
        dup = db.query(Company).filter(Company.credit_code == new_code).first()
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="该信用代码/注册编号已存在"
            )

    for key, value in data.items():
        setattr(company, key, value)
    db.commit()
    db.refresh(company)
    return company


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除公司主体")
def delete_company(company_id: int, db: DbSession, _: SuperUser) -> None:
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公司主体不存在")

    # 被店铺引用时禁止删除：否则店铺会留下指向不存在主体的 company_id
    ref_count = (
        db.query(func.count(Shop.id)).filter(Shop.company_id == company_id).scalar() or 0
    )
    usage_count = (
        db.query(func.count(AddressUsage.id))
        .filter(AddressUsage.company_id == company_id)
        .scalar()
        or 0
    )
    if usage_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该公司主体已被 {usage_count} 条地址使用记录引用，请先删除这些记录后再删除",
        )
    if ref_count:
        sample = (
            db.query(Shop.shop_name)
            .filter(Shop.company_id == company_id)
            .order_by(Shop.id)
            .limit(3)
            .all()
        )
        names = "、".join(row[0] for row in sample)
        suffix = "等" if ref_count > len(sample) else ""
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该公司主体已被 {ref_count} 个店铺引用（{names}{suffix}），请先修改这些店铺的公司主体后再删除",
        )

    db.delete(company)
    db.commit()
