from app.models.admin_rent import AdminRentRecord
from app.models.code_sequence import CodeSequence
from app.models.company import Company, REGIONS
from app.models.finance import (
    FinanceFundAccount,
    FinanceCreditCard,
    FinanceFundAccountType,
    FinanceExpenseType,
    PaymentTransaction,
)
from app.models.finance_v2 import (
    AccountingRule,
    OtherPaymentRequest,
    PayeeAccount,
    RequestType,
    Voucher,
    VoucherEntry,
    VoucherEntryAuxiliary,
)
from app.models.product import Product, ProductBundleItem
from app.models.brand import Brand
from app.models.product_source import PLATFORM_LABELS, PLATFORMS, ProductSource
from app.models.shop import (
    ACCOUNT_TYPES,
    PLATFORMS,
    Shop,
    ShopBrand,
    ShopPlanItem,
    ShopProductCategory,
    ShopSite,
)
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
from app.models.user import Permission, Role, RolePermission, User, UserRole

__all__ = [
    "CodeSequence",
    "Brand",
    "Company",
    "REGIONS",
    "Shop",
    "ShopSite",
    "ShopBrand",
    "ShopPlanItem",
    "ShopProductCategory",
    "ACCOUNT_TYPES",
    "PLATFORMS",
    "User",
    "Role",
    "Permission",
    "UserRole",
    "RolePermission",
    "FieldDefinition",
    "RoleFieldPolicy",
    "DataScopeDefinition",
    "RoleDataPolicy",
    "FIELD_SCOPE_VISIBLE",
    "FIELD_SCOPE_HIDDEN",
    "FIELD_SCOPE_OWN",
    "DATA_SCOPE_ALL",
    "DATA_SCOPE_ASSIGNED",
    "FinanceFundAccount",
    "FinanceCreditCard",
    "FinanceFundAccountType",
    "FinanceExpenseType",
    "PaymentTransaction",
    "RequestType",
    "PayeeAccount",
    "OtherPaymentRequest",
    "AccountingRule",
    "Voucher",
    "VoucherEntry",
    "VoucherEntryAuxiliary",
]

from app.models.purchase import (
    MoldOrder,
    MoldPaymentNode,
    PriceChangeLog,
    PriceList,
    PurchaseOrder,
    PurchaseOrderItem,
    SampleOrder,
    Supplier,
)

__all__.extend(
    [
        "Supplier",
        "PriceList",
        "PriceChangeLog",
        "PurchaseOrder",
        "PurchaseOrderItem",
        "MoldOrder",
        "MoldPaymentNode",
        "SampleOrder",
        "Product",
        "ProductBundleItem",
        "ProductSource",
        "PLATFORMS",
        "PLATFORM_LABELS",
    ]
)

from app.models.warehouse import Inventory, InventoryMovement, Warehouse

__all__.extend(["Warehouse", "Inventory", "InventoryMovement"])

from app.models.warehouse_doc import WarehouseDocument, WarehouseDocumentItem

__all__.extend(["WarehouseDocument", "WarehouseDocumentItem"])

from app.models.logistics import (
    SHIPMENT_STATUSES,
    FreightTemplate,
    FreightTemplateRule,
    LogisticsChannel,
    LogisticsProvider,
    LogisticsShipment,
)

__all__.extend(
    [
        "LogisticsProvider",
        "LogisticsChannel",
        "LogisticsShipment",
        "FreightTemplate",
        "FreightTemplateRule",
        "SHIPMENT_STATUSES",
    ]
)

from app.models.new_product import (
    DOMESTIC_STATUSES,
    KEYWORD_SOURCES,
    PAIN_TAGS,
    PROJECT_STATUSES,
    SENTIMENTS,
    CompetitorSpec,
    CompetitorPick,
    DomesticProduct,
    NewProductKeyword,
    NewProductProject,
    NewProductProjectImage,
    NewProductReview,
    ProductSalesAnalysis,
)

__all__.extend(
    [
        "NewProductProject",
        "NewProductProjectImage",
        "NewProductKeyword",
        "DomesticProduct",
        "NewProductReview",
        "ProductSalesAnalysis",
        "CompetitorSpec",
        "CompetitorPick",
        "PROJECT_STATUSES",
        "DOMESTIC_STATUSES",
        "SENTIMENTS",
        "PAIN_TAGS",
        "KEYWORD_SOURCES",
    ]
)

