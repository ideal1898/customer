import request from '@/utils/request'

// ---------- 物流商 ----------
export interface LogisticsProvider {
  id: number
  name: string
  code: string | null
  provider_type: string
  contact_name: string | null
  contact_phone: string | null
  contact_email: string | null
  address: string | null
  settlement_cycle: string | null
  currency: string
  is_active: boolean
  remark: string | null
  channel_count: number
  created_at: string
  updated_at: string
}

export interface ProviderPayload {
  name: string
  code?: string | null
  provider_type?: string
  contact_name?: string | null
  contact_phone?: string | null
  contact_email?: string | null
  address?: string | null
  settlement_cycle?: string | null
  currency?: string
  is_active?: boolean
  remark?: string | null
}

export const listProviders = (params?: { keyword?: string; is_active?: boolean }) =>
  request.get<never, LogisticsProvider[]>('/logistics/providers', { params })

export const createProvider = (data: ProviderPayload) =>
  request.post<never, LogisticsProvider>('/logistics/providers', data)

export const updateProvider = (id: number, data: Partial<ProviderPayload>) =>
  request.patch<never, LogisticsProvider>(`/logistics/providers/${id}`, data)

export const deleteProvider = (id: number) => request.delete(`/logistics/providers/${id}`)

// ---------- 物流渠道 ----------
export interface LogisticsChannel {
  id: number
  name: string
  code: string | null
  provider_id: number
  provider_name: string | null
  transport_mode: string
  charge_mode: string
  volume_divisor: number | null
  aging_days: number | null
  destination: string | null
  track_url: string | null
  is_active: boolean
  remark: string | null
  created_at: string
  updated_at: string
}

export interface ChannelPayload {
  name: string
  code?: string | null
  provider_id: number
  transport_mode?: string
  charge_mode?: string
  volume_divisor?: number | null
  aging_days?: number | null
  destination?: string | null
  track_url?: string | null
  is_active?: boolean
  remark?: string | null
}

export const listChannels = (params?: {
  keyword?: string
  provider_id?: number
  is_active?: boolean
}) => request.get<never, LogisticsChannel[]>('/logistics/channels', { params })

export const createChannel = (data: ChannelPayload) =>
  request.post<never, LogisticsChannel>('/logistics/channels', data)

export const updateChannel = (id: number, data: Partial<ChannelPayload>) =>
  request.patch<never, LogisticsChannel>(`/logistics/channels/${id}`, data)

export const deleteChannel = (id: number) => request.delete(`/logistics/channels/${id}`)

// ---------- 物流单 ----------
export interface LogisticsShipment {
  id: number
  shipment_no: string
  tracking_no: string | null
  ref_no: string | null
  provider_id: number | null
  provider_name: string | null
  channel_id: number | null
  channel_name: string | null
  destination_country: string | null
  receiver_name: string | null
  receiver_phone: string | null
  receiver_address: string | null
  weight: string | number | null
  volume: string | number | null
  freight_amount: string | number
  currency: string
  status: number
  status_name: string | null
  ship_time: string | null
  eta_date: string | null
  remark: string | null
  created_at: string
  updated_at: string
}

export interface ShipmentPage {
  total: number
  items: LogisticsShipment[]
}

export interface ShipmentPayload {
  tracking_no?: string | null
  ref_no?: string | null
  provider_id?: number | null
  channel_id?: number | null
  destination_country?: string | null
  receiver_name?: string | null
  receiver_phone?: string | null
  receiver_address?: string | null
  weight?: number | null
  volume?: number | null
  freight_amount?: number
  currency?: string
  status?: number
  ship_time?: string | null
  eta_date?: string | null
  remark?: string | null
}

export const SHIPMENT_STATUS_OPTIONS = [
  { value: 1, label: '待发货', type: 'info' },
  { value: 2, label: '已发货', type: 'primary' },
  { value: 3, label: '运输中', type: 'warning' },
  { value: 4, label: '已签收', type: 'success' },
  { value: 5, label: '异常', type: 'danger' },
  { value: 0, label: '已取消', type: 'info' },
]

export const shipmentStatusMeta = (status: number) =>
  SHIPMENT_STATUS_OPTIONS.find((item) => item.value === status) ?? {
    value: status,
    label: '未知',
    type: 'info',
  }

export const listShipments = (params?: Record<string, unknown>) =>
  request.get<never, ShipmentPage>('/logistics/shipments', { params })

export const shipmentStats = () =>
  request.get<never, { status: number; status_name: string; count: number }[]>(
    '/logistics/shipments/stats',
  )

export const createShipment = (data: ShipmentPayload) =>
  request.post<never, LogisticsShipment>('/logistics/shipments', data)

export const updateShipment = (id: number, data: Partial<ShipmentPayload>) =>
  request.patch<never, LogisticsShipment>(`/logistics/shipments/${id}`, data)

export const updateShipmentStatus = (id: number, status: number) =>
  request.put<never, LogisticsShipment>(`/logistics/shipments/${id}/status`, null, {
    params: { status },
  })

export const deleteShipment = (id: number) => request.delete(`/logistics/shipments/${id}`)

// ---------- 运费模板 ----------
export interface FreightRule {
  id?: number
  template_id?: number
  sort: number
  min_value: string | number
  max_value: string | number | null
  first_value: string | number
  first_price: string | number
  step_value: string | number
  step_price: string | number
  registration_fee: string | number
  min_charge: string | number
  remark?: string | null
}

export interface FreightTemplate {
  id: number
  name: string
  provider_id: number | null
  provider_name: string | null
  channel_id: number | null
  channel_name: string | null
  charge_mode: string
  charge_unit: string
  currency: string
  is_active: boolean
  remark: string | null
  rules: FreightRule[]
  created_at: string
  updated_at: string
}

export interface FreightTemplatePayload {
  name: string
  provider_id?: number | null
  channel_id?: number | null
  charge_mode?: string
  charge_unit?: string
  currency?: string
  is_active?: boolean
  remark?: string | null
  rules?: Omit<FreightRule, 'id' | 'template_id'>[]
}

export interface FreightQuote {
  template_id: number
  template_name: string
  charge_value: string | number
  matched_rule_id: number | null
  first_price: string | number
  step_count: number
  step_amount: string | number
  registration_fee: string | number
  min_charge: string | number
  freight: string | number
  currency: string
  detail: string
}

export const listFreightTemplates = () =>
  request.get<never, FreightTemplate[]>('/logistics/freight-templates')

export const createFreightTemplate = (data: FreightTemplatePayload) =>
  request.post<never, FreightTemplate>('/logistics/freight-templates', data)

export const updateFreightTemplate = (id: number, data: Partial<FreightTemplatePayload>) =>
  request.patch<never, FreightTemplate>(`/logistics/freight-templates/${id}`, data)

export const deleteFreightTemplate = (id: number) =>
  request.delete(`/logistics/freight-templates/${id}`)

export const quoteFreight = (id: number, value: number) =>
  request.get<never, FreightQuote>(`/logistics/freight-templates/${id}/quote`, {
    params: { value },
  })
