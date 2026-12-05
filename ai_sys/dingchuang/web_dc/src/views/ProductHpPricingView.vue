<template>
  <div class="pricing-page">
    <div class="demo-banner">
      <h2>货盘销售定价</h2>
      <div class="tip">
        数据取自货盘产品「产品系列默认勾选」的产品；站点可维护（默认 US），平台销售价由运营填写。
        佣金基数 = 售价 + 买家运费（免运费则运费 0），阶梯：首 $200 按 15%、超出按 10%（例：$700+$100=$800 → $90）。
        成本 = 采购价 + 对应尾程（旺/淡/跑水），分三行显示。广告费比率 / 退货比例可维护（%，暂不参与利润计算）。
        并列两套口径：<b>常规利润 = 基数 − 佣金 − 成本</b>、<b>新手利润 = 基数 − 成本（佣金全额返现，实付 0）</b>，各配利润率（利润 ÷ 基数）。
        竞品仅显示商品查询中点过「加入定价」的 ASIN，按「产品分类 = 产品系列」匹配；未加入的不显示，可到商品查询加入或移出。免运费/运费在竞品明细行维护。
      </div>
      <span class="rule">佣金基数 = 售价 + 买家运费（免运费则运费0）· 常规/新手双口径并列 · 竞品仅显示已「加入定价」的 ASIN</span>
    </div>

    <div class="toolbar">
      <el-select v-model="site" style="width:110px" @change="load">
        <el-option v-for="s in PRICING_SITES" :key="s" :label="s" :value="s" />
      </el-select>
      <el-input v-model="keyword" placeholder="编码 / 名称 / 系列" clearable style="width:220px" @keyup.enter="load" />
      <el-button type="primary" @click="load">查询</el-button>
      <span class="toolbar-hint">共 {{ rows.length }} 条定价行</span>
    </div>

    <div class="table-wrap" v-loading="loading">
      <table class="wide">
        <thead>
          <tr>
            <th style="width:36px"></th>
            <th style="width:82px">产品类别</th>
            <th style="width:90px">产品系列</th>
            <th style="width:88px">系列图片<span class="sub-h">（产品分类维护）</span></th>
            <th style="width:104px">货盘编码</th>
            <th style="min-width:150px">产品名称</th>
            <th style="width:78px">站点</th>
            <th style="width:124px">平台销售价<span class="sub-h">(USD·可维护)</span></th>
            <th style="width:82px">是否免运费</th>
            <th style="width:82px">运费(USD)</th>
            <th style="width:104px">采购价<span class="sub-h">(USD·真实)</span></th>
            <th style="width:138px">尾程物流价<span class="sub-h">(旺/淡/跑水)</span></th>
            <th style="width:140px">销售佣金<span class="sub-h" title="基数=售价+买家运费(免运费则运费0)；首$200按15%、超出按10%（悬停金额旁?看公式）">(悬停?看公式)</span></th>
            <th style="width:100px">广告费比率<span class="sub-h">(可维护·%)</span></th>
            <th style="width:100px">退货比例<span class="sub-h">(可维护·%)</span></th>
            <th style="width:150px">常规利润<span class="sub-h">(售价-佣金-成本·旺/淡/跑水)</span></th>
            <th style="width:132px">常规利润率<span class="sub-h">(利润÷基数·旺/淡/跑水)</span></th>
            <th style="width:150px">新手利润<span class="sub-h">(佣金返现·旺/淡/跑水)</span></th>
            <th style="width:132px">新手利润率<span class="sub-h">(利润÷基数·旺/淡/跑水)</span></th>
            <th style="min-width:210px">产品尺寸<span class="sub-h">(CM / INCH)</span></th>
            <th style="width:48px">包数</th>
            <th style="min-width:210px">包裹尺寸 / 毛重</th>
            <th style="width:80px">UPS</th>
            <th style="width:80px">FedEx</th>
            <th style="min-width:230px">匹配竞品<span class="sub-h">（按产品分类）</span></th>
            <th style="width:70px">状态</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="r in rows" :key="r.product.id">
            <tr class="hp-row">
              <td>
                <span v-if="r.competitors.length" class="fold-arrow" @click="toggleFold(r.product.id)">
                  {{ expanded.has(r.product.id) ? '▾' : '▸' }}
                </span>
                <span v-else class="fold-arrow muted">▸</span>
              </td>
              <td><span class="tag blue">{{ r.cat_name || '—' }}</span></td>
              <td class="series-cell">{{ r.series_name || '—' }}</td>
              <td class="series-img-cell">
                <img v-if="r.series_image_id != null && seriesImgUrls[r.series_image_id]"
                  class="series-img" :src="seriesImgUrls[r.series_image_id]"
                  :alt="r.series_name || '系列图片'" :title="(r.series_name || '') + ' · 点击放大（图片维护在产品分类）'"
                  @click="openImgPreview(r)" />
                <span v-else class="series-img-none">—</span>
              </td>
              <td class="mono">{{ r.product.code }}</td>
              <td class="name-cell">{{ r.product.name }}</td>
              <td><span class="tag gray">{{ r.site }}</span></td>
              <td>
                <input type="number" class="cell-price" step="0.01" min="0" placeholder="待维护"
                  :value="r.platform_price ?? ''" @change="setPrice(r, $event)" />
              </td>
              <td>
                <select class="fs-sel" :class="fsClass(r.free_ship)" :value="r.free_ship ? '是' : '否'"
                  @change="setHpFreeShip(r, $event)">
                  <option value="是">是</option><option value="否">否</option>
                </select>
              </td>
              <td>
                <span v-if="r.free_ship" class="fs-yes">0.00</span>
                <input v-else type="number" class="cell-price fs-fr" step="0.01" min="0" placeholder="录入运费"
                  :value="r.freight ?? ''" @change="setHpFreight(r, $event)" />
              </td>
              <td class="mono">{{ fmt(r.product.purchase_price) }}</td>
              <td>
                <span class="price-box">
                  <span class="ln"><span class="lb peak">旺季</span><span class="vl">{{ fmt(r.product.peak_freight) }}</span></span>
                  <span class="ln"><span class="lb off">淡季</span><span class="vl empty">{{ fmt(r.product.off_peak_freight) }}</span></span>
                  <span class="ln"><span class="lb wf">跑水</span><span class="vl" :class="{ empty: r.product.water_freight == null }">{{ fmt(r.product.water_freight) }}</span></span>
                </span>
              </td>
              <td>
                <div class="comm-cell" v-if="r.commission != null">
                  <span class="comm-v">${{ fmt(r.commission) }}</span>
                  <span class="comm-q" :title="commTip(r.base, r.commission)">?</span>
                </div>
                <span v-else class="pending">待维护售价</span>
              </td>
              <td>
                <input type="number" class="cell-price rate-inp" step="0.1" min="0" max="100" placeholder="录入%"
                  :value="r.ad_rate ?? ''" @change="setRate(r, 'ad_rate', $event)" title="广告费比率（%），可维护" />
              </td>
              <td>
                <input type="number" class="cell-price rate-inp" step="0.1" min="0" max="100" placeholder="录入%"
                  :value="r.return_rate ?? ''" @change="setRate(r, 'return_rate', $event)" title="退货比例（%），可维护" />
              </td>
              <td>
                <span class="profit-box" v-if="r.platform_price != null">
                  <span class="ln"><span class="lb peak">旺季</span><span class="pv" :class="pvCls(r.profit_peak)">{{ signed(r.profit_peak) }}</span></span>
                  <span class="ln"><span class="lb off">淡季</span><span class="pv" :class="pvCls(r.profit_off)">{{ signed(r.profit_off) }}</span></span>
                  <span class="ln"><span class="lb wf">跑水</span><span class="pv" :class="pvCls(r.profit_water)">{{ signed(r.profit_water) }}</span></span>
                </span>
                <span v-else class="pending">待维护售价</span>
              </td>
              <td>
                <span class="profit-box" v-if="r.platform_price != null">
                  <span class="ln"><span class="lb peak">旺季</span><span class="pv" :class="pvCls(r.rate_peak)">{{ pct(r.rate_peak) }}</span></span>
                  <span class="ln"><span class="lb off">淡季</span><span class="pv" :class="pvCls(r.rate_off)">{{ pct(r.rate_off) }}</span></span>
                  <span class="ln"><span class="lb wf">跑水</span><span class="pv" :class="pvCls(r.rate_water)">{{ pct(r.rate_water) }}</span></span>
                </span>
                <span v-else class="pending">待维护售价</span>
              </td>
              <td>
                <span class="profit-box newbie-box" v-if="r.platform_price != null">
                  <span class="ln"><span class="lb peak">旺季</span><span class="pv" :class="pvCls(r.newbie_profit_peak)">{{ signed(r.newbie_profit_peak) }}</span></span>
                  <span class="ln"><span class="lb off">淡季</span><span class="pv" :class="pvCls(r.newbie_profit_off)">{{ signed(r.newbie_profit_off) }}</span></span>
                  <span class="ln"><span class="lb wf">跑水</span><span class="pv" :class="pvCls(r.newbie_profit_water)">{{ signed(r.newbie_profit_water) }}</span></span>
                </span>
                <span v-else class="pending">待维护售价</span>
              </td>
              <td>
                <span class="profit-box newbie-box" v-if="r.platform_price != null">
                  <span class="ln"><span class="lb peak">旺季</span><span class="pv" :class="pvCls(r.newbie_rate_peak)">{{ pct(r.newbie_rate_peak) }}</span></span>
                  <span class="ln"><span class="lb off">淡季</span><span class="pv" :class="pvCls(r.newbie_rate_off)">{{ pct(r.newbie_rate_off) }}</span></span>
                  <span class="ln"><span class="lb wf">跑水</span><span class="pv" :class="pvCls(r.newbie_rate_water)">{{ pct(r.newbie_rate_water) }}</span></span>
                </span>
                <span v-else class="pending">待维护售价</span>
              </td>
              <td class="dim-cell"><b>CM</b> {{ dims(r, 'cm') }}<br/><b>INCH</b> {{ dims(r, 'inch') }}</td>
              <td>{{ r.product.package_count }}</td>
              <td class="dim-cell"><b>CM</b> {{ pkgDims(r, 'cm') }} · 毛重 {{ fmt(r.product.gross_weight_kg) }} KG<br/><b>INCH</b> {{ pkgDims(r, 'inch') }} · 毛重 {{ dj(r.product.gross_weight_lbs) }} LBS</td>
              <td><span class="tag red">超标</span></td>
              <td><span class="tag red">超标</span></td>
              <td>
                <div class="cmp-cell">
                  <div class="cmp-top">已匹配 <b>{{ r.competitors.length }}</b> 个竞品
                    <span v-if="r.competitors.length" class="cmp-link" @click="toggleFold(r.product.id)">
                      {{ expanded.has(r.product.id) ? '收起' : '展开' }} ›
                    </span>
                  </div>
                  <div class="cmp-range" v-if="priceRange(r)">售价区间 ${{ priceRange(r) }}</div>
                  <div class="cmp-none" v-else>该分类暂无已加入定价的竞品<br/>可到商品查询点「加入定价」加入「{{ r.series_name }}」分类的商品</div>
                </div>
              </td>
              <td><span class="tag green">启用</span></td>
            </tr>

            <tr v-if="r.competitors.length && expanded.has(r.product.id)" class="cmp-sub-row">
              <td :colspan="26">
                <div class="sub-inner">
                  <div class="sub-hint">
                    匹配自商品查询 · 产品分类 = <b>{{ r.series_name }}</b>（{{ r.competitors.length }} 条竞品）
                    <span class="muted">佣金基数 = 售价 + 买家运费（免运费则运费0）· 利润 = 基数 − 佣金 − 成本 · 成本 = 货盘采购价 + 对应尾程</span>
                  </div>
                  <table class="cmp-table">
                    <thead><tr>
                      <th style="width:118px">竞品 ASIN</th>
                      <th style="width:132px">亚马逊大类<span class="sub-h">(category_large)</span></th>
                      <th style="width:104px">大类排名<span class="sub-h">(大类BSR)</span></th>
                      <th style="width:132px">亚马逊小类<span class="sub-h">(category_small)</span></th>
                      <th style="width:104px">小类排名<span class="sub-h">(小类BSR)</span></th>
                      <th style="width:82px">是否免运费</th>
                      <th style="width:82px">运费(USD)</th>
                      <th style="width:96px">产品分类</th>
                      <th style="width:110px">品牌</th>
                      <th style="width:112px">售价+运费<span class="sub-h">(计价基数)</span></th>
                      <th style="width:132px">成本<span class="sub-h">(旺/淡/跑水)</span></th>
                      <th style="width:112px">销售佣金<span class="sub-h" title="基数=售价+买家运费(免运费则运费0)；首$200按15%、超出按10%（悬停金额旁?看公式）">(悬停?看公式)</span></th>
                      <th style="width:132px">常规利润<span class="sub-h">(旺/淡/跑水)</span></th>
                      <th style="width:120px">常规利润率<span class="sub-h">(利润÷基数·旺/淡/跑水)</span></th>
                      <th style="width:132px">新手利润<span class="sub-h">(佣金返现·旺/淡/跑水)</span></th>
                      <th style="width:120px">新手利润率<span class="sub-h">(利润÷基数·旺/淡/跑水)</span></th>
                      <th style="width:74px">月销量</th>
                      <th style="width:64px">评分</th>
                      <th style="width:74px">评分数</th>
                    </tr></thead>
                    <tbody>
                      <tr v-for="c in sortedComp(r.competitors)" :key="r.product.id + '-' + c.asin">
                        <td><a class="asin" :href="asinUrl(c)" target="_blank" rel="noopener">{{ c.asin }}</a></td>
                        <td>{{ c.category_large || '—' }}</td>
                        <td>{{ c.category_large_bsr != null ? c.category_large_bsr.toLocaleString() : '—' }}</td>
                        <td>{{ c.category_small || c.small || '—' }}</td>
                        <td>{{ c.category_small_bsr != null ? c.category_small_bsr.toLocaleString() : '—' }}</td>
                        <td>
                          <select class="fs-sel" :class="fsClass(c.free_ship)" :value="c.free_ship ? '是' : '否'"
                            @change="setCompFreeShip(r, c, $event)">
                            <option value="是">是</option><option value="否">否</option>
                          </select>
                        </td>
                        <td>
                          <span v-if="c.free_ship" class="fs-yes">0.00</span>
                          <input v-else type="number" class="cell-price fs-fr" step="0.01" min="0" placeholder="录入运费"
                            :value="c.freight ?? ''" @change="setCompFreight(r, c, $event)" />
                        </td>
                        <td><span class="tag purple">{{ c.cat || '—' }}</span></td>
                        <td>{{ c.brand || '—' }}</td>
                        <td class="mono">${{ fmt(c.price) }}<span v-if="num(c.freight) > 0" style="color:#e6a23c"> + 运费 {{ fmt(c.freight) }}</span>
                          <br/><b style="color:#303133">= ${{ fmt(c.base) }}</b></td>
                        <td>
                          <span class="price-box">
                            <span class="ln"><span class="lb peak">旺季</span><span class="vl">{{ fmt(c.cost_peak) }}</span></span>
                            <span class="ln"><span class="lb off">淡季</span><span class="vl" :class="{ empty: c.cost_off == null }">{{ fmt(c.cost_off) }}</span></span>
                            <span class="ln"><span class="lb wf">跑水</span><span class="vl" :class="{ empty: c.cost_water == null }">{{ fmt(c.cost_water) }}</span></span>
                          </span>
                        </td>
                        <td>
                          <div class="comm-cell" v-if="c.commission != null">
                            <span class="comm-v">${{ fmt(c.commission) }}</span>
                            <span class="comm-q" :title="commTip(c.base, c.commission)">?</span>
                          </div>
                          <span v-else class="pending">—</span>
                        </td>
                        <td>
                          <span class="profit-box">
                            <span class="ln"><span class="lb peak">旺季</span><span class="pv" :class="pvCls(c.profit_peak)">{{ signed(c.profit_peak) }}</span></span>
                            <span class="ln"><span class="lb off">淡季</span><span class="pv" :class="pvCls(c.profit_off)">{{ signed(c.profit_off) }}</span></span>
                            <span class="ln"><span class="lb wf">跑水</span><span class="pv" :class="pvCls(c.profit_water)">{{ signed(c.profit_water) }}</span></span>
                          </span>
                        </td>
                        <td>
                          <span class="profit-box">
                            <span class="ln"><span class="lb peak">旺季</span><span class="pv" :class="pvCls(c.rate_peak)">{{ pct(c.rate_peak) }}</span></span>
                            <span class="ln"><span class="lb off">淡季</span><span class="pv" :class="pvCls(c.rate_off)">{{ pct(c.rate_off) }}</span></span>
                            <span class="ln"><span class="lb wf">跑水</span><span class="pv" :class="pvCls(c.rate_water)">{{ pct(c.rate_water) }}</span></span>
                          </span>
                        </td>
                        <td>
                          <span class="profit-box newbie-box">
                            <span class="ln"><span class="lb peak">旺季</span><span class="pv" :class="pvCls(c.newbie_profit_peak)">{{ signed(c.newbie_profit_peak) }}</span></span>
                            <span class="ln"><span class="lb off">淡季</span><span class="pv" :class="pvCls(c.newbie_profit_off)">{{ signed(c.newbie_profit_off) }}</span></span>
                            <span class="ln"><span class="lb wf">跑水</span><span class="pv" :class="pvCls(c.newbie_profit_water)">{{ signed(c.newbie_profit_water) }}</span></span>
                          </span>
                        </td>
                        <td>
                          <span class="profit-box newbie-box">
                            <span class="ln"><span class="lb peak">旺季</span><span class="pv" :class="pvCls(c.newbie_rate_peak)">{{ pct(c.newbie_rate_peak) }}</span></span>
                            <span class="ln"><span class="lb off">淡季</span><span class="pv" :class="pvCls(c.newbie_rate_off)">{{ pct(c.newbie_rate_off) }}</span></span>
                            <span class="ln"><span class="lb wf">跑水</span><span class="pv" :class="pvCls(c.newbie_rate_water)">{{ pct(c.newbie_rate_water) }}</span></span>
                          </span>
                        </td>
                        <td>{{ c.sales ?? '—' }}</td>
                        <td>{{ c.rating ?? '—' }}</td>
                        <td>{{ c.reviews ?? '—' }}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </td>
            </tr>
          </template>
          <tr v-if="!rows.length && !loading"><td :colspan="26" class="empty-row">无符合条件的数据</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- 产品系列图片放大预览 -->
  <el-dialog v-model="imgPreviewVisible" :title="'产品系列图片 · ' + previewImgSeries + '（维护在产品分类）'" width="460px" align-center>
    <div class="series-img-preview"><img :src="previewImgUrl" :alt="previewImgSeries" /></div>
  </el-dialog>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  PRICING_SITES,
  listHpPricing,
  saveHpSalePrice,
  saveHpFreeShip,
  type PricingRow,
  type PricingCompetitor,
  type SalePricePayload,
  type FreeShipPayload,
} from '@/api/hpPricing'
import { downloadProjectImage } from '@/api/newProduct'