from app.models.payment_request import (
    PaymentRequest,
    PaymentRequestAttachment,
    PaymentRequestSettlement,
)

__all__.extend(
    ["PaymentRequest", "PaymentRequestAttachment", "PaymentRequestSettlement"]
)

from app.models.payment_pool import PaymentPoolItem
from app.models.writeoff import FinanceCashFlow, FinanceWriteoffDetail

__all__.extend(["PaymentPoolItem", "FinanceWriteoffDetail", "FinanceCashFlow"])

from app.models.receivable import (
    FinanceReceivable,
    ReceiptOrder,
    ReceiptSettlement,
)

__all__.extend(["FinanceReceivable", "ReceiptOrder", "ReceiptSettlement"])

from app.models.accounting import (
    AccountingSubject,
    AuxiliaryArchive,
    AuxiliaryDimension,
    SubjectAuxiliary,
)

__all__.extend([
    "AccountingSubject", "AuxiliaryArchive", "AuxiliaryDimension", "SubjectAuxiliary",
])

from app.models.amz_project_node import (
    NODE_LIST_TYPES,
    NODE_LIST_TYPE_BSR,
    NODE_LIST_TYPE_LABELS,
    NODE_LIST_TYPE_NEW,
    AmazonProjectNode,
)

__all__.extend(
    [
        "AmazonProjectNode",
        "NODE_LIST_TYPES",
        "NODE_LIST_TYPE_BSR",
        "NODE_LIST_TYPE_NEW",
        "NODE_LIST_TYPE_LABELS",
    ]
)

from app.models.tool_data import (
    CATEGORY_SOURCES,
    SellerspriteAsinCategory,
    SellerspriteImportBatch,
    SellerspriteManualData,
    SellerspriteProduct,
    SellerspriteReview,
    SellerspriteReviewBatch,
)

__all__.extend(
    [
        "SellerspriteProduct",
        "SellerspriteAsinCategory",
        "SellerspriteImportBatch",
        "SellerspriteManualData",
        "SellerspriteReview",
        "SellerspriteReviewBatch",
        "CATEGORY_SOURCES",
    ]
)

from app.models.fx import FxRate, FxSyncLog

__all__.extend(["FxRate", "FxSyncLog"])

from app.models.department import Department

__all__.extend(["Department"])

from app.models.workflow import (
    BIZ_TYPE_LABELS,
    BIZ_TYPES,
    WfDefinition,
    WfInstance,
    WfLog,
    WfNode,
    WfTask,
    WfVersion,
    WfFlowBinding,
)

__all__.extend(
    [
        "WfFlowBinding",
        "WfDefinition",
        "WfVersion",
        "WfNode",
        "WfInstance",
        "WfTask",
        "WfLog",
        "BIZ_TYPES",
        "BIZ_TYPE_LABELS",
    ]
)

from app.models.amazon_page_snapshot import AmazonPageSnapshot

__all__.extend(["AmazonPageSnapshot"])

from app.models.amazon_fee_quote import (
    AmazonFeeQuote,
    AmazonFeeQuoteItem,
    AmazonFbmOffer,
    AmazonListing,
)

__all__.extend(["AmazonFeeQuote", "AmazonFeeQuoteItem", "AmazonFbmOffer", "AmazonListing"])

from app.models.amazon_fee_task import AmazonFeeTask

__all__.extend(["AmazonFeeTask"])

from app.models.market_region import MarketRegion

__all__.extend(["MarketRegion"])


from app.models.manual_asin_detailpage import ManualAsinDetailPage, SOURCES

__all__.extend(["ManualAsinDetailPage", "SOURCES"])


from app.models.task import Task, STATUSES, STATUS_LABELS, TYPES, PRIORITIES, PRIORITY_LABELS, SOURCES

__all__.extend(["Task", "STATUSES", "STATUS_LABELS", "TYPES", "PRIORITIES", "PRIORITY_LABELS", "SOURCES"])

from app.models.telnum import Telnum

__all__.extend(["Telnum"])

