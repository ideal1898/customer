import request from '@/utils/request'

/** 亚马逊站点（卖家精灵支持的主要站点） */
export const SPR_MARKETS: { code: string; label: string; domain: string }[] = [
  { code: 'US', label: '美国', domain: 'amazon.com' },
  { code: 'CA', label: '加拿大', domain: 'amazon.ca' },
  { code: 'MX', label: '墨西哥', domain: 'amazon.com.mx' },
  { code: 'BR', label: '巴西', domain: 'amazon.com.br' },
  { code: 'UK', label: '英国', domain: 'amazon.co.uk' },
  { code: 'DE', label: '德国', domain: 'amazon.de' },
  { code: 'FR', label: '法国', domain: 'amazon.fr' },
  { code: 'IT', label: '意大利', domain: 'amazon.it' },
  { code: 'ES', label: '西班牙', domain: 'amazon.es' },
  { code: 'NL', label: '荷兰', domain: 'amazon.nl' },
  { code: 'SE', label: '瑞典', domain: 'amazon.se' },
  { code: 'PL', label: '波兰', domain: 'amazon.pl' },
  { code: 'TR', label: '土耳其', domain: 'amazon.com.tr' },
  { code: 'AE', label: '阿联酋', domain: 'amazon.ae' },
  { code: 'SA', label: '沙特', domain: 'amazon.sa' },
  { code: 'JP', label: '日本', domain: 'amazon.co.jp' },
  { code: 'AU', label: '澳大利亚', domain: 'amazon.com.au' },
  { code: 'SG', label: '新加坡', domain: 'amazon.sg' },
  { code: 'IN', label: '印度', domain: 'amazon.in' },
]

export const marketLabel = (code?: string | null) => {
  if (!code) return '—'
  const hit = SPR_MARKETS.find((item) => item.code === code)
  return hit ? `${hit.label}（${code}）` : code
}

/**
 * 站点区域分组：侧栏「区域 → 站点」两级用。
 * 区域只是筛选维度，后端不落库（按区域筛选时展开成站点 IN 查询），
 * 后端区域映射已统一到维表 amz_basic_market_region，本映射作为旧区域代码（NA/EU/…）的兼容别名保留。
 */
export const SPR_REGIONS: { code: string; label: string; markets: string[] }[] = [
  { code: 'NA', label: '北美站点', markets: ['US', 'CA', 'MX', 'BR'] },
  { code: 'EU', label: '欧洲站点', markets: ['UK', 'DE', 'FR', 'IT', 'ES', 'NL', 'SE', 'PL', 'TR'] },
  { code: 'ASIA', label: '亚洲站点', markets: ['JP', 'SG', 'IN'] },
  { code: 'ME', label: '中东站点', markets: ['AE', 'SA'] },
  { code: 'OC', label: '澳洲站点', markets: ['AU'] },
]

/** 未归入任何区域的站点统一落到「其他站点」，只能按站点单选 */
export const OTHER_REGION = 'OTHER'

export const regionLabel = (code?: string | null) => {
  if (!code) return '—'
  if (code === OTHER_REGION) return '其他站点'
  return SPR_REGIONS.find((item) => item.code === code)?.label || code
}

/** 站点 → 区域 code；不在任何区域里的站点返回 OTHER */
export const regionOf = (market?: string | null) => {
  if (!market) return ''
  const hit = SPR_REGIONS.find((item) => item.markets.includes(market))
  return hit ? hit.code : OTHER_REGION
}

export interface SellerspriteProduct {
  id: number
  market: string
  asin: string
  /** 产品分类（存在子表，按 站点+ASIN 唯一，不随每日快照变化） */
  category_id?: number | null
  category_name?: string | null
  /** 亚马逊类目榜单链接（按 站点+类目路径 匹配；未配为 null） */
  category_small_url?: string | null
  /** 生效值来源：null=卖家精灵快照，'manual'=手工表兑底（快照为空时取手工值） */
  rank_source?: 'manual' | null
  price_source?: 'manual' | null
  revenue_source?: 'manual' | null
  /** 手工维护原值与维护记录（弹窗回显用） */
  manual_category_small_bsr?: number | null
  manual_price?: number | null
  manual_monthly_revenue?: number | null
  manual_remark?: string | null
  manual_operator?: string | null
  manual_updated_at?: string | null
  created_at: string
  updated_at: string
  [key: string]: unknown
}

