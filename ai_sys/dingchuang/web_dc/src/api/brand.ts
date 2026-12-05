import request from '@/utils/request'

export type BrandStatus = 'active' | 'disabled'

export interface Brand {
  id: number
  name: string
  code?: string | null
  logo_url?: string | null
  sort: number
  status: BrandStatus
  remark?: string | null
  created_at: string
  updated_at: string
}

export interface BrandPayload {
  name: string
  code?: string | null
  logo_url?: string | null
  sort?: number
  status?: BrandStatus
  remark?: string | null
}

export const listBrands = (params?: {
  skip?: number
  limit?: number
  status?: BrandStatus
  keyword?: string
}) => request.get<never, Brand[]>('/brands', { params })

export const createBrand = (data: BrandPayload) => request.post<never, Brand>('/brands', data)

export const updateBrand = (id: number, data: Partial<BrandPayload>) =>
  request.patch<never, Brand>(`/brands/${id}`, data)

export const deleteBrand = (id: number) => request.delete(`/brands/${id}`)
