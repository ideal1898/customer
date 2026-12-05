import request from '@/utils/request'

export type Platform = 'amazon' | 'tiktok' | 'walmart'
export type ShopStatus = 'active' | 'disabled'

export interface ShopSite {
  id: number
  shop_id: number
  site: string
  seller_id?: string | null
  region_code?: string | null
  merchant_token_synced_at?: string | null
  country?: string | null
  currency?: string | null
  status: ShopStatus
  remark?: string | null
  created_at: string
  updated_at: string
}

export interface Shop {
  id: number
  shop_code: string
  shop_name: string
  platform: Platform
  company_id?: number | null
  company_name?: string | null
  company?: string | null // 历史自由文本
  seller_id?: string | null
  address?: string | null
  credit_card?: string | null
  phone?: string | null
  card_holder?: string | null
  owner_id?: number | null
  /** 账号类型：主店铺 / 分销店铺 / 测评店铺 */
  account_type?: string | null
  status: ShopStatus
  remark?: string | null
  created_at: string
  updated_at: string
  sites: ShopSite[]
}

export interface ShopSitePayload {
  site: string
  seller_id?: string | null
  region_code?: string | null
  country?: string | null
  currency?: string | null
  status?: ShopStatus
  remark?: string | null
}

export interface ShopPayload {
  shop_name: string
  shop_code?: string
  platform: Platform
  company_id?: number | null
  company?: string | null // 兼容旧接口，传了 company_id 时会被忽略
  seller_id?: string | null
  address?: string | null
  credit_card?: string | null
  phone?: string | null
  card_holder?: string | null
  owner_id?: number | null
  account_type?: string | null
  status?: ShopStatus
  remark?: string | null
  sites?: ShopSitePayload[]
}

export const PLATFORM_LABELS: Record<Platform, string> = {
  amazon: '亚马逊',
  tiktok: 'TikTok',
  walmart: '沃尔玛',
}

export const listShops = (params?: {
  skip?: number
  limit?: number
  platform?: Platform
  keyword?: string
}) => request.get<never, Shop[]>('/shops', { params })

export const createShop = (data: ShopPayload) => request.post<never, Shop>('/shops', data)

export const updateShop = (id: number, data: Partial<ShopPayload>) =>
  request.patch<never, Shop>(`/shops/${id}`, data)

export const deleteShop = (id: number) => request.delete(`/shops/${id}`)

export const createSite = (shopId: number, data: ShopSitePayload) =>
  request.post<never, ShopSite>(`/shops/${shopId}/sites`, data)

export const updateSite = (shopId: number, siteId: number, data: Partial<ShopSitePayload>) =>
  request.patch<never, ShopSite>(`/shops/${shopId}/sites/${siteId}`, data)

export const deleteSite = (shopId: number, siteId: number) =>
  request.delete(`/shops/${shopId}/sites/${siteId}`)


export interface MerchantTokenCandidate {
  token: string
  votes: number
  sites: string[]
}

export interface MerchantTokenRegionPayload {
  site: string
  region_code?: string | null
  merchant_token?: string | null
  token_consistent?: boolean
  resolution?: 'auto' | 'manual'
  candidates?: MerchantTokenCandidate[] | null
  raw_token?: string | null
  resolved_at?: string | null
}

export interface MerchantTokenSyncPayload {
  shop_name?: string
  shop_code?: string
  platform?: string
  source_url?: string
  captured_at?: string
  regions: MerchantTokenRegionPayload[]
  skipped_regions?: Record<string, unknown>[]
}

export interface MerchantTokenSyncResult {
  ok: boolean
  shop_id: number
  written: number
  created: number
  updated: number
  skipped: unknown[]
  candidates_logged: number
}

export const syncMerchantTokens = (shopId: number, data: MerchantTokenSyncPayload) =>
  request.post<never, MerchantTokenSyncResult>(`/shops/${shopId}/merchant-tokens/sync`, data)

// ---------- 店铺关联资源：信用卡 / 手机号 ----------
// 紫鸟环境暂不建表，仅前端样式展示。

export interface ShopCreditCard {
  link_id: number
  card_id: number
  card_name: string
  card_no: string | null
  bank_name: string | null
  owner_entity: string | null
  account_nature: 'personal' | 'company' | null
  is_active: boolean
  remark: string | null
  link_remark: string | null
  created_at: string
}

export interface ShopPhone {
  link_id: number
  telnum_id: number
  tel_no: string
  team_remark: string | null
  number_type: string | null
  status: string | null
  activate_status: string | null
  days_left: number | null
  expire_date: string | null
  auto_renew: boolean
  package_name: string | null
  source: string | null
  collected_by: string | null
  remark: string | null
  link_remark: string | null
  created_at: string
}

// 手机号主表（用于「关联手机号」下拉选择）
export interface TelnumItem {
  id: number
  tel_no: string
  team_remark: string | null
  number_type: string | null
  status: string | null
  [key: string]: unknown
}

