import request from '@/utils/request'
import type { ParseResult } from '@/api/product'
import type { CategorySmallOption, SellerspriteProduct } from '@/api/toolData'

// --- 枚举与字典 ---------------------------------------------------------

export type ProjectStatus = 'draft' | 'researching' | 'approved' | 'launched' | 'dropped'
export type ProjectSubType = 'form' | 'scene' | 'spec'
export type DomesticStatus = 'candidate' | 'sampling' | 'selected' | 'dropped'
export type Sentiment = 'positive' | 'neutral' | 'negative'
export type PainTag =
  | 'quality'
  | 'size'
  | 'packaging'
  | 'logistics'
  | 'description'
  | 'price'
  | 'service'
  | 'other'
export type KeywordSource = 'aba' | 'manual' | 'tool'

export const PROJECT_STATUS_LABELS: Record<ProjectStatus, string> = {
  draft: '草案',
  researching: '调研中',
  approved: '已立项',
  launched: '已上市',
  dropped: '已终止',
}

export const PROJECT_STATUS_TAG: Record<ProjectStatus, 'info' | 'warning' | 'primary' | 'success' | 'danger'> = {
  draft: 'info',
  researching: 'warning',
  approved: 'primary',
  launched: 'success',
  dropped: 'danger',
}

// 子级项目的细分维度：同一父级下的子级应统一用同一个维度，否则父级汇总会重复计算
export const SUB_TYPE_LABELS: Record<ProjectSubType, string> = {
  form: '结构形态',
  scene: '应用场景',
  spec: '规格尺寸',
}

export const DOMESTIC_STATUS_LABELS: Record<DomesticStatus, string> = {
  candidate: '候选',
  sampling: '打样中',
  selected: '已选定',
  dropped: '已淘汰',
}

export const DOMESTIC_STATUS_TAG: Record<DomesticStatus, 'info' | 'warning' | 'success' | 'danger'> = {
  candidate: 'info',
  sampling: 'warning',
  selected: 'success',
  dropped: 'danger',
}

export const SENTIMENT_LABELS: Record<Sentiment, string> = {
  positive: '好评',
  neutral: '中评',
  negative: '差评',
}

export const SENTIMENT_TAG: Record<Sentiment, 'success' | 'info' | 'danger'> = {
  positive: 'success',
  neutral: 'info',
  negative: 'danger',
}

export const PAIN_TAG_LABELS: Record<PainTag, string> = {
  quality: '质量',
  size: '尺寸',
  packaging: '包装',
  logistics: '物流',
  description: '描述不符',
  price: '价格',
  service: '客服',
  other: '其他',
}

export const SOURCE_LABELS: Record<KeywordSource, string> = {
  aba: 'ABA',
  manual: '手工录入',
  tool: '第三方工具',
}

export const MARKET_OPTIONS = ['US', 'UK', 'DE', 'FR', 'IT', 'ES', 'JP', 'CA', 'MX', 'AU']

// 亚马逊站点 → 前台域名，销量分析的 Url 按站点 + ASIN 拼出
export const AMAZON_DOMAINS: Record<string, string> = {
  US: 'www.amazon.com',
  UK: 'www.amazon.co.uk',
  DE: 'www.amazon.de',
  FR: 'www.amazon.fr',
  IT: 'www.amazon.it',
  ES: 'www.amazon.es',
  JP: 'www.amazon.co.jp',
  CA: 'www.amazon.ca',
  MX: 'www.amazon.com.mx',
  AU: 'www.amazon.com.au',
}

// --- 新品项目 -----------------------------------------------------------

export interface Project {
  id: number
  name: string
  parent_id?: number | null
  parent_name?: string | null
  level: number
  sub_type?: ProjectSubType | null
  sort: number
  status: ProjectStatus
  remark?: string | null
  created_at: string
  updated_at: string
  has_children: boolean
  child_count: number
}

export interface ProjectPayload {
  name: string
  parent_id?: number | null
  sub_type?: ProjectSubType | null
  sort?: number
  status?: ProjectStatus
  remark?: string | null
}

export const listProjects = (params?: {
  keyword?: string
  status?: ProjectStatus
  parent_id?: number
  level?: number
}) => request.get<never, Project[]>('/new-product-projects', { params })

// --- 项目树：筛选器与下拉框共用 -----------------------------------------

export interface ProjectTreeOption {
  value: number
  label: string
  children?: ProjectTreeOption[]
}

