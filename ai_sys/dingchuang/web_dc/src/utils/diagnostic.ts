/**
 * 页面诊断信息采集。
 *
 * 一键把「路由 / 环境 / 用户 / 接口调用 / 报错堆栈 / 页面 HTML」打包成一段 Markdown，
 * 复制到剪贴板后可以直接贴给协作者定位问题。
 *
 * 注意：线上是纯 HTTP 环境，navigator.clipboard 不可用，必须降级到 execCommand。
 */
import { buildErrorPrompt, errorList, fmtTime } from './error-bus'

const APP_VERSION = typeof __APP_VERSION__ === 'string' ? __APP_VERSION__ : 'dev'
const BUILD_TIME = typeof __BUILD_TIME__ === 'string' ? __BUILD_TIME__ : 'unknown'
const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'

const MAX_HTML_CHARS = 120_000
const MAX_API_CALLS = 30
const MAX_REPORT_CALLS = 12
const MAX_REPORT_ERRORS = 12
const TABLE_ROW_LIMIT = 20

/* ------------------------------------------------------------------ */
/* 接口调用记录                                                        */
/* ------------------------------------------------------------------ */

export interface ApiCallRecord {
  id: string
  time: number
  method: string
  url: string
  status: number | null
  duration: number
  rid?: string
  requestBody?: string
  responseBody?: string
  error?: string
}

const apiCalls: ApiCallRecord[] = []
let apiSeq = 0

export function recordApiCall(entry: Omit<ApiCallRecord, 'id' | 'time'>): ApiCallRecord {
  apiSeq += 1
  const record: ApiCallRecord = { id: `R${apiSeq}`, time: Date.now(), ...entry }
  apiCalls.unshift(record)
  if (apiCalls.length > MAX_API_CALLS) apiCalls.length = MAX_API_CALLS
  return record
}

export function getApiCalls(): ApiCallRecord[] {
  return apiCalls.slice()
}

export function clearApiCalls(): void {
  apiCalls.length = 0
}

/* ------------------------------------------------------------------ */
/* 脱敏与截断                                                          */
/* ------------------------------------------------------------------ */

const SENSITIVE_KEY =
  /^(password|old_password|new_password|confirm_password|pwd|token|access_token|refresh_token|authorization|secret|api_key)$/i

const JSON_SECRET =
  /("(?:password|old_password|new_password|confirm_password|token|access_token|refresh_token|authorization|secret)"\s*:\s*)"[^"]*"/gi
const BEARER_SECRET = /(Bearer\s+)[A-Za-z0-9._-]+/gi
const KV_SECRET = /((?:password|token|access_token|secret)=)[^&\s"']+/gi

export function maskString(text: string): string {
  return text
    .replace(JSON_SECRET, '$1"***"')
    .replace(BEARER_SECRET, '$1***')
    .replace(KV_SECRET, '$1***')
}

export function maskDeep(value: unknown, depth = 0): unknown {
  if (depth > 6) return '…'
  if (Array.isArray(value)) return value.slice(0, 50).map((item) => maskDeep(item, depth + 1))
  if (value && typeof value === 'object') {
    const out: Record<string, unknown> = {}
    for (const [key, val] of Object.entries(value as Record<string, unknown>)) {
      out[key] = SENSITIVE_KEY.test(key) ? '***' : maskDeep(val, depth + 1)
    }
    return out
  }
  if (typeof value === 'string') return maskString(value)
  return value
}

export function truncate(text: string, limit: number): string {
  if (text.length <= limit) return text
  return `${text.slice(0, limit)}…（已截断，原始长度 ${text.length} 字符）`
}

export function stringify(value: unknown, limit = 4000): string {
  if (value === undefined || value === null || value === '') return ''
  let text: string
  try {
    text = typeof value === 'string' ? value : JSON.stringify(maskDeep(value))
  } catch {
    text = String(value)
  }
  return truncate(maskString(text), limit)
}

/* ------------------------------------------------------------------ */
/* HTML 快照                                                           */
/* ------------------------------------------------------------------ */

export interface HtmlSnapshot {
  html: string
  bytes: number
  omittedRows: number
  mode: 'full' | 'skeleton'
}

function toSkeleton(root: Element, maxLines = 2000): string {
  const lines: string[] = []
  const walk = (el: Element, level: number) => {
    if (lines.length >= maxLines || level > 12) return
    const tag = el.tagName.toLowerCase()
    if (tag === 'script' || tag === 'style') return
    const id = el.id ? `#${el.id}` : ''
    const cls =
      typeof el.className === 'string' && el.className.trim()
        ? `.${el.className.trim().split(/\s+/).join('.')}`
        : ''
    lines.push(`${'  '.repeat(level)}${tag}${id}${cls}`)
    Array.from(el.children).forEach((child) => walk(child, level + 1))
  }
  walk(root, 0)
  return lines.join('\n')
}

export function buildHtmlSnapshot(): HtmlSnapshot {
  const root = document.getElementById('app') || document.body
  const clone = root.cloneNode(true) as HTMLElement

  // 诊断组件自身不进快照
  clone.querySelectorAll('[data-diag-ignore]').forEach((el) => el.remove())

  // Element Plus 图标 svg 的 path d 极长，占篇幅且无诊断价值
  clone.querySelectorAll('svg path').forEach((path) => {
    const d = path.getAttribute('d')
    if (d && d.length > 30) path.setAttribute('d', '…')
  })

  // 长表格只保留前 20 行
  let omittedRows = 0
  clone.querySelectorAll('tbody').forEach((tbody) => {
    const rows = Array.from(tbody.querySelectorAll(':scope > tr'))
    if (rows.length > TABLE_ROW_LIMIT) {
      omittedRows += rows.length - TABLE_ROW_LIMIT
      rows.slice(TABLE_ROW_LIMIT).forEach((row) => row.remove())
    }
  })

  // base64 内联图片截断
  clone.querySelectorAll('img').forEach((img) => {
    const src = img.getAttribute('src') || ''
    if (src.startsWith('data:') && src.length > 120) {
      img.setAttribute('src', `${src.slice(0, 60)}…`)
    }
  })

  let html = (clone.outerHTML || '')
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/>\s+</g, '><')
  html = maskString(html)

  let mode: 'full' | 'skeleton' = 'full'
  if (html.length > MAX_HTML_CHARS) {
    html = truncate(toSkeleton(root), MAX_HTML_CHARS)
    mode = 'skeleton'
  }

  const bytes = (() => {
    try {
      return new Blob([html]).size
    } catch {
      return html.length
    }
  })()

  return { html, bytes, omittedRows, mode }
}

