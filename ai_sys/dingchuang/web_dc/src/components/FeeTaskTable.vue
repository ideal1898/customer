<template>
  <div class="fee-task">
    <div class="fee-task__bar">
      <el-select v-model="site" placeholder="全部站点" clearable style="width: 150px" @change="reload">
        <el-option v-for="item in siteOptions" :key="item" :label="item" :value="item" />
      </el-select>

      <el-input
        v-model="keyword"
        placeholder="ASIN"
        clearable
        style="width: 200px"
        @keyup.enter="reload"
        @clear="reload"
      />

      <span class="fee-task__spacer" />

      <el-button
        v-if="showRetryAll"
        type="warning"
        plain
        :disabled="!summary.failed"
        :loading="retrying"
        @click="retryAll"
      >
        失败全部重试（{{ summary.failed }}）
      </el-button>
      <el-button :loading="loading" @click="refresh">刷新</el-button>
    </div>

    <el-table
      v-loading="loading"
      :data="rows"
      row-key="id"
      border
      stripe
      height="calc(100vh - 430px)"
      :empty-text="emptyText"
    >
      <el-table-column prop="site" label="站点" width="72" />
      <el-table-column label="ASIN" width="130">
        <template #default="{ row }">
          <el-link
            v-if="asinHref(row)"
            :href="asinHref(row)"
            target="_blank"
            rel="noopener"
            type="primary"
            class="fee-task__asin"
          >
            {{ row.asin }}
          </el-link>
          <span v-else class="fee-task__asin">{{ row.asin }}</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="132">
        <template #default="{ row }">
          <el-tag :type="taskTagType(row.status)" size="small" effect="plain">
            {{ taskStatusLabel(row.status) }}
          </el-tag>
          <el-tag v-if="row.source === 'force'" type="danger" size="small" class="fee-task__force">
            强制
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="来源" width="110">
        <template #default="{ row }">{{ sourceLabel(row.source) }}</template>
      </el-table-column>
      <el-table-column prop="attempts" label="尝试" width="70" align="right" />
      <el-table-column label="失败原因" min-width="220">
        <template #default="{ row }">
          <span :class="{ 'fee-task__fail': row.fail_reason }">{{ row.fail_reason || '—' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="批次" width="180">
        <template #default="{ row }">
          <span class="fee-task__batch">{{ row.batch_id || '—' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="入队时间" width="150">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="完成时间" width="150">
        <template #default="{ row }">{{ formatTime(row.finished_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <el-button v-if="row.quote_id" link type="primary" size="small" @click="emit('view-quote', row)">
            查看费用
          </el-button>
          <el-button v-if="row.status === 'failed'" link type="warning" size="small" @click="retryOne(row)">
            重试
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="fee-task__foot">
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
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  getFeeTaskSummary,
  listFeeTasks,
  retryFeeTasks,
  taskStatusLabel,
  type AmzFeeTask,
  type AmzFeeTaskSummary,
} from '@/api/amazonFeeTask'
import { SPR_MARKETS } from '@/api/toolData'

const props = defineProps<{
  /** 传了 status 就固定只看这些状态（可逗号分隔多个），例如 failed / pending,running */
  status?: string
  showRetryAll?: boolean
  emptyText?: string
}>()

/** 采集队列 ASIN → 对应站点亚马逊商品页；未知站点降级为纯文本 */
function asinHref(row: { site: string; asin: string }): string {
  const domain = SPR_MARKETS.find((m) => m.code === String(row.site || '').toUpperCase())?.domain
  return domain && row.asin ? `https://www.${domain}/dp/${row.asin}` : ''
}

const emit = defineEmits<{
  (e: 'view-quote', row: AmzFeeTask): void
  (e: 'changed'): void
}>()

const loading = ref(false)
const retrying = ref(false)
const rows = ref<AmzFeeTask[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const site = ref('')
const keyword = ref('')
const summary = ref<AmzFeeTaskSummary>({ pending: 0, running: 0, done: 0, failed: 0, sites: [] })

const siteOptions = computed(() => summary.value.sites.map((item) => item.site))

const emptyText = computed(() => {
  if (props.emptyText) return props.emptyText
  if (site.value || keyword.value) return '没有符合条件的任务'
  return props.status === 'failed'
    ? '没有失败的任务'
    : '队列是空的：去「品类ASIN库」勾选 ASIN 后点「FBA费用采集」加入队列'
})

function formatTime(value?: string | null) {
  if (!value) return '—'
  const date = new Date(String(value).replace(' ', 'T'))
  if (Number.isNaN(date.getTime())) return String(value)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function taskTagType(status: string) {
  if (status === 'pending') return 'warning'
  if (status === 'running') return 'primary'
  if (status === 'done') return 'success'
  if (status === 'failed') return 'danger'
  return 'info'
}

const SOURCE_LABELS: Record<string, string> = {
  'competitor-library': '竞品库',
  manual: '手动',
  retry: '重试',
  force: '强制采集',
}

const sourceLabel = (code: string) => SOURCE_LABELS[code] || code || '—'

async function load() {
  loading.value = true
  try {
    const data = await listFeeTasks({
      status: props.status || undefined,
      site: site.value || undefined,
      keyword: keyword.value.trim() || undefined,
      page: page.value,
      page_size: pageSize.value,
    })
    rows.value = data.items || []
    total.value = data.total || 0
  } finally {
    loading.value = false
  }
}

async function loadSummary() {
  summary.value = await getFeeTaskSummary()
}

function reload() {
  page.value = 1
  load()
}

async function refresh() {
  await Promise.all([loadSummary(), load()])
  emit('changed')
}

async function retryAll() {
  try {
    await ElMessageBox.confirm(
      `把 ${summary.value.failed} 条失败任务重新放回待采集队列？`,
      '全部重试',
      { type: 'warning', confirmButtonText: '重排', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  retrying.value = true
  try {
    const res = await retryFeeTasks({ all_failed: true })
    ElMessage.success(res.message || `已重排 ${res.reset} 条`)
    await refresh()
  } finally {
    retrying.value = false
  }
}

async function retryOne(row: AmzFeeTask) {
  const res = await retryFeeTasks({ task_ids: [row.id] })
  ElMessage.success(res.message || '已重排')
  await refresh()
}

let pollTimer: number | undefined

function startPoll() {
  stopPoll()
  pollTimer = window.setInterval(() => {
    if (!summary.value.pending && !summary.value.running) return
    refresh()
  }, 8000)
}

function stopPoll() {
  if (pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = undefined
  }
}

onMounted(async () => {
  await Promise.all([loadSummary(), load()])
  startPoll()
})

onUnmounted(stopPoll)

defineExpose({ refresh })
</script>

<style scoped>
.fee-task {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.fee-task__bar {
  display: flex;
  align-items: center;
  gap: 8px;
}

.fee-task__spacer {
  flex: 1;
}

.fee-task__asin,
.fee-task__batch {
  font-family: var(--el-font-family-mono, ui-monospace, monospace);
  font-size: 12px;
}

.fee-task__force {
  margin-left: 6px;
}

.fee-task__fail {
  color: var(--el-color-danger);
}

.fee-task__foot {
  display: flex;
  justify-content: flex-end;
}
</style>
