<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">进销存报表</span>
        <div class="card-header__actions">
          <el-select
            v-model="warehouseId"
            placeholder="全部仓库"
            clearable
            style="width: 160px"
            @change="load"
          >
            <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
          </el-select>
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            value-format="YYYY-MM-DD"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            :shortcuts="shortcuts"
            style="width: 260px"
            @change="load"
          />
          <el-input
            v-model="keyword"
            placeholder="产品编码 / 名称 / 批次号"
            clearable
            style="width: 200px"
            @keyup.enter="load"
            @clear="load"
          />
          <el-button type="primary" @click="load">查询</el-button>
          <el-button :loading="exporting" @click="handleExport">导出 Excel</el-button>
        </div>
      </div>
    </template>

    <div class="summary">
      <div class="summary__item">
        <span class="summary__label">期初库存</span>
        <span class="summary__value">{{ formatQty(summary.opening_qty) }}</span>
      </div>
      <div class="summary__item">
        <span class="summary__label">期间入库</span>
        <span class="summary__value summary__value--in">{{ formatQty(summary.in_qty) }}</span>
      </div>
      <div class="summary__item">
        <span class="summary__label">期间出库</span>
        <span class="summary__value summary__value--out">{{ formatQty(summary.out_qty) }}</span>
      </div>
      <div class="summary__item">
        <span class="summary__label">期末库存</span>
        <span class="summary__value">{{ formatQty(summary.closing_qty) }}</span>
      </div>
      <div class="summary__item">
        <span class="summary__label">当前结存</span>
        <span class="summary__value">{{ formatQty(summary.current_qty) }}</span>
      </div>
      <div class="summary__tip">口径：期初 + 入库 − 出库 = 期末（按流水统计，含作废反冲）</div>
    </div>

    <div class="toolbar">
      <el-switch v-model="onlyInStock" active-text="只看有结存" @change="load" />
      <span class="toolbar__summary">共 {{ rows.length }} 行</span>
      <el-alert
        v-if="diffCount > 0"
        :title="`${diffCount} 行期末与当前结存不一致，通常是所选期间未覆盖全部流水，或期间内有作废反冲`"
        type="warning"
        :closable="false"
        show-icon
        class="toolbar__alert"
      />
    </div>

    <el-table
      v-loading="loading"
      :data="rows"
      stripe
      border
      show-summary
      :summary-method="summaryMethod"
      row-key="rowKey"
    >
      <el-table-column type="expand" width="32">
        <template #default="{ row }">
          <div class="detail">
            <div class="detail__block">
              <div class="detail__title">入库构成</div>
              <el-table :data="detailRows(row, 'in')" size="small" border>
                <el-table-column prop="label" label="入库类型" min-width="140" />
                <el-table-column prop="value" label="数量" width="140" align="right" />
              </el-table>
            </div>
            <div class="detail__block">
              <div class="detail__title">出库构成</div>
              <el-table :data="detailRows(row, 'out')" size="small" border>
                <el-table-column prop="label" label="出库类型" min-width="140" />
                <el-table-column prop="value" label="数量" width="140" align="right" />
              </el-table>
            </div>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="warehouse_name" label="仓库" min-width="110" />
      <el-table-column prop="product_code" label="产品编码" width="120" />
      <el-table-column prop="product_name" label="产品名称" min-width="200" show-overflow-tooltip />
      <el-table-column label="批次号" width="100">
        <template #default="{ row }">{{ row.batch_no || '无批次' }}</template>
      </el-table-column>
      <el-table-column prop="opening_qty" label="期初" width="88" align="right" sortable>
        <template #default="{ row }">{{ formatQty(row.opening_qty) }}</template>
      </el-table-column>
      <el-table-column prop="in_qty" label="入库" width="88" align="right" sortable>
        <template #default="{ row }">
          <span class="qty-in">{{ formatQty(row.in_qty) }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="out_qty" label="出库" width="88" align="right" sortable>
        <template #default="{ row }">
          <span class="qty-out">{{ formatQty(row.out_qty) }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="closing_qty" label="期末" width="88" align="right" sortable>
        <template #default="{ row }">
          <strong>{{ formatQty(row.closing_qty) }}</strong>
        </template>
      </el-table-column>
      <el-table-column prop="current_qty" label="当前结存" width="120" align="right" sortable>
        <template #default="{ row }">
          <span :class="{ 'qty-diff': hasDiff(row) }">{{ formatQty(row.current_qty) }}</span>
          <el-tooltip
            v-if="hasDiff(row)"
            content="期末与当前结存不一致：所选期间可能未覆盖全部流水，或期间内有作废反冲"
          >
            <el-icon class="diff-icon"><WarningFilled /></el-icon>
          </el-tooltip>
        </template>
      </el-table-column>
    </el-table>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { WarningFilled } from '@element-plus/icons-vue'
import {
  MOVEMENT_TYPE_LABELS,
  exportStockReport,
  getStockReport,
  listWarehouses,
  type StockReportRow,
  type StockReportSummary,
  type Warehouse,
} from '@/api/warehouse'

const warehouses = ref<Warehouse[]>([])
const warehouseId = ref<number | ''>('')
const keyword = ref('')
const onlyInStock = ref(false)
const loading = ref(false)
const exporting = ref(false)

const today = new Date()
const pad = (n: number) => String(n).padStart(2, '0')
const toDateStr = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const monthStart = new Date(today.getFullYear(), today.getMonth(), 1)
const dateRange = ref<[string, string]>([toDateStr(monthStart), toDateStr(today)])

const rows = ref<StockReportRow[]>([])
const summary = ref<StockReportSummary>({
  opening_qty: 0,
  in_qty: 0,
  out_qty: 0,
  closing_qty: 0,
  current_qty: 0,
})

const shortcuts = [
  {
    text: '本月',
    value: () => [monthStart, today],
  },
  {
    text: '上月',
    value: () => {
      const start = new Date(today.getFullYear(), today.getMonth() - 1, 1)
      const end = new Date(today.getFullYear(), today.getMonth(), 0)
      return [start, end]
    },
  },
  {
    text: '近 30 天',
    value: () => {
      const start = new Date(today)
      start.setDate(start.getDate() - 29)
      return [start, today]
    },
  },
]

const num = (value: number | string | null | undefined) => Number(value ?? 0) || 0
const formatQty = (value: number | string | null | undefined) => {
  const n = num(value)
  return n.toLocaleString('zh-CN', { maximumFractionDigits: 3 })
}

const hasDiff = (row: StockReportRow) => Math.abs(num(row.closing_qty) - num(row.current_qty)) > 0.0005
const diffCount = computed(() => rows.value.filter((row) => hasDiff(row)).length)

const rowKey = (row: StockReportRow) => `${row.warehouse_id}-${row.product_id}-${row.batch_no}`

interface DetailItem {
  label: string
  value: string
}

function detailRows(row: StockReportRow, kind: 'in' | 'out'): DetailItem[] {
  const source = kind === 'in' ? row.in_detail || {} : row.out_detail || {}
  const items = Object.entries(source)
    .filter(([, value]) => num(value) !== 0)
    .map(([type, value]) => ({
      label: MOVEMENT_TYPE_LABELS[type] || type,
      value: formatQty(value),
    }))
  const total = kind === 'in' ? num(row.in_qty) : num(row.out_qty)
  items.push({ label: '合计', value: formatQty(total) })
  return items
}

function summaryMethod({ columns }: { columns: { property?: string }[] }) {
  const map: Record<string, string> = {
    opening_qty: formatQty(summary.value.opening_qty),
    in_qty: formatQty(summary.value.in_qty),
    out_qty: formatQty(summary.value.out_qty),
    closing_qty: formatQty(summary.value.closing_qty),
    current_qty: formatQty(summary.value.current_qty),
  }
  return columns.map((column) => {
    if (column.property === 'warehouse_name') return '合计'
    return column.property ? map[column.property] ?? '' : ''
  })
}

function params() {
  return {
    warehouse_id: warehouseId.value || undefined,
    keyword: keyword.value || undefined,
    date_from: dateRange.value?.[0] || undefined,
    date_to: dateRange.value?.[1] || undefined,
    only_in_stock: onlyInStock.value,
  }
}

async function load() {
  loading.value = true
  try {
    const data = await getStockReport({ ...params(), limit: 5000 })
    rows.value = data.rows
    summary.value = data.summary
  } finally {
    loading.value = false
  }
}

async function handleExport() {
  exporting.value = true
  try {
    const blob = await exportStockReport(params())
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    const from = dateRange.value?.[0] || 'all'
    const to = dateRange.value?.[1] || 'all'
    link.download = `进销存报表_${from}_${to}.xlsx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    ElMessage.success('已导出 Excel')
  } finally {
    exporting.value = false
  }
}

onMounted(async () => {
  warehouses.value = await listWarehouses()
  await load()
})
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.card-header__title {
  font-weight: 600;
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.summary {
  display: flex;
  align-items: center;
  gap: 28px;
  flex-wrap: wrap;
  padding: 12px 16px;
  margin-bottom: 12px;
  background: #f7f9fc;
  border-radius: 8px;
}

.summary__item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.summary__label {
  font-size: 12px;
  color: #909399;
}

.summary__value {
  font-size: 20px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: #303133;
}

.summary__value--in {
  color: #67c23a;
}

.summary__value--out {
  color: #f56c6c;
}

.summary__tip {
  margin-left: auto;
  font-size: 12px;
  color: #a8abb2;
}

.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}

.toolbar__summary {
  color: #606266;
  font-size: 13px;
}

.toolbar__alert {
  flex: 1;
  padding: 4px 10px;
}

.qty-in {
  color: #67c23a;
  font-weight: 600;
}

.qty-out {
  color: #f56c6c;
  font-weight: 600;
}

.qty-diff {
  color: #e6a23c;
  font-weight: 600;
}

.diff-icon {
  margin-left: 4px;
  color: #e6a23c;
  vertical-align: middle;
}

.detail {
  display: flex;
  gap: 24px;
  padding: 8px 24px 12px;
}

.detail__block {
  flex: 1;
  min-width: 260px;
}

.detail__title {
  font-size: 12px;
  color: #909399;
  margin-bottom: 6px;
}
</style>
