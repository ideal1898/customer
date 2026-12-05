import request from '@/utils/request'

/** 评论明细（后端把换行分隔的图片/视频地址拆成了数组） */
export interface ReviewItem {
  id: number
  market: string
  asin: string
  review_id: string
  review_url?: string | null
  reviewer_name?: string | null
  reviewer_profile_url?: string | null
  reviewer_avatar?: string | null
  country?: string | null
  rating?: number | null
  title?: string | null
  title_translated?: string | null
  content?: string | null
  content_translated?: string | null
  is_vp: boolean
  is_vine: boolean
  variation?: string | null
  size_name?: string | null
  colour_name?: string | null
  helpful_count: number
  image_count: number
  image_urls: string[]
  has_video: boolean
  video_urls: string[]
  influencer_url?: string | null
  review_date?: string | null
  first_batch_id?: number | null
  last_batch_id?: number | null
  created_at: string
  updated_at: string
}

export interface ReviewPage {
  items: ReviewItem[]
  total: number
  page: number
  page_size: number
}

export interface ReviewQuery {
  market?: string
  region?: string
  asin?: string
  keyword?: string
  /** 星级多选，如 [1, 2] */
  rating?: number[]
  date_from?: string
  date_to?: string
  only_vp?: boolean
  only_image?: boolean
  only_video?: boolean
  only_negative?: boolean
  order_by?: string
  order?: 'asc' | 'desc'
  page?: number
  page_size?: number
}

export interface RatingBucket {
  rating: number
  count: number
}

/**
 * 统计口径提醒：total 是「已入库评论」条数，不等于商品真实评论总数。
 * 卖家精灵按星级分档导出（每档上限约 100 条），真实总量看商品表的 rating_count。
 */
export interface ReviewStats {
  total: number
  avg_rating?: number | null
  negative: number
  negative_rate: number
  with_image: number
  with_video: number
  vp: number
  vine: number
  asin_count: number
  market_count: number
  ratings: RatingBucket[]
}

export interface ReviewAsinOption {
  asin: string
  count: number
}

export interface ReviewFilterOptions {
  markets: string[]
  market_options: { market: string; count: number }[]
  asins: ReviewAsinOption[]
  ratings: RatingBucket[]
  total: number
}

/**
 * 导入结果。created/updated 的口径是评论条数：
 * 同一文件导第二次应得到 created=0、updated=总数——这是验证 upsert 的核心指标。
 */
export interface ReviewImportResult {
  total: number
  created: number
  updated: number
  skipped: number
  batch_no?: string | null
  asin_count: number
  market_count: number
  errors: string[]
}

/**
 * 数组参数必须序列化成重复 key（rating=1&rating=2）。
 * axios 默认会写成 rating[]=1，FastAPI 的 list[int] 收不到，星级筛选会静默失效。
 */
const serializeParams = (params: Record<string, unknown>): string => {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return
    if (Array.isArray(value)) {
      value.forEach((item) => search.append(key, String(item)))
      return
    }
    search.append(key, String(value))
  })
  return search.toString()
}

/** 过滤空串/空值：后端 date_from 是 date，传空串会 422 */
const cleanParams = (params?: ReviewQuery): Record<string, unknown> => {
  if (!params) return {}
  const out: Record<string, unknown> = {}
  Object.entries(params).forEach(([key, value]) => {
    if (value === '' || value === null || value === undefined) return
    if (Array.isArray(value) && !value.length) return
    out[key] = value
  })
  return out
}

const withParams = (params?: ReviewQuery) => ({
  params: cleanParams(params),
  paramsSerializer: serializeParams,
})

export const listReviews = (params?: ReviewQuery) =>
  request.get<never, ReviewPage>('/sellersprite-reviews', withParams(params))

export const getReviewStats = (params?: ReviewQuery) =>
  request.get<never, ReviewStats>('/sellersprite-reviews/stats', withParams(params))

export const getReviewFilterOptions = () =>
  request.get<never, ReviewFilterOptions>('/sellersprite-reviews/filter-options')

export const getReview = (id: number) =>
  request.get<never, ReviewItem>(`/sellersprite-reviews/${id}`)

export const deleteReview = (id: number) => request.delete(`/sellersprite-reviews/${id}`)

/** 导入评论导出文件：站点由后端逐行按评论链接域名判定，一个文件可含多个站点 */
export const importReviews = (file: File) => {
  const form = new FormData()
  form.append('file', file)
  return request.post<never, ReviewImportResult>('/sellersprite-reviews/import', form, {
    timeout: 120000,
  })
}

export const exportReviews = async (params?: ReviewQuery): Promise<Blob> =>
  request.get<never, Blob>('/sellersprite-reviews/export', {
    ...withParams(params),
    responseType: 'blob',
  })

export const saveBlob = (blob: Blob, filename: string) => {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}
