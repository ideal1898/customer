import request from '@/utils/request'

const BASE = '/finance/cash-flow'

export interface CashFlow {
  id: number
  flow_no: string
  direction: 'in' | 'out'
  account: string
  req_id: number | null
  req_no: string | null
  account_id: number | null
  pool_item_id: number | null
  amount: number | string
  summary: string
  trans_date: string
  status: '有效' | '红冲'
  reversal_of: number | null
  source: '登记付款' | '手工新增' | '凭证转入' | string
  created_by_name: string | null
}

export interface CashFlowSummary {
  account: string
  opening_balance: number | string
  balance: number | string
  total_in: number | string
  total_out: number | string
  flow_count: number
  paid_requests: number
}

export interface CashFlowOverview {
  flows: CashFlow[]
  requests: any[]
  summary: CashFlowSummary
}

export const getCashFlowOverview = () =>
  request.get<never, CashFlowOverview>(`${BASE}/overview`)

export const registerPayment = (data: {
  req_ids: number[]
  amount: number
  summary?: string
}) => request.post<never, CashFlow[]>(`${BASE}/payment`, data)

export const createManualFlow = (data: {
  direction: 'in' | 'out'
  amount: number
  summary: string
  trans_date?: string
  req_id?: number | null
  account_id?: number | null
}) => request.post<never, CashFlow>(`${BASE}/manual`, data)

export const reverseCashFlow = (id: number, remark?: string) =>
  request.post<never, CashFlow>(`${BASE}/${id}/reverse`, { remark })

export const updateCashFlow = (id: number, data: {
  direction: 'in' | 'out'
  amount: number
  summary: string
  trans_date: string
  account_id?: number | null
}) => request.patch<never, CashFlow>(`${BASE}/${id}`, data)

export const deleteCashFlow = (id: number) => request.delete<never, void>(`${BASE}/${id}`)


// --- 批量功能 ---
export interface FundAccountOption { id: number; name: string; type: string; nature: string; owner_entity?: string }
export interface SubjectOption { id: number; code: string; name: string; label: string }

export const getPoolAccounts = () =>
  request.get<never, FundAccountOption[]>(`${BASE}/pool-accounts`)

export const getSubjects = () =>
  request.get<never, SubjectOption[]>(`${BASE}/subjects`)

export const batchUpdateCashFlow = (data: {
  ids: number[]
  trans_date?: string
  account_id?: number | null
}) => request.post<never, { updated: number; skipped: any[] }>(`${BASE}/batch-update`, data)

export interface ToPoolItem {
  flow_id: number
  subject_code: string | null
  subject_name: string | null
  category: string
  product_cat: string | null
  pay_account_id: number | null
}
export interface ToPoolResult {
  created: { flow_id: number; item_no: string | null; ok: boolean; message: string }[]
  skipped: { flow_id: number; item_no: string | null; ok: boolean; message: string }[]
}
export const cashFlowToPool = (data: { items: ToPoolItem[]; apply_date?: string }) =>
  request.post<never, ToPoolResult>(`${BASE}/to-pool`, data)