/** 把扁平的项目列表组成 el-tree-select 需要的两级结构。 */
export function buildProjectTreeOptions(projects: Project[]): ProjectTreeOption[] {
  const nodes = new Map<number, ProjectTreeOption>()
  projects.forEach((p) => nodes.set(p.id, { value: p.id, label: p.name, children: [] }))
  const roots: ProjectTreeOption[] = []
  projects.forEach((p) => {
    const node = nodes.get(p.id)!
    const parent = p.parent_id ? nodes.get(p.parent_id) : undefined
    if (parent) parent.children!.push(node)
    else roots.push(node)
  })
  const strip = (n: ProjectTreeOption) => {
    if (!n.children?.length) delete n.children
    else n.children.forEach(strip)
  }
  roots.forEach(strip)
  return roots
}

/** 选中的是不是「有子级的父级」——决定列表查询要不要带 include_children。 */
export function isParentProject(
  projects: Project[],
  id: number | string | null | undefined,
): boolean {
  // 筛选器的清空值是 ''，非数字一律当作「没选」
  if (typeof id !== 'number') return false
  return projects.some((p) => p.id === id && p.has_children)
}

export const createProject = (data: ProjectPayload) =>
  request.post<never, Project>('/new-product-projects', data)

export const updateProject = (id: number, data: Partial<ProjectPayload>) =>
  request.patch<never, Project>(`/new-product-projects/${id}`, data)

export const deleteProject = (id: number) => request.delete(`/new-product-projects/${id}`)

// --- 新品项目图片：仅子级项目可上传，文件鉴权读取 ----------------------

export interface ProjectImage {
  id: number
  project_id: number
  file_name: string
  stored_path: string
  file_size: number
  content_type?: string | null
  sort_order: number
  is_cover: boolean
  uploaded_by?: number | null
  created_at: string
}

export const listProjectImages = (projectId: number) =>
  request.get<never, ProjectImage[]>(`/new-product-projects/${projectId}/images`)

export const uploadProjectImages = (projectId: number, files: File[]) => {
  const form = new FormData()
  files.forEach((file) => form.append('files', file))
  return request.post<never, ProjectImage[]>(`/new-product-projects/${projectId}/images`, form)
}

export const updateProjectImage = (
  imageId: number,
  data: { is_cover?: boolean; sort_order?: number },
) => request.patch<never, ProjectImage>(`/new-product-projects/images/${imageId}`, data)

export const deleteProjectImage = (imageId: number) =>
  request.delete(`/new-product-projects/images/${imageId}`)

export const downloadProjectImage = (imageId: number) =>
  request.get<never, Blob>(`/new-product-projects/images/${imageId}/download`, {
    responseType: 'blob',
  })

export async function saveProjectImage(imageId: number, fileName: string): Promise<void> {
  const blob = await downloadProjectImage(imageId)
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}

// --- 新品关键词 ---------------------------------------------------------

export interface Keyword {
  id: number
  project_id?: number | null
  project_name?: string | null
  keyword: string
  market: string
  search_volume?: number | null
  competition?: number | null
  cpc?: number | string | null
  conversion_rate?: number | string | null
  relevance?: number | null
  source: KeywordSource
  remark?: string | null
  created_at: string
  updated_at: string
}

export interface KeywordPayload {
  project_id?: number | null
  keyword: string
  market?: string
  search_volume?: number | null
  competition?: number | null
  cpc?: number | null
  conversion_rate?: number | null
  relevance?: number | null
  source?: KeywordSource
  remark?: string | null
}

export const listKeywords = (params?: {
  project_id?: number
  include_children?: boolean
  keyword?: string
  market?: string
}) => request.get<never, Keyword[]>('/new-product-keywords', { params })

export const createKeyword = (data: KeywordPayload) =>
  request.post<never, Keyword>('/new-product-keywords', data)

export const updateKeyword = (id: number, data: Partial<KeywordPayload>) =>
  request.patch<never, Keyword>(`/new-product-keywords/${id}`, data)

export const deleteKeyword = (id: number) => request.delete(`/new-product-keywords/${id}`)

// --- 国内产品库 ---------------------------------------------------------

export interface DomesticProduct {
  id: number
  project_id?: number | null
  project_name?: string | null
  name: string
  spec?: string | null
  length_cm?: number | string | null
  width_cm?: number | string | null
  height_cm?: number | string | null
  weight_g?: number | string | null
  size_text?: string | null
  price: number | string
  moq?: number | null
  supplier_name?: string | null
  supplier_url?: string | null
  supplier_contact?: string | null
  image_url?: string | null
  /** 由后端从 supplier_url 解析填充，前端只读 */
  source_platform?: string | null
  source_item_id?: string | null
  platform_label?: string | null
  status: DomesticStatus
  remark?: string | null
  created_at: string
  updated_at: string
}