const route = useRoute()
const site = ref<string>('US')
const keyword = ref('')
const loading = ref(false)
const rows = ref<PricingRow[]>([])
const expanded = ref<Set<number>>(new Set())
// 产品系列图片（维护在产品分类，走鉴权下载接口转 blob URL）
const seriesImgUrls = ref<Record<number, string>>({})
const previewImgUrl = ref('')
const previewImgSeries = ref('')
const imgPreviewVisible = ref(false)
const _imgObjectUrls: string[] = []
const clearSeriesImgs = () => {
  _imgObjectUrls.forEach(u => window.URL.revokeObjectURL(u))
  _imgObjectUrls.length = 0
  seriesImgUrls.value = {}
}
const loadSeriesImgs = async (list: PricingRow[]) => {
  clearSeriesImgs()
  const ids = [...new Set(list.map(r => r.series_image_id).filter((id): id is number => id != null))]
  await Promise.all(ids.map(async id => {
    try {
      const blob = await downloadProjectImage(id)
      const url = window.URL.createObjectURL(blob)
      _imgObjectUrls.push(url)
      seriesImgUrls.value = { ...seriesImgUrls.value, [id]: url }
    } catch { /* 图片加载失败则显示占位 */ }
  }))
}
const openImgPreview = (r: PricingRow) => {
  const url = r.series_image_id != null ? seriesImgUrls.value[r.series_image_id] : undefined
  if (!url) return
  previewImgUrl.value = url
  previewImgSeries.value = r.series_name || ''
  imgPreviewVisible.value = true
}

