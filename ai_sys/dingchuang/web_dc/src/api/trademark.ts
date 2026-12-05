import request from '@/utils/request'

export type Jurisdiction = 'US' | 'EU' | 'UK' | 'CA' | 'CN'

export const JURISDICTION_LABELS: Record<string, string> = {
  US: '美国', EU: '欧盟', UK: '英国', CA: '加拿大', CN: '中国',
}

export interface Trademark {
  id: number
  jurisdiction: Jurisdiction
  office?: string | null
  name: string
  application_no?: string | null
  registration_no?: string | null
  wordmark?: string | null
  mark_type?: string | null
  nice_classes?: string | null
  goods_services?: string | null
  status_text?: string | null
  status_live?: boolean | null
  owner_name?: string | null
  owner_name_raw?: string | null
  owner_id?: string | null
  owner_country?: string | null
  owner_address?: string | null
  owner_entity_type?: string | null
  agent_name?: string | null
  agent_id?: string | null
  agent_address?: string | null
  agent_email?: string | null
  filing_date?: string | null
  registration_date?: string | null
  publication_date?: string | null
  expiry_date?: string | null
  days_left?: number | null
  source?: string | null
  source_url?: string | null
  collected_at?: string | null
  synced_at?: string | null
  code?: string | null
  logo_url?: string | null
  sort: number
  status: string
  remark?: string | null
  created_at: string
  updated_at: string
}

export interface TrademarkListParams {
  jurisdiction?: string
  status_text?: string
  owner_name?: string
  nice_classes?: string
  keyword?: string
  soon_days?: number
  limit?: number
}

export interface TrademarkListOut {
  total: number
  rows: Trademark[]
}

export interface TrademarkPayload {
  jurisdiction?: string
  name: string
  application_no?: string | null
  registration_no?: string | null
  wordmark?: string | null
  mark_type?: string | null
  nice_classes?: string | null
  goods_services?: string | null
  status_text?: string | null
  owner_name?: string | null
  owner_name_raw?: string | null
  owner_country?: string | null
  owner_address?: string | null
  owner_entity_type?: string | null
  agent_name?: string | null
  filing_date?: string | null
  registration_date?: string | null
  publication_date?: string | null
  expiry_date?: string | null
  logo_url?: string | null
  code?: string | null
  sort?: number
  status?: string
  remark?: string | null
}

export const listTrademarks = (params?: TrademarkListParams) =>
  request.get<never, TrademarkListOut>('/trademark/list', { params })

export const syncTrademarks = (
  data: { source?: string; source_url?: string; rows: Partial<TrademarkPayload>[] },
  confirm = false,
) =>
  request.post<never, { ok: boolean; preview: boolean; created?: number; updated?: number; total: number }>(
    `/trademark/sync?confirm=${confirm}`, data,
  )

export const createTrademark = (data: TrademarkPayload) =>
  request.post<never, { id: number; created: boolean }>('/trademark', data)

export const updateTrademark = (id: number, data: Partial<TrademarkPayload>) =>
  request.patch<never, { id: number }>(`/trademark/${id}`, data)

export const deleteTrademark = (id: number) => request.delete(`/trademark/${id}`)