export const listShopCreditCards = (shopId: number) =>
  request.get<never, ShopCreditCard[]>(`/shops/${shopId}/credit-cards`)

export const addShopCreditCard = (shopId: number, cardId: number) =>
  request.post<never, ShopCreditCard>(`/shops/${shopId}/credit-cards`, { card_id: cardId })

export const updateShopCreditCardRemark = (shopId: number, linkId: number, remark: string | null) =>
  request.patch<never, ShopCreditCard>(`/shops/${shopId}/credit-cards/${linkId}`, { remark })

export const removeShopCreditCard = (shopId: number, linkId: number) =>
  request.delete(`/shops/${shopId}/credit-cards/${linkId}`)

export const listShopPhones = (shopId: number) =>
  request.get<never, ShopPhone[]>(`/shops/${shopId}/phones`)

export const addShopPhone = (shopId: number, telnumId: number) =>
  request.post<never, ShopPhone>(`/shops/${shopId}/phones`, { telnum_id: telnumId })

export const updateShopPhoneRemark = (shopId: number, linkId: number, remark: string | null) =>
  request.patch<never, ShopPhone>(`/shops/${shopId}/phones/${linkId}`, { remark })

export const removeShopPhone = (shopId: number, linkId: number) =>
  request.delete(`/shops/${shopId}/phones/${linkId}`)

// 手机号主表列表（供关联下拉；后端 /telnum/list 返回 {items, total}）
export const listTelnums = (limit = 500) =>
  request.get<never, { rows: TelnumItem[]; total: number }>('/telnum/list', { params: { limit } })

// ---------- 店铺规划：账号类型 / 品牌信息 / 产品分类 ----------

export const ACCOUNT_TYPE_OPTIONS = ['主店铺', '分销店铺', '测评店铺'] as const
export type AccountType = (typeof ACCOUNT_TYPE_OPTIONS)[number]

export interface PlanBrand {
  id: number
  name: string
  jurisdiction: string | null
  registration_no: string | null
  nice_classes: string | null
  owner_name: string | null
  status_text: string | null
  status_live: boolean | null
  expiry_date: string | null
  code: string | null
  sort: number
  status: string
}

export interface PlanCategory {
  id: number
  name: string
  parent_id: number | null
  parent_name: string | null
  level: number
  sub_type: string | null
  sort: number
  status: string
  remark: string | null
}

export interface ShopPlan {
  account_type: string
  brands: PlanBrand[]
  categories: PlanCategory[]
}

export const getShopPlan = (shopId: number) =>
  request.get<never, ShopPlan>(`/shop-planning/${shopId}/plan`)
export const listPlanBrandOptions = (keyword?: string) =>
  request.get<never, PlanBrand[]>('/shop-planning/brand-options', { params: { keyword } })
export const listPlanCategoryOptions = () =>
  request.get<never, PlanCategory[]>('/shop-planning/category-options')
export const addShopPlanBrand = (shopId: number, brandId: number) =>
  request.post<never, ShopPlan>(`/shop-planning/${shopId}/brands`, { id: brandId })
export const removeShopPlanBrand = (shopId: number, brandId: number) =>
  request.delete<never, ShopPlan>(`/shop-planning/${shopId}/brands/${brandId}`)
export const addShopPlanCategory = (shopId: number, categoryId: number) =>
  request.post<never, ShopPlan>(`/shop-planning/${shopId}/categories`, { id: categoryId })
export const removeShopPlanCategory = (shopId: number, categoryId: number) =>
  request.delete<never, ShopPlan>(`/shop-planning/${shopId}/categories/${categoryId}`)

// 合并明细表：一行 = 品牌 + 父级产品分类
export interface PlanItem {
  id: number
  brand: PlanBrand
  category: PlanCategory
}

export interface ShopPlanItems {
  account_type: string
  items: PlanItem[]
}

export const getShopPlanItems = (shopId: number) =>
  request.get<never, ShopPlanItems>(`/shop-planning/${shopId}/items`)
export const addShopPlanItem = (shopId: number, brandId: number, categoryId: number) =>
  request.post<never, ShopPlanItems>(`/shop-planning/${shopId}/items`, {
    brand_id: brandId,
    category_id: categoryId,
  })
export const removeShopPlanItem = (shopId: number, itemId: number) =>
  request.delete<never, ShopPlanItems>(`/shop-planning/${shopId}/items/${itemId}`)

// 侧边栏三级导航树：产品分类 → 品牌 → 账号类型
export interface NavAccountType {
  name: string
  shop_ids: number[]
  count: number
}
export interface NavBrand {
  id: number
  name: string
  shop_ids: number[]
  count: number
  account_types: NavAccountType[]
}
export interface NavCategory {
  id: number
  name: string
  shop_ids: number[]
  count: number
  brands: NavBrand[]
}
export interface NavTree {
  all_shop_ids: number[]
  categories: NavCategory[]
}
export const getShopNavTree = () => request.get<never, NavTree>('/shop-planning/nav-tree')
