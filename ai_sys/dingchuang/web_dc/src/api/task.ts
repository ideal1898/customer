import request from '@/utils/request'

export type TaskStatus = 'todo' | 'done' | 'cancelled'
export type TaskType = '新品开发' | '财务' | '每日统计'
export type TaskPriority = 'high' | 'medium' | 'low'
export type TaskSource = 'manual' | 'wechat' | 'android' | 'pwa'

export interface Task {
  id: number
  title: string
  content: string | null
  task_type: TaskType
  requester_name: string | null
  assignee_id: number
  assignee_name: string | null
  status: TaskStatus
  priority: TaskPriority
  due_date: string | null
  source: TaskSource
  source_ref: string | null
  attachments: string | null
  is_daily_check: boolean
  check_key: string | null
  check_project_id: number | null
  created_by: number | null
  created_at: string
  updated_at: string
}

export interface TaskPayload {
  title: string
  content?: string | null
  task_type?: TaskType
  requester_name?: string | null
  assignee_id: number
  priority?: TaskPriority
  due_date?: string | null
  is_daily_check?: boolean
  check_key?: string | null
  check_project_id?: number | null
}

export interface DailyCheckCell {
  date: string
  status: 'done' | 'todo'
  menu_name: string | null
  row_count: number
  evidence: string | null
}

export interface DailyCheckTask {
  id: number
  title: string
  project_name: string | null
  market: string | null
  requester_name: string | null
  assignee_name: string | null
  days: DailyCheckCell[]
}

export interface DailyCheckBoard {
  dates: string[]
  tasks: DailyCheckTask[]
}

export interface TaskMeta {
  types: string[]
  statuses: { value: TaskStatus; label: string }[]
  priorities: { value: TaskPriority; label: string }[]
  sources: string[]
}

export const listTasks = (params?: {
  skip?: number
  limit?: number
  status?: TaskStatus
  task_type?: TaskType
  assignee_id?: number
  keyword?: string
}) => request.get<never, Task[]>('/tasks', { params })

export const getTaskMeta = () => request.get<never, TaskMeta>('/tasks/meta')

export const getDailyCheckBoard = () => request.get<never, DailyCheckBoard>('/tasks/daily-check')

export const createTask = (data: TaskPayload) => request.post<never, Task>('/tasks', data)

export const updateTask = (id: number, data: Partial<TaskPayload> & { status?: TaskStatus }) =>
  request.patch<never, Task>(`/tasks/${id}`, data)

export const toggleTask = (id: number) => request.post<never, Task>(`/tasks/${id}/toggle`)

export const deleteTask = (id: number) => request.delete(`/tasks/${id}`)
