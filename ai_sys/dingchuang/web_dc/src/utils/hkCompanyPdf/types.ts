export type Confidence = 'high' | 'review' | 'empty'

export interface DraftField {
  key: string
  label: string
  value: string
  page: number
  confidence: Confidence
  note?: string
}

export interface ParseCheck {
  label: string
  ok: boolean
  detail: string
}

/** 只保留字段值 + 指纹 + 来源页码；PDF 字节、页面原文一律不进入该对象。 */
export interface CompanyDraft {
  fields: Record<string, DraftField>
  extra: Record<string, DraftField>
  sha256: string
  fileName: string
  fileSize: number
  pageCount: number
  parserVersion: string
  warnings: string[]
  checks: ParseCheck[]
  needsReview: boolean
}

export interface PageText {
  page: number
  text: string
}
