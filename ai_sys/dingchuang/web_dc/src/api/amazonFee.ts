import request from '@/utils/request'

export interface AmzFeeItem {
  id: number
  fee_code: string
  amount: string | number
  currency: string
  is_peak: boolean | null
}

/** FBM 自发货推荐报价详情（仅展示，不参与 FBA 费用计算） */
export interface AmzFbmOffer {
  id: number
  site: string
  asin: string
  currency: string
  item_price: string | number
  shipping_fee: string | number
  ship_from: string | null
  seller_name: string | null
  captured_at: string
}

/** 一次试算：某个站点 + ASIN + 淡旺季 + 规格 + 售价 下的 FBA 费用组合 */
export interface AmzFeeQuote {
  id: number
  listing_id: number
  site: string
  asin: string
  msku: string | null
  fnsku: string | null
  title: string | null
  season_code: string
  program: string
  /** FBA=亚马逊物流 / FBM=自发货 */
  fulfillment_type: string
  item_price: string | number
  currency: string
  dim_key: string
  /** 页面原值，未排序未换算 */
  length: string | number
  width: string | number
  height: string | number
  dim_unit: string
  weight: string | number
  weight_unit: string
  product_group: string | null
  product_id: number | null
  first_captured_at: string
  last_captured_at: string
  total_amount: string | number
  /** 今天该 site+asin 已完成采集的次数（失败不计），用于按钮四态 */
  today_capture_count: number
  /** 队列里是否已有待采/采集中的任务 */
  pending: boolean
  items: AmzFeeItem[]
  /** FBM 专用：推荐报价详情 */
  fbm_offer: AmzFbmOffer | null
}

export interface AmzFeeQuotePage {
  total: number
  items: AmzFeeQuote[]
}

export interface AmzFeeSiteStat {
  site: string
  count: number
}

export interface AmzFeeQuoteQuery {
  site?: string
  keyword?: string
  season_code?: string
  fulfillment_type?: string
  date_from?: string
  date_to?: string
  /** true=只看今天采过的，false=只看今天还没采的 */
  captured_today?: boolean
  page?: number
  page_size?: number
}

export const listAmzFeeQuotes = (params: AmzFeeQuoteQuery) =>
  request.get<never, AmzFeeQuotePage>('/amazon-fee-quotes', { params })

export const listAmzFeeSites = () => request.get<never, AmzFeeSiteStat[]>('/amazon-fee-quotes/sites')

export const linkAmzFeeQuoteProduct = (id: number, productId: number) =>
  request.post<never, AmzFeeQuote>(`/amazon-fee-quotes/${id}/link-product`, {
    product_id: productId,
  })

/** 费用代码 → 中文名，未知代码原样显示 */
export const FEE_LABELS: Record<string, string> = {
  referral: '销售佣金',
  fulfillment: '配送费（FBA）',
  storage: '月度仓储费',
}

export const feeLabel = (code: string) => FEE_LABELS[code] || code

export const SEASON_LABELS: Record<string, string> = {
  nonPeak: '淡季 1-9月',
  peak: '旺季 10-12月',
  single: '单档（FBM）',
}

export const seasonLabel = (code: string) => SEASON_LABELS[code] || code

const CURRENCY_SIGN: Record<string, string> = {
  BRL: 'R$',
  USD: '$',
  MXN: 'MX$',
  EUR: '€',
  GBP: '£',
  JPY: '¥',
  CAD: 'C$',
}

export function money(value: string | number | null | undefined, currency = ''): string {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  if (Number.isNaN(num)) return String(value)
  const sign = CURRENCY_SIGN[currency] || (currency ? `${currency} ` : '')
  return `${sign}${num.toFixed(2)}`
}

/** 尺寸重量按页面原值展示，只去掉无意义的末尾 0 */
export function plainNumber(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  if (Number.isNaN(num)) return String(value)
  return String(Number(num.toFixed(4)))
}
