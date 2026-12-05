import request from '@/utils/request'

const BASE = '/finance/v2'

export interface RequestType {
  id: number
  name: string
  source: string
  nature: string
  default_debit_subject: string | null
  default_debit_subject_hk: string | null
  is_active: boolean
  sort: number
  remark: string | null
}

export const listRequestTypes = (source?: string) =>
  request.get<never, RequestType[]>(`${BASE}/request-types`, { params: { source } })
export const createRequestType = (data: Partial<RequestType>) =>
  request.post<never, RequestType>(`${BASE}/request-types`, data)
export const updateRequestType = (id: number, data: Partial<RequestType>) =>
  request.put<never, RequestType>(`${BASE}/request-types/${id}`, data)
export const deleteRequestType = (id: number) =>
  request.delete(`${BASE}/request-types/${id}`)

export interface PayeeAccount {
  id: number
  account_type: string
  account_no: string
  account_name: string
  bank_name: string | null
  remark: string | null
  is_active: boolean
}

export const listPayees = (accountType?: string) =>
  request.get<never, PayeeAccount[]>(`${BASE}/payee-accounts`, { params: { account_type: accountType } })
export const createPayee = (data: Partial<PayeeAccount>) =>
  request.post<never, PayeeAccount>(`${BASE}/payee-accounts`, data)
export const updatePayee = (id: number, data: Partial<PayeeAccount>) =>
  request.put<never, PayeeAccount>(`${BASE}/payee-accounts/${id}`, data)
export const deletePayee = (id: number) => request.delete(`${BASE}/payee-accounts/${id}`)

export interface AccountingRule {
  id: number
  name: string
  entity: string
  source: string
  request_type_id: number
  pool_cat?: string
  debit_subject: string
  credit_mode: string
  credit_subject: string | null
  fee_subject: string | null
  priority: number
  is_active: boolean
  remark: string | null
}

export const listRules = (entity?: string, source?: string) =>
  request.get<never, AccountingRule[]>(`${BASE}/rules`, { params: { entity, source } })
export const createRule = (data: Partial<AccountingRule>) =>
  request.post<never, AccountingRule>(`${BASE}/rules`, data)
export const updateRule = (id: number, data: Partial<AccountingRule>) =>
  request.put<never, AccountingRule>(`${BASE}/rules/${id}`, data)
export const deleteRule = (id: number) => request.delete(`${BASE}/rules/${id}`)
export const testRule = (data: Record<string, unknown>) =>
  request.post<never, { matched: boolean; message?: string; rule?: AccountingRule; debit_subject?: string; credit_subject?: string; fee_subject?: string | null }>(`${BASE}/rules/test`, data)

export interface OtherRequest {
  id: number
  request_no: string
  entity: string
  entity_label: string
  applicant_name: string
  department: string | null
  apply_date: string | null
  purpose: string
  request_type_id: number
  request_type_name: string
  subject_code: string | null
  subject_name: string | null
  amount: number
  currency: string
  exchange_rate: number
  amount_cny: number
  fee: number
  pay_account_id: number | null
  pay_account_name: string | null
  account_type: string
  payee: string
  payee_account_id: number | null
  rcv_account: string | null
  rcv_name: string | null
  rcv_bank: string | null
  rcv_remark: string | null
  expect_pay_date: string | null
  status: string
  voucher_id: number | null
  remark: string | null
}

export interface OtherRequestPayload {
  entity: string
  applicant_name: string
  department?: string | null
  apply_date?: string | null
  purpose: string
  request_type_id: number
  subject_code?: string | null
  subject_name?: string | null
  amount: number
  currency?: string
  exchange_rate?: number
  fee?: number
  pay_account_id?: number | null
  account_type: string
  payee: string
  payee_account_id?: number | null
  rcv_account?: string | null
  rcv_name?: string | null
  rcv_bank?: string | null
  rcv_remark?: string | null
  expect_pay_date?: string | null
  status?: string
  remark?: string | null
}

export const listOtherRequests = (params?: Record<string, unknown>) =>
  request.get<never, OtherRequest[]>(`${BASE}/other-requests`, { params })
export const createOtherRequest = (data: OtherRequestPayload) =>
  request.post<never, OtherRequest>(`${BASE}/other-requests`, data)
export const updateOtherRequest = (id: number, data: OtherRequestPayload) =>
  request.put<never, OtherRequest>(`${BASE}/other-requests/${id}`, data)
export const deleteOtherRequest = (id: number) => request.delete(`${BASE}/other-requests/${id}`)
export const previewEntry = (id: number) =>
  request.post<never, { matched: boolean; message?: string; lines?: Array<{ direction: string; subject: string; amount: number; is_fee: boolean }> }>(`${BASE}/other-requests/${id}/preview`)
export const postOtherRequest = (id: number) =>
  request.post<never, { ok: boolean; reused?: boolean; voucher: Voucher }>(`${BASE}/other-requests/${id}/post`)