export interface ProductPage {
  items: SellerspriteProduct[]
  total: number
  page: number
  page_size: number
}

export interface ProductQuery {
  market?: string
  /** 站点区域（区域与站点互斥，传了 market 就忽略 region） */
  region?: string
  keyword?: string
  brand?: string
  category_large?: string
  category_small?: string
  category_id?: number
  uncategorized?: boolean
  /** true=只看没有小类目（类目路径缺失）的商品 */
  uncategorized_small?: boolean
  /** 缺数据页签：rank=无排名 / price=无单价 / revenue=无销售额（快照与手工表都空才算） */
  missing?: string
  min_price?: number
  max_price?: number
  batch_date?: string
  order_by?: string
  order?: 'asc' | 'desc'
  page?: number
  page_size?: number
}

/** 产品分类下拉项：来自「新品开发 → 新品项目」，count 为该分类下已打标 ASIN 数 */
export interface CategoryOption {
  id: number
  name: string
  status?: string | null
  /** 该分类下的 ASIN 数；父级已含子级合计 */
  count: number
  parent_id?: number | null
  level?: number
  /** 有子级时不能作为 ASIN 归属，只能作为筛选（含子级） */
  has_children?: boolean
}

export interface CategorySetResult {
  market?: string | null
  asin?: string | null
  category_id?: number | null
  category_name?: string | null
  updated: number
}

export interface ImportResult {
  total: number
  created: number
  updated: number
  skipped: number
  batch_date?: string | null
  batch_no?: string | null
  market?: string | null
  /** 本次导入归入的分类（导入时指定了才有） */
  category_id?: number | null
  category_name?: string | null
  errors: string[]
}

/** 日期页签选项（最近 7 天，倒序） */
export interface DateOption {
  batch_date: string
  count: number
}

/** 导入批次（创建日期 + 站点） */
export interface BatchOption {
  batch_date: string
  market: string
  count: number
}

/** 站点侧栏项：count 为该站点下按 ASIN 去重后的商品数 */
export interface MarketOption {
  market: string
  count: number
}

/** 小类目侧栏项：name 是类目路径末级名，count 为该类目下的商品数 */
export interface CategorySmallOption {
  name: string
  count: number
}

export interface FilterOptions {
  markets: string[]
  market_options: MarketOption[]
  /** 各站点最新批次的 ASIN 合计（「最新批次」页签角标） */
  latest_count: number
  brands: string[]
  categories_large: string[]
  categories_small: string[]
  categories: CategoryOption[]
  uncategorized_count: number
  /** 小类目侧栏：[{name, count}]，按当前站点/区域/日期页签统计 */
  category_small_options: CategorySmallOption[]
  /** 没有小类目的商品数 */
  uncategorized_small_count: number
  batches: BatchOption[]
  date_options: DateOption[]
}

export type FieldType = 'text' | 'wide' | 'number' | 'money' | 'percent' | 'bool' | 'date' | 'url' | 'image'

export interface FieldMeta {
  key: string
  label: string
  type: FieldType
}

export interface FieldGroup {
  title: string
  fields: FieldMeta[]
}

