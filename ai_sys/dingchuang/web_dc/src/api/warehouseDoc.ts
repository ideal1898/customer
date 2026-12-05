import request from '@/utils/request'

export type DocType =
  | 'receipt'
  | 'inspection'
  | 'inbound'
  | 'outbound'
  | 'transfer'
  | 'stocktake'
  | 'sales_return'
  | 'removal'
  | 'overseas_stocking'

export type DocStatus = 'draft' | 'approved' | 'cancelled'

export interface DocItem {
  id: number
  line_no: number
  product_id: number
  batch_no: string
  production_date?: string | null
  quantity: number | string
  book_quantity?: number | string | null
  actual_quantity?: number | string | null
  qualified_quantity?: number | string | null
  unqualified_quantity?: number | string | null
  remark?: string | null
  product_code?: string | null
  product_name?: string | null
  unit?: string | null
}

export interface WarehouseDoc {
  id: number
  doc_no: string
  doc_type: DocType
  status: DocStatus
  warehouse_id: number
  warehouse_name?: string | null
  target_warehouse_id?: number | null
  target_warehouse_name?: string | null
  source_doc_type?: string | null
  source_doc_id?: number | null
  source_doc_no?: string | null
  biz_date: string
  total_quantity: number | string
  remark?: string | null
  created_by?: number | null
  creator_name?: string | null
  approved_by?: number | null
  approver_name?: string | null
  approved_at?: string | null
  created_at: string
  updated_at: string
  items: DocItem[]
}

export interface DocItemPayload {
  product_id: number
  batch_no?: string
  production_date?: string | null
  quantity?: number
  book_quantity?: number | null
  actual_quantity?: number | null
  qualified_quantity?: number | null
  unqualified_quantity?: number | null
  remark?: string | null
}

export interface DocPayload {
  doc_type: DocType
  warehouse_id: number
  target_warehouse_id?: number | null
  biz_date?: string | null
  source_doc_type?: string | null
  source_doc_id?: number | null
  source_doc_no?: string | null
  remark?: string | null
  items: DocItemPayload[]
}

export interface PoOptionItem {
  material_code: string
  material_name: string
  unit?: string | null
  quantity: number | string
  received_qty: number | string
  product_id?: number | null
}

export interface PoOption {
  id: number
  order_no: string
  supplier_name?: string | null
  status: string
  order_date?: string | null
  items: PoOptionItem[]
}

export const DOC_TYPE_LABELS: Record<DocType, string> = {
  receipt: '收货单',
  inspection: '质检单',
  inbound: '入库单',
  outbound: '出库单',
  transfer: '调拨单',
  stocktake: '盘点单',
  sales_return: '销售退货单',
  removal: '移除入库单',
  overseas_stocking: '海外仓备货单',
}

export const DOC_STATUS_LABELS: Record<DocStatus, string> = {
  draft: '草稿',
  approved: '已审核',
  cancelled: '已作废',
}

export const listDocs = (params: {
  doc_type: DocType
  status?: DocStatus
  warehouse_id?: number
  keyword?: string
  start_date?: string
  end_date?: string
  limit?: number
}) => request.get<never, WarehouseDoc[]>('/warehouse/docs', { params })

export const getDoc = (id: number) => request.get<never, WarehouseDoc>(`/warehouse/docs/${id}`)

export const createDoc = (data: DocPayload) =>
  request.post<never, WarehouseDoc>('/warehouse/docs', data)

export const updateDoc = (id: number, data: Omit<Partial<DocPayload>, 'doc_type'>) =>
  request.patch<never, WarehouseDoc>(`/warehouse/docs/${id}`, data)

export const deleteDoc = (id: number) => request.delete(`/warehouse/docs/${id}`)

export const approveDoc = (id: number) =>
  request.post<never, WarehouseDoc>(`/warehouse/docs/${id}/approve`)

export const cancelDoc = (id: number) =>
  request.post<never, WarehouseDoc>(`/warehouse/docs/${id}/cancel`)

export const listPoOptions = () =>
  request.get<never, PoOption[]>('/warehouse/docs/options/purchase-orders')

export const listReceiptOptions = () =>
  request.get<never, WarehouseDoc[]>('/warehouse/docs/options/receipts')