export interface DomesticProductPayload {
  project_id?: number | null
  name: string
  spec?: string | null
  length_cm?: number | null
  width_cm?: number | null
  height_cm?: number | null
  weight_g?: number | null
  price?: number
  moq?: number | null
  supplier_name?: string | null
  supplier_url?: string | null
  supplier_contact?: string | null
  image_url?: string | null
  status?: DomesticStatus
  remark?: string | null
}

export const listDomesticProducts = (params?: {
  project_id?: number
  include_children?: boolean
  keyword?: string
  supplier_name?: string
  status?: DomesticStatus
}) => request.get<never, DomesticProduct[]>('/domestic-products', { params })

export const createDomesticProduct = (data: DomesticProductPayload) =>
  request.post<never, DomesticProduct>('/domestic-products', data)

export const updateDomesticProduct = (id: number, data: Partial<DomesticProductPayload>) =>
  request.patch<never, DomesticProduct>(`/domestic-products/${id}`, data)

export const deleteDomesticProduct = (id: number) => request.delete(`/domestic-products/${id}`)

/** 解析货源商品链接（预览，不落库）。itemId 用于排除当前货源自己 */
export const parseDomesticSource = (text: string, itemId?: number) =>
  request.post<never, ParseResult>('/domestic-products/parse-source', {
    text,
    product_id: itemId,
  })

// --- 评论分析 -----------------------------------------------------------

export interface Review {
  id: number
  project_id?: number | null
  project_name?: string | null
  asin?: string | null
  market: string
  rating: number
  title?: string | null
  content?: string | null
  review_date?: string | null
  verified: boolean
  helpful_votes: number
  sentiment: Sentiment
  pain_tag?: PainTag | null
  remark?: string | null
  created_at: string
}

export interface ReviewPayload {
  project_id?: number | null
  asin?: string | null
  market?: string
  rating?: number
  title?: string | null
  content?: string | null
  review_date?: string | null
  verified?: boolean
  helpful_votes?: number
  sentiment?: Sentiment
  pain_tag?: PainTag | null
  remark?: string | null
}

export interface ReviewStats {
  total: number
  avg_rating: number
  positive: number
  neutral: number
  negative: number
  positive_rate: number
  pain_tags: { tag: string; count: number }[]
}

export const listReviews = (params?: {
  project_id?: number
  include_children?: boolean
  asin?: string
  sentiment?: Sentiment
  pain_tag?: PainTag
  unassigned?: boolean
}) => request.get<never, Review[]>('/new-product-reviews', { params })

export const getReviewStats = (params?: {
  project_id?: number
  asin?: string
  unassigned?: boolean
}) => request.get<never, ReviewStats>('/new-product-reviews/stats', { params })

export interface ProjectReviewSummary {
  project_id?: number | null
  project_name?: string | null
  total: number
  avg_rating: number
  positive: number
  neutral: number
  negative: number
  positive_rate: number
  asin_count: number
  pain_tags: { tag: string; count: number }[]
  last_review_date?: string | null
}

export const getReviewSummaryByProject = (params?: { keyword?: string }) =>
  request.get<never, ProjectReviewSummary[]>('/new-product-reviews/summary', { params })

export const createReview = (data: ReviewPayload) =>
  request.post<never, Review>('/new-product-reviews', data)

export const updateReview = (id: number, data: Partial<ReviewPayload>) =>
  request.patch<never, Review>(`/new-product-reviews/${id}`, data)

export const deleteReview = (id: number) => request.delete(`/new-product-reviews/${id}`)

// --- 销量分析 -----------------------------------------------------------

export interface SalesAnalysis {
  id: number
  project_id?: number | null
  project_name?: string | null
  asin: string
  market: string
  category_large_name?: string | null
  category_large_rank?: number | null
  category_small_name?: string | null
  category_small_rank?: number | null
  seller_sprite_sales?: number | null
  url?: string | null
  remark?: string | null
  created_at: string
  updated_at: string
}

export interface SalesAnalysisPayload {
  project_id?: number | null
  asin: string
  market?: string
  category_large_name?: string | null
  category_large_rank?: number | null
  category_small_name?: string | null
  category_small_rank?: number | null
  seller_sprite_sales?: number | null
  remark?: string | null
}

