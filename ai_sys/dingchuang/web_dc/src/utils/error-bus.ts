/**
 * 全局错误总线。
 *
 * 所有前端异常（Vue 组件异常、脚本运行时错误、未处理的 Promise、路由加载失败、
 * 接口错误、Vue 警告）都往这里汇总，供「错误详情」弹窗与「复制诊断」使用。
 */
import type { App } from 'vue'
import { computed, ref } from 'vue'
import type { Router } from 'vue-router'

export type ErrorKind = 'vue' | 'runtime' | 'promise' | 'router' | 'api' | 'warn'

export interface AppErrorRecord {
  id: string
  time: number
  kind: ErrorKind
  title: string
  message: string
  stack?: string
  extra?: Record<string, unknown>
}

const MAX_ERRORS = 40
const MAX_WARNS = 8
const DEDUP_WINDOW = 3000

export const errorDialogVisible = ref(false)
export const errorDialogFocusId = ref<string | null>(null)

const records = ref<AppErrorRecord[]>([])
let warnCount = 0
let seq = 0
const recentKeys = new Map<string, number>()

export const errorList = computed(() => records.value)

/** 真正需要关注的错误数量（不含 Vue 警告） */
export const errorCount = computed(() => records.value.filter((r) => r.kind !== 'warn').length)

export function nextErrorId(): string {
  seq += 1
  return `E${seq.toString(36).toUpperCase()}${Math.random().toString(36).slice(2, 4).toUpperCase()}`
}

const KIND_LABEL: Record<ErrorKind, string> = {
  vue: '组件异常',
  runtime: '运行时报错',
  promise: 'Promise 异常',
  router: '路由异常',
  api: '接口错误',
  warn: 'Vue 警告',
}

export const kindLabel = KIND_LABEL

function normalize(error: unknown): { message: string; stack?: string } {
  if (error instanceof Error) {
    return { message: error.message || String(error), stack: error.stack }
  }
  if (typeof error === 'string') return { message: error }
  try {
    return { message: JSON.stringify(error) }
  } catch {
    return { message: String(error) }
  }
}

export interface RecordErrorInput {
  kind: ErrorKind
  title?: string
  message: string
  stack?: string
  extra?: Record<string, unknown>
  /** 去重键，默认用 kind + message */
  dedupKey?: string
}

export function recordError(input: RecordErrorInput): AppErrorRecord {
  const now = Date.now()
  const key = input.dedupKey || `${input.kind}|${input.message.slice(0, 120)}`
  const last = recentKeys.get(key)

  if (last && now - last < DEDUP_WINDOW) {
    const exist = records.value.find((r) => r.message === input.message)
    if (exist) return exist
  }
  recentKeys.set(key, now)

  const record: AppErrorRecord = {
    id: nextErrorId(),
    time: now,
    kind: input.kind,
    title: input.title || KIND_LABEL[input.kind],
    message: input.message.slice(0, 2000),
    stack: input.stack ? input.stack.slice(0, 8000) : undefined,
    extra: input.extra,
  }

  if (input.kind === 'warn') {
    if (warnCount >= MAX_WARNS) return record
    warnCount += 1
  }

  records.value = [record, ...records.value].slice(0, MAX_ERRORS)
  return record
}

export function clearErrors(): void {
  records.value = []
  warnCount = 0
  recentKeys.clear()
}

export function getErrors(): AppErrorRecord[] {
  return records.value
}

export function openErrorDetail(id?: string): void {
  errorDialogFocusId.value = id || records.value[0]?.id || null
  errorDialogVisible.value = true
}

export function fmtTime(ts: number): string {
  const d = new Date(ts)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}

function extraText(extra: Record<string, unknown> | undefined, key: string): string {
  const value = extra?.[key]
  if (value === undefined || value === null || value === '') return ''
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value)
  } catch {
    return String(value)
  }
}

function pageLabel(): string {
  try {
    return `${document.title || '未命名'}（${window.location.pathname}）`
  } catch {
    return '—'
  }
}

/**
 * 单条报错 → 可直接粘贴给 AI 的排错提示词。
 * 「复制这条 / 复制全部 / 只复制报错」共用，复制后不需要再补上下文。
 */
