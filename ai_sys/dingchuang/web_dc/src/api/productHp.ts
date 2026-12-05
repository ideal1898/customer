import request from '@/utils/request'

export type ProductHpStatus = 'active' | 'disabled'

/** 销售国家：PDF 导入时人工指定，不从 PDF 解析 */
export const SALES_COUNTRIES = ['美国', '加拿大', '墨西哥', '英国', '德国', '澳大利亚', '日本'] as const

/** 单个包裹：包装尺寸(cm/inch) + 净重/毛重(kg/lbs) */
export interface ProductHpPackage {
  id?: number
  package_no: number
  package_name?: string | null
  package_size_length_cm?: number | string | null
  package_size_length_inch?: number | string | null
  package_size_width_cm?: number | string | null
  package_size_width_inch?: number | string | null
  package_size_height_cm?: number | string | null
  package_size_height_inch?: number | string | null
  net_weight_kg?: number | string | null
  net_weight_lbs?: number | string | null
  gross_weight_kg?: number | string | null
  gross_weight_lbs?: number | string | null
}

/** 货盘产品：独立表 basic_product_hp，字段参照产品管理并补充货盘/装柜信息 */
export interface ProductHp {
  id: number
  code: string
  name: string
  category_id?: number | null
  category_name?: string | null
  series_id?: number | null
  series_name?: string | null
  group_id?: number | null
  group_name?: string | null
  package_count?: number
  packages?: ProductHpPackage[]
  peak_freight?: number | string | null
  off_peak_freight?: number | string | null
  water_freight?: number | string | null
  sales_country?: string | null
  unit?: string | null
  stock_qty: number | string
  safe_stock_qty: number | string
  pcs_per_pallet: number
  carton_qty: number
  pallet_spec?: string | null
  gross_weight?: number | string | null
  // 采购价 / 尾程物流（USD），PDF 导入或人工录入
  series?: string | null
  purchase_price?: number | string | null
  freight?: number | string | null
  currency?: string | null
  // PDF 解析双单位字段（读不到为 null）
  product_size_length_cm?: number | string | null
  product_size_length_inch?: number | string | null
  product_size_width_cm?: number | string | null
  product_size_width_inch?: number | string | null
  product_size_height_cm?: number | string | null
  product_size_height_inch?: number | string | null
  package_size_length_cm?: number | string | null
  package_size_length_inch?: number | string | null
  package_size_width_cm?: number | string | null
  package_size_width_inch?: number | string | null
  package_size_height_cm?: number | string | null
  package_size_height_inch?: number | string | null
  net_weight_kg?: number | string | null
  net_weight_lbs?: number | string | null
  gross_weight_kg?: number | string | null
  gross_weight_lbs?: number | string | null
  load_capacity_kg?: number | string | null
  load_capacity_lbs?: number | string | null
  [key: string]: unknown
  status: ProductHpStatus
  is_series_default?: boolean | null
  remark?: string | null
  created_at: string
  updated_at: string
}

/** PDF 批量解析结果（单个文件） */
export interface PdfParseItem {
  filename: string
  folder_path: string
  series: string
  code: string
  purchase_price?: number | string | null
  freight?: number | string | null
  currency: string
  status: 'ok' | 'error'
  exists_in_db: boolean
  fields: Record<string, number | string | null>
  blanks: string[]
  rule_name?: string | null
  error_code?: string | null
  human_text?: string | null
  ai_prompt?: string | null
  raw_excerpt?: string | null
}

export interface PdfParseBatchOut {
  total: number
  ok: number
  failed: number
  items: PdfParseItem[]
}

export interface PdfIngestRow {
  code: string
  series?: string | null
  name?: string | null
  category_id?: number | null
  purchase_price?: number | string | null
  freight?: number | string | null
  currency?: string | null
  sales_country?: string | null
  fields: Record<string, number | string | null>
  package_count?: number
  packages?: ProductHpPackage[]
}

export interface PdfIngestBatchOut {
  total: number
  created: number
  updated: number
  rows: { code: string; action: 'created' | 'updated'; id: number }[]
}

export interface ProductHpPayload {
  code: string
  name: string
  category_id?: number | null
  series_id?: number | null
  group_id?: number | null
  package_count?: number
  packages?: ProductHpPackage[]
  peak_freight?: number | null
  off_peak_freight?: number | null
  water_freight?: number | null
  sales_country?: string | null
  unit?: string | null
  purchase_price?: number | null
  freight?: number | null
  currency?: string | null
  stock_qty?: number
  safe_stock_qty?: number
  pcs_per_pallet?: number
  carton_qty?: number
  pallet_spec?: string | null
  gross_weight?: number
  status?: ProductHpStatus
  remark?: string | null
}

