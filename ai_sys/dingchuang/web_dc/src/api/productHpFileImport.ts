/** 货盘文件导入规则 + 数据导入 API（2026-11-30） */
import request from '@/utils/request'

export type FileType = 'pdf' | 'excel'

export interface FileRuleItem {
  id: number
  rule_key: string
  rule_name: string
  file_type: FileType
  import_type: string | null
  fingerprint_desc: string
  fp_json: string | null
  aliases_json: string | null
  rule_card: string
  sample_excerpt: string
  active: boolean
  group_id: number | null
  group_name: string | null
  supplier_id: number | null
  supplier_name: string | null
  priority: number | null
  table_suffix: string | null
  created_at: string | null
  updated_at: string | null
  remark: string | null
}

export interface FileGroupItem {
  id: number
  group_key: string
  name: string
  supplier_id: number
  supplier_name: string | null
  table_suffix: string | null
  target_table: string | null
  active: boolean
  rules: Array<{ rule_key: string; priority: number; is_active: boolean; rule_name: string; file_type: string | null }>
  remark: string | null
  created_at: string | null
  updated_at: string | null
}

export const listFileRules = () => request.get<never, FileRuleItem[]>('/product-hp/file-rules')
export const updateFileRule = (ruleKey: string, data: Partial<FileRuleItem>) =>
  request.patch<never, FileRuleItem>(`/product-hp/file-rules/${encodeURIComponent(ruleKey)}`, data)
export const createFileRule = (data: Partial<FileRuleItem>) =>
  request.post<never, FileRuleItem>('/product-hp/file-rules', data)

export const listFileGroups = () => request.get<never, FileGroupItem[]>('/product-hp/file-groups')
export const createFileGroup = (data: { name: string; supplier_id: number; table_suffix?: string; remark?: string }) =>
  request.post<never, FileGroupItem>('/product-hp/file-groups', data)
export const updateFileGroup = (id: number, data: Partial<FileGroupItem>) =>
  request.patch<never, FileGroupItem>(`/product-hp/file-groups/${id}`, data)
export const saveFileGroupMembers = (id: number, members: Array<{ rule_key: string; priority: number; is_active: boolean }>) =>
  request.put<never, FileGroupItem>(`/product-hp/file-groups/${id}/members`, { members })
export const deleteFileGroup = (id: number) => request.delete(`/product-hp/file-groups/${id}`)

/** 新增规则提示词：样本文件 + 供应商 + 文件类型 + 相对/绝对路径 */
export const buildFileRulePrompt = (
  files: File[],
  supplierId: number,
  fileType: 'auto' | FileType,
  relPaths: string[],
  absPaths: string[],
) => {
  const form = new FormData()
  files.forEach(f => form.append('files', f))
  form.append('supplier_id', String(supplierId))
  form.append('file_type', fileType)
  form.append('folder_paths', JSON.stringify(relPaths))
  form.append('abs_paths', JSON.stringify(absPaths))
  return request.post<never, { prompt: string }>('/product-hp/file-rule-manage/prompt', form, { timeout: 180000 })
}

export interface ImportPreviewRow {
  code: string
  model: string | null
  data: Record<string, unknown>
  exists: boolean
}

export interface ImportPreviewOut {
  file_type: FileType
  detected_by: string
  group_id: number | null
  group_name: string | null
  rule_key: string | null
  rule_name: string | null
  fp_code: string
  fp_checked: Array<{ rule_key: string; rule_name: string; hit: boolean; miss: string[] }>
  headers: string[]
  mapped_fields: string[]
  ignored_fields: string[]
  rows: ImportPreviewRow[]
  total: number
  target_table: string | null
  need_table_confirm: boolean
  message: string
}

export const previewImport = (
  file: File,
  supplierId: number,
  chosen: Record<string, string> | null,
  ruleKey?: string,
) => {
  const form = new FormData()
  form.append('file', file)
  form.append('supplier_id', String(supplierId))
  if (chosen) form.append('chosen', JSON.stringify(chosen))
  if (ruleKey) form.append('rule_key', ruleKey)
  return request.post<never, ImportPreviewOut>('/product-hp/file-import/preview', form, { timeout: 180000 })
}

export interface ImportIngestOut {
  total: number
  created: number
  updated: number
  target_table: string
  need_table_confirm: boolean
  message: string
}

export const ingestImport = (data: {
  supplier_id: number
  file_type: FileType
  sales_country: string | null
  import_type: string | null
  rule_key: string | null
  table_suffix?: string | null
  rows: Array<{ code: string; model: string | null; data: Record<string, unknown> }>
}) => request.post<never, ImportIngestOut>('/product-hp/file-import/ingest', data)
