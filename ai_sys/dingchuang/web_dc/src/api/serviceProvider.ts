import request from '@/utils/request'

export const SERVICE_TYPES = [
  '亚马逊技术服务商',
  '营业执照',
  '地址服务商',
  '财税服务商',
  '商标服务商',
  'VAT服务商',
  'EPR服务商',
] as const

export const SETTLE_TYPES = ['月结', '票到', '款到', '单次结算'] as const

export interface ServiceProvider {
  id: number
  code: string
  name: string
  types: string
  account: string | null
  wechat: string | null
  contact_person: string | null
  phone: string | null
  email: string | null
  tax_no: string | null
  address: string | null
  settle_type: string | null
  payment_days: number | null
  remark: string | null
  is_active: boolean
  created_at: string
}

// 新建时由页面保证 name/types 必填；更新可只传单个字段（如启停只传 is_active）
export type ServiceProviderPayload = Partial<ServiceProvider>

export const listServiceProviders = (params?: Record<string, unknown>) =>
  request.get<never, ServiceProvider[]>('/service-providers', { params })

export const createServiceProvider = (data: ServiceProviderPayload) =>
  request.post<never, ServiceProvider>('/service-providers', data)

export const updateServiceProvider = (id: number, data: ServiceProviderPayload) =>
  request.patch<never, ServiceProvider>(`/service-providers/${id}`, data)

export const deleteServiceProvider = (id: number) =>
  request.delete(`/service-providers/${id}`)
