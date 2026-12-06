import request from '@/utils/request'

// ---------- 信用卡信息 ----------
export interface CreditCard {
  id: number
  card_name: string
  card_no: string | null
  bank_name: string | null
  owner_entity: string | null
  account_nature: 'personal' | 'company'
  is_active: boolean
  remark: string | null
  created_at: string
  updated_at: string
}

export interface CreditCardPayload {
  card_name: string
  card_no?: string | null
  bank_name?: string | null
  owner_entity?: string | null
  account_nature?: 'personal' | 'company'
  is_active?: boolean
  remark?: string | null
}

export const listCreditCards = () => request.get<never, CreditCard[]>('/finance/credit-cards')

export const getCreditCard = (id: number) =>
  request.get<never, CreditCard>(`/finance/credit-cards/${id}`)

export const createCreditCard = (data: CreditCardPayload) =>
  request.post<never, CreditCard>('/finance/credit-cards', data)

export const updateCreditCard = (id: number, data: Partial<CreditCardPayload>) =>
  request.patch<never, CreditCard>(`/finance/credit-cards/${id}`, data)

export const deleteCreditCard = (id: number) => request.delete(`/finance/credit-cards/${id}`)
