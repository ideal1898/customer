import request from '@/utils/request'

// ---------- 会计科目 ----------
export type SubjectCategory = 'asset' | 'liability' | 'equity' | 'cost' | 'profit'

export const SUBJECT_CATEGORY_LABELS: Record<SubjectCategory, string> = {
  asset: '资产类',
  liability: '负债类',
  equity: '权益类',
  cost: '成本类',
  profit: '损益类',
}

export interface AccountingSubject {
  id: number
  code: string
  name: string
  category: SubjectCategory
  direction: 'debit' | 'credit'
  parent_id: number | null
  is_leaf: boolean
  is_active: boolean
  remark: string | null
  auxiliary_codes: string[]
  created_at: string
  updated_at: string
}

export interface AccountingSubjectPayload {
  code?: string
  name?: string
  category?: SubjectCategory
  direction?: 'debit' | 'credit'
  parent_id?: number | null
  auxiliary_codes?: string[]
  is_active?: boolean
  remark?: string | null
}

export const listSubjects = (params?: { keyword?: string; is_active?: boolean }) =>
  request.get<never, AccountingSubject[]>('/finance/accounting-subjects', { params })

export const getSubject = (id: number) =>
  request.get<never, AccountingSubject>(`/finance/accounting-subjects/${id}`)

export const createSubject = (data: AccountingSubjectPayload) =>
  request.post<never, AccountingSubject>('/finance/accounting-subjects', data)

export const updateSubject = (id: number, data: AccountingSubjectPayload) =>
  request.patch<never, AccountingSubject>(`/finance/accounting-subjects/${id}`, data)

export const deleteSubject = (id: number) => request.delete(`/finance/accounting-subjects/${id}`)

// ---------- 辅助核算维度 ----------
export interface AuxiliaryDimension {
  id: number
  code: string
  name: string
  is_active: boolean
  remark: string | null
  created_at: string
  updated_at: string
}

export interface AuxiliaryDimensionPayload {
  code?: string
  name?: string
  is_active?: boolean
  remark?: string | null
}

export const listDimensions = (params?: { is_active?: boolean }) =>
  request.get<never, AuxiliaryDimension[]>('/finance/auxiliary-dimensions', { params })

export const createDimension = (data: AuxiliaryDimensionPayload) =>
  request.post<never, AuxiliaryDimension>('/finance/auxiliary-dimensions', data)

export const updateDimension = (id: number, data: AuxiliaryDimensionPayload) =>
  request.patch<never, AuxiliaryDimension>(`/finance/auxiliary-dimensions/${id}`, data)

export const deleteDimension = (id: number) =>
  request.delete(`/finance/auxiliary-dimensions/${id}`)

// ---------- 辅助核算档案（凭证选值用） ----------
export interface AuxArchive {
  id: number
  code: string
  name: string
}

export const searchAuxArchives = (code: string, keyword: string, limit = 50) =>
  request.get<never, AuxArchive[]>(`/finance/auxiliary-dimensions/${code}/archives`, {
    params: { keyword, limit },
  })