/** 详情抽屉与可选列共用的字段分组（与卖家精灵 74 列一一对应） */
export const FIELD_GROUPS: FieldGroup[] = [
  {
    // 分类不在主表：按 ASIN+站点 存在子表，改一次全站同 ASIN 生效
    title: '分类归属',
    fields: [{ key: 'category_name', label: '产品分类', type: 'text' }],
  },
  {
    title: '商品信息',
    fields: [
      { key: 'image_url', label: '图片', type: 'image' },
      { key: 'asin', label: 'ASIN', type: 'text' },
      { key: 'parent_asin', label: '父ASIN', type: 'text' },
      { key: 'sku', label: 'SKU', type: 'text' },
      { key: 'seq_no', label: '导出序号', type: 'number' },
      { key: 'brand', label: '品牌', type: 'text' },
      { key: 'title', label: '商品标题', type: 'wide' },
      { key: 'title_translated', label: '标题(翻译)', type: 'wide' },
      { key: 'brand_url', label: '品牌链接', type: 'url' },
      { key: 'product_url', label: '商品详情页链接', type: 'url' },
      { key: 'amazon_url', label: '商品链接(自动)', type: 'url' },
      { key: 'currency', label: '币种', type: 'text' },
      { key: 'main_image_url', label: '商品主图', type: 'image' },
    ],
  },
  {
    title: '类目与排名',
    fields: [
      { key: 'category_path', label: '类目路径', type: 'wide' },
      { key: 'category_large', label: '大类目', type: 'text' },
      { key: 'category_large_bsr', label: '大类BSR', type: 'number' },
      { key: 'category_large_bsr_growth', label: '大类BSR增长数', type: 'number' },
      { key: 'category_large_bsr_growth_rate', label: '大类BSR增长率', type: 'number' },
      { key: 'category_small', label: '小类目', type: 'text' },
      { key: 'category_small_bsr', label: '小类BSR', type: 'number' },
    ],
  },
  {
    title: '销量',
    fields: [
      { key: 'monthly_sales', label: '月销量', type: 'number' },
      { key: 'monthly_sales_growth_rate', label: '月销量增长率', type: 'number' },
      { key: 'monthly_revenue', label: '月销售额', type: 'money' },
      { key: 'child_sales', label: '子体销量', type: 'number' },
      { key: 'child_revenue', label: '子体销售额', type: 'money' },
      { key: 'variant_count', label: '变体数', type: 'number' },
    ],
  },
  {
    title: '价格与费用',
    fields: [
      { key: 'price', label: '价格', type: 'money' },
      { key: 'prime_price', label: 'Prime价格', type: 'money' },
      { key: 'coupon', label: 'Coupon', type: 'text' },
      { key: 'fba_fee', label: 'FBA费用', type: 'money' },
      { key: 'buyer_shipping_fee', label: '买家运费', type: 'money' },
      { key: 'gross_margin', label: '毛利率', type: 'number' },
    ],
  },
  {
    title: '评价',
    fields: [
      { key: 'rating', label: '评分', type: 'number' },
      { key: 'rating_count', label: '评分数', type: 'number' },
      { key: 'monthly_new_rating_count', label: '月新增评分数', type: 'number' },
      { key: 'qa_count', label: 'Q&A数', type: 'number' },
      { key: 'review_rate', label: '留评率', type: 'number' },
    ],
  },
  {
    title: '上架与配送',
    fields: [
      { key: 'grade', label: '评级', type: 'text' },
      { key: 'listed_at', label: '上架时间', type: 'date' },
      { key: 'listed_days', label: '上架天数', type: 'number' },
      { key: 'fulfillment', label: '配送方式', type: 'text' },
      { key: 'delivery_days', label: '配送时长', type: 'text' },
      { key: 'prime_delivery_days', label: 'Prime配送时长', type: 'text' },
      { key: 'lqs', label: 'LQS', type: 'number' },
    ],
  },
  {
    title: '卖家',
    fields: [
      { key: 'seller_count', label: '卖家数', type: 'number' },
      { key: 'buybox_seller', label: 'Buybox卖家', type: 'text' },
      { key: 'buybox_type', label: 'BuyBox类型', type: 'text' },
      { key: 'seller_location', label: '卖家所属地', type: 'text' },
      { key: 'seller_info', label: '卖家信息', type: 'wide' },
      { key: 'seller_url', label: '卖家首页', type: 'url' },
    ],
  },
  {
    title: '标识',
    fields: [
      { key: 'is_best_seller', label: 'Best Seller标识', type: 'bool' },
      { key: 'is_amazon_choice', label: "Amazon's Choice", type: 'bool' },
      { key: 'is_new_release', label: 'New Release标识', type: 'bool' },
      { key: 'has_a_plus', label: 'A+页面', type: 'bool' },
      { key: 'has_video', label: '视频介绍', type: 'bool' },
      { key: 'has_sp_ad', label: 'SP广告', type: 'bool' },
      { key: 'has_brand_story', label: '品牌故事', type: 'bool' },
      { key: 'has_brand_ad', label: '品牌广告', type: 'bool' },
      { key: 'has_deal', label: '秒杀', type: 'bool' },
      { key: 'is_cpf', label: 'CPF绿标', type: 'bool' },
      { key: 'cpf_info', label: 'CPF绿标信息', type: 'text' },
      { key: 'ac_keyword', label: 'AC关键词', type: 'text' },
    ],
  },
  {
    title: '重量与尺寸',
    fields: [
      { key: 'item_weight', label: '商品重量', type: 'text' },
      { key: 'item_weight_converted', label: '商品重量（换算）', type: 'text' },
      { key: 'item_size', label: '商品尺寸', type: 'text' },
      { key: 'item_size_converted', label: '商品尺寸（换算）', type: 'text' },
      { key: 'package_weight', label: '包装重量', type: 'text' },
      { key: 'package_weight_converted', label: '包装重量（换算）', type: 'text' },
      { key: 'package_size', label: '包装尺寸', type: 'text' },
      { key: 'package_size_converted', label: '包装尺寸（换算）', type: 'text' },
      { key: 'package_size_segment', label: '包装尺寸分段', type: 'text' },
    ],
  },
  {
    title: '详情描述',
    fields: [
      { key: 'detail_params', label: '详细参数', type: 'wide' },
      { key: 'highlights', label: '亮点', type: 'wide' },
      { key: 'highlights_translated', label: '亮点(翻译)', type: 'wide' },
      { key: 'selling_points', label: '产品卖点', type: 'wide' },
      { key: 'selling_points_translated', label: '产品卖点(翻译)', type: 'wide' },
    ],
  },
]

