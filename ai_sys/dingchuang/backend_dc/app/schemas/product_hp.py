"""货盘产品 Pydantic 模式。"""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProductHpStatus = Literal["active", "disabled"]

# PDF 导入字段（双单位并存，读不到留空写 None）
PDF_FIELDS = [
    "series", "purchase_price", "freight", "currency",
    "product_size_length_cm", "product_size_length_inch",
    "product_size_width_cm", "product_size_width_inch",
    "product_size_height_cm", "product_size_height_inch",
    "package_size_length_cm", "package_size_length_inch",
    "package_size_width_cm", "package_size_width_inch",
    "package_size_height_cm", "package_size_height_inch",
    "net_weight_kg", "net_weight_lbs",
    "gross_weight_kg", "gross_weight_lbs",
    "load_capacity_kg", "load_capacity_lbs",
]


class ProductHpPdfFields(BaseModel):
    """PDF 导入扩展字段，供 Out/Create/Update 复用。"""

    series: str | None = Field(default=None, max_length=32, description="系列（路径型号，可人工改）")
    purchase_price: Decimal | None = Field(default=None, ge=0, description="采购价")
    freight: Decimal | None = Field(default=None, ge=0, description="尾程物流费")
    currency: str | None = Field(default="USD", max_length=8, description="结算币种，默认 USD")
    product_size_length_cm: Decimal | None = None
    product_size_length_inch: Decimal | None = None
    product_size_width_cm: Decimal | None = None
    product_size_width_inch: Decimal | None = None
    product_size_height_cm: Decimal | None = None
    product_size_height_inch: Decimal | None = None
    package_size_length_cm: Decimal | None = None
    package_size_length_inch: Decimal | None = None
    package_size_width_cm: Decimal | None = None
    package_size_width_inch: Decimal | None = None
    package_size_height_cm: Decimal | None = None
    package_size_height_inch: Decimal | None = None
    net_weight_kg: Decimal | None = None
    net_weight_lbs: Decimal | None = None
    gross_weight_kg: Decimal | None = None
    gross_weight_lbs: Decimal | None = None
    load_capacity_kg: Decimal | None = None
    load_capacity_lbs: Decimal | None = None


class ProductHpPackageIn(BaseModel):
    """单个包裹的尺寸与重量（入库/回传）。"""

    package_no: int = Field(gt=0, le=200, description="包裹编号 1..N")
    package_name: str | None = Field(default=None, max_length=64, description="包裹名称")
    package_size_length_cm: Decimal | None = None
    package_size_length_inch: Decimal | None = None
    package_size_width_cm: Decimal | None = None
    package_size_width_inch: Decimal | None = None
    package_size_height_cm: Decimal | None = None
    package_size_height_inch: Decimal | None = None
    net_weight_kg: Decimal | None = None
    net_weight_lbs: Decimal | None = None
    gross_weight_kg: Decimal | None = None
    gross_weight_lbs: Decimal | None = None