export const listSalesAnalysis = (params?: {
  project_id?: number
  include_children?: boolean
  asin?: string
  market?: string
}) => request.get<never, SalesAnalysis[]>('/new-product-sales', { params })

export const createSalesAnalysis = (data: SalesAnalysisPayload) =>
  request.post<never, SalesAnalysis>('/new-product-sales', data)

export const updateSalesAnalysis = (id: number, data: Partial<SalesAnalysisPayload>) =>
  request.patch<never, SalesAnalysis>(`/new-product-sales/${id}`, data)

export const deleteSalesAnalysis = (id: number) => request.delete(`/new-product-sales/${id}`)

// --- 品类ASIN库 ---------------------------------------------------------
// 数据来源：工具数据导入 → 商品查询，只收已打「产品分类」的 ASIN（分类即新品项目），
// 同一 (站点, ASIN) 只返回最新一天的快照，所以列表是 ASIN 级资产视图。

export interface CompetitorQuery {
  market?: string
  /** 站点区域（区域与站点互斥，传了 market 就忽略 region） */
  region?: string
  keyword?: string
  brand?: string
  /** 小类目名（类目路径末级），精确匹配 */
  category_small?: string
  /** true=只看没有小类目的商品 */
  uncategorized_small?: boolean
  category_id?: number
  /** true=只看已加入竞品库的 ASIN（竞品库页面用） */
  picked?: boolean
  /** FBA费用采集状态：has_fee/missing/never/failed/done_no_fee/pending，空=全部 */
  fee_status?: string
  /** true=只看各站点最新批次，隐藏已掉出最新文件的 ASIN */
  latest_only?: boolean
  order_by?: string
  order?: 'asc' | 'desc'
  page?: number
  page_size?: number
}

export interface CompetitorCategoryStat {
  category_id: number
  category_name: string
  count: number
  parent_id?: number | null
  level?: number
  has_children?: boolean
}

export interface CompetitorMarketStat {
  market: string
  count: number
}

export interface CompetitorFeeStatusStat {
  /** 从未提交采集：任务表无记录 */
  never: number
  /** 采集失败/取消 */
  failed: number
  /** 任务成功但费用表无数据（异常） */
  done_no_fee: number
  /** 采集中：有 pending 任务、无 done/failed/canceled */
  pending: number
  /** 未采集合计 = never + failed + done_no_fee + pending */
  total: number
}

export interface CompetitorSummary {
  total: number
  /** 掉出站点最新批次、展示最后出现数据的 ASIN 数 */
  stale_total: number
  categories: CompetitorCategoryStat[]
  markets: CompetitorMarketStat[]
  /** 小类目筛选项：[{name, count}]，跟随当前站点/区域统计 */
  category_small_options: CategorySmallOption[]
  /** 没有小类目的商品数 */
  uncategorized_small_count: number
  /** FBA 费用采集状态统计，供采集状态页签显示角标 */
  fee_status: CompetitorFeeStatusStat
}

// --- ASIN 自维护规格（子表 competitor_specs）------------------------------
// 品类ASIN库是每日快照视图，手工维护的长宽高/重量/套装件数单独存子表，
// 按「站点 + ASIN」唯一，PUT 覆盖保存。

export interface CompetitorSpec {
  id?: number | null
  market: string
  asin: string
  length_cm?: number | string | null
  width_cm?: number | string | null
  height_cm?: number | string | null
  /** 单产品重量 g */
  weight_g?: number | string | null
  /** 套装件数（一套几个） */
  qty_per_set?: number | null
  /** 炸锅内胆容量1 qt（按分类从标题提取或手工填写） */
  airfryer_qt?: number | string | null
  /** 炸锅内胆容量2 qt（手工填写） */
  airfryer_qt2?: number | string | null
  /** 容量提取原文，如 for 4 to 8 QT */
  capacity_raw?: string | null
  /** 容量来源：regex 自动 / manual 手工 */
  capacity_source?: string | null
  /** 容量原意单位：qt / l / ml（数值统一按 qt 存） */
  capacity_unit?: string | null
  remark?: string | null
  updated_by_name?: string | null
  created_at?: string | null
  updated_at?: string | null
  /** 派生值，后端算好返回 */
  size_text?: string | null
  volume_cm3?: number | null
  volumetric_weight_kg?: number | null
  set_weight_g?: number | null
}

