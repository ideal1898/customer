<template>
  <div class="page">
    <div class="product-layout">
      <!-- 左侧：供应商 / 货盘分类，与货盘产品页一致的筛选口径 -->
      <el-card shadow="never" class="category-card">
        <template #header>
          <div class="category-header"><span>供应商 / 分类</span></div>
        </template>
        <div
          class="category-item"
          :class="{ 'category-item--active': !filterSupplierId && !filterCategoryId }"
          @click="clearFilter"
        >全部货盘关键词</div>
        <div v-for="group in groups" :key="group.id" class="supplier-group">
          <div
            class="supplier-group__title"
            :class="{ 'supplier-group__title--active': filterSupplierId === group.id && !filterCategoryId }"
            @click="chooseSupplier(group.id)"
          >{{ group.name }}</div>
          <div
            v-for="cat in group.categories"
            :key="cat.id"
            class="category-item category-item--sub"
            :class="{ 'category-item--active': filterSupplierId === group.id && filterCategoryId === cat.id }"
            @click="chooseCategory(group.id, cat.id)"
          >{{ cat.name }}</div>
        </div>
      </el-card>

      <!-- 右侧：关键词列表 -->
      <el-card shadow="never" class="list-card">
        <div class="toolbar">
          <el-input v-model="search" placeholder="搜索关键词" clearable style="width: 190px" @keyup.enter="loadRows" @clear="loadRows" />
          <el-select v-model="marketFilter" placeholder="全部站点" clearable style="width: 140px" @change="loadRows">
            <el-option v-for="m in markets" :key="m" :label="m" :value="m" />
          </el-select>
          <el-button @click="loadRows">查询</el-button>
          <div class="toolbar__spacer" />
          <el-button type="warning" @click="openImport">从 Excel 导入</el-button>
        </div>
        <el-table :data="rows" border stripe size="small" v-loading="loading">
          <el-table-column prop="keyword" label="关键词" min-width="200" show-overflow-tooltip />
          <el-table-column prop="market" label="站点" width="80" />
          <el-table-column prop="supplier_name" label="归属供应商" min-width="150" show-overflow-tooltip />
          <el-table-column prop="category_name" label="货盘分类" width="110">
            <template #default="{ row }">{{ row.category_name || '—' }}</template>
          </el-table-column>
          <el-table-column prop="search_volume" label="月搜索量" width="100">
            <template #default="{ row }">{{ row.search_volume ?? '—' }}</template>
          </el-table-column>
          <el-table-column prop="competition" label="竞品数" width="90">
            <template #default="{ row }">{{ row.competition ?? '—' }}</template>
          </el-table-column>
          <el-table-column prop="cpc" label="CPC" width="80">
            <template #default="{ row }">{{ row.cpc ?? '—' }}</template>
          </el-table-column>
          <el-table-column prop="relevance" label="相关性" width="80">
            <template #default="{ row }">{{ row.relevance ?? '—' }}</template>
          </el-table-column>
          <el-table-column prop="batch_no" label="导入批次" width="150" show-overflow-tooltip />
          <el-table-column label="操作" width="80" fixed="right">
            <template #default="{ row }">
              <el-popconfirm title="确认删除该关键词？" @confirm="removeRow(row.id)">
                <template #reference><el-button link type="danger" size="small">删除</el-button></template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>
        <div class="list-foot">
          共 {{ total }} 条{{ total > 500 ? '（当前显示前 500 条，请用筛选缩小范围）' : '' }}
        </div>
      </el-card>
    </div>

    <!-- 导入弹窗：选供应商 → 选文件 → 勾选入库 -->
    <el-dialog
      v-model="importVisible"
      title="货盘关键词 · 从 Excel 导入"
      width="980px"
      top="4vh"
      :close-on-click-modal="false"
    >
      <el-alert type="info" :closable="false" show-icon style="margin-bottom: 14px">
        <template #title>选货盘供应商 → 选 Excel 文件 → 勾选入库。</template>
        <template #description>
          整批关键词归到所选供应商；按「供应商 + 关键词 + 站点」幂等，库中已有则更新、不新增。
          分类未指定时自动取该供应商第一个关联的货盘分类；异常行不入库。
        </template>
      </el-alert>

      <div class="sec">
        <div class="sec-title"><span class="step">1</span>选择货盘供应商（整批共用）</div>
        <el-select v-model="impSupplierId" filterable placeholder="请选择供应商" style="width: 320px" @change="clearPreview">
          <el-option v-for="s in suppliers" :key="s.id" :label="s.name" :value="s.id" />
        </el-select>
        <span v-if="impSupplierId" class="supplier-badge">当前供应商：{{ supplierName }}</span>
      </div>

      <div class="sec">
        <div class="sec-title"><span class="step">2</span>选择 Excel 文件</div>
        <el-upload
          :auto-upload="false"
          :file-list="[]"
          :limit="1"
          accept=".xlsx,.xlsm,.csv"
          :on-change="onFileChange"
        >
          <el-button type="primary" :loading="parsing">选择文件</el-button>
          <template #tip>
            <div class="tip">支持 .xlsx / .xlsm / .csv，单批 ≤5000 行；列名：关键词 / 站点 / 月搜索量 / 竞品数 / CPC / 相关性。</div>
          </template>
        </el-upload>
        <el-button link type="primary" style="margin-top: 4px" @click="downloadTemplate">下载导入模板</el-button>
      </div>

      <div v-if="preview" class="sec">
        <div class="sec-title"><span class="step">3</span>{{ supplierName }} · 预览结果（勾选要入库的行）</div>
        <div class="stats">
          <el-tag size="small">共 {{ preview.total }}</el-tag>
          <el-tag size="small" type="success">新增 {{ preview.rows.filter(r => r.status === 'ok' && r.action === 'add').length }}</el-tag>
          <el-tag size="small" type="warning">更新 {{ preview.rows.filter(r => r.status === 'ok' && r.action === 'update').length }}</el-tag>
          <el-tag size="small" type="danger">异常 {{ preview.rows.filter(r => r.status === 'bad').length }}</el-tag>
          <el-tag size="small">已勾选 {{ selectedKeys.length }}</el-tag>
        </div>
        <div class="preview-ops">
          <el-button link type="primary" size="small" @click="toggleAll(true)">全选可入库</el-button>
          <el-button link size="small" @click="toggleAll(false)">全不选</el-button>
        </div>
        <el-table :data="preview.rows" border size="small" max-height="300">
          <el-table-column width="44">
            <template #default="{ row }">
              <el-checkbox
                v-if="row.status === 'ok'"
                :model-value="selectedKeys.includes(row.key)"
                @change="(v: boolean) => toggleRow(row.key, v)"
              />
              <span v-else>—</span>
            </template>
          </el-table-column>
          <el-table-column prop="idx" label="#" width="44" />
          <el-table-column prop="keyword" label="关键词" min-width="170" show-overflow-tooltip />
          <el-table-column prop="market" label="站点" width="70" />
          <el-table-column prop="search_volume" label="搜索量" width="80" />
          <el-table-column prop="competition" label="竞品" width="70" />
          <el-table-column prop="cpc" label="CPC" width="70" />
          <el-table-column label="状态 / 动作" width="90">
            <template #default="{ row }">
              <el-tag v-if="row.status === 'bad'" type="danger" size="small">异常</el-tag>
              <el-tag v-else-if="row.action === 'update'" type="warning" size="small">更新</el-tag>
              <el-tag v-else type="success" size="small">新增</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="note" label="说明" min-width="180" show-overflow-tooltip />
        </el-table>
      </div>

      <template #footer>
        <el-button @click="importVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" :disabled="!selectedKeys.length" @click="doImport">
          确认导入（{{ selectedKeys.length }}）
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { listSuppliers, type Supplier } from '@/api/purchase'
import { listProductHpCategories, type ProductHpCategory } from '@/api/productHpCategory'
import {
  deleteHpKeyword,
  downloadHpKeywordTemplate,
  importHpKeywords,
  listHpKeywords,
  previewHpKeywordImport,
  type HpKeyword,
  type HpKeywordPreviewOut,
} from '@/api/productHpKeyword'

