import request from '@/utils/request'

/** 六个源数据接口的配置键 */
export type ApiKey = 'device' | 'price' | 'store' | 'store_user' | 'user_store' | 'staff'

export interface ZiniaoApiMeta {
  key: ApiKey
  name: string
  sub: string
  method: string
}

export interface ZiniaoMeta {
  apis: ZiniaoApiMeta[]
  api_names: Record<string, string>
}

export interface PageResult<T = Record<string, unknown>> {
  total: number
  page: number
  limit: number
  items: T[]
}

export interface SyncResult {
  ok: boolean
  total?: number
  created?: number
  updated?: number
  rows?: number
  failed?: number
  batch?: boolean
  errors?: string[]
  error?: string
  code?: string
}

const PATHS: Record<ApiKey, { list: string; sync: string }> = {
  device: { list: '/ziniao/devices', sync: '/ziniao/sync/devices' },
  price: { list: '/ziniao/device-prices', sync: '/ziniao/sync/device-prices' },
  store: { list: '/ziniao/stores', sync: '/ziniao/sync/stores' },
  store_user: { list: '/ziniao/store-users', sync: '/ziniao/sync/store-users' },
  user_store: { list: '/ziniao/user-stores', sync: '/ziniao/sync/user-stores' },
  staff: { list: '/ziniao/staff', sync: '/ziniao/sync/staff' },
}

export const getMeta = () => request.get<never, ZiniaoMeta>('/ziniao/meta')

export function listZiniao(
  key: ApiKey,
  params: { page: number; limit: number; keyword?: string; platform?: string; group?: string },
) {
  return request.get<never, PageResult>(PATHS[key].list, { params })
}

export interface PlatformGroup {
  name: string
  count: number
  children: { name: string; count: number }[]
}
export interface PlatformGroupsResult {
  total: number
  groups: PlatformGroup[]
}

/** 账号类接口的平台分组统计（父级 + 子平台） */
export const getPlatformGroups = () =>
  request.get<never, Record<ApiKey, PlatformGroupsResult>>('/ziniao/platform-groups')

export function syncZiniao(key: ApiKey, payload: Record<string, unknown>) {
  return request.post<never, SyncResult>(PATHS[key].sync, payload)
}

export interface SyncLog {
  id: number
  api_code: string
  api_name: string
  params: string | null
  total: number
  created: number
  updated: number
  status: string
  error_msg: string | null
  operator: string | null
  created_at: string
}

export const listSyncLogs = (limit = 50) =>
  request.get<never, { items: SyncLog[] }>('/ziniao/sync-logs', { params: { limit } })
