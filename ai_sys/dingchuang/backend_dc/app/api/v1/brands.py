"""品牌管理：基础资料下的品牌主数据 CRUD（方案A，暂不与产品表联动）。"""

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_

from app.api.deps import DbSession, SuperUser
from app.models import Brand
from app.schemas.product import BrandCreate, BrandOut, BrandUpdate

router = APIRouter(prefix="/brands", tags=["品牌管理"])


@router.get("", response_model=list[BrandOut], summary="品牌列表")
def list_brands(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status_filter: str | None = Query(None, alias="status", description="按状态筛选"),
    keyword: str | None = Query(None, description="品牌名称/编码 模糊搜索"),
) -> list[Brand]:
    query = db.query(Brand)
    if status_filter:
        query = query.filter(Brand.status == status_filter)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(or_(Brand.name.like(like), Brand.code.like(like)))
    return query.order_by(Brand.sort, Brand.id).offset(skip).limit(limit).all()


@router.post("", response_model=BrandOut, status_code=status.HTTP_201_CREATED, summary="创建品牌")
def create_brand(payload: BrandCreate, db: DbSession, _: SuperUser) -> Brand:
    if db.query(Brand).filter(Brand.name == payload.name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="品牌名称已存在")

    brand = Brand(**payload.model_dump())
    db.add(brand)
    db.commit()
    db.refresh(brand)
    return brand


@router.get("/{brand_id}", response_model=BrandOut, summary="品牌详情")
def get_brand(brand_id: int, db: DbSession, _: SuperUser) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="品牌不存在")
    return brand


@router.patch("/{brand_id}", response_model=BrandOut, summary="更新品牌")
def update_brand(brand_id: int, payload: BrandUpdate, db: DbSession, _: SuperUser) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="品牌不存在")

    data = payload.model_dump(exclude_unset=True)
    new_name = data.get("name")
    if new_name and new_name != brand.name:
        if db.query(Brand).filter(Brand.name == new_name).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="品牌名称已存在")

    for key, value in data.items():
        setattr(brand, key, value)
    db.commit()
    db.refresh(brand)
    return brand


@router.delete("/{brand_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除品牌")
def delete_brand(brand_id: int, db: DbSession, _: SuperUser) -> None:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="品牌不存在")
    db.delete(brand)
    db.commit()
