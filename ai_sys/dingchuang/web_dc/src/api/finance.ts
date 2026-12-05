import request from '@/utils/request'

// ---------- 资金账号 ----------
export interface FinanceFundAccount {
  id: number
  account_name: string
  account_type: string
  account_no: string | null
  bank_name: string | null
  owner_entity: string | null
  account_nature: 'personal' | 'company'
  initial_balance: string | number
  currency: string
  is_active: boolean
  remark: string | null
  balance: string | number
}

export const listFundAccounts = () => request.get<never, FinanceFundAccount[]>('/finance/fund-accounts')

export interface FinanceFundAccountPayload {
  account_name: string
  account_type?: string
  account_no?: string | null
  bank_name?: string | null
  owner_entity?: string | null
  account_nature?: 'personal' | 'company'
  currency?: string
  is_active?: boolean
  remark?: string | null
}

export const createFundAccount = (data: FinanceFundAccountPayload) =>
  request.post<never, FinanceFundAccount>('/finance/fund-accounts', data)

export const updateFundAccount = (id: number, data: Partial<FinanceFundAccountPayload>) =>
  request.patch<never, FinanceFundAccount>(`/finance/fund-accounts/${id}`, data)

export const deleteFundAccount = (id: number) => request.delete(`/finance/fund-accounts/${id}`)

// ---------- 收付款异动明细 ----------
export interface PaymentTransaction {
  id: number
  transaction_no: string
  direction: number // 1=收款 2=付款
  biz_type: string
  biz_id: number
  biz_no: string
  counterparty: string
  counterparty_id: number | null
  amount: string | number
  currency: string
  account_id: number | null
  pay_method: string | null
  trans_time: string
  status: number // 1=有效 0=已作废
  operator_id: number
  remark: string | null
  extra: Record<string, unknown> | null
  created_at: string
}

export interface PaymentTransactionPage {
  total: number
  items: PaymentTransaction[]
}

export interface PaymentTransactionPayload {
  direction: number
  biz_type: string
  biz_id: number
  biz_no: string
  counterparty: string
  counterparty_id?: number | null
  amount: number
  currency?: string
  account_id?: number | null
  pay_method?: string | null
  trans_time?: string
  remark?: string | null
  extra?: Record<string, unknown> | null
}

export const listTransactions = (params?: Record<string, unknown>) =>
  request.get<never, PaymentTransactionPage>('/finance/payment-transactions', { params })

export const createTransaction = (data: PaymentTransactionPayload) =>
  request.post<never, PaymentTransaction>('/finance/payment-transactions', data)

export const cancelTransaction = (id: number) =>
  request.put<never, PaymentTransaction>(`/finance/payment-transactions/${id}/cancel`)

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

// ---------- 资金账号类型 ----------
export interface FundAccountType {
  id: number
  name: string
  is_active: boolean
  remark: string | null
  created_at: string
  updated_at: string
}

export interface FundAccountTypePayload {
  name: string
  is_active?: boolean
  remark?: string | null
}

export const listFundAccountTypes = () =>
  request.get<never, FundAccountType[]>('/finance/fund-account-types')

export const createFundAccountType = (data: FundAccountTypePayload) =>
  request.post<never, FundAccountType>('/finance/fund-account-types', data)

export const updateFundAccountType = (id: number, data: Partial<FundAccountTypePayload>) =>
  request.patch<never, FundAccountType>(`/finance/fund-account-types/${id}`, data)

export const deleteFundAccountType = (id: number) =>
  request.delete(`/finance/fund-account-types/${id}`)

// ---------- 费用类型 ----------
export interface ExpenseType {
  id: number
  name: string
  is_active: boolean
  remark: string | null
  created_at: string
  updated_at: string
}

export interface ExpenseTypePayload {
  name: string
  is_active?: boolean
  remark?: string | null
}

export const listExpenseTypes = () => request.get<never, ExpenseType[]>('/finance/expense-types')

export const getExpenseType = (id: number) =>
  request.get<never, ExpenseType>(`/finance/expense-types/${id}`)

export const createExpenseType = (data: ExpenseTypePayload) =>
  request.post<never, ExpenseType>('/finance/expense-types', data)

export const updateExpenseType = (id: number, data: Partial<ExpenseTypePayload>) =>
  request.patch<never, ExpenseType>(`/finance/expense-types/${id}`, data)

export const deleteExpenseType = (id: number) => request.delete(`/finance/expense-types/${id}`)
