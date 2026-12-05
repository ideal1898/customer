import request from '@/utils/request'

// ---------- 请款池：待付事项 ----------

export const POOL_STATUS_LABELS: Record<string, string> = {
  pending: '待生成',
  generated: '已生成请款申请单',
  cancelled: '已作废',
}

export const POOL_STATUS_TAG: Record<string, 'success' | 'info' | 'warning' | 'danger'> = {
  pending: 'warning',
  generated: 'success',
  cancelled: 'info',
}

export const SETTLE_TYPE_LABELS: Record<string, string> = {
  normal: '普通付款',
  deposit: '保证金/押金',
}

/** 款项分类（左侧分类栏，参照领星） */
export const POOL_CATEGORY_OPTIONS: { value: string; label: string }[] = [
  { value: 'purchase', label: '采购款' },
  { value: 'first_leg', label: '头程款' },
  { value: 'overseas_warehouse', label: '海外仓款' },
  { value: 'operation', label: '运营款' },
  { value: 'rent', label: '租金请款申请单' },
]

export const POOL_CATEGORY_LABELS: Record<string, string> = Object.fromEntries(
  POOL_CATEGORY_OPTIONS.map((o) => [o.value, o.label]),
)

export interface PoolCategoryStat {
  code: string
  label: string
  pending_count: number
  pending_amount_cny: string | number
  generated_count: number
}

export interface PoolCategoryStats {
  total: { pending_count: number; pending_amount_cny: string | number; generated_count: number }
  categories: PoolCategoryStat[]
}

export interface PoolItem {
  id: number
  item_no: string
  title: string
  category: string
  category_label: string | null
  apply_date: string | null
  product_cat: string | null
  payment_note: string | null
  is_paid: boolean
  entity: string
  account_type: string
  rcv_account: string | null
  rcv_name: string | null
  rcv_bank: string | null
  rcv_remark: string | null
  fee: string | number
  voucher_id: number | null
  department: string | null
  applicant_name: string | null
  expense_type_id: number | null
  expense_type_name: string | null
  subject_id: number | null
  subject_code: string | null
  subject_name: string | null
  amount: string | number
  currency: string
  exchange_rate: string | number
  amount_cny: string | number
  payee: string
  payee_account_no: string | null
  payee_bank: string | null
  expect_pay_date: string | null
  settle_type: string
  settle_type_label: string | null
  status: string
  status_label: string | null
  request_id: number | null
  request_no: string | null
  generated_at: string | null
  remark: string | null
  created_at: string | null
}

export interface PoolItemPayload {
  title: string
  category?: string
  apply_date?: string | null
  product_cat?: string | null
  payment_note?: string | null
  is_paid?: boolean
  entity?: string
  account_type?: string
  rcv_account?: string | null
  rcv_name?: string | null
  rcv_bank?: string | null
  rcv_remark?: string | null
  fee?: string | number | null
  department?: string | null
  applicant_name?: string | null
  expense_type_id?: number | null
  subject_id?: number | null
  amount: string | number
  currency?: string
  exchange_rate?: string | number | null
  payee: string
  payee_account_no?: string | null
  payee_bank?: string | null
  expect_pay_date?: string | null
  settle_type?: string
  remark?: string | null
}

export interface PoolSummary {
  count: number
  total_cny: string | number
  generated_count: number
  by_currency: { currency: string; amount: string | number; count: number }[]
}

export interface GenerateItemResult {
  pool_id: number
  item_no: string | null
  request_id: number | null
  request_no: string | null
  ok: boolean
  message: string | null
}

export interface GenerateResult {
  generated: GenerateItemResult[]
  skipped: GenerateItemResult[]
}

export const listPoolItems = (params?: { status?: string; category?: string; keyword?: string }) =>
  request.get<never, PoolItem[]>('/finance/payment-pool', { params })

/** 左侧分类栏：各分类待生成笔数与金额 */
export const getPoolCategoryStats = () =>
  request.get<never, PoolCategoryStats>('/finance/payment-pool/categories')

export const getPoolSummary = (category?: string) =>
  request.get<never, PoolSummary>('/finance/payment-pool/summary', {
    params: category ? { category } : undefined,
  })

export const createPoolItem = (data: PoolItemPayload) =>
  request.post<never, PoolItem>('/finance/payment-pool', data)

export const updatePoolItem = (id: number, data: Partial<PoolItemPayload>) =>
  request.patch<never, PoolItem>(`/finance/payment-pool/${id}`, data)

export const deletePoolItem = (id: number) =>
  request.delete<never, void>(`/finance/payment-pool/${id}`)

export const cancelPoolItem = (id: number) =>
  request.post<never, PoolItem>(`/finance/payment-pool/${id}/cancel`)

/** 勾选池内事项生成请款申请单（submit=true 直接提交审批） */
export const generateRequests = (payload: {
  ids: number[]
  submit?: boolean
  department?: string | null
  remark?: string | null
}) => request.post<never, GenerateResult>('/finance/payment-pool/generate', payload)