/** 系统字段：不可编辑，但允许在列设置里显示 */
export const SYSTEM_FIELD_GROUPS: FieldGroup[] = [
  {
    title: '系统字段',
    fields: [
      { key: 'market', label: '站点', type: 'text' },
      { key: 'created_at', label: '创建日期', type: 'date' },
      { key: 'updated_at', label: '更新时间', type: 'date' },
    ],
  },
]

/** 列设置可选的全部字段（业务字段 + 系统字段） */
export const COLUMN_GROUPS: FieldGroup[] = [...FIELD_GROUPS, ...SYSTEM_FIELD_GROUPS]

const TYPE_MAP: Record<string, FieldType> = {}
COLUMN_GROUPS.forEach((group) => group.fields.forEach((f) => (TYPE_MAP[f.key] = f.type)))

export const fieldType = (key: string): FieldType => TYPE_MAP[key] || 'text'
export const fieldLabel = (key: string): string => {
  for (const group of FIELD_GROUPS) {
    const hit = group.fields.find((f) => f.key === key)
    if (hit) return hit.label
  }
  return key
}

/** 过滤空串/空值：后端 batch_date 是 date，传空串会 422 */
const cleanParams = (params?: object) => {
  if (!params) return {}
  const out: Record<string, unknown> = {}
  Object.entries(params as Record<string, unknown>).forEach(([key, value]) => {
    if (value === '' || value === null || value === undefined) return
    out[key] = value
  })
  return out
}

export const listSellerspriteProducts = (params?: ProductQuery) =>
  request.get<never, ProductPage>('/sellersprite-products', { params: cleanParams(params) })

export const getSellerspriteProduct = (id: number) =>
  request.get<never, SellerspriteProduct>(`/sellersprite-products/${id}`)

export const updateSellerspriteProduct = (id: number, data: Record<string, unknown>) =>
  request.patch<never, SellerspriteProduct>(`/sellersprite-products/${id}`, data)

/** 设置单个商品的产品分类；categoryId 传 null 表示清除分类 */
export const setProductCategory = (id: number, categoryId: number | null) =>
  request.patch<never, CategorySetResult>(`/sellersprite-products/${id}/category`, {
    category_id: categoryId,
  })

/** 批量设置分类：ids 是表格选中的行 id，后端按 站点+ASIN 去重后写一次 */
export const batchSetProductCategory = (ids: number[], categoryId: number | null) =>
  request.post<never, CategorySetResult>('/sellersprite-products/categories/batch', {
    ids,
    category_id: categoryId,
  })

export const deleteSellerspriteProduct = (id: number) =>
  request.delete(`/sellersprite-products/${id}`)

/** 手工维护数据（排名/单价/销售额）：数值传 null 表示清除对应手工值 */
export interface ManualDataPayload {
  category_small_bsr?: number | null
  price?: number | null
  monthly_revenue?: number | null
  remark?: string | null
}

/** 维护手工数据：按 站点+ASIN 写入，该 ASIN 所有日期快照同步生效 */
export const upsertManualData = (id: number, data: ManualDataPayload) =>
  request.put<never, SellerspriteProduct>(`/sellersprite-products/${id}/manual`, data)

