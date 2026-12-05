import request from '@/utils/request'

export type ProductType = 'normal' | 'combo'
export type PriceMode = 'manual' | 'auto'
export type ProductStatus = 'active' | 'disabled'

// 产品分类即「新品项目」，只读；新增/改名/删除在新品项目页面维护
export interface ProductCategory {
  id: number
  name: string
  status: string
  remark?: string | null
  created_at: string
  updated_at: string
}

export interface BundleItem {
  id: number
  combo_id: number
  item_id: number
  quantity: number | string
  item_code?: string | null
  item_name?: string | null
  item_unit?: string | null
  item_price?: number | string | null
  item_cost?: number | string | null
}

export interface Product {
  id: number
  code: string
  name: string
  category_id?: number | null
  category_name?: string | null
  unit?: string | null
  product_type: ProductType
  price: number | string
  cost: number | string
  price_mode: PriceMode
  stock_qty: number | string
  safe_stock_qty: number | string
  status: ProductStatus
  remark?: string | null
  created_at: string
  updated_at: string
  bundle_items: BundleItem[]
  // 线上来源链接：1688 取 offerId，京东取 skuId，其余平台暂存原始链接
  sources: ProductSource[]
}

export interface BundleItemPayload {
  item_id: number
  quantity: number
}

export interface ProductPayload {
  code: string
  name: string
  category_id?: number | null
  unit?: string | null
  product_type: ProductType
  price?: number
  cost?: number
  price_mode?: PriceMode
  stock_qty?: number
  safe_stock_qty?: number
  status?: ProductStatus
  remark?: string | null
  bundle_items?: BundleItemPayload[]
}

export const PRODUCT_TYPE_LABELS: Record<ProductType, string> = {
  normal: '普通',
  combo: '组合',
}

// 分类只读：数据来自新品项目，增删改在新品项目页面
export const listCategories = () =>
  request.get<never, ProductCategory[]>('/product-categories')

export const listProducts = (params?: {
  skip?: number
  limit?: number
  product_type?: ProductType
  category_id?: number
  status?: ProductStatus
  keyword?: string
}) => request.get<never, Product[]>('/products', { params })

export const getProduct = (id: number) => request.get<never, Product>(`/products/${id}`)

export const createProduct = (data: ProductPayload) =>
  request.post<never, Product>('/products', data)

export const updateProduct = (id: number, data: Partial<ProductPayload>) =>
  request.patch<never, Product>(`/products/${id}`, data)

export const deleteProduct = (id: number) => request.delete(`/products/${id}`)

// --- 线上来源链接 -------------------------------------------------------

export interface ProductSource {
  id: number
  product_id: number
  platform: string
  platform_label?: string | null
  item_id?: string | null
  url: string
  raw_input?: string | null
  remark?: string | null
  created_at: string
}

export interface ParseResult {
  platform: string
  platform_label: string
  item_id: string | null
  url: string
  raw_text: string | null
  supported: boolean
  message: string | null
  /** 唯一值已被别的产品占用时带出 */
  occupied_by_id: number | null
  occupied_by_code: string | null
  occupied_by_name: string | null
  already_attached: boolean
}

/** 解析线上商品链接（预览，不落库）。productId 用于排除当前产品自己 */
export const parseProductSource = (text: string, productId?: number) =>
  request.post<never, ParseResult>('/product-sources/parse', {
    text,
    product_id: productId,
  })

export const addProductSource = (productId: number, data: { text: string; remark?: string }) =>
  request.post<never, ProductSource>(`/products/${productId}/sources`, data)

export const deleteProductSource = (productId: number, sourceId: number) =>
  request.delete(`/products/${productId}/sources/${sourceId}`)

export const PLATFORM_LABELS: Record<string, string> = {
  '1688': '1688',
  taobao: '淘宝',
  tmall: '天猫',
  jd: '京东',
  pdd: '拼多多',
  unknown: '其他',
}
