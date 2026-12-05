/** 人工采集 · ASIN 详情页 API 封装 */

import request from '@/utils/request'

export interface ManualAsinRow {
  id: number
  market: string
  asin: string
  url?: string | null
  brand?: string | null
  category_large?: string | null
  category_large_bsr?: number | null
  category_small?: string | null
  category_small_bsr?: number | null
  source?: string | null
  source_file?: string | null
  collected_by?: string | null
  created_at?: string | null
  updated_at?: string | null
}

export interface ManualAsinPage {
  items: ManualAsinRow[]
  total: number
  page: number
  page_size: number
}

export interface ParseFields {
  market?: string | null
  asin?: string | null
  url?: string | null
  brand?: string | null
  category_large?: string | null
  category_large_bsr?: number | null
  category_small?: string | null
  category_small_bsr?: number | null
}

export interface ParseResult {
  fields: ParseFields
  market?: string | null
  asin?: string | null
}

/** 解析 HTML 预览（不入库）：form-data 传 text 或 file */
export function parseAsinDetail(data: FormData) {
  return request.post<never, ParseResult>('/manual-asin-detailpages/parse', data, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

/** 上报结构化字段入库（插件/手工），按 market+asin 覆盖 */
export function ingestAsinDetail(payload: Partial<ManualAsinRow>) {
  return request.post<never, { status: string; message: string; record: ManualAsinRow }>(
    '/manual-asin-detailpages/ingest', payload,
  )
}

/** 上传 HTML 直接解析并入库 */
export function uploadAsinDetail(data: FormData) {
  return request.post<never, { status: string; message: string; record: ManualAsinRow }>(
    '/manual-asin-detailpages/upload', data,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  )
}

/** 列表分页 */
export function listAsinDetail(params: {
  page: number
  page_size: number
  market?: string
  asin?: string
  keyword?: string
}) {
  return request.get<never, ManualAsinPage>('/manual-asin-detailpages', { params })
}

/** 删除 */
export function deleteAsinDetail(id: number) {
  return request.delete(`/manual-asin-detailpages/${id}`)
}