/** 清除手工数据（整行删除） */
export const deleteManualData = (id: number) =>
  request.delete(`/sellersprite-products/${id}/manual`)

/** 筛选候选值：batchDate 对应当前日期页签，站点数与分类数按它统计；不传表示「最新批次」 */
export const getFilterOptions = (market?: string, region?: string, batchDate?: string) =>
  request.get<never, FilterOptions>('/sellersprite-products/filter-options', {
    params: cleanParams({ market, region, batch_date: batchDate }),
  })

/** 导入卖家精灵导出文件；站点由后端按文件里的商品链接域名判定，不接受人工指定 */
export const importSellerspriteProducts = (file: File, categoryId?: number | null) => {
  const form = new FormData()
  form.append('file', file)
  // 选了分类就导入即归类：本批 (站点 + ASIN) 全部写到该分类上
  if (categoryId) form.append('category_id', String(categoryId))
  return request.post<never, ImportResult>('/sellersprite-products/import', form, {
    timeout: 120000,
  })
}

const saveBlob = (blob: Blob, filename: string) => {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}

export const downloadTemplate = async () => {
  const blob = await request.get<never, Blob>('/sellersprite-products/template', {
    responseType: 'blob',
  })
  saveBlob(blob, '卖家精灵商品导入模板.xlsx')
}

export const exportProducts = async (params: ProductQuery) => {
  const blob = await request.get<never, Blob>('/sellersprite-products/export', {
    params: cleanParams(params),
    responseType: 'blob',
  })
  const scope = params.market || (params.region ? regionLabel(params.region) : '全部站点')
  saveBlob(blob, `卖家精灵商品_${scope}_${Date.now()}.xlsx`)
}

// --- 亚马逊类目：按商品查询的类目路径汇总，人工补榜单链接 ---

/** 一条 (站点 + 类目路径) 的统计行 */
export interface AmazonCategoryItem {
  market: string
  category_path: string
  /** 类目路径按层级拆开，末级即小类目 */
  levels: string[]
  category_small: string | null
  asin_count: number
  bsr_count: number
  best_bsr: number | null
  worst_bsr: number | null
  latest_date: string | null
  /** 已配好的亚马逊类目榜单链接，未配为 null */
  url: string | null
  node_id: string | null
  updated_at: string | null
  updated_by: string | null
  /** 归属新品项目（插件采集时指定），未挂为 null */
  project_id: number | null
  project_path: string | null
  /** 只在链接表里存在、商品快照里没有这个类目（插件采集进来的） */
  link_only: boolean
  /** 路径来源，name-only 表示只记了末级 */
  path_source: string | null
  /** 路径层级数，1 表示待补全 */
  path_levels: number
}

export interface AmazonCategoryGroup {
  market: string
  category_count: number
  filled_count: number
  asin_count: number
  items: AmazonCategoryItem[]
}

export interface AmazonCategoryPage {
  total: number
  filled: number
  /** 没有类目路径、无法归类的商品数 */
  unclassified: number
  groups: AmazonCategoryGroup[]
}

export interface AmazonCategoryQuery {
  market?: string
  keyword?: string
  latest_only?: boolean
  /** true=只看已配，false=只看未配，不传=全部 */
  filled?: boolean
}

export interface AmazonCategoryLinkPayload {
  market: string
  category_path: string
  /** 传空表示清除该行链接 */
  url?: string | null
}

export interface AmazonCategorySaveResult {
  saved: number
  cleared: number
  errors: string[]
}

export const listAmazonCategories = (params?: AmazonCategoryQuery) =>
  request.get<never, AmazonCategoryPage>('/amazon-categories', { params: cleanParams(params) })

export const saveAmazonCategoryLinks = (items: AmazonCategoryLinkPayload[]) =>
  request.put<never, AmazonCategorySaveResult>('/amazon-categories/links', { items })

/** 把一条类目挂到新品项目（project_id 传 null 取消挂靠） */
export const setAmazonCategoryProject = (payload: {
  market: string
  category_path: string
  project_id: number | null
}) =>
  request.put<never, { ok: boolean; project_id: number | null; project_path: string | null; message?: string }>(
    '/amazon-categories/project',
    payload,
  )

