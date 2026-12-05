import request from '@/utils/request'

// ---------- 请款申请单（一期请款池） ----------

export const REQUEST_STATUS_LABELS: Record<string, string> = {
  draft: '草稿',
  pending: '待审批',
  approved: '已批准',
  rejected: '已驳回',
  paid: '已付款',
  cancelled: '已取消',
}

export const REQUEST_STATUS_TAG: Record<string, 'success' | 'info' | 'warning' | 'danger' | 'primary'> =
  {
    draft: 'info',
    pending: 'warning',
    approved: 'primary',
    rejected: 'danger',
    paid: 'success',
    cancelled: 'info',
  }

/** 常用币种；也允许手工输入其他代码 */
export const CURRENCY_OPTIONS = ['CNY', 'USD', 'HKD', 'EUR', 'JPY', 'GBP']

export const CURRENCY_LABELS: Record<string, string> = {
  CNY: '人民币',
  USD: '美元',
  HKD: '港币',
  EUR: '欧元',
  JPY: '日元',
  GBP: '英镑',
}

export interface PaymentAttachment {
  id: number
  file_name: string
  file_size: number
  content_type: string | null
  created_at: string | null
}

export interface PaymentRequest {
  id: number
  request_no: string
  applicant_id: number
  applicant_name: string
  department: string | null
  apply_date: string
  purpose: string
  expense_type_id: number | null
  expense_type_name: string | null
  subject_id: number | null
  subject_code: string | null
  subject_name: string | null
  auxiliary: string | null
  payment_note: string | null
  is_paid: boolean
  wecom_sp_no: string | null
  wecom_sp_status: string | null
  amount: string | number
  currency: string
  exchange_rate: string | number
  amount_cny: string | number
  payee: string
  payee_account_no: string | null
  payee_bank: string | null
  expect_pay_date: string | null
  status: string
  status_label: string | null
  submitted_at: string | null
  approved_by: number | null
  approved_by_name: string | null
  approved_at: string | null
  reject_reason: string | null
  pay_account_id: number | null
  pay_account_name: string | null
  pay_method: string | null
  paid_at: string | null
  paid_by: number | null
  transaction_id: number | null
  settle_type: string
  settle_type_label: string | null
  settled_cny: string | number
  settle_balance_cny: string | number
  settlements: DepositSettlement[]

  remark: string | null
  created_at: string | null
  attachments: PaymentAttachment[]
}

export interface DepositSettlement {
  id: number
  settle_way: string
  settle_way_label: string | null
  amount: string | number
  amount_cny: string | number
  settled_at: string | null
  ref_no: string | null
  remark: string | null
}

export const SETTLE_TYPE_LABELS: Record<string, string> = {
  normal: '普通付款',
  deposit: '保证金/押金',
}

export const SETTLE_WAY_LABELS: Record<string, string> = {
  refund: '退回',
  deduct: '抵扣货款',
  expense: '转费用',
  other: '其他',
}

export interface PaymentRequestPayload {
  apply_date?: string | null
  department?: string | null
  purpose: string
  expense_type_id?: number | null
  subject_id?: number | null
  auxiliary?: string | null
  amount: string | number
  currency?: string
  exchange_rate?: string | number | null
  payee: string
  payee_account_no?: string | null
  payee_bank?: string | null
  expect_pay_date?: string | null
  settle_type?: string
  payment_note?: string | null
  is_paid?: boolean
  remark?: string | null
}

export interface ListParams {
  status?: string[]
  keyword?: string
  currency?: string
  date_from?: string
  date_to?: string
}

export const listPaymentRequests = (params?: ListParams) =>
  request.get<never, PaymentRequest[]>('/finance/payment-requests', {
    params: { ...params, status: params?.status?.length ? params.status : undefined },
    paramsSerializer: { indexes: null },
  })

export const getPaymentRequest = (id: number) =>
  request.get<never, PaymentRequest>(`/finance/payment-requests/${id}`)