const num = (v: unknown): number => (v == null || v === '' ? 0 : Number(v))
const fmt = (v: unknown): string => (v == null || v === '' ? '—' : Number(v).toFixed(2))
const dj = (v: unknown): string => (v == null || v === '' ? '—' : Number(v).toFixed(1))
const signed = (v: unknown): string => (v == null || v === '' ? '—' : (Number(v) >= 0 ? '+' : '') + Number(v).toFixed(2))
const pct = (v: unknown): string => (v == null || v === '' ? '—' : (Number(v) >= 0 ? '+' : '') + Number(v).toFixed(1) + '%')
const pvCls = (v: unknown): string => (v == null || v === '' ? 'empty' : (Number(v) >= 0 ? 'diff-pos' : 'diff-neg'))
const fsClass = (v: boolean): string => (v ? 'fs-yes' : 'fs-no')

const asinUrl = (c: PricingCompetitor): string => {
  const domain = c.market && c.market.toLowerCase() !== 'us' ? `www.amazon.${c.market.toLowerCase()}` : 'www.amazon.com'
  return `https://${domain}/dp/${c.asin}`
}
const sortedComp = (list: PricingCompetitor[]) => [...list].sort((a, b) => (b.sales || 0) - (a.sales || 0))

const commFormula = (r: PricingRow): string => {
  const base = num(r.base)
  if (base <= 0) return '—'
  if (base <= 200) return base.toFixed(1) + '×15%'
  return '200×15% + ' + (base - 200).toFixed(1) + '×10%'
}
// 佣金悬停公式文案：基数 = 售价 + 买家运费（免运费则运费0），首$200按15%、超出按10%
const commTip = (baseVal: number | string | null, commissionVal: number | string | null): string => {
  const b = num(baseVal)
  const formula = b <= 0 ? '—' : (b <= 200 ? b.toFixed(1) + '×15%' : '200×15% + ' + (b - 200).toFixed(1) + '×10%')
  return '佣金基数 = 售价 + 买家运费（免运费则运费0）= $' + dj(b) +
    '；阶梯：首$200按15%、超出按10% → ' + formula + ' = $' + fmt(commissionVal)
}
const priceRange = (r: PricingRow): string => {
  const ps = r.competitors.map(c => num(c.price)).filter(p => p > 0)
  if (!ps.length) return ''
  return Math.min(...ps).toFixed(2) + ' ~ $' + Math.max(...ps).toFixed(2)
}
const dims = (r: PricingRow, unit: 'cm' | 'inch'): string => {
  const p = r.product
  const keys = unit === 'cm'
    ? ['product_size_length_cm', 'product_size_width_cm', 'product_size_height_cm']
    : ['product_size_length_inch', 'product_size_width_inch', 'product_size_height_inch']
  const vals = keys.map(k => (p as unknown as Record<string, unknown>)[k])
  return vals.every(v => v == null || v === '') ? '—' : vals.map(v => (v == null ? '—' : v)).join(' × ')
}
const pkgDims = (r: PricingRow, unit: 'cm' | 'inch'): string => {
  const p = r.product
  const keys = unit === 'cm'
    ? ['package_size_length_cm', 'package_size_width_cm', 'package_size_height_cm']
    : ['package_size_length_inch', 'package_size_width_inch', 'package_size_height_inch']
  const vals = keys.map(k => (p as unknown as Record<string, unknown>)[k])
  return vals.every(v => v == null || v === '') ? '—' : vals.map(v => (v == null ? '—' : v)).join(' × ')
}

