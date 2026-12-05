import request from '@/utils/request'
import type { ProductHp } from './productHp'

export const PRICING_SITES = ['US', 'UK', 'DE', 'JP', 'CA', 'AU'] as const
export type PricingSite = (typeof PRICING_SITES)[number]

/** 竞品明细（成本/佣金/利润/利润率由后端按货盘口径算好） */
export interface PricingCompetitor {
  asin: string
  cat: string | null
  brand: string | null
  price: number | string | null
  sales: number | null
  rating: number | string | null
  reviews: number | null
  small: string | null
  category_large: string | null
  category_large_bsr: number | null
  category_small: string | null
  category_small_bsr: number | null
  market: string | null
  free_ship: boolean
  freight: number | string | null
  base: number | string | null
  cost_peak: number | string | null
  cost_off: number | string | null
  cost_water: number | string | null
  commission: number | string | null
  profit_peak: number | string | null
  profit_off: number | string | null
  profit_water: number | string | null
  rate_peak: number | string | null
  rate_off: number | string | null
  rate_water: number | string | null
  newbie_profit_peak: number | string | null
  newbie_profit_off: number | string | null
  newbie_profit_water: number | string | null
  newbie_rate_peak: number | string | null
  newbie_rate_off: number | string | null
  newbie_rate_water: number | string | null
}

/** 货盘销售定价行 */
export interface PricingRow {
  product: ProductHp
  series_name: string | null
  series_image_id: number | null
  cat_name: string | null
  site: string
  platform_price: number | string | null
  free_ship: boolean
  freight: number | string | null
  ad_rate: number | string | null
  return_rate: number | string | null
  base: number | string | null
  commission: number | string | null
  cost_peak: number | string | null
  cost_off: number | string | null
  cost_water: number | string | null
  profit_peak: number | string | null
  profit_off: number | string | null
  profit_water: number | string | null
  rate_peak: number | string | null
  rate_off: number | string | null
  rate_water: number | string | null
  newbie_profit_peak: number | string | null
  newbie_profit_off: number | string | null
  newbie_profit_water: number | string | null
  newbie_rate_peak: number | string | null
  newbie_rate_off: number | string | null
  newbie_rate_water: number | string | null
  competitors: PricingCompetitor[]
}

export const listHpPricing = (params?: { site?: string; keyword?: string }) =>
  request.get<never, PricingRow[]>('/product-hp-pricing/list', { params })

export interface SalePricePayload {
  hp_id: number
  site: string
  platform_price: number | null
  free_ship: boolean
  freight: number | null
  ad_rate: number | null
  return_rate: number | null
}

export const saveHpSalePrice = (data: SalePricePayload) =>
  request.put<never, { ok: boolean }>('/product-hp-pricing/sale-price', data)

export interface FreeShipPayload {
  asin: string
  site: string
  free_ship: boolean
  freight: number | null
}

export const saveHpFreeShip = (data: FreeShipPayload) =>
  request.put<never, { ok: boolean }>('/product-hp-pricing/free-ship', data)

/** 已加入定价的 ASIN */
export interface JoinedAsin {
  asin: string
  market: string
  category_name: string | null
}

/** 已加入定价的 ASIN 列表 */
export const listJoinedAsins = () =>
  request.get<never, JoinedAsin[]>('/product-hp-pricing/joined-asins')

/** 加入定价 */
export interface JoinAsinPayload {
  asin: string
  market: string
  category_name?: string | null
}

export const joinPricingAsin = (data: JoinAsinPayload) =>
  request.post<never, JoinedAsin>('/product-hp-pricing/join-asin', data)

/** 移出定价 */
export const unjoinPricingAsin = (params: { asin: string; market?: string }) =>
  request.delete<never, { ok: boolean }>('/product-hp-pricing/join-asin', { params })
