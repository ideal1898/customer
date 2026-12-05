import request from '@/utils/request'

/** 货盘产品专用分类：独立表 basic_product_hp_category，与产品管理的分类互不干扰 */
export type ProductHpCategoryStatus = 'active' | 'disabled'

export interface ProductHpCategory {
  id: number
  name: string
  sort: number
  status: ProductHpCategoryStatus
  remark?: string | null
  /** 关联的供应商 ID（交叉表 basic_product_hp_catgory_supplier） */
  supplier_ids: number[]
  created_at: string
  updated_at: string
}

export interface ProductHpCategoryPayload {
  name: string
  sort?: number
  status?: ProductHpCategoryStatus
  remark?: string | null
  /** 传入则整体替换关联的供应商 */
  supplier_ids?: number[]
}

export const listProductHpCategories = (params?: {
  skip?: number
  limit?: number
  status?: ProductHpCategoryStatus
  keyword?: string
}) => request.get<never, ProductHpCategory[]>('/product-hp-categories', { params })

export const createProductHpCategory = (data: ProductHpCategoryPayload) =>
  request.post<never, ProductHpCategory>('/product-hp-categories', data)

export const updateProductHpCategory = (
  id: number,
  data: Partial<ProductHpCategoryPayload>,
) => request.patch<never, ProductHpCategory>(`/product-hp-categories/${id}`, data)

export const deleteProductHpCategory = (id: number) =>
  request.delete(`/product-hp-categories/${id}`)
