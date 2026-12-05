import request from '@/utils/request'

export interface FxRate {
  id: number
  currency: string
  rate_date: string
  rate_to_cny: number
  rate_to_usd: number
  source: string
  is_manual: boolean
  remark: string | null
  markets: string[]
}

export interface FxSyncInfo {
  id: number
  rate_date: string
  status: string
  source: string
  currency_count: number
  message: string | null
  created_at: string | null
}

export interface FxRateList {
  rate_date: string | null
  base: string
  rows: FxRate[]
  last_sync: FxSyncInfo | null
}

export interface FxSyncResult {
  status: string
  rate_date: string
  count: number
  kept_manual: number
  missing: string[]
  source: string | null
  message: string | null
}

export const listFxRates = (params?: { rate_date?: string; base?: string }) =>
  request.get<never, FxRateList>('/finance/fx/rates', { params })

export const syncFxRates = () => request.post<never, FxSyncResult>('/finance/fx/sync')

export const listFxSyncLogs = (limit = 20) =>
  request.get<never, FxSyncInfo[]>('/finance/fx/sync-logs', { params: { limit } })

export const updateFxRate = (
  id: number,
  data: { rate_to_cny: number; rate_to_usd?: number; remark?: string | null },
) => request.put<never, FxRate>(`/finance/fx/rates/${id}`, data)