export const createPaymentRequest = (data: PaymentRequestPayload, submit = false) =>
  request.post<never, PaymentRequest>('/finance/payment-requests', data, {
    params: submit ? { submit: true } : undefined,
  })

export const updatePaymentRequest = (id: number, data: Partial<PaymentRequestPayload>) =>
  request.patch<never, PaymentRequest>(`/finance/payment-requests/${id}`, data)

export const deletePaymentRequest = (id: number) =>
  request.delete(`/finance/payment-requests/${id}`)

export const submitPaymentRequest = (id: number) =>
  request.post<never, PaymentRequest>(`/finance/payment-requests/${id}/submit`)

export const approvePaymentRequest = (id: number) =>
  request.post<never, PaymentRequest>(`/finance/payment-requests/${id}/approve`)

export const rejectPaymentRequest = (id: number, reason: string) =>
  request.post<never, PaymentRequest>(`/finance/payment-requests/${id}/reject`, { reason })

export const cancelPaymentRequest = (id: number) =>
  request.post<never, PaymentRequest>(`/finance/payment-requests/${id}/cancel`)

/** 同步企微审批状态（主动查兜底） */
export const syncWecomStatus = (id: number) =>
  request.post<never, PaymentRequest>(`/finance/payment-requests/${id}/sync-wecom`)

/** 撤回：企微审批中时会返回 409 + code=WECOM_STILL_RUNNING，引导去企微撤销 */
export const withdrawPaymentRequest = (id: number) =>
  request.post<never, PaymentRequest>(`/finance/payment-requests/${id}/withdraw`)

export interface PayPayload {
  account_id: number
  pay_method?: string | null
  pay_time?: string | null
  remark?: string | null
}

export const payPaymentRequest = (id: number, data: PayPayload) =>
  request.post<never, PaymentRequest>(`/finance/payment-requests/${id}/pay`, data)

// ---------- 请款池 ----------

export const listPaymentPool = () =>
  request.get<never, PaymentRequest[]>('/finance/payment-requests/pool')

export interface PoolCurrencySummary {
  currency: string
  count: number
  amount: string
  amount_cny: string
}

export interface PoolSummary {
  count: number
  total_cny: string | number
  by_currency: PoolCurrencySummary[]
}

export const getPoolSummary = () =>
  request.get<never, PoolSummary>('/finance/payment-requests/pool/summary')

export interface BatchPayPayload {
  ids: number[]
  account_id: number
  pay_method?: string | null
  pay_time?: string | null
  remark?: string | null
}

export interface BatchPayResult {
  paid: string[]
  skipped: { id: number; request_no?: string; reason: string }[]
}

export const batchPayPool = (data: BatchPayPayload) =>
  request.post<never, BatchPayResult>('/finance/payment-requests/pool/pay', data)

// ---------- 附件 ----------

export const uploadAttachment = (requestId: number, file: File) => {
  const form = new FormData()
  form.append('file', file)
  return request.post<never, PaymentAttachment>(
    `/finance/payment-requests/${requestId}/attachments`,
    form,
  )
}

export const deleteAttachment = (attachmentId: number) =>
  request.delete(`/finance/payment-requests/attachments/${attachmentId}`)

export async function downloadAttachment(attachmentId: number, fileName: string): Promise<void> {
  const blob = await request.get<never, Blob>(
    `/finance/payment-requests/attachments/${attachmentId}/download`,
    { responseType: 'blob' },
  )
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}

// ---------- 保证金/押金核销 ----------

export interface DepositSettlementPayload {
  settle_way: string
  amount: string | number
  settled_at?: string | null
  ref_no?: string | null
  remark?: string | null
}

export const settleDeposit = (id: number, data: DepositSettlementPayload) =>
  request.post<never, PaymentRequest>(`/finance/payment-requests/${id}/settlements`, data)

export const deleteDepositSettlement = (id: number, settlementId: number) =>
  request.delete<never, PaymentRequest>(
    `/finance/payment-requests/${id}/settlements/${settlementId}`,
  )
