<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">库存查询</span>
        <div class="card-header__actions">
          <el-select
            v-model="warehouseId"
            placeholder="全部仓库"
            clearable
            style="width: 160px"
            @change="reload"
          >
            <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
          </el-select>
          <el-input
            v-model="keyword"
            placeholder="产品编码 / 名称 / 批次号"
            clearable
            style="width: 220px"
            @keyup.enter="reload"
            @clear="reload"
          />
          <el-button @click="reload">查询</el-button>
        </div>
      </div>
    </template>

    <el-tabs v-model="tab">
      <el-tab-pane label="库存余额" name="stock">
        <div class="toolbar">
          <el-switch v-model="onlyInStock" active-text="只看有库存" @change="loadStock" />
          <span class="toolbar__summary">
            共 {{ stockRows.length }} 行，合计 {{ totalQty }} 件
          </span>
        </div>
        <el-table v-loading="loadingStock" :data="stockRows" stripe border>
          <el-table-column prop="warehouse_name" label="仓库" min-width="140" />
          <el-table-column prop="product_code" label="产品编码" width="140" />
          <el-table-column prop="product_name" label="产品名称" min-width="180" />
          <el-table-column label="批次号" width="150">
            <template #default="{ row }">{{ row.batch_no || '无批次' }}</template>
          </el-table-column>
          <el-table-column prop="production_date" label="生产日期" width="120">
            <template #default="{ row }">{{ row.production_date || '—' }}</template>
          </el-table-column>
          <el-table-column prop="quantity" label="现存量" width="110" align="right" />
          <el-table-column prop="locked_quantity" label="占用量" width="100" align="right" />
          <el-table-column prop="updated_at" label="更新时间" width="170">
            <template #default="{ row }">{{ formatTime(row.updated_at) }}</template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="库存流水" name="movements">
        <div class="toolbar">
          <el-select
            v-model="movementType"
            placeholder="全部类型"
            clearable
            style="width: 160px"
            @change="loadMovements"
          >
            <el-option
              v-for="(label, value) in MOVEMENT_TYPE_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </el-select>
        </div>
        <el-table v-loading="loadingMovements" :data="movementRows" stripe border>
          <el-table-column prop="created_at" label="时间" width="170">
            <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column prop="warehouse_name" label="仓库" min-width="130" />
          <el-table-column prop="product_code" label="产品编码" width="130" />
          <el-table-column prop="product_name" label="产品名称" min-width="150" />
          <el-table-column label="批次号" width="130">
            <template #default="{ row }">{{ row.batch_no || '无批次' }}</template>
          </el-table-column>
          <el-table-column label="类型" width="110">
            <template #default="{ row }">
              <el-tag :type="directionTagType(row.direction)" size="small">
                {{ MOVEMENT_TYPE_LABELS[row.movement_type] || row.movement_type }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="100" align="right">
            <template #default="{ row }">
              <span :class="row.direction === 'out' ? 'qty-out' : 'qty-in'">
                {{ row.direction === 'out' ? '-' : '+' }}{{ row.quantity }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="before_quantity" label="变动前" width="100" align="right" />
          <el-table-column prop="after_quantity" label="变动后" width="100" align="right" />
          <el-table-column prop="ref_doc_no" label="来源单据" width="150">
            <template #default="{ row }">{{ row.ref_doc_no || '—' }}</template>
          </el-table-column>
          <el-table-column prop="remark" label="备注" min-width="150" show-overflow-tooltip>
            <template #default="{ row }">{{ row.remark || '—' }}</template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  MOVEMENT_TYPE_LABELS,
  listInventories,
  listMovements,
  listWarehouses,
  type InventoryRow,
  type MovementRow,
  type Warehouse,
} from '@/api/warehouse'

const tab = ref<'stock' | 'movements'>('stock')
const warehouses = ref<Warehouse[]>([])
const warehouseId = ref<number | ''>('')
const keyword = ref('')
const onlyInStock = ref(false)
const movementType = ref('')

const stockRows = ref<InventoryRow[]>([])
const movementRows = ref<MovementRow[]>([])
const loadingStock = ref(false)
const loadingMovements = ref(false)

const totalQty = computed(() =>
  stockRows.value.reduce((sum, row) => sum + (Number(row.quantity) || 0), 0).toFixed(2),
)

const formatTime = (value: string) => (value ? value.replace('T', ' ').slice(0, 19) : '—')
const directionTagType = (direction: string) =>
  direction === 'out' ? 'danger' : direction === 'in' ? 'success' : 'warning'

async function loadStock() {
  loadingStock.value = true
  try {
    stockRows.value = await listInventories({
      warehouse_id: warehouseId.value || undefined,
      keyword: keyword.value || undefined,
      only_in_stock: onlyInStock.value,
      limit: 1000,
    })
  } finally {
    loadingStock.value = false
  }
}

async function loadMovements() {
  loadingMovements.value = true
  try {
    movementRows.value = await listMovements({
      warehouse_id: warehouseId.value || undefined,
      movement_type: movementType.value || undefined,
      keyword: keyword.value || undefined,
      limit: 300,
    })
  } finally {
    loadingMovements.value = false
  }
}

function reload() {
  if (tab.value === 'stock') loadStock()
  else loadMovements()
}

watch(tab, (value) => {
  if (value === 'stock') loadStock()
  else loadMovements()
})

onMounted(async () => {
  warehouses.value = await listWarehouses()
  await loadStock()
})
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-header__title {
  font-weight: 600;
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 8px;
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

.qty-in {
  color: #67c23a;
  font-weight: 600;
}

.qty-out {
  color: #f56c6c;
  font-weight: 600;
}
</style>