export const exportAmazonCategories = async (
  params?: AmazonCategoryQuery & { only_unfilled?: boolean },
) => {
  const blob = await request.get<never, Blob>('/amazon-categories/export', {
    params: cleanParams(params),
    responseType: 'blob',
  })
  saveBlob(blob, `亚马逊类目链接_${Date.now()}.xlsx`)
}

export interface AmazonAutoMatchItem {
  market: string
  category_path: string
  status: 'matched' | 'partial' | 'missed' | 'blocked' | 'skipped'
  node_id?: string | null
  url?: string | null
  matched_name?: string | null
  matched_level?: number | null
  levels_total: number
  reason?: string | null
}

export interface AmazonAutoMatchResult {
  tried: number
  matched: number
  partial: number
  missed: number
  blocked_markets: string[]
  items: AmazonAutoMatchItem[]
}

export const autoMatchAmazonCategories = (payload: {
  market?: string
  only_unfilled?: boolean
  limit?: number
}) =>
  request.post<never, AmazonAutoMatchResult>('/amazon-categories/auto-match', payload)

/* ---------------- 亚马逊类目（按项目末级）：项目 × 站点 → 榜单链接 ---------------- */

/** 项目在某站点下的一条候选类目路径 */
export interface AmazonProjectCandidate {
  path: string
  asin_count: number
  /** 路径无法解析（如导入文件里混进的 JSON 串） */
  dirty: boolean
}

/** 一个项目在一个站点下的一条类目榜单链接（一个类目 = 一个亚马逊节点） */
export interface AmazonProjectSiteLink {
  node_id: string
  url: string
  category_name: string | null
  category_path: string | null
  path_source: string | null
  path_lang: string | null
  /** 精准类目：该产品真正所属的末级类目（是/否） */
  is_precise: boolean
  updated_at: string | null
  updated_by: string | null
}

/** 一个末级项目在一个站点的维护行（一个站点可挂多个类目） */
export interface AmazonProjectSite {
  market: string
  category_path: string | null
  levels: string[]
  category_small: string | null
  category_name: string | null
  path_source: string | null
  asin_count: number
  best_bsr: number | null
  candidates: AmazonProjectCandidate[]
  url: string | null
  node_id: string | null
  updated_at: string | null
  updated_by: string | null
  /** 该站点下已采的类目链接（主类目也在里面） */
  links: AmazonProjectSiteLink[]
  link_count: number
}

export interface AmazonProjectBrief {
  id: number
  name: string
  parent_id: number | null
  parent_name: string | null
  status: string | null
  is_leaf: boolean
}

export interface AmazonProjectDetail {
  project: AmazonProjectBrief
  site_count: number
  filled_count: number
  /** 已采类目链接总条数（一个站点可能多条） */
  link_count: number
  asin_count: number
  candidate_count: number
  sites: AmazonProjectSite[]
}

export interface AmazonProjectLeafStat {
  id: number
  name: string
  status: string | null
  site_count: number
  filled_count: number
  asin_count: number
  path_count: number
  /** 该项目有 ASIN 的站点集合（供前端按区域/国家筛选树计数） */
  markets: string[]
  filled_markets: string[]
}

export interface AmazonProjectGroup {
  id: number
  name: string
  status: string | null
  leaves: AmazonProjectLeafStat[]
  site_count: number
  filled_count: number
  asin_count: number
  /** 组内所有末级站点并集 */
  markets: string[]
  filled_markets: string[]
}

export interface AmazonProjectTree {
  leaf_total: number
  site_total: number
  filled_total: number
  asin_total: number
  unassigned_asin: number
  groups: AmazonProjectGroup[]
}

export interface AmazonProjectNodePayload {
  project_id: number
  market: string
  /** 传空 + 带 node_id 表示删除该站点下这一条类目链接 */
  url?: string | null
  list_type?: string
  /** 类目身份：同站点靠 node 区分多个类目；新增时可留空由后端从链接解析 */
  node_id?: string | null
  /** 该类目自己的路径，不传则沿用已有路径或取 ASIN 最多的那条 */
  category_path?: string | null
  /** 精准类目：不传表示保持原值（只改链接时不冲掉标记） */
  is_precise?: boolean | null
}

export interface AmazonProjectSaveResult {
  saved: number
  cleared: number
  errors: string[]
}

