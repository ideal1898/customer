import request from '@/utils/request'

export type AddressCountry = 'mainland' | 'hongkong'
export type AddressUsageStatus = 'active' | 'invalid'

export const ADDRESS_COUNTRY_LABELS: Record<AddressCountry, string> = {
  mainland: '中国大陆',
  hongkong: '中国香港',
}

/** 基础地址主数据 */
export interface BasicAddress {
  id: number
  address_short: string
  agent: string | null
  service_provider_id: number | null
  service_provider_name: string | null
  country: AddressCountry
  city: string | null
  district: string | null
  address1: string | null
  address2: string | null
  address1_en: string | null
  address2_en: string | null
  created_at: string
  updated_at: string
}

export type BasicAddressPayload = Omit<
  BasicAddress,
  'id' | 'created_at' | 'updated_at' | 'service_provider_name'
>

/** 地址使用记录：只存两个 ID + 序号，展示字段由后端 JOIN 带出 */
export interface AddressUsage {
  id: number
  company_id: number
  address_id: number
  seq: string | null
  is_default: boolean
  status: AddressUsageStatus
  company_name: string | null
  address_short: string | null
  detail_cn: string
  detail_en: string
  created_at: string
  updated_at: string
}

export interface AddressUsagePayload {
  company_id: number
  address_id: number
  seq?: string | null
  is_default?: boolean
  status?: AddressUsageStatus
}

// ---- 基础地址 ----
export const listAddresses = (params?: {
  skip?: number
  limit?: number
  country?: AddressCountry
  keyword?: string
}) => request.get<never, BasicAddress[]>('/addresses', { params })

export const createAddress = (data: BasicAddressPayload) =>
  request.post<never, BasicAddress>('/addresses', data)

export const updateAddress = (id: number, data: Partial<BasicAddressPayload>) =>
  request.patch<never, BasicAddress>(`/addresses/${id}`, data)

export const deleteAddress = (id: number) => request.delete(`/addresses/${id}`)

// ---- 地址使用记录 ----
export const listAddressUsages = (params?: {
  skip?: number
  limit?: number
  company_id?: number
  address_id?: number
  status?: AddressUsageStatus
  keyword?: string
}) => request.get<never, AddressUsage[]>('/addresses/usages', { params })

export const createAddressUsage = (data: AddressUsagePayload) =>
  request.post<never, AddressUsage>('/addresses/usages', data)

export const updateAddressUsage = (id: number, data: Partial<AddressUsagePayload>) =>
  request.patch<never, AddressUsage>(`/addresses/usages/${id}`, data)

export const deleteAddressUsage = (id: number) => request.delete(`/addresses/usages/${id}`)

// ---- 地址自动匹配：预览只读 / 弹窗确认后才写入 ----
export type AddressMatchDecision = 'high' | 'review' | 'none'
export type AddressMatchTrigger = 'manual' | 'company_save' | 'address_change' | 'cron'

export interface AddressMatchOption {
  address_id: number
  address_short: string
  country: AddressCountry
  score: number
}

export interface AddressMatchSuggestion {
  company_id: number
  company_name: string
  region: string
  registered_address: string
  address_id: number | null
  address_short: string | null
  score: number
  seq: string
  detail_cn: string
  detail_en: string
  decision: AddressMatchDecision
  decision_label: string
  has_usage: boolean
  warning: string | null
  options: AddressMatchOption[]
}

export interface AddressMatchPreview {
  trigger: AddressMatchTrigger
  trigger_label: string
  threshold: number
  total: number
  suggestions: AddressMatchSuggestion[]
}

export interface AddressMatchPreviewPayload {
  company_ids?: number[]
  threshold?: number
  trigger?: AddressMatchTrigger
  include_existing?: boolean
}

export interface AddressMatchCommitPayload {
  items: { company_id: number; address_id: number; seq?: string | null }[]
  trigger?: AddressMatchTrigger
}

export interface AddressMatchCommitResult {
  created: number
  skipped: number
  usage_ids: number[]
  skipped_company_ids: number[]
}

/** 只读预览：绝不写 basic_address_usages。 */
export const previewAddressMatch = (data: AddressMatchPreviewPayload) =>
  request.post<never, AddressMatchPreview>('/addresses/auto-match/preview', data)

/** 用户在确认弹窗点「确认写入」后才调用。 */
export const commitAddressMatch = (data: AddressMatchCommitPayload) =>
  request.post<never, AddressMatchCommitResult>('/addresses/auto-match/commit', data)
