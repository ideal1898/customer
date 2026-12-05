import request from '@/utils/request'

export type WarehouseType = 'supplier' | 'third_party' | 'platform' | 'self'
export type WarehousePlatform = 'amazon' | 'walmart' | 'tiktok' | 'ebay' | 'shein' | 'other'

export interface Warehouse {
  id: number
  code: string
  name: string
  type: WarehouseType
  supplier_id?: number | null
  supplier_name?: string | null
  platform?: WarehousePlatform | null
  country?: string | null
  address?: string | null
  manager?: string | null
  phone?: string | null
  remark?: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface WarehousePayload {
  code: string
  name: string
  type: WarehouseType
  supplier_id?: number | null
  platform?: WarehousePlatform | null
  country?: string | null
  address?: string | null
  manager?: string | null
  phone?: string | null
  remark?: string | null
  is_active?: boolean
}

export const WAREHOUSE_TYPE_LABELS: Record<WarehouseType, string> = {
  supplier: '供应商仓',
  third_party: '第三方仓',
  platform: '平台仓',
  self: '自建仓',
}

export const WAREHOUSE_PLATFORM_LABELS: Record<WarehousePlatform, string> = {
  amazon: 'Amazon',
  walmart: 'Walmart',
  tiktok: 'TikTok Shop',
  ebay: 'eBay',
  shein: 'SHEIN',
  other: '其他',
}

export const listWarehouses = (params?: {
  type?: WarehouseType
  is_active?: boolean
  keyword?: string
}) => request.get<never, Warehouse[]>('/warehouses', { params })

export const createWarehouse = (data: WarehousePayload) =>
  request.post<never, Warehouse>('/warehouses', data)

export const updateWarehouse = (id: number, data: Partial<WarehousePayload>) =>
  request.patch<never, Warehouse>(`/warehouses/${id}`, data)

export const deleteWarehouse = (id: number) => request.delete(`/warehouses/${id}`)

export interface InventoryRow {
  id: number
  warehouse_id: number
  warehouse_name?: string | null
  product_id: number
  product_code?: string | null
  product_name?: string | null
  batch_no: string
  production_date?: string | null
  quantity: number | string
  locked_quantity: number | string
  updated_at: string
}

export interface MovementRow {
  id: number
  warehouse_id: number
  warehouse_name?: string | null
  product_id: number
  product_code?: string | null
  product_name?: string | null
  batch_no: string
  movement_type: string
  direction: string
  quantity: number | string
  before_quantity: number | string
  after_quantity: number | string
  ref_doc_type?: string | null
  ref_doc_id?: number | null
  ref_doc_no?: string | null
  remark?: string | null
  created_at: string
}

export const listInventories = (params?: {
  warehouse_id?: number
  keyword?: string
  only_in_stock?: boolean
  limit?: number
}) => request.get<never, InventoryRow[]>('/warehouses/inventories', { params })

export const listMovements = (params?: {
  warehouse_id?: number
  movement_type?: string
  keyword?: string
  limit?: number
}) => request.get<never, MovementRow[]>('/warehouses/movements', { params })

export const MOVEMENT_TYPE_LABELS: Record<string, string> = {
  purchase_in: '采购入库',
  sale_out: '销售出库',
  return_in: '退货入库',
  removal_in: '移除入库',
  stocking_out: '备货出库',
  stocking_in: '备货入库',
  transfer_out: '调拨出库',
  transfer_in: '调拨入库',
  adjust: '盘点调整',
  other_in: '其他入库',
  other_out: '其他出库',
}

// --- 进销存报表 ---------------------------------------------------------

export interface StockReportRow {
  warehouse_id: number
  warehouse_name?: string | null
  product_id: number
  product_code?: string | null
  product_name?: string | null
  batch_no: string
  opening_qty: number | string
  in_qty: number | string
  out_qty: number | string
  closing_qty: number | string
  current_qty: number | string
  in_detail: Record<string, number | string>
  out_detail: Record<string, number | string>
}

export interface StockReportSummary {
  opening_qty: number | string
  in_qty: number | string
  out_qty: number | string
  closing_qty: number | string
  current_qty: number | string
}

export interface StockReport {
  date_from?: string | null
  date_to?: string | null
  rows: StockReportRow[]
  summary: StockReportSummary
}

export interface StockReportParams {
  warehouse_id?: number
  keyword?: string
  date_from?: string
  date_to?: string
  only_in_stock?: boolean
  limit?: number
}

export const getStockReport = (params?: StockReportParams) =>
  request.get<never, StockReport>('/warehouses/stock-report', { params })

export const exportStockReport = (params?: StockReportParams) =>
  request.get<never, Blob>('/warehouses/stock-report/export', {
    params,
    responseType: 'blob',
    timeout: 120000,
  })