export interface AmazonProjectAutoMatchItem {
  project_id: number
  project_name: string
  market: string
  category_path: string | null
  status: 'matched' | 'partial' | 'missed' | 'blocked' | 'skipped' | 'nopath'
  node_id?: string | null
  url?: string | null
  matched_name?: string | null
  matched_level?: number | null
  levels_total: number
  reason?: string | null
}

export interface AmazonProjectAutoMatchResult {
  tried: number
  matched: number
  partial: number
  missed: number
  blocked_markets: string[]
  items: AmazonProjectAutoMatchItem[]
}

export interface AmazonUnassignedRow {
  market: string
  category_path: string
  asin_count: number
  dirty: boolean
}

export interface AmazonUnassignedPage {
  total: number
  rows: AmazonUnassignedRow[]
}

/** 站点维表一行：站点代码 → 站组（区域）+ 国家中文名（amz_basic_market_region） */
export interface AmazonMarketMeta {
  market: string
  country_cn: string
  region_name: string
  currency: string | null
  home_url: string | null
  sort: number
}

export interface AmazonMarketsOut {
  regions: string[]
  markets: AmazonMarketMeta[]
}

export const listAmazonMarkets = () =>
  request.get<never, AmazonMarketsOut>('/amazon-categories/markets')

export const listAmazonProjectTree = () =>
  request.get<never, AmazonProjectTree>('/amazon-categories/tree')

export const getAmazonProject = (projectId: number) =>
  request.get<never, AmazonProjectDetail>(`/amazon-categories/projects/${projectId}`)

export const saveAmazonProjectNodes = (items: AmazonProjectNodePayload[]) =>
  request.put<never, AmazonProjectSaveResult>('/amazon-categories/project-nodes', { items })

export const autoMatchAmazonProjects = (payload: {
  project_id?: number
  market?: string
  only_unfilled?: boolean
  limit?: number
}) =>
  request.post<never, AmazonProjectAutoMatchResult>(
    '/amazon-categories/project-auto-match',
    payload,
  )

export const exportAmazonProjects = async (params?: {
  project_id?: number
  only_unfilled?: boolean
}) => {
  const blob = await request.get<never, Blob>('/amazon-categories/projects-export', {
    params: cleanParams(params),
    responseType: 'blob',
  })
  saveBlob(blob, `项目类目链接_${Date.now()}.xlsx`)
}

export const listAmazonUnassigned = (params?: { limit?: number }) =>
  request.get<never, AmazonUnassignedPage>('/amazon-categories/unassigned', {
    params: cleanParams(params),
  })

/* ---------------- 紫鸟插件采集的待认领链接 ---------------- */

export interface AmazonBsrLinkItem {
  id: number
  market: string
  node_id: string
  list_type: string
  list_type_label?: string | null
  url: string
  category_name?: string | null
  page?: number | null
  status: 'pending' | 'claimed' | 'ignored'
  source?: string | null
  collected_by?: string | null
  remark?: string | null
  claimed_market?: string | null
  claimed_category_path?: string | null
  claimed_by?: string | null
  claimed_at?: string | null
  collected_at?: string | null
}

export interface AmazonBsrLinkPage {
  total: number
  /** 全部待认领条数，不受筛选影响 */
  pending: number
  items: AmazonBsrLinkItem[]
}

export interface AmazonBsrLinkQuery {
  market?: string
  status?: 'pending' | 'claimed' | 'ignored'
  keyword?: string
  limit?: number
  offset?: number
}

export interface AmazonBsrClaimPayload {
  market: string
  category_path: string
  overwrite?: boolean
  remark?: string
}

export interface AmazonBsrClaimResult {
  ok: boolean
  market?: string | null
  category_path?: string | null
  node_id?: string | null
  message?: string | null
}

export const listAmazonBsrLinks = (params?: AmazonBsrLinkQuery) =>
  request.get<never, AmazonBsrLinkPage>('/amazon-bsr-links', { params: cleanParams(params) })

export const claimAmazonBsrLink = (id: number, payload: AmazonBsrClaimPayload) =>
  request.post<never, AmazonBsrClaimResult>(`/amazon-bsr-links/${id}/claim`, payload)

export const ignoreAmazonBsrLink = (id: number) =>
  request.post<never, AmazonBsrLinkItem>(`/amazon-bsr-links/${id}/ignore`)

export const deleteAmazonBsrLink = (id: number) =>
  request.delete<never, { ok: boolean }>(`/amazon-bsr-links/${id}`)