export const listProductHp = (params?: {
  skip?: number
  limit?: number
  category_id?: number
  series_id?: number
  group_id?: number
  supplier_id?: number
  sales_country?: string
  status?: ProductHpStatus
  keyword?: string
}) => request.get<never, ProductHp[]>('/product-hp', { params })

export const getProductHp = (id: number) =>
  request.get<never, ProductHp>(`/product-hp/${id}`)

export const createProductHp = (data: ProductHpPayload) =>
  request.post<never, ProductHp>('/product-hp', data)

export const updateProductHp = (id: number, data: Partial<ProductHpPayload>) =>
  request.patch<never, ProductHp>(`/product-hp/${id}`, data)

export const deleteProductHp = (id: number) => request.delete(`/product-hp/${id}`)

/** 批量分配产品类别 / 分组 / 系列（单维度，幂等覆盖） */
export type BatchDim = 'category' | 'series' | 'group'
export const batchAssignProductHp = (data: {
  ids: number[]
  dim: BatchDim
  value_id: number
}) => request.post<never, { updated: number; dim: string; value_id: number }>('/product-hp/batch-assign', data)

/** 按产品系列应用默认产品成本：基准产品的采购价+三档物流价复制给同系列产品 */
export const applySeriesDefaultCost = (data: {
  default_id: number
  only_missing: boolean
}) => request.post<never, { updated: number; series_id: number; default_id: number }>(
  '/product-hp/apply-series-default-cost', data,
)

/** 取消产品系列的默认成本产品标记（不改成本） */
export const cancelSeriesDefault = (seriesId: number) =>
  request.post<never, { series_id: number; cleared: number }>(
    '/product-hp/cancel-series-default', { series_id: seriesId },
  )

/** 跑水物流价全局规则 */
export interface WaterFreightRule {
  unit_price: number
  apply_condition: 'ups' | 'ups_or_fedex' | 'none'
}
export const getWaterFreightRule = () =>
  request.get<never, WaterFreightRule>('/product-hp-water-freight-rule')
export const saveWaterFreightRule = (data: WaterFreightRule) =>
  request.put<never, WaterFreightRule>('/product-hp-water-freight-rule', data)
export const batchWaterFreight = (data: {
  items: Array<{ id: number; water_freight: number | null }>
}) => request.post<never, { updated: number }>('/product-hp/batch-water-freight', data)

/** 产品系列 / 分组档案（结构与类别一致） */
export interface ProductHpDim {
  id: number
  name: string
  sort: number
  status: ProductHpStatus
  remark?: string | null
  supplier_ids: number[]
  created_at: string
  updated_at: string
}

export const listProductHpSeries = () =>
  request.get<never, ProductHpDim[]>('/product-hp-series', { params: { limit: 1000 } })
export const createProductHpSeries = (data: Partial<ProductHpDim>) =>
  request.post<never, ProductHpDim>('/product-hp-series', data)
export const updateProductHpSeries = (id: number, data: Partial<ProductHpDim>) =>
  request.patch<never, ProductHpDim>(`/product-hp-series/${id}`, data)
export const deleteProductHpSeries = (id: number) =>
  request.delete(`/product-hp-series/${id}`)

export const listProductHpGroups = () =>
  request.get<never, ProductHpDim[]>('/product-hp-groups', { params: { limit: 1000 } })
export const createProductHpGroup = (data: Partial<ProductHpDim>) =>
  request.post<never, ProductHpDim>('/product-hp-groups', data)
export const updateProductHpGroup = (id: number, data: Partial<ProductHpDim>) =>
  request.patch<never, ProductHpDim>(`/product-hp-groups/${id}`, data)
export const deleteProductHpGroup = (id: number) =>
  request.delete(`/product-hp-groups/${id}`)

/** 批量解析货盘 PDF（预览，不入库）。上传文件 + 与文件顺序对应的文件夹相对路径。 */
export const parseProductHpPdfBatch = (
  files: File[],
  supplierId: number | null,
  folderPaths: string[],
  ruleKeys?: string[] | null,
) => {
  const form = new FormData()
  files.forEach((f) => form.append('files', f))
  if (supplierId) form.append('supplier_id', String(supplierId))
  form.append('folder_paths', JSON.stringify(folderPaths))
  if (ruleKeys) form.append('rule_keys', JSON.stringify(ruleKeys))
  return request.post<never, PdfParseBatchOut>('/product-hp/parse-pdf-batch', form, {
    timeout: 180000,
  })
}

