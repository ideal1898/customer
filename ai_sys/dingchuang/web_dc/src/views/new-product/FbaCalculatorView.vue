<template>
  <div class="fba-page">
    <header class="fba-head">
      <div class="fba-head__main">
        <h2 class="fba-head__title">FBA 计算器</h2>
        <p class="fba-head__desc">
          数据来自亚马逊后台「收益计算器」，只收亚马逊物流（FBA）费用。尺寸长宽高与重量按页面原值存，
          单位即页面单位，不做换算。
        </p>
      </div>
      <div class="fba-head__stats">
        <span>记录 <b>{{ total }}</b></span>
        <span>站点 <b>{{ sites.length }}</b></span>
        <span v-if="latestAt">最近抓取 <b>{{ formatTime(latestAt) }}</b></span>
        <span :class="{ 'is-warn': taskSummary.pending > 0 }">
          待采集 <b>{{ taskSummary.pending }}</b>
        </span>
        <span v-if="rows.length">本页今日 <b>{{ todayCaptured }}/{{ rows.length }}</b></span>
      </div>
    </header>

    <el-tabs v-model="activeTab" class="fba-tabs" @tab-change="onTabChange">
      <!-- 已采集费用 -->
      <el-tab-pane name="quotes">
        <template #label>
          <span>已采集费用</span>
        </template>

        <div class="fba-toolbar">
          <el-select
            v-model="site"
            placeholder="全部站点"
            clearable
            style="width: 150px"
            @change="reload"
          >
            <el-option
              v-for="item in sites"
              :key="item.site"
              :label="`${item.site}（${item.count}）`"
              :value="item.site"
            />
          </el-select>

          <el-input
            v-model="keyword"
            placeholder="ASIN / MSKU / FNSKU / 标题"
            clearable
            style="width: 240px"
            @keyup.enter="reload"
            @clear="reload"
          />

          <el-select
            v-model="season"
            placeholder="全部季节"
            clearable
            style="width: 140px"
            @change="reload"
          >
            <el-option label="淡季 1-9月" value="nonPeak" />
            <el-option label="旺季 10-12月" value="peak" />
          </el-select>

          <el-date-picker
            v-model="dateRange"
            type="daterange"
            value-format="YYYY-MM-DD"
            start-placeholder="抓取起"
            end-placeholder="抓取止"
            style="width: 250px"
            @change="reload"
          />

          <el-select
            v-model="todayFilter"
            placeholder="今日采集"
            clearable
            style="width: 150px"
            @change="reload"
          >
            <el-option label="今日已采集" value="today" />
            <el-option label="今日未采集" value="untoday" />
          </el-select>

          <span class="fba-toolbar__spacer" />

          <el-button :loading="loading" @click="reload">刷新</el-button>
        </div>

        <el-table
          v-loading="loading"
          :data="rows"
          row-key="id"
          border
          stripe
          height="calc(100vh - 356px)"
          :empty-text="emptyText"
        >
          <el-table-column type="expand">
            <template #default="{ row }">
              <div class="fba-expand">
                <div class="fba-expand__meta">
                  <div><span>规格指纹</span><b>{{ row.dim_key }}</b></div>
                  <div><span>亚马逊分类</span><b>{{ row.product_group || '—' }}</b></div>
                  <div><span>配送计划</span><b>{{ row.program }}</b></div>
                  <div><span>发货类型</span><b>{{ row.fulfillment_type === 'FBM' ? 'FBM 自发货' : 'FBA 亚马逊物流' }}</b></div>
                  <div><span>首次抓取</span><b>{{ formatTime(row.first_captured_at) }}</b></div>
                  <div><span>关联产品</span><b>{{ row.product_id ? `#${row.product_id}` : '未关联' }}</b></div>
                  <div><span>售价</span><b>{{ money(row.item_price, row.currency) }}</b></div>
                </div>

                <!-- FBM 专用：推荐报价详情卡片 -->
                <div v-if="row.fulfillment_type === 'FBM' && row.fbm_offer" class="fba-expand__fbm">
                  <div class="fba-expand__fbm-title">推荐报价详情（自发货展示数据，不参与 FBA 费用计算）</div>
                  <div class="fba-expand__meta">
                    <div><span>商品价格</span><b>{{ money(row.fbm_offer.item_price, row.fbm_offer.currency) }}</b></div>
                    <div><span>运费</span><b>{{ money(row.fbm_offer.shipping_fee, row.fbm_offer.currency) }}</b></div>
                    <div><span>发货地</span><b>{{ row.fbm_offer.ship_from || '—' }}</b></div>
                    <div><span>卖方</span><b>{{ row.fbm_offer.seller_name || '—' }}</b></div>
                    <div><span>采集时间</span><b>{{ formatTime(row.fbm_offer.captured_at) }}</b></div>
                  </div>
                </div>

                <el-table v-if="row.fulfillment_type !== 'FBM'" :data="row.items" size="small" border class="fba-expand__table">
                  <el-table-column label="费用项" min-width="150">
                    <template #default="scope">{{ feeLabel(scope.row.fee_code) }}</template>
                  </el-table-column>
                  <el-table-column prop="fee_code" label="代码" width="140" />
                  <el-table-column label="金额" width="140" align="right">
                    <template #default="scope">{{ money(scope.row.amount, scope.row.currency) }}</template>
                  </el-table-column>
                  <el-table-column label="页面旺季标记" width="130">
                    <template #default="scope">
                      {{ scope.row.is_peak === null ? '—' : scope.row.is_peak ? '旺季' : '淡季' }}
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </template>
          </el-table-column>

          <el-table-column prop="site" label="站点" width="72" fixed />
          <el-table-column prop="asin" label="ASIN" width="126" fixed>
            <template #default="{ row }">
              <el-link
                v-if="asinHref(row)"
                :href="asinHref(row)"
                target="_blank"
                rel="noopener"
                type="primary"
                class="fba-asin"
              >
                {{ row.asin }}
              </el-link>
              <span v-else class="fba-asin">{{ row.asin }}</span>
            </template>
          </el-table-column>
          <el-table-column label="MSKU / FNSKU" width="170">
            <template #default="{ row }">
              <div class="fba-sku">
                <span>{{ row.msku || '—' }}</span>
                <em v-if="row.fnsku">FNSKU {{ row.fnsku }}</em>
              </div>
            </template>
          </el-table-column>

          <el-table-column label="长" width="90" align="right">
            <template #default="{ row }">{{ plainNumber(row.length) }}</template>
          </el-table-column>
          <el-table-column label="宽" width="90" align="right">
            <template #default="{ row }">{{ plainNumber(row.width) }}</template>
          </el-table-column>
          <el-table-column label="高" width="90" align="right">
            <template #default="{ row }">{{ plainNumber(row.height) }}</template>
          </el-table-column>
          <el-table-column label="尺寸单位" width="120">
            <template #default="{ row }">{{ row.dim_unit }}</template>
          </el-table-column>
          <el-table-column label="重量" width="90" align="right">
            <template #default="{ row }">{{ plainNumber(row.weight) }}</template>
          </el-table-column>
          <el-table-column label="重量单位" width="110">
            <template #default="{ row }">{{ row.weight_unit }}</template>
          </el-table-column>

          <el-table-column label="售价" width="110" align="right">
            <template #default="{ row }">{{ money(row.item_price, row.currency) }}</template>
          </el-table-column>
          <el-table-column label="发货类型" width="110">
            <template #default="{ row }">
              <el-tag :type="row.fulfillment_type === 'FBM' ? 'success' : 'primary'" size="small" effect="plain">
                {{ row.fulfillment_type === 'FBM' ? 'FBM 自发货' : 'FBA 物流' }}
              </el-tag>
            </template>
          </el-table-column>

          <el-table-column label="季节" width="110">
            <template #default="{ row }">
              <el-tag v-if="row.season_code === 'single'" type="success" size="small" effect="plain">
                单档（FBM）
              </el-tag>
              <el-tag v-else :type="row.season_code === 'peak' ? 'warning' : 'info'" size="small" effect="plain">
                {{ row.season_code === 'peak' ? '旺季' : '淡季' }}
              </el-tag>
            </template>
          </el-table-column>

          <el-table-column label="佣金" width="100" align="right">
            <template #default="{ row }">{{ feeAmount(row, 'referral') }}</template>
          </el-table-column>
          <el-table-column label="配送费" width="100" align="right">
            <template #default="{ row }">{{ feeAmount(row, 'fulfillment') }}</template>
          </el-table-column>
          <el-table-column label="仓储费" width="100" align="right">
            <template #default="{ row }">{{ feeAmount(row, 'storage') }}</template>
          </el-table-column>
          <el-table-column label="费用合计" width="120" align="right">
            <template #default="{ row }">
              <b v-if="row.fulfillment_type !== 'FBM'" class="fba-total">{{ money(row.total_amount, row.currency) }}</b>
              <span v-else class="fba-muted">—（FBM 无 FBA 费用）</span>
            </template>
          </el-table-column>

          <el-table-column label="抓取时间" width="160">
            <template #default="{ row }">
              <el-tag v-if="isToday(row.last_captured_at)" type="success" size="small" effect="plain">
                今日 {{ timeOnly(row.last_captured_at) }}
              </el-tag>
              <span v-else class="fba-muted">{{ formatTime(row.last_captured_at) }}</span>
            </template>
          </el-table-column>

          <el-table-column label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <el-button
                :type="recollectButton(row).type"
                link
                size="small"
                :disabled="!recollectButton(row).enabled"
                :loading="recollecting === `${row.site}|${row.asin}`"
                @click="pushOne(row)"
              >
                {{ recollectButton(row).text }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="fba-foot">
          <el-pagination
            v-model:current-page="page"
            v-model:page-size="pageSize"
            :total="total"
            :page-sizes="[20, 50, 100]"
            layout="total, sizes, prev, pager, next"
            background
            @current-change="load"
            @size-change="reload"
          />
        </div>
      </el-tab-pane>

      <!-- 采集队列 -->
      <el-tab-pane name="queue" lazy>
        <template #label>
          <span>
            采集队列
            <el-badge
              v-if="taskSummary.pending + taskSummary.running"
              :value="taskSummary.pending + taskSummary.running"
              class="fba-tab-badge"
            />
          </span>
        </template>

        <FeeTaskTable
          ref="queueTable"
          status="pending,running"
          show-retry-all
          @view-quote="viewQuote"
          @changed="loadTaskSummary"
        />
      </el-tab-pane>

      <!-- 采集失败 -->
      <el-tab-pane name="failed" lazy>
        <template #label>
          <span>
            采集失败
            <el-badge v-if="taskSummary.failed" :value="taskSummary.failed" type="danger" class="fba-tab-badge" />
          </span>
        </template>

        <FeeTaskTable
          ref="failedTable"
          status="failed"
          show-retry-all
          @view-quote="viewQuote"
          @changed="loadTaskSummary"
        />
      </el-tab-pane>

    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  feeLabel,
  listAmzFeeQuotes,
  listAmzFeeSites,
  money,
  plainNumber,
  type AmzFeeQuote,
  type AmzFeeSiteStat,
} from '@/api/amazonFee'
import {
  createFeeTaskBatch,
  getFeeTaskSummary,
  recollectFeeTasks,
  type AmzFeeTask,
  type AmzFeeTaskSummary,
} from '@/api/amazonFeeTask'
import FeeTaskTable from '@/components/FeeTaskTable.vue'
import { SPR_MARKETS } from '@/api/toolData'