const load = async () => {
  loading.value = true
  try {
    rows.value = await listHpPricing({ site: site.value, keyword: keyword.value || undefined })
    await loadSeriesImgs(rows.value)
  } catch (e: any) {
    ElMessage.error('加载定价数据失败：' + (e?.message || '未知错误'))
  } finally {
    loading.value = false
  }
}
const toggleFold = (id: number) => {
  const s = new Set(expanded.value)
  s.has(id) ? s.delete(id) : s.add(id)
  expanded.value = s
}

const setPrice = async (r: PricingRow, ev: Event) => {
  const val = (ev.target as HTMLInputElement).value
  const n = val === '' ? null : Number(val)
  if (n != null && (!isFinite(n) || n < 0)) { ElMessage.warning('请输入有效售价'); await load(); return }
  const payload: SalePricePayload = { hp_id: r.product.id, site: r.site, platform_price: n, free_ship: r.free_ship, freight: r.free_ship ? null : num(r.freight) || null, ad_rate: num(r.ad_rate) || null, return_rate: num(r.return_rate) || null }
  await saveHpSalePrice(payload)
  ElMessage.success('平台销售价已保存')
  await load()
}
const setHpFreeShip = async (r: PricingRow, ev: Event) => {
  const isFree = (ev.target as HTMLSelectElement).value === '是'
  const payload: SalePricePayload = { hp_id: r.product.id, site: r.site, platform_price: num(r.platform_price) || null, free_ship: isFree, freight: isFree ? null : num(r.freight) || null, ad_rate: num(r.ad_rate) || null, return_rate: num(r.return_rate) || null }
  await saveHpSalePrice(payload)
  ElMessage.success('免运费状态已保存')
  await load()
}
const setHpFreight = async (r: PricingRow, ev: Event) => {
  const val = (ev.target as HTMLInputElement).value
  const payload: SalePricePayload = { hp_id: r.product.id, site: r.site, platform_price: num(r.platform_price) || null, free_ship: r.free_ship, freight: val === '' ? null : Number(val), ad_rate: num(r.ad_rate) || null, return_rate: num(r.return_rate) || null }
  await saveHpSalePrice(payload)
  ElMessage.success('运费已保存')
  await load()
}
const setRate = async (r: PricingRow, key: 'ad_rate' | 'return_rate', ev: Event) => {
  const val = (ev.target as HTMLInputElement).value
  if (val !== '' && (!isFinite(Number(val)) || Number(val) < 0 || Number(val) > 100)) {
    ElMessage.warning('比率请输入 0~100 的数字'); await load(); return
  }
  const n = val === '' ? null : Number(val)
  const payload: SalePricePayload = {
    hp_id: r.product.id, site: r.site, platform_price: num(r.platform_price) || null,
    free_ship: r.free_ship, freight: r.free_ship ? null : num(r.freight) || null,
    ad_rate: key === 'ad_rate' ? n : (num(r.ad_rate) || null),
    return_rate: key === 'return_rate' ? n : (num(r.return_rate) || null),
  }
  await saveHpSalePrice(payload)
  ElMessage.success((key === 'ad_rate' ? '广告费比率' : '退货比例') + '已保存')
  await load()
}
const setCompFreeShip = async (r: PricingRow, c: PricingCompetitor, ev: Event) => {
  const isFree = (ev.target as HTMLSelectElement).value === '是'
  const payload: FreeShipPayload = { asin: c.asin, site: r.site, free_ship: isFree, freight: isFree ? null : num(c.freight) || null }
  await saveHpFreeShip(payload)
  ElMessage.success('竞品免运费状态已保存')
  await load()
}
const setCompFreight = async (r: PricingRow, c: PricingCompetitor, ev: Event) => {
  const val = (ev.target as HTMLInputElement).value
  const payload: FreeShipPayload = { asin: c.asin, site: r.site, free_ship: c.free_ship, freight: val === '' ? null : Number(val) }
  await saveHpFreeShip(payload)
  ElMessage.success('竞品运费已保存')
  await load()
}

