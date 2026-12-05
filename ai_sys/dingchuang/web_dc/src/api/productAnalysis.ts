import request from '@/utils/request'

/** 硅胶盘容量统计行（统计视图 + 销售额/FBA费用聚合，无数据显示 null → 前端 '—'） */
export interface AirfryerCapacityRow {
  market: string
  country_cn: string
  region_name: string
  /** 容量（升）文本：'8.52' 等；'未标注' 表示规格缺容量 */
  capacity_l: string
  asin_count: number
  /** 月销售额合计（卖家精灵 monthly_revenue，站点本地币种；行内币种一致，跨站不可加总） */
  sales_total: number | null
  /** 有销售额数据的 ASIN 数 */
  sales_sample: number | null
  /** 月销量合计（卖家精灵 monthly_sales） */
  sales_qty_total: number | null
  /** 有月销量数据的 ASIN 数 */
  sales_qty_sample: number | null
  /** 淡季（nonPeak）平均佣金（referral） */
  avg_referral: number | null
  /** 淡季平均 FBA 配送费（fulfillment） */
  avg_fulfillment: number | null
  /** 淡季平均仓储费（storage） */
  avg_storage: number | null
  /** 有费用采集数据的 ASIN 数 */
  fee_sample: number | null
}

/** 分析表格排序参数：字段 key 见后端白名单；空 = 服务端默认顺序 */
export interface AnalysisSortParams {
  sort_by?: string
  sort_order?: 'asc' | 'desc'
}

/** 硅胶盘容量统计：站点 × 容量（升）→ ASIN 数 */
export const fetchAirfryerCapacity = (
  params?: { region?: string; market?: string } & AnalysisSortParams,
) =>
  request.get<never, { rows: AirfryerCapacityRow[] }>('/product-analysis/airfryer-capacity', {
    params,
  })

/** 空气炸锅内胆统计行（站点 × 内胆容量(qt) × 单/双胆；无数据显示 null → 前端 '—'） */
export interface AirfryerLinerRow {
  market: string
  country_cn: string
  region_name: string
  /** 内胆容量(qt)文本：'8.52' 等；'未标注' 表示规格缺容量 */
  capacity_l: string
  /** 胆数：'单胆'（仅内胆容量1）/ '双胆'（有第二内胆容量，两个内胆各计一行） */
  basket_type: '单胆' | '双胆'
  asin_count: number
  /** 月销售额合计（站点本地币种；跨站不可加总） */
  sales_total: number | null
  /** 有销售额数据的 ASIN 数 */
  sales_sample: number | null
  /** 月销量合计 */
  sales_qty_total: number | null
  /** 有月销量数据的 ASIN 数 */
  sales_qty_sample: number | null
  /** 淡季（nonPeak）平均佣金（referral） */
  avg_referral: number | null
  /** 淡季平均 FBA 配送费（fulfillment） */
  avg_fulfillment: number | null
  /** 淡季平均仓储费（storage） */
  avg_storage: number | null
  /** 有费用采集数据的 ASIN 数 */
  fee_sample: number | null
}

/** 空气炸锅内胆统计：站点 × 内胆容量(qt) × 单/双胆 → ASIN 数 + 销售额/FBA费用 */
export const fetchAirfryerLiner = (
  params?: { region?: string; market?: string } & AnalysisSortParams,
) =>
  request.get<never, { rows: AirfryerLinerRow[] }>('/product-analysis/airfryer-liner', {
    params,
  })

/** 内胆分析的数据源分类（后端 /airfryer-liner 与 /asins 的 category 过滤同口径） */
export const AIRFRYER_LINER_CATEGORY = '硅胶盘-空气炸锅'

/** ASIN 清单行（容量分析弹窗用，展示字段参考品类ASIN库） */
export interface ProductAsinRow {
  /** 快照行 id（设置产品分类接口 PATCH /sellersprite-products/{id}/category 要用） */
  id: number
  asin: string
  market: string
  image_url: string | null
  /** 按站点拼接的亚马逊前台链接 */
  amazon_url: string | null
  title: string | null
  brand: string | null
  price: number | null
  currency: string | null
  monthly_sales: number | null
  rating: number | null
  rating_count: number | null
  category_small_bsr: number | null
  /** '—'=非硅胶盘目录 ASIN；'未标注'=硅胶盘但缺容量值；否则为容量数值文本 */
  capacity_note: string
}

/** ASIN 清单（服务端分页，可按容量/胆数过滤，口径同容量统计视图 capacity_l） */
export const fetchProductAsins = (params: {
  market: string
  /** 容量值文本：'8.52' 或 '未标注'；不传 = 该站点全部 */
  capacity?: string
  /** 胆数过滤（内胆分析弹窗用）：single=单胆 / dual=双胆；dual 容量匹配 qt1 或 qt2 */
  basket?: 'single' | 'dual'
  /** 分类名过滤（内胆分析传 '硅胶盘-空气炸锅'）；不传 = 默认硅胶盘目录（双耳结构） */
  category?: string
  page?: number
  page_size?: number
}) =>
  request.get<never, { rows: ProductAsinRow[]; total: number; page: number; page_size: number }>(
    '/product-analysis/asins',
    { params },
  )