const route = useRoute()
const router = useRouter()

type TabName = 'quotes' | 'queue' | 'failed'

function tabFromQuery(value: unknown): TabName {
  return value === 'queue' || value === 'failed' ? value : 'quotes'
}

const activeTab = ref<TabName>(tabFromQuery(route.query.tab))

/* --- 已采集费用 --- */
const loading = ref(false)
const rows = ref<AmzFeeQuote[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

const sites = ref<AmzFeeSiteStat[]>([])
const site = ref('')
const keyword = ref('')
const season = ref('')
const dateRange = ref<[string, string] | null>(null)
const todayFilter = ref<'' | 'today' | 'untoday'>('')
const recollecting = ref('')

/** 已采集费用 ASIN → 对应站点亚马逊商品页；未知站点降级为纯文本 */
function asinHref(row: { site: string; asin: string }): string {
  const domain = SPR_MARKETS.find((m) => m.code === String(row.site || '').toUpperCase())?.domain
  return domain && row.asin ? `https://www.${domain}/dp/${row.asin}` : ''
}

const emptyText = computed(() =>
  site.value || keyword.value || season.value || dateRange.value || todayFilter.value
    ? '没有符合条件的记录'
    : '还没有试算记录：在亚马逊后台收益计算器页面点插件「抓取」即可写入',
)

const latestAt = computed(() => rows.value[0]?.last_captured_at || '')
const todayCaptured = computed(() => rows.value.filter((row) => isToday(row.last_captured_at)).length)

/* --- 队列统计：顶部与页签角标共用 --- */
const taskSummary = ref<AmzFeeTaskSummary>({ pending: 0, running: 0, done: 0, failed: 0, sites: [] })
const queueTable = ref<InstanceType<typeof FeeTaskTable> | null>(null)
const failedTable = ref<InstanceType<typeof FeeTaskTable> | null>(null)

function pad(n: number) {
  return String(n).padStart(2, '0')
}

function parseTime(value?: string | null) {
  if (!value) return null
  const date = new Date(String(value).replace(' ', 'T'))
  return Number.isNaN(date.getTime()) ? null : date
}

function formatTime(value?: string | null) {
  const date = parseTime(value)
  if (!date) return value ? String(value) : '—'
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function timeOnly(value?: string | null) {
  const date = parseTime(value)
  return date ? `${pad(date.getHours())}:${pad(date.getMinutes())}` : ''
}

/** 抓取时间是不是今天：决定按钮显示「加入采集」还是「强制再采」 */
function isToday(value?: string | null) {
  const date = parseTime(value)
  if (!date) return false
  const now = new Date()
  return (
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate()
  )
}

function feeAmount(row: AmzFeeQuote, code: string) {
  const item = (row.items || []).find((it) => it.fee_code === code)
  return item ? money(item.amount, item.currency || row.currency) : '—'
}

/**
 * 按钮四态：
 * 已排队 → 不可点；今天没采过 → 加入队列；今天采过 1 次 → 强制再采；已 2 次 → 锁死。
 */
function recollectButton(row: AmzFeeQuote): {
  text: string
  type: 'primary' | 'warning' | 'info'
  enabled: boolean
} {
  if (row.pending) return { text: '已排队', type: 'info', enabled: false }
  if (!isToday(row.last_captured_at)) return { text: '加入采集队列', type: 'primary', enabled: true }
  if ((row.today_capture_count || 0) < 2) return { text: '强制再采一次', type: 'warning', enabled: true }
  return { text: '今日已采满', type: 'info', enabled: false }
}

async function pushOne(row: AmzFeeQuote) {
  const button = recollectButton(row)
  if (!button.enabled) return

  const reused = isToday(row.last_captured_at)
  const used = row.today_capture_count || 0
  try {
    await ElMessageBox.confirm(
      reused
        ? `${row.site} ${row.asin} 今天已采集 ${used} 次，要再采集一次吗？同一自然日最多采集 2 次。`
        : `把 ${row.site} ${row.asin} 加入采集队列？`,
      reused ? '强制再采一次' : '加入采集队列',
      {
        type: reused ? 'warning' : 'info',
        confirmButtonText: reused ? '再采一次' : '加入队列',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  recollecting.value = `${row.site}|${row.asin}`
  try {
    const items = [{ site: row.site, asin: row.asin }]
    const res = reused ? await recollectFeeTasks(items) : await createFeeTaskBatch(items)
    if (res.created) {
      ElMessage.success(reused ? '已重新加入采集队列，插件领取后立即采集' : '已加入采集队列')
      await Promise.all([load(), loadTaskSummary()])
    } else {
      ElMessage.warning(res.skipped[0]?.reason || '未加入队列')
    }
  } finally {
    recollecting.value = ''
  }
}

async function load() {
  loading.value = true
  try {
    const data = await listAmzFeeQuotes({
      site: site.value || undefined,
      keyword: keyword.value.trim() || undefined,
      season_code: season.value || undefined,
      date_from: dateRange.value?.[0] ? `${dateRange.value[0]} 00:00:00` : undefined,
      date_to: dateRange.value?.[1] ? `${dateRange.value[1]} 23:59:59` : undefined,
      captured_today: todayFilter.value === 'today' ? true : todayFilter.value === 'untoday' ? false : undefined,
      page: page.value,
      page_size: pageSize.value,
    })
    rows.value = data.items || []
    total.value = data.total || 0
  } finally {
    loading.value = false
  }
}

async function loadSites() {
  sites.value = await listAmzFeeSites()
}

function reload() {
  page.value = 1
  load()
}

async function loadTaskSummary() {
  taskSummary.value = await getFeeTaskSummary()
}

function viewQuote(row: AmzFeeTask) {
  activeTab.value = 'quotes'
  router.replace({ query: {} })
  site.value = row.site
  season.value = ''
  dateRange.value = null
  todayFilter.value = ''
  keyword.value = row.asin
  page.value = 1
  load()
}

function onTabChange(name: string | number) {
  const tab = tabFromQuery(name)
  router.replace({ query: tab === 'quotes' ? {} : { tab } })
  if (tab === 'queue') queueTable.value?.refresh()
  if (tab === 'failed') failedTable.value?.refresh()
}

onMounted(() => {
  loadSites()
  load()
  loadTaskSummary()
})
</script>

<style scoped>
.fba-page {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
}

.fba-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 16px;
  background: #fff;
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
}

.fba-head__title {
  margin: 0;
  font-size: 16px;
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.fba-head__desc {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.fba-head__stats {
  display: flex;
  gap: 16px;
  flex-shrink: 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.fba-head__stats b {
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.fba-head__stats .is-warn b {
  color: var(--el-color-warning);
}

.fba-tabs {
  display: flex;
  flex-direction: column;
  min-height: 0;
  flex: 1;
}

.fba-tabs :deep(.el-tabs__header) {
  margin-bottom: 10px;
}

.fba-tabs :deep(.el-tabs__content) {
  flex: 1;
  min-height: 0;
}

.fba-tabs :deep(.el-tab-pane) {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.fba-tab-count {
  display: inline-block;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  margin-left: 4px;
  border-radius: 8px;
  background: var(--el-color-warning);
  color: #fff;
  font-size: 11px;
  font-weight: 500;
  line-height: 16px;
  text-align: center;
}

.fba-muted {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.fba-tab-badge {
  margin-left: 6px;
  vertical-align: middle;
}

.fba-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.fba-toolbar__spacer {
  flex: 1;
}

.fba-asin {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
}

.fba-sku {
  display: flex;
  flex-direction: column;
  line-height: 1.4;
}

.fba-sku em {
  font-style: normal;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.fba-total {
  font-weight: 500;
  color: var(--el-color-primary);
}

.fba-expand {
  padding: 8px 16px 12px;
}

.fba-expand__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 28px;
  margin-bottom: 10px;
  font-size: 12px;
}

.fba-expand__meta span {
  color: var(--el-text-color-secondary);
  margin-right: 6px;
}

.fba-expand__meta b {
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.fba-expand__table {
  max-width: 720px;
}

.fba-expand__fbm {
  border: 1px solid var(--el-border-color-lighter);
  background: var(--el-fill-color-lighter);
  border-radius: 6px;
  padding: 10px 12px;
  margin-bottom: 10px;
  max-width: 720px;
}

.fba-expand__fbm-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--el-color-success);
  margin-bottom: 8px;
}

.fba-foot {
  display: flex;
  justify-content: flex-end;
}

.fba-queue-tip {
  border-radius: 6px;
}

.fba-queue-stats {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.fba-queue-stat {
  display: flex;
  align-items: baseline;
  gap: 6px;
  padding: 6px 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  background: #fff;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.fba-queue-stat b {
  font-size: 16px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.fba-queue-stat b.is-pending {
  color: var(--el-color-warning);
}

.fba-queue-stat b.is-running {
  color: var(--el-color-primary);
}

.fba-queue-stat b.is-done {
  color: var(--el-color-success);
}

.fba-queue-stat b.is-failed {
  color: var(--el-color-danger);
}

.fba-queue-stat--sites {
  gap: 10px;
}

.fba-queue-stat--sites em {
  font-style: normal;
  color: var(--el-text-color-regular);
}

.fba-fail {
  color: var(--el-color-danger);
  font-size: 12px;
}

.fba-batch {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}
</style>
