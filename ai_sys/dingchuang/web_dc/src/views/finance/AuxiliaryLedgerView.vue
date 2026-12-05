<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">辅助核算账簿</span>
        <div class="card-header__actions">
          <el-button :loading="loading" @click="load">刷新</el-button>
          <el-button type="primary" :disabled="!rows.length" @click="exportCsv">导出明细</el-button>
        </div>
      </div>
    </template>

    <el-alert
      type="info"
      :closable="false"
      show-icon
      style="margin-bottom: 12px"
      title="辅助核算维度由会计科目设置决定；凭证按档案选值后结构化入账，可按维度 + 具体档案 + 期间查询明细与余额。"
    />

    <div class="filters">
      <div class="filter-item">
        <label>辅助核算维度</label>
        <el-select v-model="dimension" placeholder="请选择维度" style="width: 100%" @change="onDimChange">
          <el-option v-for="d in dimensions" :key="d.code" :label="d.name" :value="d.code" />
        </el-select>
      </div>
      <div class="filter-item">
        <label>具体档案</label>
        <el-select v-model="refId" filterable clearable placeholder="全部档案" style="width: 100%">
          <el-option v-for="a in archives" :key="a.id" :label="`${a.code} ${a.name}`" :value="a.id" />
        </el-select>
      </div>
      <div class="filter-item">
        <label>期间</label>
        <el-date-picker v-model="range" type="daterange" value-format="YYYY-MM-DD" range-separator="至"
          start-placeholder="开始日期" end-placeholder="结束日期" style="width: 100%" />
      </div>
      <div class="filter-item">
        <label>科目（模糊）</label>
        <el-input v-model="subject" clearable placeholder="如 1122 或 应收账款" />
      </div>
      <el-button type="primary" style="align-self: flex-end" @click="load">查询</el-button>
    </div>

    <el-table v-loading="loading" :data="rowsWithBalance" stripe border size="small" style="margin-top: 14px">
      <el-table-column prop="voucher_date" label="日期" width="110" />
      <el-table-column prop="voucher_no" label="凭证号" width="170" />
      <el-table-column prop="subject" label="科目" min-width="220" show-overflow-tooltip />
      <el-table-column prop="summary" label="摘要" min-width="180" show-overflow-tooltip />
      <el-table-column label="辅助核算" min-width="220">
        <template #default="{ row }">
          <el-tag size="small" type="info">{{ dimName(row.dimension_code) }}</el-tag>
          <span style="margin-left: 6px">{{ row.ref_code }} {{ row.ref_name }}</span>
        </template>
      </el-table-column>
      <el-table-column label="方向" width="70" align="center">
        <template #default="{ row }">
          <el-tag :type="row.direction === 'debit' ? 'success' : 'danger'" size="small">
            {{ row.direction === 'debit' ? '借' : '贷' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="金额" width="130" align="right">
        <template #default="{ row }">{{ money(row.amount) }}</template>
      </el-table-column>
      <el-table-column label="余额" width="130" align="right">
        <template #default="{ row }">{{ money(row.balance) }}</template>
      </el-table-column>
    </el-table>

    <div class="summary-title">按档案汇总（当前查询结果）</div>
    <el-table :data="summaries" stripe border size="small">
      <el-table-column prop="code" label="档案编码" width="140" />
      <el-table-column prop="name" label="档案名称" min-width="240" />
      <el-table-column label="借方合计" width="150" align="right">
        <template #default="{ row }">{{ money(row.debit) }}</template>
      </el-table-column>
      <el-table-column label="贷方合计" width="150" align="right">
        <template #default="{ row }">{{ money(row.credit) }}</template>
      </el-table-column>
      <el-table-column label="余额" width="150" align="right">
        <template #default="{ row }">{{ money(row.debit - row.credit) }}</template>
      </el-table-column>
    </el-table>
    <div v-if="!rows.length && !loading" class="empty-tip">当前筛选条件下没有辅助核算分录</div>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { listDimensions, searchAuxArchives, type AuxiliaryDimension, type AuxArchive } from '@/api/accounting'
import { listAuxiliaryLedger, type AuxiliaryLedgerRow } from '@/api/finance_v2'

const loading = ref(false)
const dimensions = ref<AuxiliaryDimension[]>([])
const archives = ref<AuxArchive[]>([])
const dimension = ref('')
const refId = ref<number | null>(null)
const range = ref<[string, string] | null>(null)
const subject = ref('')
const rows = ref<AuxiliaryLedgerRow[]>([])

const money = (n: unknown) =>
  Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const dimName = (code: string) => dimensions.value.find(d => d.code === code)?.name || code

const rowsWithBalance = computed(() => {
  const bal = new Map<number, number>()
  return rows.value.map(r => {
    const next = (bal.get(r.ref_id) || 0) + (r.direction === 'debit' ? r.amount : -r.amount)
    bal.set(r.ref_id, next)
    return { ...r, balance: next }
  })
})

const summaries = computed(() => {
  const map = new Map<number, { code: string; name: string; debit: number; credit: number }>()
  for (const r of rows.value) {
    const item = map.get(r.ref_id) || { code: r.ref_code, name: r.ref_name, debit: 0, credit: 0 }
    if (r.direction === 'debit') item.debit += r.amount
    else item.credit += r.amount
    map.set(r.ref_id, item)
  }
  return [...map.values()]
})

const loadArchives = async () => {
  if (!dimension.value) { archives.value = []; return }
  archives.value = await searchAuxArchives(dimension.value, '', 100)
}

const onDimChange = () => {
  refId.value = null
  loadArchives()
  rows.value = []
}

const load = async () => {
  if (!dimension.value) return ElMessage.warning('请先选择辅助核算维度')
  loading.value = true
  try {
    rows.value = await listAuxiliaryLedger({
      dimension_code: dimension.value,
      ref_id: refId.value || undefined,
      date_from: range.value?.[0],
      date_to: range.value?.[1],
      subject: subject.value.trim() || undefined,
    })
  } finally {
    loading.value = false
  }
}

const exportCsv = () => {
  const quote = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`
  const lines = [['日期', '凭证号', '科目', '摘要', '辅助核算', '档案', '方向', '金额', '余额'].map(quote).join(',')]
  for (const r of rowsWithBalance.value) {
    lines.push([
      r.voucher_date, r.voucher_no, r.subject, r.summary,
      dimName(r.dimension_code), `${r.ref_code} ${r.ref_name}`,
      r.direction === 'debit' ? '借' : '贷', r.amount, r.balance,
    ].map(quote).join(','))
  }
  const blob = new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv;charset=utf-8' })
  const url = window.URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `辅助核算明细_${dimension.value}_${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  window.URL.revokeObjectURL(url)
}

onMounted(async () => {
  dimensions.value = await listDimensions({ is_active: true })
  if (dimensions.value.length) {
    dimension.value = dimensions.value[0].code
    await loadArchives()
    await load()
  }
})
</script>

<style scoped>
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-weight: 600; }
.card-header__actions { display: flex; gap: 8px; }
.filters { display: flex; gap: 12px; align-items: flex-end; flex-wrap: wrap; }
.filter-item { width: 210px; }
.filter-item label { display: block; font-size: 12px; color: #606266; margin-bottom: 6px; }
.summary-title { font-weight: 600; margin: 18px 0 8px; }
.empty-tip { text-align: center; color: #909399; padding: 20px; font-size: 13px; }
</style>