class ProductHpPackageOut(ProductHpPackageIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ProductHpOut(ProductHpPdfFields):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    category_id: int | None = None
    category_name: str | None = None
    series_id: int | None = None
    series_name: str | None = None
    group_id: int | None = None
    group_name: str | None = None
    package_count: int = 1
    peak_freight: Decimal | None = None
    off_peak_freight: Decimal | None = None
    water_freight: Decimal | None = None
    sales_country: str | None = Field(default=None, max_length=32, description="销售国家")
    packages: list[ProductHpPackageOut] = Field(default_factory=list)
    unit: str | None = None
    stock_qty: Decimal
    safe_stock_qty: Decimal
    pcs_per_pallet: int
    carton_qty: int
    pallet_spec: str | None = None
    gross_weight: Decimal | None = None
    status: ProductHpStatus
    is_series_default: bool = False
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class ProductHpCreate(ProductHpPdfFields):
    code: str = Field(min_length=1, max_length=32, description="货盘产品编码")
    name: str = Field(min_length=1, max_length=128, description="货盘产品名称")
    category_id: int | None = None
    series_id: int | None = None
    group_id: int | None = None
    package_count: int = Field(default=1, ge=1, le=200)
    packages: list[ProductHpPackageIn] = Field(default_factory=list)
    peak_freight: Decimal | None = Field(default=None, ge=0)
    off_peak_freight: Decimal | None = Field(default=None, ge=0)
    water_freight: Decimal | None = Field(default=None, ge=0)
    sales_country: str | None = Field(default=None, max_length=32, description="销售国家")
    unit: str | None = Field(default=None, max_length=16)
    stock_qty: Decimal = Field(default=Decimal("0"), ge=0)
    safe_stock_qty: Decimal = Field(default=Decimal("0"), ge=0)
    pcs_per_pallet: int = Field(default=0, ge=0)
    carton_qty: int = Field(default=0, ge=0)
    pallet_spec: str | None = Field(default=None, max_length=64)
    gross_weight: Decimal | None = Field(default=None, ge=0)
    status: ProductHpStatus = "active"
    remark: str | None = Field(default=None, max_length=255)


class ProductHpUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=128)
    category_id: int | None = None
    series_id: int | None = None
    group_id: int | None = None
    package_count: int | None = Field(default=None, ge=1, le=200)
    packages: list[ProductHpPackageIn] | None = Field(
        default=None, description="传入则按产品全量替换包裹明细"
    )
    peak_freight: Decimal | None = Field(default=None, ge=0)
    off_peak_freight: Decimal | None = Field(default=None, ge=0)
    water_freight: Decimal | None = Field(default=None, ge=0)
    sales_country: str | None = Field(default=None, max_length=32, description="销售国家")
    unit: str | None = Field(default=None, max_length=16)
    stock_qty: Decimal | None = Field(default=None, ge=0)
    safe_stock_qty: Decimal | None = Field(default=None, ge=0)
    pcs_per_pallet: int | None = Field(default=None, ge=0)
    carton_qty: int | None = Field(default=None, ge=0)
    pallet_spec: str | None = Field(default=None, max_length=64)
    gross_weight: Decimal | None = Field(default=None, ge=0)
    status: ProductHpStatus | None = None
    remark: str | None = Field(default=None, max_length=255)
    # PDF 字段：Update 全部可选，用 exclude_unset 控制只更新前端提交的字段
    series: str | None = Field(default=None, max_length=32)
    purchase_price: Decimal | None = Field(default=None, ge=0)
    freight: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=8)
    product_size_length_cm: Decimal | None = None
    product_size_length_inch: Decimal | None = None
    product_size_width_cm: Decimal | None = None
    product_size_width_inch: Decimal | None = None
    product_size_height_cm: Decimal | None = None
    product_size_height_inch: Decimal | None = None
    package_size_length_cm: Decimal | None = None
    package_size_length_inch: Decimal | None = None
    package_size_width_cm: Decimal | None = None
    package_size_width_inch: Decimal | None = None
    package_size_height_cm: Decimal | None = None
    package_size_height_inch: Decimal | None = None
    net_weight_kg: Decimal | None = None
    net_weight_lbs: Decimal | None = None
    gross_weight_kg: Decimal | None = None
    gross_weight_lbs: Decimal | None = None
    load_capacity_kg: Decimal | None = None
    load_capacity_lbs: Decimal | None = None


# ---- PDF 批量解析接口专用 schema ----

class PdfParseItem(BaseModel):
    """单个文件的解析结果（预览，不写库）。"""

    filename: str
    folder_path: str
    series: str                      # 路径识别的型号
    code: str                        # 颜色文件夹名（幂等键）
    purchase_price: Decimal | None = None
    freight: Decimal | None = None
    currency: str = "USD"
    status: Literal["ok", "error"] = "ok"
    exists_in_db: bool = False
    fields: dict = Field(default_factory=dict, description="22 个入库字段，读不到为 None")
    blanks: list[str] = Field(default_factory=list, description="未识别字段列表")
    rule_name: str | None = Field(default=None, description="命中的规则显示名")
    error_code: str | None = None
    human_text: str | None = None
    ai_prompt: str | None = None
    raw_excerpt: str | None = None
    package_count: int = 1
    packages: list[ProductHpPackageIn] = Field(default_factory=list)


class PdfParseBatchOut(BaseModel):
    total: int
    ok: int
    failed: int
    items: list[PdfParseItem]


class PdfIngestRow(BaseModel):
    """入库行：前端勾选后可改字段再提交。"""

    code: str = Field(min_length=1, max_length=32)
    series: str | None = None
    name: str | None = None
    category_id: int | None = None
    purchase_price: Decimal | None = None
    freight: Decimal | None = None
    currency: str | None = "USD"
    sales_country: str | None = Field(default=None, max_length=32, description="销售国家，导入时人工指定")
    fields: dict = Field(default_factory=dict, description="尺寸重量等字段")
    package_count: int = Field(default=1, ge=1, le=200)
    packages: list[ProductHpPackageIn] = Field(default_factory=list)


class PdfIngestBatchIn(BaseModel):
    supplier_id: int | None = None
    rows: list[PdfIngestRow]


class PdfIngestRowOut(BaseModel):
    code: str
    action: Literal["created", "updated"]
    id: int


class PdfIngestBatchOut(BaseModel):
    total: int
    created: int
    updated: int
    rows: list[PdfIngestRowOut]


# ---- 批量分配（产品类别 / 产品分组 / 产品系列） ----

class BatchAssignIn(BaseModel):
    """对勾选产品批量分配单一维度。"""

    ids: list[int] = Field(min_length=1, description="货盘产品 ID 列表")
    dim: Literal["category", "series", "group"]
    value_id: int = Field(gt=0, description="目标档案 ID")


class BatchAssignOut(BaseModel):
    updated: int
    dim: str
    value_id: int


