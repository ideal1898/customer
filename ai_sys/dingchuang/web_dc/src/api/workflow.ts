import request from '@/utils/request'

// ---------- 设置 · 工作流设计 ----------

export interface WfOption {
  value: string
  label: string
}

export interface WfMeta {
  biz_types: WfOption[]
  approver_types: WfOption[]
  approve_modes: WfOption[]
  reject_actions: WfOption[]
}

export interface WfUserOption {
  id: number
  name: string
  username: string
}

export interface WfRoleOption {
  id: number
  name: string
  code: string
}

export interface WfDeptOption {
  id: number
  name: string
  leader_user_id: number | null
}

export interface WfOptions {
  users: WfUserOption[]
  roles: WfRoleOption[]
  departments: WfDeptOption[]
}

export interface WfNode {
  id: number
  seq: number
  name: string
  approver_type: string
  approver_type_label: string | null
  approver_ids: number[]
  approver_names: string[]
  approve_mode: string
  approve_mode_label: string | null
  reject_action: string
  reject_action_label: string | null
  allow_transfer: boolean
  allow_add_sign: boolean
  deadline_hours: number | null
  remark: string | null
}

export interface WfNodePayload {
  name: string
  approver_type: string
  approver_ids: number[]
  approve_mode: string
  reject_action: string
  allow_transfer: boolean
  allow_add_sign: boolean
  deadline_hours: number | null
  remark?: string | null
}

export interface WfVersion {
  id: number
  version_no: number
  status: string
  status_label: string | null
  remark: string | null
  published_by_name: string | null
  published_at: string | null
  node_count: number
  nodes: WfNode[]
}

export interface WfDefinition {
  biz_type: string
  biz_type_label: string
  name: string
  is_active: boolean
  remark: string | null
  published_version: WfVersion | null
  draft_version: WfVersion | null
  has_pending_instance: boolean
}

export interface WfTask {
  id: number
  instance_id: number
  seq: number
  node_name: string | null
  assignee_id: number
  assignee_name: string | null
  status: string
  status_label: string | null
  comment: string | null
  created_at: string | null
  acted_at: string | null
  biz_type: string
  biz_type_label: string | null
  biz_id: number
  biz_no: string | null
  summary: string | null
  amount: string | number | null
  biz_date: string | null
  applicant_id: number
  applicant_name: string | null
  started_at: string | null
}

export interface WfInstance {
  id: number
  biz_type: string
  biz_type_label: string | null
  biz_id: number
  biz_no: string | null
  status: string
  status_label: string | null
  current_node_name: string | null
  applicant_name: string | null
  started_at: string | null
  finished_at: string | null
}

export interface WfLog {
  id: number
  seq: number | null
  node_name: string | null
  action: string
  action_label: string | null
  operator_name: string | null
  comment: string | null
  created_at: string | null
}

export interface WfTrace extends WfInstance {
  tasks: WfTask[]
  logs: WfLog[]
}

export const APPROVER_TYPE_LABELS: Record<string, string> = {
  user: '指定人员',
  role: '按角色',
  dept_leader: '部门主管',
  self_select: '发起人自选',
}

export const BIZ_TYPE_LABELS: Record<string, string> = {
  payment_request: '请款申请单',
  receipt_order: '收款单',
}

export const INSTANCE_STATUS_TAG: Record<string, 'primary' | 'success' | 'info' | 'warning' | 'danger'> = {
  running: 'warning',
  approved: 'success',
  rejected: 'danger',
  cancelled: 'info',
}


export interface WfBinding {
  id: number
  biz_type: string
  biz_type_label: string
  definition_id: number
  definition_name: string
  enabled: boolean
  remark: string | null
}

export const listAllDefinitions = () => request.get<never, { id: number; name: string }[]>('/workflow/definition-list')

export const listBindings = () => request.get<never, WfBinding[]>('/workflow/bindings')

export const saveBinding = (bizType: string, data: { definition_id: number; enabled: boolean; remark?: string | null }) =>
  request.put<never, WfBinding>(`/workflow/bindings/${bizType}`, data)

export const deleteBinding = (bizType: string) =>
  request.delete<never, void>(`/workflow/bindings/${bizType}`)

export const getWorkflowMeta = () => request.get<never, WfMeta>('/workflow/meta')

export const getWorkflowOptions = () => request.get<never, WfOptions>('/workflow/options')

export const listDefinitions = () => request.get<never, WfDefinition[]>('/workflow/definitions')

export const getDefinition = (bizType: string) =>
  request.get<never, WfDefinition>(`/workflow/definitions/${bizType}`)

export const saveDefinition = (
  bizType: string,
  data: { name?: string | null; is_active: boolean; remark?: string | null; nodes: WfNodePayload[] },
) => request.put<never, WfDefinition>(`/workflow/definitions/${bizType}`, data)

export const publishDefinition = (bizType: string) =>
  request.post<never, WfDefinition>(`/workflow/definitions/${bizType}/publish`)

export const listVersions = (bizType: string) =>
  request.get<never, WfVersion[]>(`/workflow/definitions/${bizType}/versions`)

export const listMyTasks = (taskStatus = 'pending') =>
  request.get<never, WfTask[]>('/workflow/my-tasks', { params: { task_status: taskStatus } })

export const getPendingCount = () => request.get<never, { count: number }>('/workflow/pending-count')

export const approveTask = (taskId: number, comment?: string) =>
  request.post<never, WfInstance>(`/workflow/tasks/${taskId}/approve`, { comment: comment || null })

export const rejectTask = (taskId: number, comment?: string) =>
  request.post<never, WfInstance>(`/workflow/tasks/${taskId}/reject`, { comment: comment || null })

export const transferTask = (taskId: number, transferTo: number, comment?: string) =>
  request.post<never, WfInstance>(`/workflow/tasks/${taskId}/transfer`, {
    transfer_to: transferTo,
    comment: comment || null,
  })

export const getInstanceTrace = (bizType: string, bizId: number) =>
  request.get<never, WfTrace | null>(`/workflow/instances/${bizType}/${bizId}`)
