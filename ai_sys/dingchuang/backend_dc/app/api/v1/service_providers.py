"""基础资料 - 服务商 API。

路由：/service-providers
编码：保存时自动生成 SP + 5 位流水，允许断号。
"""

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select

from app.api.deps import CurrentUser, DbSession
from app.core.code_seq import next_code
from app.models.service_provider import ServiceProvider
from app.schemas.service_provider import (
    ServiceProviderIn,
    ServiceProviderOut,
    ServiceProviderUpdate,
)

router = APIRouter(prefix="/service-providers", tags=["基础资料-服务商"])

SERVICE_PROVIDER_CODE_TYPE = "service_provider"


@router.get("", response_model=list[ServiceProviderOut])
def list_service_providers(
    db: DbSession,
    user: CurrentUser,
    keyword: str | None = Query(None, description="编码/名称/联系人/收款账号模糊搜索"),
    type_flag: str | None = Query(None, description="服务类型精确匹配（中文）"),
    is_active: bool | None = Query(None),
):
    stmt = select(ServiceProvider).order_by(ServiceProvider.id.desc())
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(
            or_(
                ServiceProvider.code.like(like),
                ServiceProvider.name.like(like),
                ServiceProvider.contact_person.like(like),
                ServiceProvider.account.like(like),
            )
        )
    if type_flag:
        stmt = stmt.where(ServiceProvider.types.contains(type_flag))
    if is_active is not None:
        stmt = stmt.where(ServiceProvider.is_active == is_active)
    return list(db.scalars(stmt))


@router.post("", response_model=ServiceProviderOut)
def create_service_provider(db: DbSession, user: CurrentUser, data: ServiceProviderIn):
    payload = data.model_dump()
    code = (payload.pop("code", None) or "").strip()
    if not code:
        code = next_code(
            db,
            code_type=SERVICE_PROVIDER_CODE_TYPE,
            prefix="SP",
            width=5,
        )
    if db.scalar(
        select(func.count())
        .select_from(ServiceProvider)
        .where(ServiceProvider.code == code)
    ):
        raise HTTPException(status_code=400, detail=f"服务商编码 {code} 已存在")
    obj = ServiceProvider(code=code, **payload)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/{provider_id}", response_model=ServiceProviderOut)
def update_service_provider(
    db: DbSession, user: CurrentUser, provider_id: int, data: ServiceProviderUpdate
):
    obj = db.get(ServiceProvider, provider_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="服务商不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{provider_id}")
def delete_service_provider(db: DbSession, user: CurrentUser, provider_id: int):
    obj = db.get(ServiceProvider, provider_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="服务商不存在")
    db.delete(obj)
    db.commit()
    return {"ok": True}
