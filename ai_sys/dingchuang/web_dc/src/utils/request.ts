import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { openErrorDetail, recordError } from '@/utils/error-bus'
import { recordApiCall, stringify, truncate } from '@/utils/diagnostic'

interface TimedConfig extends InternalAxiosRequestConfig {
  __startedAt?: number
  __rid?: string
  __retryCount?: number
}

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 30000,
})

/**
 * 幂等 GET 的重试策略。
 *
 * 背景：浏览器可能复用一条已被中间链路（运营商 NAT / 云网络）悄悄回收的
 * keepalive 连接，请求发出去始终没有响应，直到 axios 30 秒超时。这类失败
 * 在服务端完全没有访问记录，重试走新连接通常几百毫秒就成功。
 *
 * 幂等 POST（FBA 费用入队）同样适用：服务端 _enqueue() 按 (site, asin)
 * 检查 queued/seen，重复提交安全，因此网络层失败时可重试一次；
 * 但只要收到响应（含 5xx）就不重试，避免后端已处理却重复提交。
 * 业务 4xx/5xx 一律不重试，避免把真实故障放大成重试风暴。
 */
const GET_RETRY_LIMIT = 2
const GET_RETRY_DELAYS = [200, 600]
const GET_RETRY_TIMEOUT = 15000
const RETRYABLE_STATUS = new Set([502, 503, 504])

// 仅白名单内的 POST 允许网络重试：这两个入队接口在服务端按 (site, asin) 去重，
// 重试不会重复入队。其他写操作（删除、提交订单等）一律不重试。
const IDEMPOTENT_POST_PATHS = ['/amazon-fee-tasks/batch', '/amazon-fee-tasks/recollect']
const POST_RETRY_LIMIT = 1
const POST_RETRY_DELAYS = [300]
const POST_RETRY_TIMEOUT = 15000

function shouldRetry(error: AxiosError, config: TimedConfig | undefined): boolean {
  if (!config) return false
  const method = (config.method || 'get').toLowerCase()
  const count = config.__retryCount ?? 0

  if (method === 'get') {
    if (count >= GET_RETRY_LIMIT) return false
    if (!error.response) return true
    return RETRYABLE_STATUS.has(error.response.status)
  }

  if (method === 'post') {
    if (count >= POST_RETRY_LIMIT) return false
    // 只在完全没有响应时重试：请求可能死在中间链路上，后端根本没收到。
    // 一旦有 response（哪怕 5xx），说明请求已到达网关，不再重试。
    if (error.response) return false
    return IDEMPOTENT_POST_PATHS.includes(config.url || '')
  }

  return false
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function clientRequestId(): string {
  return Math.random().toString(16).slice(2, 10)
}

function headerRequestId(headers: unknown): string {
  const map = headers as Record<string, unknown> | undefined
  const value = map?.['x-request-id']
  return typeof value === 'string' ? value : ''
}

/** FastAPI 422 的 detail 数组元素，兼容 {field,message} 与 {loc,msg,type} 两种形态 */
function fieldLabel(item: unknown): string {
  if (typeof item === 'string') return item
  if (!item || typeof item !== 'object') {
    try {
      return JSON.stringify(item)
    } catch {
      return String(item)
    }
  }
  const obj = item as Record<string, unknown>
  const field = typeof obj.field === 'string' ? obj.field : ''
  const loc = Array.isArray(obj.loc)
    ? obj.loc.filter((part) => part !== 'body' && part !== '__root__').join('.')
    : ''
  const msg =
    typeof obj.message === 'string' ? obj.message : typeof obj.msg === 'string' ? obj.msg : ''
  if (field || loc) return `${field || loc}：${msg || '参数不合法'}`
  if (msg) return msg
  try {
    return JSON.stringify(item)
  } catch {
    return String(item)
  }
}

function extractMessage(data: unknown): string | null {
  if (data === null || data === undefined || data === '') return null
  if (typeof data === 'string') {
    const text = data.replace(/\s+/g, ' ').trim()
    if (!text) return null
    if (text.startsWith('<')) return `服务返回了 HTML 错误页：${truncate(text, 120)}`
    return truncate(text, 300)
  }
  if (typeof data !== 'object') return String(data)

  const obj = data as Record<string, unknown>
  if (typeof obj.message === 'string' && obj.message.trim()) return obj.message

  const detail = obj.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const parts = detail.map(fieldLabel).filter((part) => part.trim())
    if (parts.length) return parts.join('；')
  }
  if (detail && typeof detail === 'object') {
    try {
      return truncate(JSON.stringify(detail), 300)
    } catch {
      return '响应内容无法解析'
    }
  }
  return null
}

