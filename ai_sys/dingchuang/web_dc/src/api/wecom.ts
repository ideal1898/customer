import request from '@/utils/request'

export interface WecomConfig {
  configured: boolean
  corp_id: string
  agent_id: number
  scope_dept_id: number
  notify_enabled: boolean
}

export interface WecomUserItem {
  wecom_userid: string
  name: string
  status: number
  departments: string | null
  erp_user_id: number | null
  erp_username: string | null
  bind_type: string | null
}

export interface WecomDeptItem {
  wecom_dept_id: number
  name: string
  parent_wecom_dept_id: number | null
  erp_dept_id: number | null
  synced_at: string | null
}

export interface UserBinding {
  id: number
  erp_user_id: number
  erp_username: string | null
  erp_full_name: string | null
  wecom_userid: string
  bind_type: string
  status: string
}

export interface DeptBinding {
  id: number
  erp_dept_id: number
  erp_dept_name: string | null
  wecom_dept_id: number
  wecom_dept_name: string | null
  bind_type: string
  status: string
}

export interface SyncLog {
  id: number
  sync_type: string
  scope_root_dept_id: number | null
  total: number
  created: number
  updated: number
  failed: number
  status: string
  message: string | null
  started_at: string
  finished_at: string | null
}

export interface NotifyLog {
  id: number
  biz_type: string
  biz_id: number | null
  event: string
  touser: string
  errcode: number | null
  errmsg: string | null
  status: string
  created_at: string
}

export const getWecomConfig = () => request.get<never, WecomConfig>('/wecom/config')
export const syncWecom = () => request.post<never, Record<string, unknown>>('/wecom/sync')
export const listWecomUsers = () => request.get<never, WecomUserItem[]>('/wecom/users')
export const listWecomDepts = () => request.get<never, WecomDeptItem[]>('/wecom/departments')
export const listUserBindings = () => request.get<never, UserBinding[]>('/wecom/bindings')
export const bindUser = (data: { erp_user_id: number; wecom_userid: string }) =>
  request.post<never, { id: number; status: string }>('/wecom/bindings', data)
export const unbindUser = (id: number) => request.delete(`/wecom/bindings/${id}`)

export const listDeptBindings = () => request.get<never, DeptBinding[]>('/wecom/department-bindings')
export const bindDept = (data: { erp_dept_id: number; wecom_dept_id: number }) =>
  request.post<never, { id: number; status: string }>('/wecom/department-bindings', data)
export const unbindDept = (id: number) => request.delete(`/wecom/department-bindings/${id}`)

export const listSyncLogs = (limit = 20) =>
  request.get<never, SyncLog[]>('/wecom/sync-logs', { params: { limit } })
export const listNotifyLogs = (limit = 50) =>
  request.get<never, NotifyLog[]>('/wecom/notify-logs', { params: { limit } })
export const sendTestMessage = (data: { wecom_userid?: string; content?: string }) =>
  request.post<never, { errcode: number; errmsg: string; touser: string }>('/wecom/test-message', data)
export const createLoginLink = (redirect = '/dashboard') =>
  request.post<never, { url: string }>('/wecom/login-link', { redirect })
