import request from '@/utils/request'

export type AmzTaskStatus = 'pending' | 'running' | 'done' | 'failed' | 'canceled'

/** 一条采集任务：(站点, ASIN) */
export interface AmzFeeTask {
  id: number
  site: string
  asin: string
  status: AmzTaskStatus
  batch_id: string | null
  quote_id: number | null
  fail_reason: string | null
  attempts: number
  source: string
  created_by: string | null
  created_at: string
  finished_at: string | null
}

export interface AmzFeeTaskPage {
  total: number
  items: AmzFeeTask[]
}

export interface AmzFeeTaskSiteStat {
  site: string
  pending: number
  running: number
  failed: number
  done: number
}

export interface AmzFeeTaskSummary {
  pending: number
  running: number
  done: number
  failed: number
  sites: AmzFeeTaskSiteStat[]
}

export interface TaskBatchSkipped {
  site: string
  asin: string
  reason: string
}

export interface TaskBatchResult {
  batch_id: string
  created: number
  skipped: TaskBatchSkipped[]
  message: string
}

export interface TaskQuery {
  status?: string
  site?: string
  keyword?: string
  page?: number
  page_size?: number
}

export const createFeeTaskBatch = (items: { site: string; asin: string }[], source = 'competitor-library') =>
  request.post<never, TaskBatchResult>('/amazon-fee-tasks/batch', { items, source })

/** 强制再采一次（已采集费用页专用，同一自然日最多 2 次） */
export const recollectFeeTasks = (items: { site: string; asin: string }[]) =>
  request.post<never, TaskBatchResult>('/amazon-fee-tasks/recollect', { items })

export const listFeeTasks = (params: TaskQuery) =>
  request.get<never, AmzFeeTaskPage>('/amazon-fee-tasks', { params })

export const getFeeTaskSummary = () =>
  request.get<never, AmzFeeTaskSummary>('/amazon-fee-tasks/summary')

export const retryFeeTasks = (data: { task_ids?: number[]; batch_id?: string; all_failed?: boolean }) =>
  request.post<never, { reset: number; message: string }>('/amazon-fee-tasks/retry', data)

export const TASK_STATUS_LABELS: Record<string, string> = {
  pending: '待采集',
  running: '采集中',
  done: '已采集',
  failed: '失败',
  canceled: '已取消',
}

export const taskStatusLabel = (code: string) => TASK_STATUS_LABELS[code] || code