function buildMessage(error: AxiosError, data: unknown): string {
  const detail = extractMessage(data)
  if (detail) return detail
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
    return '请求超时（30 秒），后端服务可能未响应'
  }
  if (!error.response) return '无法连接服务器，请确认后端服务与网络是否正常'
  return error.message || '请求失败'
}

function logCall(
  config: TimedConfig | undefined,
  status: number | null,
  data: unknown,
  rid: string,
  error?: string,
): void {
  if (!config) return
  recordApiCall({
    method: (config.method || 'get').toUpperCase(),
    url: config.url || '',
    status,
    duration: config.__startedAt ? performance.now() - config.__startedAt : 0,
    rid: rid || config.__rid,
    requestBody: stringify(config.data, 1500),
    responseBody: stringify(data, 2500),
    error,
  })
}

request.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  const timed = config as TimedConfig
  timed.__startedAt = performance.now()
  timed.__rid = clientRequestId()
  return config
})

request.interceptors.response.use(
  (response) => {
    logCall(
      response.config as TimedConfig,
      response.status,
      response.data,
      headerRequestId(response.headers),
    )
    return response.data
  },
  (error: AxiosError) => {
    const config = error.config as TimedConfig | undefined

    // 网络层抖动先静默重试：不弹提示、不上报，重试成功后用户完全无感
    if (config && shouldRetry(error, config)) {
      const attempt = (config.__retryCount ?? 0) + 1
      config.__retryCount = attempt
      const isGet = (config.method || 'get').toLowerCase() === 'get'
      config.timeout = isGet ? GET_RETRY_TIMEOUT : POST_RETRY_TIMEOUT
      const delays = isGet ? GET_RETRY_DELAYS : POST_RETRY_DELAYS
      const wait = delays[attempt - 1] ?? (isGet ? 600 : 300)
      return delay(wait).then(() => request(config))
    }

    const status = error.response?.status ?? null
    const data = error.response?.data
    const rid = headerRequestId(error.response?.headers) || config?.__rid || ''
    const duration = config?.__startedAt ? performance.now() - config.__startedAt : 0
    const method = (config?.method || 'get').toUpperCase()
    const url = config?.url || ''
    const message = buildMessage(error, data)

    logCall(config, status, data, rid, status ? undefined : message)

    const record = recordError({
      kind: 'api',
      title: `${method} ${url} → ${status ?? '网络异常'}`,
      message,
      extra: {
        status: status ?? '网络异常',
        requestId: rid || undefined,
        duration: `${Math.round(duration)}ms`,
        requestBody: stringify(config?.data, 1200) || undefined,
        responseBody: stringify(data, 2500) || undefined,
        url: `${config?.baseURL || ''}${url}`,
      },
      dedupKey: `api|${method}|${url}|${status}|${message.slice(0, 60)}`,
    })

    if (status === 401) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('user_info')
      ElMessage.error('登录已失效，请重新登录')
      router.push({ name: 'login' })
    } else if (status === null || status >= 500) {
      ElMessage.error(rid ? `${message}（跟踪号 ${rid}）` : message)
      openErrorDetail(record.id)
    } else if (status === 422 || status === 413) {
      // 422=参数/校验失败，413=文件超限：都弹持久的错误详情，可直接复制排错提示词
      ElMessage.error(message)
      openErrorDetail(record.id)
    } else {
      ElMessage.error(message)
    }

    return Promise.reject(error)
  },
)

export default request
