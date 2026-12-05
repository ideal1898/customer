import request from '@/utils/request'

// ---------- 通用类型 ----------
export interface Supplier {
  id: number
  code: string
  name: string
  types: string
  contact_person: string | null
  phone: string | null
  tax_no: string | null
  address: string | null
  settle_type: string | null
  payment_days: number | null
  remark: string | null
  is_active: boolean
  created_at: string
}

export interface PriceList {
  id: number
  supplier_id: number
  material_code: string
  material_name: string
  unit: string | null
  tax_rate: string | number
  current_price: string | number
  effective_from: string | null
  effective_to: string | null
  remark: string | null
  is_active: boolean
}

export interface PriceChange {
  id: number
  price_list_id: number
  old_price: string | number
  new_price: string | number
  reason: string | null
  changed_by: number | null
  changed_at: string
}

export interface OrderItem {
  id?: number
  material_code: string
  material_name: string
  product_category_id?: number | null
  product_category_name?: string | null
  unit: string | null
  quantity: number
  unit_price: number
  tax_rate: number
  price_list_id: number | null
  amount?: number
  received_qty?: number
}

export interface PurchaseOrder {
  id: number
  order_no: string
  supplier_id: number
  product_category_id?: number | null
  product_category_name?: string | null
  order_date: string
  delivery_date: string | null
  total_amount: string | number
  status: string
  remark: string | null
  created_at: string
  items: OrderItem[]
}

export interface MoldPaymentNode {
  id?: number
  stage_no: number
  ratio: number
  amount: number
  trigger_desc: string | null
  is_paid: boolean
  paid_at?: string | null
}

export interface MoldOrderItem {
  id?: number
  product_category_id?: number | null
  product_category_name?: string | null
  mold_code: string
  mold_name: string
  cavity_count: number | null
  mold_material: string | null
  life_cycles: number | null
  price: number
}

export interface MoldOrder {
  id: number
  order_no: string
  supplier_id: number
  product_category_id?: number | null
  product_category_name?: string | null
  mold_code: string
  mold_name: string
  cavity_count: number | null
  mold_material: string | null
  life_cycles: number | null
  total_price: string | number
  acceptance_criteria: string | null
  order_date: string
  expected_delivery: string | null
  status: string
  remark: string | null
  items: MoldOrderItem[]
  payment_nodes: MoldPaymentNode[]
}

export interface SampleOrderItem {
  id?: number
  product_category_id?: number | null
  product_category_name?: string | null
  sample_name: string
  quantity: number
  unit: string | null
  unit_price: number
  amount?: number
}

export interface SampleOrder {
  id: number
  sample_no: string
  supplier_id: number
  product_category_id?: number | null
  product_category_name?: string | null
  sample_name: string
  quantity: number
  unit: string | null
  unit_price: number
  amount: string | number
  fee_bearer: string
  purpose: string
  status: string
  converted_order_id: number | null
  order_date: string
  remark: string | null
  items: SampleOrderItem[]
}

// ---------- 供应商 ----------
export const listSuppliers = (params?: Record<string, unknown>) =>
  request.get<never, Supplier[]>('/suppliers', { params })
export const createSupplier = (data: Record<string, unknown>) =>
  request.post<never, Supplier>('/suppliers', data)
export const updateSupplier = (id: number, data: Record<string, unknown>) =>
  request.patch<never, Supplier>(`/suppliers/${id}`, data)
export const deleteSupplier = (id: number) => request.delete(`/suppliers/${id}`)

// ---------- 价目表 ----------
export const listPriceList = (params?: Record<string, unknown>) =>
  request.get<never, PriceList[]>('/price-list', { params })
export const createPriceList = (data: Record<string, unknown>) =>
  request.post<never, PriceList>('/price-list', data)
export const updatePriceList = (id: number, data: Record<string, unknown>) =>
  request.patch<never, PriceList>(`/price-list/${id}`, data)
export const deletePriceList = (id: number) => request.delete(`/price-list/${id}`)
export const changePrice = (id: number, data: { new_price: number; reason?: string }) =>
  request.post<never, PriceChange>(`/price-list/${id}/change-price`, data)
export const listPriceChanges = (priceListId: number) =>
  request.get<never, PriceChange[]>('/price-changes', { params: { price_list_id: priceListId } })

// ---------- 普通采购订单 ----------
export const listOrders = (params?: Record<string, unknown>) =>
  request.get<never, PurchaseOrder[]>('/purchase-orders', { params })
export const getOrder = (id: number) => request.get<never, PurchaseOrder>(`/purchase-orders/${id}`)
export const createOrder = (data: Record<string, unknown>) =>
  request.post<never, PurchaseOrder>('/purchase-orders', data)
export const updateOrder = (id: number, data: Record<string, unknown>) =>
  request.patch<never, PurchaseOrder>(`/purchase-orders/${id}`, data)
export const submitOrder = (id: number) =>
  request.post<never, PurchaseOrder>(`/purchase-orders/${id}/submit`)
export const approveOrder = (id: number) =>
  request.post<never, PurchaseOrder>(`/purchase-orders/${id}/approve`)
export const closeOrder = (id: number) =>
  request.post<never, PurchaseOrder>(`/purchase-orders/${id}/close`)
export const deleteOrder = (id: number) => request.delete(`/purchase-orders/${id}`)

// ---------- 模具采购订单 ----------
export const listMoldOrders = (params?: Record<string, unknown>) =>
  request.get<never, MoldOrder[]>('/mold-orders', { params })
export const createMoldOrder = (data: Record<string, unknown>) =>
  request.post<never, MoldOrder>('/mold-orders', data)
export const updateMoldOrder = (id: number, data: Record<string, unknown>) =>
  request.patch<never, MoldOrder>(`/mold-orders/${id}`, data)
export const changeMoldStatus = (id: number, target: string) =>
  request.post<never, MoldOrder>(`/mold-orders/${id}/status`, null, { params: { target } })
export const deleteMoldOrder = (id: number) => request.delete(`/mold-orders/${id}`)

// ---------- 样品采购 ----------
export const listSampleOrders = (params?: Record<string, unknown>) =>
  request.get<never, SampleOrder[]>('/sample-orders', { params })
export const createSampleOrder = (data: Record<string, unknown>) =>
  request.post<never, SampleOrder>('/sample-orders', data)
export const updateSampleOrder = (id: number, data: Record<string, unknown>) =>
  request.patch<never, SampleOrder>(`/sample-orders/${id}`, data)
export const changeSampleStatus = (id: number, target: string) =>
  request.post<never, SampleOrder>(`/sample-orders/${id}/status`, null, { params: { target } })
export const deleteSampleOrder = (id: number) => request.delete(`/sample-orders/${id}`)