const markets = ['US', 'UK', 'DE', 'FR', 'CA', 'JP', 'AU']
const suppliers = ref<Supplier[]>([])
const categories = ref<ProductHpCategory[]>([])
const rows = ref<HpKeyword[]>([])
const total = ref(0)
const loading = ref(false)
const search = ref('')
const marketFilter = ref('')
const filterSupplierId = ref<number | null>(null)
const filterCategoryId = ref<number | null>(null)

const groups = computed(() =>
  suppliers.value.map((s) => ({
    id: s.id,
    name: s.name,
    categories: categories.value.filter((c) => (c.supplier_ids || []).includes(s.id)),
  })),
)

async function loadRows() {
  loading.value = true
  try {
    const data = await listHpKeywords({
      supplier_id: filterSupplierId.value ?? undefined,
      category_id: filterCategoryId.value ?? undefined,
      market: marketFilter.value || undefined,
      keyword: search.value.trim() || undefined,
      page: 1,
      page_size: 500,
    })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

function clearFilter() {
  filterSupplierId.value = null
  filterCategoryId.value = null
  loadRows()
}
function chooseSupplier(id: number) {
  if (filterSupplierId.value === id && !filterCategoryId.value) filterSupplierId.value = null
  else { filterSupplierId.value = id; filterCategoryId.value = null }
  loadRows()
}
function chooseCategory(supplierId: number, categoryId: number) {
  if (filterCategoryId.value === categoryId) filterCategoryId.value = null
  else { filterSupplierId.value = supplierId; filterCategoryId.value = categoryId }
  loadRows()
}
async function removeRow(id: number) {
  await deleteHpKeyword(id)
  ElMessage.success('已删除')
  loadRows()
}

// --- 导入弹窗 ---
const importVisible = ref(false)
const impSupplierId = ref<number | null>(null)
const preview = ref<HpKeywordPreviewOut | null>(null)
const selectedKeys = ref<string[]>([])
const importFile = ref<File | null>(null)
const parsing = ref(false)
const saving = ref(false)
const supplierName = computed(() =>
  suppliers.value.find((s) => s.id === impSupplierId.value)?.name || '',
)

function openImport() {
  importVisible.value = true
  impSupplierId.value = null
  importFile.value = null
  preview.value = null
  selectedKeys.value = []
}
function clearPreview() {
  importFile.value = null
  preview.value = null
  selectedKeys.value = []
}
async function onFileChange(uploadFile: any) {
  if (!impSupplierId.value) { ElMessage.warning('请先选择货盘供应商'); return }
  const file = (uploadFile.raw || uploadFile) as File
  importFile.value = file
  parsing.value = true
  try {
    preview.value = await previewHpKeywordImport(file, impSupplierId.value)
    selectedKeys.value = preview.value.rows
      .filter((r) => r.status === 'ok')
      .map((r) => r.key)
  } catch {
    preview.value = null
    selectedKeys.value = []
  } finally {
    parsing.value = false
  }
}
function toggleRow(key: string, checked: boolean) {
  if (checked && !selectedKeys.value.includes(key)) selectedKeys.value.push(key)
  if (!checked) selectedKeys.value = selectedKeys.value.filter((k) => k !== key)
}
function toggleAll(checked: boolean) {
  if (!preview.value) return
  selectedKeys.value = checked
    ? preview.value.rows.filter((r) => r.status === 'ok').map((r) => r.key)
    : []
}
async function doImport() {
  if (!importFile.value || !impSupplierId.value || !selectedKeys.value.length) return
  saving.value = true
  try {
    const result = await importHpKeywords(importFile.value, impSupplierId.value, selectedKeys.value)
    ElMessage.success(`导入完成：新增 ${result.created} 条，更新 ${result.updated} 条，跳过 ${result.skipped} 条`)
    importVisible.value = false
    clearPreview()
    loadRows()
  } finally {
    saving.value = false
  }
}
async function downloadTemplate() {
  const res: any = await downloadHpKeywordTemplate()
  const blob = res instanceof Blob ? res : new Blob([res])
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = '货盘关键词导入模板.xlsx'
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(async () => {
  const [sup, cats] = await Promise.all([
    listSuppliers({ types: 'hp' }),
    listProductHpCategories({ status: 'active' }),
  ])
  suppliers.value = sup.filter((s) => (s.types || '').split(',').includes('hp'))
  categories.value = cats
  loadRows()
})
</script>

<style scoped>
.product-layout { display: flex; gap: 12px; align-items: flex-start; }
.category-card { width: 210px; flex: 0 0 210px; }
.category-header { font-size: 14px; font-weight: 600; }
.category-item { padding: 7px 10px; border-radius: 6px; cursor: pointer; font-size: 13px; color: var(--el-text-color-regular); }
.category-item:hover { background: var(--el-fill-color-light); }
.category-item--active { background: var(--el-color-primary-light-9); color: var(--el-color-primary); font-weight: 600; }
.supplier-group { margin-top: 8px; }
.supplier-group__title { padding: 7px 10px; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 600; }
.supplier-group__title:hover { background: var(--el-fill-color-light); }
.supplier-group__title--active { background: var(--el-color-primary-light-9); color: var(--el-color-primary); }
.category-item--sub { padding-left: 24px; font-weight: 400; }
.list-card { flex: 1; min-width: 0; }
.toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.toolbar__spacer { flex: 1; }
.list-foot { margin-top: 10px; font-size: 12px; color: var(--el-text-color-secondary); }
.sec { margin-bottom: 18px; }
.sec-title { font-size: 13px; font-weight: 600; margin-bottom: 10px; display: flex; align-items: center; gap: 8px; }
.step { width: 18px; height: 18px; border-radius: 50%; background: var(--el-color-primary); color: #fff; display: inline-grid; place-items: center; font-size: 11px; }
.supplier-badge { margin-left: 10px; font-size: 12px; color: var(--el-color-primary); background: var(--el-color-primary-light-9); padding: 4px 8px; border-radius: 4px; }
.tip { font-size: 12px; color: var(--el-text-color-secondary); line-height: 1.7; }
.stats { display: flex; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
.preview-ops { margin-bottom: 6px; }
@media (max-width: 860px) { .product-layout { flex-direction: column; } .category-card { width: 100%; flex: auto; } }
</style>
