import request from '@/utils/request'

/** 办公/宿舍租金台账：一张表按 type 区分 */
export interface RentRecord {
  id: number
  type: 'office' | 'dorm'
  type_label: string | null
  name: string
  property_name: string
  owner: string
  payee: string
  payee_account_no: string | null
  payee_bank: string | null
  amount: string | number
  cycle: 'month' | 'quarter' | 'half' | 'year'
  cycle_label: string | null
  pay_day: number | null
  next_pay_date: string | null
  pay_status: 'pending' | 'paid'
  subject_code: string | null
  subject_name: string | null
  pool_status: 'none' | 'pending' | 'generated' | string
  pool_item_id: number | null
  request_no: string | null
  remark: string | null
  created_at: string | null
}

export interface RentPayload {
  type: 'office' | 'dorm'
  name: string
  property_name: string
  owner: string
  payee: string
  payee_account_no?: string | null
  payee_bank?: string | null
  amount: string | number
  cycle: 'month' | 'quarter' | 'half' | 'year'
  pay_day?: number | null
  next_pay_date?: string | null
  pay_status?: 'pending' | 'paid'
  remark?: string | null
}

export interface AddToPoolPayload {
  title: string
  payment_note: string
  apply_date?: string | null
  expect_pay_date?: string | null
  remark?: string | null
}

export const listRents = (type?: string) =>
  request.get<never, RentRecord[]>('/admin-rent', { params: type ? { type } : undefined })

export const createRent = (data: RentPayload) =>
  request.post<never, RentRecord>('/admin-rent', data)

export const updateRent = (id: number, data: Partial<RentPayload>) =>
  request.patch<never, RentRecord>(`/admin-rent/${id}`, data)

export const deleteRent = (id: number) => request.delete<never, void>(`/admin-rent/${id}`)

/** 加入请款池：租金请款申请单（弹窗确认后调用） */
export const addRentToPool = (id: number, data: AddToPoolPayload) =>
  request.post<never, RentRecord>(`/admin-rent/${id}/add-to-pool`, data)
