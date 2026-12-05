import request from '@/utils/request'

const BASE = '/finance/writeoff'

export interface WriteoffDetail {
  id: number
  writeoff_no: string
  req_id: number
  req_no: string
  src_type: 'pool' | 'oa' | 'voucher'
  src_id: number
  src_no: string
  amount: number | string
  source: '关联自动' | '人工指定'
  basis: string | null
  status: '有效' | '冲销'
  reversal_of: number | null
  remark: string | null
  created_by_name: string | null
  created_at: string | null
}

export interface WriteoffStats {
  detailCount: number
  doneAmount: number
  remainAmount: number
  completionRate: number
  autoCount: number
  manualCount: number
  partialCount: number
}

export interface WriteoffOverview {
  tab: string
  requests: any[]
  sources: any[]
  details: WriteoffDetail[]
  stats: WriteoffStats
}

export interface AutoWriteoffResult {
  matched: number
  amount: number | string
  hit_reqs: number[]
  messages: string[]
}

export const getWriteoffOverview = (tab: string) =>
  request.get<never, WriteoffOverview>(`${BASE}/overview`, { params: { tab } })

export const autoWriteoff = (tab: string) =>
  request.post<never, AutoWriteoffResult>(`${BASE}/auto`, null, { params: { tab } })

export interface ManualWriteoffItem {
  req_id: number
  src_type: string
  src_id: number
  amount: number
}

export const manualWriteoff = (data: {
  items: ManualWriteoffItem[]
  source?: string
  basis?: string
  remark?: string
}) => request.post<never, WriteoffDetail[]>(`${BASE}/manual`, data)

export const reverseWriteoff = (id: number, remark?: string) =>
  request.post<never, WriteoffDetail>(`${BASE}/${id}/reverse`, { remark })

export const SRC_LABELS: Record<string, string> = {
  pool: '请款池单据',
  oa: 'OA 审批单',
  voucher: '记账凭证',
}