# ---- 跑水物流价全局规则 + 批量写回 ----

class WaterFreightRuleOut(BaseModel):
    unit_price: float = Field(description="单包裹跑水物流价 USD")
    apply_condition: str = Field(description="适用条件 ups/ups_or_fedex/none")


class WaterFreightRuleIn(BaseModel):
    unit_price: float = Field(ge=0, description="单包裹跑水物流价 USD")
    apply_condition: Literal["ups", "ups_or_fedex", "none"] = "ups"


class WaterFreightItemIn(BaseModel):
    id: int = Field(gt=0)
    water_freight: float | None = Field(default=None, ge=0, description="计算出的跑水物流价，None 表示不计算")


class BatchWaterFreightIn(BaseModel):
    items: list[WaterFreightItemIn] = Field(min_length=1)


class BatchWaterFreightOut(BaseModel):
    updated: int


# ---- PDF 规则绑定（规则表 basic_product_hp_sup_pdfrule） ----

class PdfRuleOption(BaseModel):
    """规则库选项：供应商档案绑定页下拉。"""

    rule_key: str
    rule_name: str
    fingerprint_desc: str = ""
    # 规则独占：该规则若已被某供应商绑定，返回其 id/名称；前端据此置灰禁止其他供应商再选
    bound_supplier_id: int | None = None
    bound_supplier_name: str | None = None


class PdfRuleBindingOut(BaseModel):
    """供应商已绑定的一条规则（规则表存档）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    rule_key: str
    rule_name: str | None = None
    priority: int = 0
    is_active: bool = True
    fingerprint_desc: str | None = None
    rule_card: str | None = None
    sample_excerpt: str | None = None
    remark: str | None = None


class PdfRuleBindingIn(BaseModel):
    """保存绑定时的一行（前端下拉勾选规则后提交；优先级按顺序自动生成）。"""

    rule_key: str = Field(min_length=1, max_length=32)
    rule_name: str | None = Field(default=None, max_length=64)
    rule_card: str | None = None
    sample_excerpt: str | None = None
    remark: str | None = Field(default=None, max_length=255)


class PdfRuleBindingsSaveIn(BaseModel):
    """整单保存某供应商的规则绑定：先删该供应商旧行、再按此列表插入。"""

    supplier_id: int = Field(gt=0)
    rules: list[PdfRuleBindingIn]


class PdfRuleBindingsSaveOut(BaseModel):
    supplier_id: int
    saved: int


# ---- PDF 解析规则管理（采购管理 · 产品PDF解析规则页） ----

class PdfRuleFormat(BaseModel):
    """规则覆盖的一种写法（详情抽屉里的格式清单）。"""

    label: str
    sample: str
    models: str = ""


class PdfRuleManageItem(BaseModel):
    """规则管理列表的一行：规则本体在代码，绑定/名称/时间来自规则表。"""

    id: int | None = None
    rule_key: str
    rule_name: str
    fingerprint_desc: str = ""
    rule_card: str = ""
    sample_excerpt: str = ""
    formats: list[PdfRuleFormat] = []
    bound_supplier_id: int | None = None
    bound_supplier_name: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    remark: str | None = None


class PdfRuleUpdateIn(BaseModel):
    """编辑规则名称/规则卡/备注（存库即生效，解析逻辑仍需发版）。"""

    rule_name: str | None = Field(default=None, max_length=64)
    rule_card: str | None = None
    fingerprint_desc: str | None = None
    sample_excerpt: str | None = None
    remark: str | None = Field(default=None, max_length=255)


class PdfRuleBindIn(BaseModel):
    """绑定/改绑供应商（规则独占：先释放旧占用，再写入新供应商）。"""

    supplier_id: int = Field(gt=0)


class PdfRulePromptOut(BaseModel):
    """生成给 AI 的规则提取提示词。"""

    prompt: str


class PdfSampleIn(BaseModel):
    """生成可复制样本包：上传单份 PDF 的文字（前端抽取或后端抽取）。"""

    supplier_id: int | None = None
    filename: str = ""
    folder_path: str = ""
    text: str = ""


class PdfSampleOut(BaseModel):
    """可直接复制给 AI 的 Markdown 样本包。"""

    sample_text: str



# ---- 按产品系列应用默认产品成本 ----

class ApplySeriesDefaultCostIn(BaseModel):
    default_id: int = Field(gt=0, description="作为系列成本基准的货盘产品 ID")
    only_missing: bool = Field(default=False, description="仅补全成本缺失的产品，不覆盖已有成本")


class ApplySeriesDefaultCostOut(BaseModel):
    updated: int
    series_id: int
    default_id: int



# ---- 取消产品系列的默认成本产品 ----

class CancelSeriesDefaultIn(BaseModel):
    series_id: int = Field(gt=0, description="要取消默认标记的产品系列 ID")


class CancelSeriesDefaultOut(BaseModel):
    series_id: int
    cleared: int
