import type { DocType } from '@/api/warehouseDoc'

export interface DocConfig {
  type: DocType
  title: string
  route: string
  icon: string
  /** 是否需要目标仓（调拨/海外仓备货） */
  needTarget: boolean
  targetLabel?: string
  /** 明细录入模式 */
  itemMode: 'qty' | 'stocktake' | 'inspection'
  /** 来源单据选择 */
  sourceKind?: 'po' | 'receipt'
  qtyLabel: string
  tip: string
}

export const DOC_CONFIGS: Record<DocType, DocConfig> = {
  receipt: {
    type: 'receipt',
    title: '收货单',
    route: '/warehouse/receipts',
    icon: 'Download',
    needTarget: false,
    itemMode: 'qty',
    sourceKind: 'po',
    qtyLabel: '实收数量',
    tip: '登记采购到货；审核后进入待质检，质检合格部分才会计入库存。',
  },
  inspection: {
    type: 'inspection',
    title: '质检单',
    route: '/warehouse/inspections',
    icon: 'Checked',
    needTarget: false,
    itemMode: 'inspection',
    sourceKind: 'receipt',
    qtyLabel: '送检数量',
    tip: '选择待质检的收货单，填写合格/不合格数；审核后合格数自动生成入库单并入账。',
  },
  inbound: {
    type: 'inbound',
    title: '入库单',
    route: '/warehouse/inbounds',
    icon: 'Box',
    needTarget: false,
    itemMode: 'qty',
    qtyLabel: '入库数量',
    tip: '其他入库（无采购来源）；审核即增加库存。',
  },
  outbound: {
    type: 'outbound',
    title: '出库单',
    route: '/warehouse/outbounds',
    icon: 'Upload',
    needTarget: false,
    itemMode: 'qty',
    qtyLabel: '出库数量',
    tip: '批次留空按先进先出（FIFO）自动扣减；审核即减少库存。',
  },
  transfer: {
    type: 'transfer',
    title: '调拨单',
    route: '/warehouse/transfers',
    icon: 'Sort',
    needTarget: true,
    targetLabel: '调入仓库',
    itemMode: 'qty',
    qtyLabel: '调拨数量',
    tip: '调出仓减、调入仓加，一次审核完成；批次留空按 FIFO 扣减。',
  },
  stocktake: {
    type: 'stocktake',
    title: '盘点单',
    route: '/warehouse/stocktakes',
    icon: 'DocumentChecked',
    needTarget: false,
    itemMode: 'stocktake',
    qtyLabel: '',
    tip: '选择仓库后「载入账面库存」，逐行填写实盘数；审核按差额生成调整流水。',
  },
  sales_return: {
    type: 'sales_return',
    title: '销售退货单',
    route: '/warehouse/sales-returns',
    icon: 'RefreshLeft',
    needTarget: false,
    itemMode: 'qty',
    qtyLabel: '退货数量',
    tip: '客户退货入库；审核即增加库存。',
  },
  removal: {
    type: 'removal',
    title: '移除入库单',
    route: '/warehouse/removals',
    icon: 'Van',
    needTarget: false,
    itemMode: 'qty',
    qtyLabel: '移除入库数量',
    tip: 'FBA/海外仓移除回本地仓；审核即增加库存。',
  },
  overseas_stocking: {
    type: 'overseas_stocking',
    title: '海外仓备货单',
    route: '/warehouse/overseas-stocking',
    icon: 'Ship',
    needTarget: true,
    targetLabel: '目标海外仓',
    itemMode: 'qty',
    qtyLabel: '备货数量',
    tip: '本地仓出库 + 目标海外仓入库，一次过账；批次留空按 FIFO 扣减。',
  },
}