from app.models.product_hp_category import (
    ProductHPCategory,
    PRODUCT_HP_CATEGORY_STATUSES,
)
from app.models.product_hp_category_supplier import ProductHPCategorySupplier
from app.models.product_hp_series import (
    ProductHPSeries,
    PRODUCT_HP_SERIES_STATUSES,
)
from app.models.product_hp_series_supplier import ProductHPSeriesSupplier
from app.models.product_hp_group import (
    ProductHPGroup,
    PRODUCT_HP_GROUP_STATUSES,
)
from app.models.product_hp_group_supplier import ProductHPGroupSupplier
from app.models.product_hp_package import ProductHPPackage
from app.models.product_hp import ProductHP, PRODUCT_HP_STATUSES
from app.models.product_hp_pdf_rule import ProductHpPdfRule, ProductHpPdfRuleDef
from app.models.product_hp_wf_rule import ProductHPWaterFreightRule
from app.models.product_hp_sale_price import ProductHpSalePrice, DEFAULT_SITE, SITES
from app.models.product_hp_free_ship import ProductHpFreeShip
from app.models.product_hp_pricing_asin import ProductHpPricingAsin
from app.models.product_hp_keyword import (
    ProductHpKeyword,
    ProductHpKeywordBatch,
    KEYWORD_SOURCES,
)

__all__.extend(
    [
        "ProductHPCategory",
        "PRODUCT_HP_CATEGORY_STATUSES",
        "ProductHPCategorySupplier",
        "ProductHPSeries",
        "PRODUCT_HP_SERIES_STATUSES",
        "ProductHPSeriesSupplier",
        "ProductHPGroup",
        "PRODUCT_HP_GROUP_STATUSES",
        "ProductHPGroupSupplier",
        "ProductHPPackage",
        "ProductHP",
        "PRODUCT_HP_STATUSES",
        "ProductHpPdfRule",
        "ProductHpPdfRuleDef",
        "ProductHPWaterFreightRule",
        "ProductHpSalePrice",
        "ProductHpFreeShip",
        "ProductHpPricingAsin",
        "ProductHpKeyword",
        "ProductHpKeywordBatch",
        "KEYWORD_SOURCES",
        "DEFAULT_SITE",
        "SITES",
    ]
)

# ---- 店铺关联资源：信用卡 / 手机号 ----
from app.models.shop_resource import ShopCreditCard, ShopPhone

__all__.extend(["ShopCreditCard", "ShopPhone"])

# ---- 货盘文件导入解析规则：规则 / 规则组 / 组-规则 ----
from app.models.product_hp_filerule import (
    ProductHpFileRule,
    ProductHpFileGroup,
    ProductHpFileGroupRule,
    FILE_TYPES,
)

__all__.extend(["ProductHpFileRule", "ProductHpFileGroup", "ProductHpFileGroupRule", "FILE_TYPES"])

# ---- 紫鸟浏览器源数据（api_ziniao_*）----
from app.models.ziniao import (
    ZiniaoDevice,
    ZiniaoDevicePrice,
    ZiniaoStore,
    ZiniaoStoreUser,
    ZiniaoUserStore,
    ZiniaoStaff,
    ZiniaoSyncLog,
)

__all__.extend(
    [
        "ZiniaoDevice",
        "ZiniaoDevicePrice",
        "ZiniaoStore",
        "ZiniaoStoreUser",
        "ZiniaoUserStore",
        "ZiniaoStaff",
        "ZiniaoSyncLog",
    ]
)

# ---- 地址基础资料 ----
from app.models.address import AddressUsage, BasicAddress, COUNTRIES as ADDRESS_COUNTRIES

__all__.extend(["BasicAddress", "AddressUsage", "ADDRESS_COUNTRIES"])

# ---- 服务商档案 ----
from app.models.service_provider import ServiceProvider, SERVICE_TYPES

__all__.extend(["ServiceProvider", "SERVICE_TYPES"])

# ---- 企业微信组织与通知 ----
from app.models.wecom import (
    WecomDepartment,
    WecomDepartmentBinding,
    WecomUser,
    WecomUserBinding,
    WecomSyncLog,
    WecomNotifyLog,
)

__all__.extend([
    "WecomDepartment",
    "WecomDepartmentBinding",
    "WecomUser",
    "WecomUserBinding",
    "WecomSyncLog",
    "WecomNotifyLog",
])
