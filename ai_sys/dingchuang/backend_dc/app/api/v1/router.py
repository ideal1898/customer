from fastapi import APIRouter

from app.api.v1 import (
    addresses,
    auth,
    companies,
    departments,
    finance,
    roles,
    service_providers,
    shops,
    users,
    ziniao,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(departments.router)
# 公司主体/服务商：地址与使用记录的关联下拉依赖，保留只读所需接口
api_router.include_router(companies.router)
api_router.include_router(service_providers.router)
# 财务-信用卡信息（起源 ERP 复刻）
api_router.include_router(finance.credit_cards_router)
# 六大业务模块
api_router.include_router(addresses.router)
api_router.include_router(shops.router)
api_router.include_router(ziniao.router)
