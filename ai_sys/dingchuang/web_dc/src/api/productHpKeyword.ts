/** 货盘关键词：按货盘供应商归属的关键词导入 API */
import request from '@/utils/request'

export interface HpKeyword {
  id: number
  supplier_id: number
  supplier_name: string | null
  category_id: number | null
  category_name: string | null
  keyword: string
  market: string
  search_volume: number | null
  competition: number | null
  cpc: number | string | null
  relevance: number | null
  source: string
  batch_no: string | null
  remark: string | null
  created_at: string
  updated_at: string
}

export interface HpKeywordPage {
  items: HpKeyword[]
  total: number
  page: number
  page_size: number
}

export interface HpKeywordBatch {
  id: number
  batch_no: string
  supplier_id: number
  supplier_name: string | null
  category_id: number | null
  market: string | null
  file_name: string | null
  total: number
  created: number
  updated: number
  skipped: number
  operator: string | null
  created_at: string
}

export interface HpKeywordPreviewRow {
  idx: number
  key: string
  keyword: string
  market: string
  search_volume: number | null
  competition: number | null
  cpc: number | string | null
  relevance: number | null
  status: 'ok' | 'bad'
  action: 'add' | 'update'
  note: string
}

export interface HpKeywordPreviewOut {
  file_name: string | null
  total: number
  rows: HpKeywordPreviewRow[]
  errors: string[]
}

export interface HpKeywordImportResult {
  batch_no: string | null
  total: number
  created: number
  updated: number
  skipped: number
  errors: string[]
}

export const listHpKeywords = (params: {
  supplier_id?: number
  category_id?: number
  market?: string
  keyword?: string
  page?: number
  page_size?: number
}) => request.get<never, HpKeywordPage>('/product-hp-keywords', { params })

export const listHpKeywordBatches = () =>
  request.get<never, HpKeywordBatch[]>('/product-hp-keywords/batches')

export const deleteHpKeyword = (id: number) =>
  request.delete(`/product-hp-keywords/${id}`)

export const previewHpKeywordImport = (
  file: File,
  supplierId: number,
  categoryId?: number | null,
) => {
  const data = new FormData()
  data.append('file', file)
  data.append('supplier_id', String(supplierId))
  if (categoryId) data.append('category_id', String(categoryId))
  return request.post<never, HpKeywordPreviewOut>('/product-hp-keywords/import/preview', data)
}

export const importHpKeywords = (
  file: File,
  supplierId: number,
  selectedKeys: string[],
  categoryId?: number | null,
) => {
  const data = new FormData()
  data.append('file', file)
  data.append('supplier_id', String(supplierId))
  if (categoryId) data.append('category_id', String(categoryId))
  data.append('selected', JSON.stringify(selectedKeys))
  return request.post<never, HpKeywordImportResult>('/product-hp-keywords/import', data)
}

export const downloadHpKeywordTemplate = () =>
  request.get('/product-hp-keywords/template', { responseType: 'blob' })
