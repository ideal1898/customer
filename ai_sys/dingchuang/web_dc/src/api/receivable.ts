import request from '@/utils/request'

// ---------- 往来管理：应收台账 + 收款单 ----------

export const RECEIVABLE_STATUS_LABELS: Record<string, string> = {
  open: '未收款',
  partial: '部分收款',
  settled: '已收清',
  void: '已作废',
}

export const RECEIVABLE_STATUS_TAG: Record<
  string,
  'primary' | 'success' | 'info' | 'warning' | 'danger'
> = {
  open: 'warning',
  partial: 'primary',
  settled: 'success',
  void: 'info',
}

export interface Receivable {
  id: number
  receivable_no: string
  customer_name: string
  source_type: string | null
  source_no: string | null
  biz_date: string | null
  amount: string | number
  currency: string
  exchange_rate: string | number
  amount_cny: string | number
  received_cny: string | number
  balance_cny: string | number
  due_date: string | null
  status: string
  status_label: string | null
  remark: string | null
  created_at: string | null
}

export interface ReceivablePayload {
  customer_name: string
  source_type?: string | null
  source_no?: string | null
  biz_date?: string | null
  amount: string | number
  currency?: string
  exchange_rate?: string | number | null
  due_date?: string | null
  remark?: string | null
}

export interface ReceivableSummary {
  count: number
  total_cny: string | number
  received_cny: string | number
  balance_cny: string | number
  overdue_count: number
}

export interface SettlementLine {
  id?: number
  receivable_id: number
  receivable_no?: string | null
  amount: string | number
  amount_cny?: string | number
  remark?: string | null
}

export interface ReceiptOrder {
  id: number
  receipt_no: string
  receipt_date: string
  customer_name: string
  biz_type: string
  biz_type_label: string | null
  amount: string | number
  currency: string
  exchange_rate: string | number
  amount_cny: string | number
  settled_cny: string | number
  unsettled_cny: string | number
  account_id: number | null
  account_name: string | null
  pay_method: string | null
  status: string
  status_label: string | null
  wf_instance_id: number | null
  current_node_name: string | null
  reject_reason: string | null
  transaction_id: number | null
  remark: string | null
  created_at: string | null
  settlements: SettlementLine[]
}

export interface ReceiptPayload {
  receipt_date?: string | null
  customer_name: string
  biz_type?: string
  amount: string | number
  currency?: string
  exchange_rate?: string | number | null
  account_id?: number | null
  pay_method?: string | null
  remark?: string | null
  settlements?: { receivable_id: number; amount: string | number; remark?: string | null }[]
}

export const RECEIPT_BIZ_LABELS: Record<string, string> = {
  receivable: '应收核销',
  other: '其他收款',
}

export const RECEIPT_STATUS_TAG: Record<
  string,
  'primary' | 'success' | 'info' | 'warning' | 'danger'
> = {
  draft: 'info',
  pending: 'warning',
  rejected: 'danger',
  confirmed: 'success',
  void: 'info',
}

// ---- 应收台账 ----

export const listReceivables = (params?: { status?: string; keyword?: string }) =>
  request.get<never, Receivable[]>('/finance/receivables', { params })

export const getReceivableSummary = () =>
  request.get<never, ReceivableSummary>('/finance/receivables/summary')

export const createReceivable = (data: ReceivablePayload) =>
  request.post<never, Receivable>('/finance/receivables', data)

export const updateReceivable = (id: number, data: Partial<ReceivablePayload>) =>
  request.patch<never, Receivable>(`/finance/receivables/${id}`, data)

export const deleteReceivable = (id: number) =>
  request.delete<never, void>(`/finance/receivables/${id}`)

// ---- 收款单 ----

export const listReceipts = (params?: { keyword?: string; biz_type?: string }) =>
  request.get<never, ReceiptOrder[]>('/finance/receipts', { params })

export const getReceipt = (id: number) =>
  request.get<never, ReceiptOrder>(`/finance/receipts/${id}`)

export const createReceipt = (data: ReceiptPayload) =>
  request.post<never, ReceiptOrder>('/finance/receipts', data)

export const updateReceipt = (id: number, data: Partial<ReceiptPayload>) =>
  request.patch<never, ReceiptOrder>(`/finance/receipts/${id}`, data)

export const deleteReceipt = (id: number) =>
  request.delete<never, void>(`/finance/receipts/${id}`)

export const submitReceipt = (id: number) =>
  request.post<never, ReceiptOrder>(`/finance/receipts/${id}/submit`)

export const withdrawReceipt = (id: number) =>
  request.post<never, ReceiptOrder>(`/finance/receipts/${id}/withdraw`)
