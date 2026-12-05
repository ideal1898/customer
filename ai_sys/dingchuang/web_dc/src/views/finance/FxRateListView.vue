<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">汇率管理</span>
        <div class="card-header__actions">
          <el-radio-group v-model="base" size="default" @change="load">
            <el-radio-button value="USD">折美元</el-radio-button>
            <el-radio-button value="CNY">折人民币</el-radio-button>
          </el-radio-group>
          <el-date-picker
            v-model="rateDate"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="汇率日期"
            :clearable="false"
            style="width: 150px"
            @change="load"
          />
          <el-button type="primary" :loading="syncing" @click="handleSync">
            立即同步
          </el-button>
        </div>
      </div>
    </template>

    <el-alert type="info" :closable="false" show-icon class="fx-tip">
      <template #title>
        每天 <b>09:10</b> 与 <b>21:00</b>（北京时间）自动同步，覆盖亚马逊全部站点币种；
        周末与节假日源不更新时沿用上一交易日汇率；手工修正过的记录不会被自动同步覆盖。
        <span v-if="lastSync">
          最近同步：{{ lastSync.created_at }} ·
          <el-tag :type="syncTagType(lastSync.status)" size="small">
            {{ syncStatusLabel(lastSync.status) }}
          </el-tag>
          {{ lastSync.message }}
        </span>
        <span v-else>尚无同步记录，点「立即同步」拉取一次。</span>
      </template>
    </el-alert>

    <el-table v-loading="loading" :data="rows" stripe border>
      <el-table-column prop="currency" label="币种" width="90" />
      <el-table-column label="覆盖站点" min-width="200">
        <template #default="{ row }">
          {{ (row.markets || []).map(marketLabel).join('、') || '—' }}
        </template>
      </el-table-column>
      <el-table-column label="1 单位折美元" width="170" align="right">
        <template #default="{ row }">
          <span :class="{ 'fx-base': base === 'USD' }">
            {{ base === 'USD' ? 'USD ' : '' }}{{ formatRate(row.rate_to_usd) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="1 单位折人民币" width="170" align="right">
        <template #default="{ row }">
          <span :class="{ 'fx-base': base === 'CNY' }">
            {{ base === 'CNY' ? '¥ ' : '' }}{{ formatRate(row.rate_to_cny) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="1 万单位折算" width="200" align="right">
        <template #default="{ row }">
          {{ base === 'CNY' ? '¥' : 'USD' }}
          {{ formatAmount((base === 'CNY' ? row.rate_to_cny : row.rate_to_usd) * 10000) }}
        </template>
      </el-table-column>
      <el-table-column label="来源" width="170">
        <template #default="{ row }">
          <el-tag v-if="row.is_manual" type="warning" size="small">手工修正</el-tag>
          <el-tag v-else size="small">{{ row.source }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">修正</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-divider content-position="left">同步日志</el-divider>
    <el-table :data="logs" size="small" border>
      <el-table-column prop="created_at" label="时间" width="180" />
      <el-table-column prop="rate_date" label="汇率日期" width="120" />
      <el-table-column label="结果" width="100">
        <template #default="{ row }">
          <el-tag :type="syncTagType(row.status)" size="small">
            {{ syncStatusLabel(row.status) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="currency_count" label="币种数" width="90" align="right" />
      <el-table-column prop="source" label="来源" width="180" />
      <el-table-column prop="message" label="明细" min-width="260" show-overflow-tooltip />
    </el-table>

    <el-dialog v-model="dialogVisible" title="手工修正汇率" width="460px">
      <el-form label-width="110px">
        <el-form-item label="币种 / 日期">
          <span>{{ editing?.currency }} · {{ editing?.rate_date }}</span>
        </el-form-item>
        <el-form-item label="1 单位折人民币">
          <el-input-number
            v-model="form.rate_to_cny"
            :precision="6"
            :step="0.0001"
            :min="0.000001"
            controls-position="right"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="1 单位折美元">
          <el-input-number
            v-model="form.rate_to_usd"
            :precision="6"
            :step="0.0001"
            :min="0.000001"
            controls-position="right"
            style="width: 100%"
          />
          <div class="fx-hint">留空则按当天美元汇率自动反算</div>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="如：月度锁汇" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listFxRates,
  listFxSyncLogs,
  syncFxRates,
  updateFxRate,
  type FxRate,
  type FxSyncInfo,
} from '@/api/fx'

const MARKET_LABELS: Record<string, string> = {
  US: '美国',
  CA: '加拿大',
  MX: '墨西哥',
  BR: '巴西',
  UK: '英国',
  GB: '英国',
  DE: '德国',
  FR: '法国',
  IT: '意大利',
  ES: '西班牙',
  NL: '荷兰',
  BE: '比利时',
  SE: '瑞典',
  PL: '波兰',
  TR: '土耳其',
  AE: '阿联酋',
  SA: '沙特',
  EG: '埃及',
  JP: '日本',
  AU: '澳大利亚',
  SG: '新加坡',
  IN: '印度',
  ZA: '南非',
  CN: '中国',
}

const loading = ref(false)
const syncing = ref(false)
const saving = ref(false)
const base = ref<'USD' | 'CNY'>('USD')
const rateDate = ref<string>('')
const rows = ref<FxRate[]>([])
const logs = ref<FxSyncInfo[]>([])
const lastSync = ref<FxSyncInfo | null>(null)
const dialogVisible = ref(false)
const editing = ref<FxRate | null>(null)
const form = ref({ rate_to_cny: 0, rate_to_usd: 0, remark: '' })

function marketLabel(code: string) {
  return MARKET_LABELS[code] || code
}

function formatRate(value: number | string) {
  const num = Number(value)
  if (!Number.isFinite(num)) return '—'
  if (num >= 100) return num.toFixed(4)
  if (num >= 1) return num.toFixed(4)
  return num.toFixed(6)
}

function formatAmount(value: number) {
  return Number(value).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

function syncStatusLabel(status: string) {
  return { success: '成功', partial: '部分成功', failed: '失败' }[status] || status
}

function syncTagType(status: string) {
  return status === 'success' ? 'success' : status === 'partial' ? 'warning' : 'danger'
}

async function load() {
  loading.value = true
  try {
    const data = await listFxRates({
      rate_date: rateDate.value || undefined,
      base: base.value,
    })
    rows.value = data.rows || []
    lastSync.value = data.last_sync
    if (!rateDate.value && data.rate_date) rateDate.value = data.rate_date
    logs.value = await listFxSyncLogs(10)
  } finally {
    loading.value = false
  }
}

async function handleSync() {
  syncing.value = true
  try {
    const result = await syncFxRates()
    ElMessage.success(
      `同步完成：${result.count} 个币种${result.kept_manual ? `，保留手工 ${result.kept_manual} 个` : ''}`,
    )
    rateDate.value = result.rate_date
    await load()
  } catch (error) {
    const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    ElMessage.error(detail || '同步失败，请稍后重试')
  } finally {
    syncing.value = false
  }
}

function openEdit(row: FxRate) {
  editing.value = row
  form.value = {
    rate_to_cny: Number(row.rate_to_cny),
    rate_to_usd: Number(row.rate_to_usd),
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

async function handleSave() {
  if (!editing.value) return
  saving.value = true
  try {
    await updateFxRate(editing.value.id, {
      rate_to_cny: form.value.rate_to_cny,
      rate_to_usd: form.value.rate_to_usd || undefined,
      remark: form.value.remark.trim() || null,
    })
    ElMessage.success('已修正，该记录后续自动同步不会覆盖')
    dialogVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.card-header__title {
  font-size: 15px;
  font-weight: 600;
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.fx-tip {
  margin-bottom: 12px;
}

.fx-tip :deep(.el-alert__title) {
  line-height: 1.7;
  font-size: 13px;
}

.fx-base {
  font-weight: 600;
  color: var(--el-color-primary);
}

.fx-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.6;
}
</style>