export interface EntryAuxiliary {
  dimension_code: string
  ref_id: number
  ref_code: string
  ref_name: string
}

export interface VoucherEntry {
  id: number
  line_no: number
  direction: string
  subject: string
  amount: number
  currency: string
  auxiliary: string | null
  summary: string | null
  is_fee: boolean
  auxiliaries?: EntryAuxiliary[]
}

export interface VoucherAttachment {
  id: number
  file_name: string
  file_size: number
  content_type: string | null
  uploaded_by: number | null
  created_at: string | null
}

export interface Voucher {
  id: number
  voucher_no: string
  voucher_date: string
  entity: string
  entity_label: string
  source_type: string
  source_no: string | null
  voucher_kind?: string
  remark?: string | null
  created_by?: number | null
  created_by_name?: string
  pool_no?: string | null
  product_cat?: string | null
  summary: string
  currency: string
  total_debit: number
  total_credit: number
  status: string
  pay_account_name: string | null
  rcv_name: string | null
  account_type: string | null
  rcv_account: string | null
  rcv_remark: string | null
  posted_at: string | null
  entries: VoucherEntry[]
  attachments?: VoucherAttachment[]
}

export const listVouchers = (params?: Record<string, unknown>) =>
  request.get<never, Voucher[]>(`${BASE}/vouchers`, { params })
export const getVoucher = (id: number) =>
  request.get<never, Voucher>(`${BASE}/vouchers/${id}`)

export interface ManualVoucherEntryPayload {
  direction: 'debit' | 'credit'
  subject: string
  amount: number
  auxiliary?: string | null
  summary?: string | null
  auxiliaries?: EntryAuxiliary[]
}

export interface ManualVoucherPayload {
  entity: string
  voucher_date: string
  voucher_kind: string
  currency: string
  exchange_rate: number
  summary: string
  remark?: string | null
  status: 'draft' | 'posted'
  entries: ManualVoucherEntryPayload[]
}

export const createManualVoucher = (data: ManualVoucherPayload) =>
  request.post<never, Voucher>(`${BASE}/vouchers`, data)
export const updateManualVoucher = (id: number, data: ManualVoucherPayload) =>
  request.put<never, Voucher>(`${BASE}/vouchers/${id}`, data)
export const voidVoucher = (id: number) =>
  request.post<never, Voucher>(`${BASE}/vouchers/${id}/void`)

// 批量记账 / 取消记账：仅手工凭证，服务端只改状态与过账时间
export interface BatchStatusResult {
  ok: boolean
  succeeded: Array<{ id: number; voucher_no: string }>
  failed: Array<{ id: number; voucher_no: string | null; reason: string }>
  succeeded_count: number
  failed_count: number
}
export const batchPostVouchers = (ids: number[]) =>
  request.post<never, BatchStatusResult>(`${BASE}/vouchers/batch-post`, { ids })
export const batchUnpostVouchers = (ids: number[]) =>
  request.post<never, BatchStatusResult>(`${BASE}/vouchers/batch-unpost`, { ids })

export interface AuxiliaryLedgerRow {
  voucher_date: string
  voucher_no: string
  line_no: number
  subject: string
  summary: string | null
  direction: string
  amount: number
  dimension_code: string
  ref_id: number
  ref_code: string
  ref_name: string
}

export const listAuxiliaryLedger = (params: {
  dimension_code: string
  ref_id?: number
  date_from?: string
  date_to?: string
  subject?: string
}) => request.get<never, AuxiliaryLedgerRow[]>(`${BASE}/vouchers/auxiliary-ledger`, { params })

export const ACCOUNT_TYPES = ['银行转账', '微信', '支付宝', '京东购买', '淘宝购买', '咸鱼购买']
export const ACCOUNT_TYPE_VALUES: Record<string, string> = {
  银行转账: 'bank', 微信: 'wechat', 支付宝: 'alipay',
  京东购买: 'jd', 淘宝购买: 'taobao', 咸鱼购买: 'xianyu',
}
export const VALUE_TO_ACCOUNT_TYPE: Record<string, string> = Object.fromEntries(
  Object.entries(ACCOUNT_TYPE_VALUES).map(([k, v]) => [v, k]),
)


export const uploadVoucherAttachment = (voucherId: number, file: File) => {
  const form = new FormData()
  form.append('file', file)
  return request.post<never, VoucherAttachment>(
    `${BASE}/vouchers/${voucherId}/attachments`,
    form,
  )
}

export const deleteVoucherAttachment = (attachmentId: number) =>
  request.delete(`${BASE}/vouchers/attachments/${attachmentId}`)

export async function downloadVoucherAttachment(attachmentId: number, fileName: string): Promise<void> {
  const blob = await request.get<never, Blob>(
    `${BASE}/vouchers/attachments/${attachmentId}/download`,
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