export function buildErrorPrompt(record: AppErrorRecord, index?: number): string {
  const extra = record.extra
  const endpoint =
    extraText(extra, 'url') || (record.kind === 'api' ? record.title.split(' → ')[0] : '')
  const lines: string[] = [
    `【ERP 报错处理${index !== undefined ? ` ${index}` : ''}】`,
    '项目：鼎创店铺信息系统（dingchuang）',
    `报错时间：${new Date(record.time).toLocaleString('zh-CN', { hour12: false })}`,
    `错误编号：${record.id}`,
    `接口：${endpoint || '—（非接口错误）'}`,
    `HTTP 状态：${extraText(extra, 'status') || '—'}`,
    `requestId / 跟踪号：${extraText(extra, 'requestId') || '—'}`,
    `请求体：${extraText(extra, 'requestBody') || '—'}`,
    `响应体：${extraText(extra, 'responseBody') || '—'}`,
    `前端页面/操作：${pageLabel()}`,
    `错误类型：${record.title}`,
    `消息：${record.message}`,
  ]
  if (record.stack) {
    lines.push('堆栈：')
    lines.push('```text')
    lines.push(record.stack)
    lines.push('```')
  }
  lines.push('处理要求：')
  lines.push('1. 先只读排查：按 requestId 查 app-api 日志，给根因和证据，不要猜；')
  lines.push('2. 确认是代码 bug 后，在独立 worktree 分支修复并推送，禁止改运行目录；')
  lines.push('3. 合并 main / 部署 / 重启服务前，先给我看 diff 并等我确认；')
  lines.push('4. 只处理本条报错，不顺手改其它模块；')
  lines.push('5. 不是 bug（如权限预期行为）就直说，不改代码；')
  lines.push('6. 不要重复问我连接方式、服务器地址、开发流程。')
  return lines.join('\n')
}

export function formatErrorRecord(record: AppErrorRecord, index?: number): string {
  return buildErrorPrompt(record, index)
}

export function formatAllErrors(): string {
  if (!records.value.length) return '（当前没有报错记录）'
  return records.value.map((r, i) => buildErrorPrompt(r, i + 1)).join('\n\n---\n\n')
}

/** 注册全局钩子：Vue 组件异常、警告、window 错误、未处理 Promise、路由异常 */
export function installGlobalErrorHandlers(app: App, router?: Router): void {
  app.config.errorHandler = (err, _instance, info) => {
    const n = normalize(err)
    recordError({
      kind: 'vue',
      title: `组件异常（${info}）`,
      message: n.message,
      stack: n.stack,
      extra: { info },
    })
    console.error('[vue-error]', info, err)
  }

  app.config.warnHandler = (msg, _instance, trace) => {
    recordError({
      kind: 'warn',
      message: msg,
      stack: trace || undefined,
      dedupKey: `warn|${msg.slice(0, 80)}`,
    })
    console.warn('[vue-warn]', msg)
  }

  window.addEventListener(
    'error',
    (event: Event) => {
      const e = event as ErrorEvent
      // 资源加载失败：img/script/link 没有 message，target 是元素本身
      if (!e.message && e.target && e.target !== window) {
        const el = e.target as HTMLElement
        const url = (el as HTMLImageElement).src || (el as HTMLAnchorElement).href || ''
        recordError({
          kind: 'runtime',
          title: '资源加载失败',
          message: `${el.tagName ? el.tagName.toLowerCase() : 'resource'} 加载失败：${url}`,
          dedupKey: `res|${url}`,
        })
        return
      }
      const n = normalize(e.error ?? e.message)
      recordError({
        kind: 'runtime',
        title: '脚本运行时错误',
        message: n.message,
        stack: n.stack,
        extra: { filename: e.filename, line: e.lineno, column: e.colno },
      })
    },
    true,
  )

  window.addEventListener('unhandledrejection', (event) => {
    const reason = (event as PromiseRejectionEvent).reason
    const n = normalize(reason)
    recordError({
      kind: 'promise',
      title: '未处理的 Promise 异常',
      message: n.message,
      stack: n.stack,
    })
  })

  router?.onError((error) => {
    const n = normalize(error)
    recordError({
      kind: 'router',
      title: '路由跳转或组件加载失败',
      message: n.message,
      stack: n.stack,
    })
  })
}