/** 批量入库（按编码 upsert，读不到写 null） */
export const ingestProductHpPdfBatch = (
  rows: PdfIngestRow[],
  supplierId: number | null,
) =>
  request.post<never, PdfIngestBatchOut>('/product-hp/ingest-pdf-batch', {
    supplier_id: supplierId,
    rows,
  })

// ---------- PDF 规则绑定（basic_product_hp_sup_pdfrule，后台表） ----------

/** 规则库选项（供应商档案绑定用） */
export interface PdfRuleOption {
  rule_key: string
  rule_name: string
  fingerprint_desc: string
  bound_supplier_id?: number | null
  bound_supplier_name?: string | null
}

/** 供应商已绑定的一条规则 */
export interface PdfRuleBinding {
  id: number
  supplier_id: number
  rule_key: string
  rule_name: string | null
  priority: number
  is_active: boolean
  fingerprint_desc: string | null
  rule_card: string | null
  sample_excerpt: string | null
  remark: string | null
}

export const listPdfRuleOptions = () =>
  request.get<never, PdfRuleOption[]>('/product-hp/pdf-rule-options')

export const listPdfRules = (supplierId: number) =>
  request.get<never, PdfRuleBinding[]>('/product-hp/pdf-rules', { params: { supplier_id: supplierId } })

export const savePdfRules = (supplierId: number, rules: Array<{
  rule_key: string
  rule_name?: string | null
}>) =>
  request.put<never, { supplier_id: number; saved: number }>('/product-hp/pdf-rules', {
    supplier_id: supplierId,
    rules,
  })

// ---------- PDF 解析规则管理（采购管理 · 产品PDF解析规则页） ----------

export interface PdfRuleFormat {
  label: string
  sample: string
  models: string
}

/** 规则管理列表的一行 */
export interface PdfRuleManageItem {
  id: number | null
  rule_key: string
  rule_name: string
  fingerprint_desc: string
  rule_card: string
  sample_excerpt: string
  formats: PdfRuleFormat[]
  bound_supplier_id: number | null
  bound_supplier_name: string | null
  created_at: string | null
  updated_at: string | null
  remark: string | null
}

export const listPdfRuleManage = () =>
  request.get<never, PdfRuleManageItem[]>('/product-hp/pdf-rule-manage')

export const updatePdfRuleManage = (ruleKey: string, data: {
  rule_name?: string | null
  rule_card?: string | null
  fingerprint_desc?: string | null
  sample_excerpt?: string | null
  remark?: string | null
}) => request.patch<never, PdfRuleManageItem>(`/product-hp/pdf-rule-manage/${encodeURIComponent(ruleKey)}`, data)

export const bindPdfRuleManage = (ruleKey: string, supplierId: number) =>
  request.put<never, PdfRuleManageItem>(
    `/product-hp/pdf-rule-manage/${encodeURIComponent(ruleKey)}/binding`,
    { supplier_id: supplierId },
  )

export const unbindPdfRuleManage = (ruleKey: string) =>
  request.delete(`/product-hp/pdf-rule-manage/${encodeURIComponent(ruleKey)}/binding`)

/** 新增规则：按样本生成给 AI 的提示词（整批找规律 / 单份精准解析） */
export const buildPdfRulePrompt = (
  files: File[],
  supplierId: number,
  mode: 'folder' | 'file',
  folderPaths: string[],
) => {
  const form = new FormData()
  files.forEach(f => form.append('files', f))
  form.append('supplier_id', String(supplierId))
  form.append('mode', mode)
  form.append('folder_paths', JSON.stringify(folderPaths))
  return request.post<never, { prompt: string }>('/product-hp/pdf-rule-manage/prompt', form, {
    timeout: 180000,
  })
}

/** 生成可复制的 PDF 格式样本包（给 AI 适配新规则） */
export const buildPdfSample = (file: File, supplierId: number | null, folderPath: string) => {
  const form = new FormData()
  form.append('file', file)
  if (supplierId) form.append('supplier_id', String(supplierId))
  form.append('folder_path', folderPath)
  return request.post<never, { sample_text: string }>('/product-hp/pdf-sample', form, {
    timeout: 180000,
  })
}