/* ------------------------------------------------------------------ */
/* 环境信息                                                            */
/* ------------------------------------------------------------------ */

function browserLabel(): string {
  const ua = navigator.userAgent
  const table: Array<[string, RegExp, RegExp]> = [
    ['Edge', /Edg\//, /Edg\/(\d+)/],
    ['Opera', /OPR\//, /OPR\/(\d+)/],
    ['Firefox', /Firefox\//, /Firefox\/(\d+)/],
    ['Chrome', /Chrome\//, /Chrome\/(\d+)/],
    ['Safari', /Safari\//, /Version\/(\d+)/],
  ]
  let name = '未知浏览器'
  let version = ''
  for (const [label, match, ver] of table) {
    if (match.test(ua)) {
      name = label
      version = ua.match(ver)?.[1] || ''
      break
    }
  }
  const os = /Windows NT 1[01]/.test(ua)
    ? 'Windows 10/11'
    : /Mac OS X/.test(ua)
      ? 'macOS'
      : /Android/.test(ua)
        ? 'Android'
        : /iPhone|iPad/.test(ua)
          ? 'iOS'
          : /Linux/.test(ua)
            ? 'Linux'
            : ''
  return `${name}${version ? ` ${version}` : ''}${os ? ` / ${os}` : ''}`
}

interface CurrentUser {
  username?: string
  full_name?: string | null
  id?: number
  is_superuser?: boolean
  roles?: Array<{ name?: string }>
}

function currentUser(): CurrentUser | null {
  try {
    const raw = localStorage.getItem('user_info')
    if (!raw) return null
    return JSON.parse(raw) as CurrentUser
  } catch {
    return null
  }
}

function userLine(): string {
  const user = currentUser()
  if (!user) return '未登录或用户信息未缓存'
  const roles = (user.roles || []).map((r) => r.name).filter(Boolean)
  const tags: string[] = []
  if (user.is_superuser) tags.push('超级管理员')
  if (roles.length) tags.push(`角色 ${roles.join('/')}`)
  return `${user.username || '未知'}${user.id ? `（id=${user.id}` : '（'}${tags.length ? `，${tags.join('，')}` : ''}）`
}

export function fmtDateTime(date: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())} ${p(date.getHours())}:${p(date.getMinutes())}:${p(date.getSeconds())}`
}

function formatBytes(bytes: number): string {
  return bytes > 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${bytes} B`
}

/* ------------------------------------------------------------------ */
/* 快照组装                                                            */
/* ------------------------------------------------------------------ */

export interface SnapshotOptions {
  includeHtml?: boolean
  onlyErrors?: boolean
}

export function collectSnapshot(options: SnapshotOptions = {}): string {
  const { includeHtml = true, onlyErrors = false } = options
  const errors = errorList.value
  const now = new Date()
  const lines: string[] = []

  if (!onlyErrors) {
    lines.push('# 页面诊断信息（自动生成）')
    lines.push('')
    lines.push('## 基本信息')
    lines.push(`- 时间：${fmtDateTime(now)}`)
    lines.push(`- 页面：${document.title || '未命名'}（${window.location.pathname}）`)
    lines.push(`- 完整地址：${window.location.href}`)
    lines.push(`- 用户：${userLine()}`)
    lines.push(`- 前端版本：v${APP_VERSION} ｜ 构建于 ${BUILD_TIME}`)
    lines.push(`- 接口前缀：${API_BASE} ｜ 来源：${window.location.origin}`)
    lines.push(`- 浏览器：${browserLabel()}`)
    lines.push(`- 视口：${window.innerWidth}×${window.innerHeight} ｜ DPR ${window.devicePixelRatio} ｜ 语言 ${navigator.language}`)
    lines.push(`- UA：${navigator.userAgent}`)
    lines.push('')
  }

  lines.push(`## 报错记录（${errors.length} 条，最新在前）`)
  if (!errors.length) {
    lines.push('（无）')
    lines.push('')
  } else {
    errors.slice(0, MAX_REPORT_ERRORS).forEach((record, index) => {
      lines.push(buildErrorPrompt(record, index + 1))
      lines.push('')
    })
  }

  if (!onlyErrors) {
    const calls = apiCalls.slice(0, MAX_REPORT_CALLS)
    lines.push(`## 接口调用（最近 ${calls.length} 条，最新在前）`)
    if (!calls.length) {
      lines.push('（无）')
    } else {
      calls.forEach((call, index) => {
        const statusText = call.status === null ? '网络异常' : String(call.status)
        const rid = call.rid ? ` ｜ rid=${call.rid}` : ''
        lines.push(`${index + 1}. \`${fmtTime(call.time).slice(6)}\` ${call.method} ${call.url} → ${statusText} ${Math.round(call.duration)}ms${rid}`)
        if (call.error) lines.push(`   - 错误：${call.error}`)
        if (call.requestBody) lines.push(`   - 请求体：${call.requestBody}`)
        if (call.responseBody) lines.push(`   - 响应体：${call.responseBody}`)
      })
    }
    lines.push('')
  }

  if (includeHtml) {
    const snap = buildHtmlSnapshot()
    const modeText = snap.mode === 'full' ? '完整' : '骨架（页面过大，已降级为标签结构）'
    const rowText = snap.omittedRows ? `，表格省略 ${snap.omittedRows} 行` : ''
    lines.push(`## 页面 HTML（${formatBytes(snap.bytes)}，${modeText}${rowText}）`)
    lines.push('```html')
    lines.push(snap.html)
    lines.push('```')
    lines.push('')
  }

  lines.push('> 以上信息由页面上的「复制诊断」按钮自动生成，已对密码与 token 做脱敏。')
  return lines.join('\n')
}

/* ------------------------------------------------------------------ */
/* 剪贴板（必须兼容纯 HTTP）                                           */
/* ------------------------------------------------------------------ */

export type CopyMethod = 'clipboard' | 'execCommand'

export async function copyText(text: string): Promise<CopyMethod> {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text)
      return 'clipboard'
    } catch {
      // 落到降级方案
    }
  }

  const textarea = document.createElement('textarea')
  textarea.value = text
  textarea.setAttribute('readonly', '')
  textarea.setAttribute('data-diag-ignore', '')
  textarea.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;padding:0;border:0;'
  document.body.appendChild(textarea)
  const selection = document.getSelection()
  const previous = selection && selection.rangeCount > 0 ? selection.getRangeAt(0) : null
  textarea.select()
  textarea.setSelectionRange(0, textarea.value.length)
  let ok = false
  try {
    ok = document.execCommand('copy')
  } catch {
    ok = false
  }
  document.body.removeChild(textarea)
  if (previous && selection) {
    selection.removeAllRanges()
    selection.addRange(previous)
  }
  if (!ok) throw new Error('浏览器拒绝了复制操作')
  return 'execCommand'
}

export function snapshotSize(text: string): string {
  try {
    return formatBytes(new Blob([text]).size)
  } catch {
    return formatBytes(text.length)
  }
}