onMounted(async () => {
  await load()
  // 从商品查询「加入定价」跳转来时，自动展开对应系列的行
  const series = route.query.series
  if (typeof series === 'string' && series) {
    const hit = rows.value.find(r => r.series_name === series)
    if (hit && hit.competitors.length) {
      expanded.value = new Set([hit.product.id])
      ElMessage.success(`已定位到「${series}」定价行并展开 ${hit.competitors.length} 条竞品`)
    } else if (hit) {
      ElMessage.info(`已定位到「${series}」定价行（该系列暂无匹配竞品）`)
    }
  }
})
</script>

<style scoped>
.pricing-page { padding: 14px; background: #f5f7fa; min-height: 100%; }
.demo-banner { background: #fff; border: 1px solid #e4e7ed; border-radius: 4px; padding: 14px 16px; margin-bottom: 12px; }
.demo-banner h2 { margin: 0 0 8px; font-size: 18px; color: #303133; }
.demo-banner .tip { font-size: 12px; color: #606266; line-height: 1.8; }
.demo-banner .rule { display: inline-block; margin-top: 8px; font-size: 11px; color: #909399; background: #f4f4f5; padding: 4px 10px; border-radius: 3px; }
.toolbar { display: flex; gap: 10px; align-items: center; margin-bottom: 12px; }
.toolbar-hint { font-size: 12px; color: #909399; margin-left: 8px; }
.table-wrap { background: #fff; border: 1px solid #e4e7ed; border-radius: 4px; overflow: auto; }
table.wide { border-collapse: collapse; width: 100%; font-size: 12px; }
table.wide th { background: #f5f7fa; color: #606266; font-weight: 600; padding: 9px 8px; border-bottom: 1px solid #e4e7ed; border-right: 1px solid #ebeef5; text-align: center; white-space: nowrap; position: sticky; top: 0; z-index: 2; }
table.wide td { padding: 8px; border-bottom: 1px solid #ebeef5; border-right: 1px solid #f2f4f7; text-align: center; color: #606266; vertical-align: middle; }
table.wide tbody tr.hp-row:hover { background: #f5faff; }
.sub-h { display: block; font-size: 10px; color: #a0a4ab; font-weight: 400; }
.mono { font-family: Consolas, monospace; color: #303133; }
.series-cell { font-weight: 600; color: #303133; }
.series-img-cell { text-align: center; }
.series-img { width: 52px; height: 40px; object-fit: cover; border: 1px solid #e4e7ed; border-radius: 3px; cursor: zoom-in; display: block; margin: 0 auto; }
.series-img:hover { border-color: #409eff; box-shadow: 0 0 0 2px rgba(64,158,255,.15); }
.series-img-none { color: #c0c4cc; }
.series-img-preview { text-align: center; }
.series-img-preview img { max-width: 100%; max-height: 60vh; border: 1px solid #e4e7ed; border-radius: 4px; }
.name-cell { text-align: left; color: #303133; }
.dim-cell { text-align: left; font-size: 11px; line-height: 1.6; }
.dim-cell b { color: #909399; font-weight: 600; }
.tag { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; }
.tag.blue { background: #ecf5ff; color: #409eff; }
.tag.gray { background: #f4f4f5; color: #909399; }
.tag.green { background: #f0f9eb; color: #67c23a; }
.tag.red { background: #fef0f0; color: #f56c6c; }
.tag.purple { background: #f4ecff; color: #9b59b6; }
.fold-arrow { display: inline-block; width: 16px; color: #409eff; cursor: pointer; font-size: 14px; }
.fold-arrow.muted { color: #c0c4cc; cursor: default; }
.cell-price { width: 88px; height: 26px; border: 1px solid #dcdfe6; border-radius: 3px; padding: 0 6px; font-size: 12px; font-family: Consolas, monospace; color: #303133; text-align: right; background: transparent; }
.cell-price::placeholder { color: #c0c4cc; }
.cell-price:focus { border-color: #409eff; outline: none; background: transparent; }
.cell-price.fs-fr { width: 74px; }
.cell-price.rate-inp { width: 72px; }
.fs-sel { width: 66px; height: 26px; border: 1px solid #dcdfe6; border-radius: 3px; font-size: 12px; background: #fff; }
.fs-yes { color: #67c23a; } .fs-no { color: #f56c6c; }
.price-box { display: inline-block; text-align: left; line-height: 1.7; }
.price-box .ln { font-size: 11px; white-space: nowrap; display: block; }
.price-box .lb { display: inline-block; width: 26px; font-weight: 600; }
.price-box .lb.peak { color: #f56c6c; } .price-box .lb.off { color: #409eff; } .price-box .lb.wf { color: #e6a23c; }
.price-box .vl { font-family: Consolas, monospace; color: #303133; }
.price-box .vl.empty { color: #c0c4cc; }
.profit-box { display: inline-block; text-align: left; line-height: 1.7; }
.profit-box .ln { font-size: 11px; white-space: nowrap; display: block; }
.profit-box.newbie-box { background: #fffaf0; border-radius: 3px; padding: 2px 4px; }
.profit-box .lb { display: inline-block; width: 26px; font-weight: 600; }
.profit-box .lb.peak { color: #f56c6c; } .profit-box .lb.off { color: #409eff; } .profit-box .lb.wf { color: #e6a23c; }
.profit-box .pv { font-family: Consolas, monospace; }
.profit-box .pv.empty { color: #c0c4cc; }
.diff-pos { color: #f56c6c; font-weight: 600; } .diff-neg { color: #67c23a; font-weight: 600; }
.pending { color: #c0c4cc; font-size: 11px; }
.comm-cell { display: inline-block; line-height: 1.5; }
.comm-cell .comm-v { font-family: Consolas, monospace; font-weight: 600; color: #303133; }
.comm-cell .comm-f { display: block; font-size: 10px; color: #909399; white-space: nowrap; }
.comm-cell .comm-q { display: inline-block; width: 13px; height: 13px; line-height: 13px; text-align: center; margin-left: 4px;
  border: 1px solid #dcdfe6; border-radius: 50%; color: #909399; font-size: 10px; font-weight: 600; cursor: help; vertical-align: middle; }
.comm-cell .comm-q:hover { color: #409eff; border-color: #409eff; }
.cmp-cell { text-align: left; font-size: 11px; }
.cmp-cell .cmp-top { color: #606266; }
.cmp-cell .cmp-link { color: #409eff; cursor: pointer; margin-left: 6px; }
.cmp-cell .cmp-range { color: #e6a23c; margin-top: 2px; }
.cmp-cell .cmp-none { color: #c0c4cc; }
.cmp-sub-row > td { background: #f0f7ff; padding: 10px 14px; }
.sub-inner { text-align: left; }
.sub-hint { font-size: 11px; color: #606266; margin-bottom: 7px; }
.sub-hint b { color: #409eff; }
.sub-hint .muted { color: #a0a4ab; margin-left: 10px; }
table.cmp-table { border-collapse: collapse; width: 100%; font-size: 11px; background: #fff; }
table.cmp-table th { background: #e8f2ff; color: #1f4e79; padding: 7px 6px; border: 1px solid #d6e6ff; text-align: center; white-space: nowrap; }
table.cmp-table td { padding: 6px; border: 1px solid #ebeef5; text-align: center; color: #606266; }
.asin { color: #409eff; text-decoration: none; font-family: Consolas, monospace; }
.empty-row { padding: 30px; color: #909399; }
</style>
