"""模型包：只导出鼎创店铺信息系统六模块所需的模型。

六模块 = 用户管理 / 角色管理 / 地址 / 地址使用记录 / 店铺管理 / 紫鸟。
其余起源 ERP 模型（财务、新品、物流、仓储、企微、亚马逊等）已从代码库移除。
"""

from app.models.access import (
    DATA_SCOPE_ALL,
    DATA_SCOPE_ASSIGNED,
    FIELD_SCOPE_HIDDEN,
    FIELD_SCOPE_OWN,
    FIELD_SCOPE_VISIBLE,
    DataScopeDefinition,
    FieldDefinition,
    RoleDataPolicy,
    RoleFieldPolicy,
)
from app.models.address import AddressUsage, BasicAddress, COUNTRIES as ADDRESS_COUNTRIES
from app.models.company import Company, REGIONS
from app.models.department import Department
from app.models.service_provider import SERVICE_TYPES, ServiceProvider
from app.models.shop import (
    ACCOUNT_TYPES,
    PLATFORMS,
    Shop,
    ShopSite,
)
from app.models.user import Permission, Role, RolePermission, User, UserRole
from app.models.ziniao import (
    ZiniaoDevice,
    ZiniaoDevicePrice,
    ZiniaoStaff,
    ZiniaoStore,
    ZiniaoStoreUser,
    ZiniaoSyncLog,
    ZiniaoUserStore,
)

__all__ = [
    # 用户 / 角色 / 权限
    "User", "Role", "Permission", "UserRole", "RolePermission", "Department",
    "FieldDefinition", "RoleFieldPolicy", "DataScopeDefinition", "RoleDataPolicy",
    "FIELD_SCOPE_VISIBLE", "FIELD_SCOPE_HIDDEN", "FIELD_SCOPE_OWN",
    "DATA_SCOPE_ALL", "DATA_SCOPE_ASSIGNED",
    # 地址 / 公司 / 服务商
    "BasicAddress", "AddressUsage", "ADDRESS_COUNTRIES",
    "Company", "REGIONS", "ServiceProvider", "SERVICE_TYPES",
    # 店铺
    "Shop", "ShopSite", "ACCOUNT_TYPES", "PLATFORMS",
    # 紫鸟
    "ZiniaoDevice", "ZiniaoDevicePrice", "ZiniaoStore", "ZiniaoStoreUser",
    "ZiniaoUserStore", "ZiniaoStaff", "ZiniaoSyncLog",
]