export interface CompetitorSpecPayload {
  length_cm?: number | null
  width_cm?: number | null
  height_cm?: number | null
  weight_g?: number | null
  qty_per_set?: number | null
  airfryer_qt?: number | null
  airfryer_qt2?: number | null
  capacity_raw?: string | null
  capacity_source?: string | null
  capacity_unit?: string | null
  remark?: string | null
}

/** ASIN 列表行：商品快照字段 + 自维护规格 */
export interface CompetitorProduct extends SellerspriteProduct {
  spec?: CompetitorSpec | null
  /** 竞品名单（competitor_picks）：是否已加入竞品库 */
  picked?: boolean
  picked_at?: string | null
  pick_remark?: string | null
  pick_by_name?: string | null
  /** 该站点最近一次导入的批次日期 */
  market_batch_date?: string | null
  /** false 表示已掉出站点最新批次，展示的是最后出现那天的数据 */
  in_latest_batch?: boolean
  /** FBA 费用（存储过程 pro_page_asin_catinv 派生，旺淡各一组）；np_=淡季，pk_=旺季；三边按数值降序 */
  has_fee?: boolean
  sc_currency?: string | null
  sc_last_captured_at?: string | null
  np_longest_cm?: number | null
  np_second_cm?: number | null
  np_shortest_cm?: number | null
  np_weight_g?: number | null
  np_fee_referral?: number | null
  np_fee_fulfillment?: number | null
  np_fee_storage?: number | null
  np_fee_digitalservices?: number | null
  np_fee_fixedclosing?: number | null
  np_fee_variableclosing?: number | null
  np_fee_disposal?: number | null
  np_fee_removal?: number | null
  pk_longest_cm?: number | null
  pk_second_cm?: number | null
  pk_shortest_cm?: number | null
  pk_weight_g?: number | null
  pk_fee_referral?: number | null
  pk_fee_fulfillment?: number | null
  pk_fee_storage?: number | null
  pk_fee_digitalservices?: number | null
  pk_fee_fixedclosing?: number | null
  pk_fee_variableclosing?: number | null
  pk_fee_disposal?: number | null
  pk_fee_removal?: number | null
}

/** FBA 费用旺淡季切换：np=淡季(默认)，pk=旺季 */
export type FeeSeason = 'np' | 'pk'

export interface CompetitorPage {
  items: CompetitorProduct[]
  total: number
  page: number
  page_size: number
}

export const listCompetitors = (params?: CompetitorQuery) =>
  request.get<never, CompetitorPage>('/new-product-competitors', { params })

export const getCompetitorSummary = (params?: {
  market?: string
  region?: string
  picked?: boolean
  category_id?: number
  fee_status?: string
}) => request.get<never, CompetitorSummary>('/new-product-competitors/summary', { params })

/** 读单个 ASIN 规格，没维护过返回 null */
export const getCompetitorSpec = (market: string, asin: string) =>
  request.get<never, CompetitorSpec | null>(
    `/new-product-competitors/${market}/${asin}/spec`,
  )

export const saveCompetitorSpec = (
  market: string,
  asin: string,
  data: CompetitorSpecPayload,
) =>
  request.put<never, CompetitorSpec>(
    `/new-product-competitors/${market}/${asin}/spec`,
    data,
  )

export const deleteCompetitorSpec = (market: string, asin: string) =>
  request.delete(`/new-product-competitors/${market}/${asin}/spec`)

/** 单个 ASIN 从标题提取容量 */
export const extractCompetitorSpec = (market: string, asin: string, overwrite = false) =>
  request.post<never, CompetitorSpec>(
    `/new-product-competitors/${market}/${asin}/extract-spec`,
    null,
    { params: { overwrite } },
  )

// --- 竞品名单（勾选加入） ------------------------------------------------

export interface CompetitorPickItem {
  market: string
  asin: string
  remark?: string | null
}

export interface CompetitorPickResult {
  /** 实际新增/移除数 */
  changed: number
  /** 因已存在/不存在而跳过数 */
  skipped: number
}

/** 批量加入竞品库（幂等，已存在的跳过） */
export const addCompetitorPicks = (items: CompetitorPickItem[]) =>
  request.post<never, CompetitorPickResult>('/new-product-competitor-picks', { items })

/** 批量移出竞品库 */
export const removeCompetitorPicks = (items: CompetitorPickItem[]) =>
  request.post<never, CompetitorPickResult>('/new-product-competitor-picks/batch-remove', {
    items,
  })

/** 单个移出竞品库 */
export const removeCompetitorPick = (market: string, asin: string) =>
  request.delete<never, CompetitorPickResult>(
    `/new-product-competitor-picks/${market}/${asin}`,
  )
