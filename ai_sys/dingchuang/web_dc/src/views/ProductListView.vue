<template>
  <div class="page">
    <div class="product-layout">
      <!-- 左侧：产品分类 -->
      <el-card shadow="never" class="category-card">
        <template #header>
          <div class="category-header">
            <span>产品分类</span>
            <el-button link type="primary" @click="goManageCategories">管理</el-button>
          </div>
        </template>
        <div
          v-for="item in categoryOptions"
          :key="item.id"
          class="category-item"
          :class="{ 'category-item--active': filterCategoryId === item.id }"
          @click="toggleCategory(item.id)"
        >
          <span>{{ item.name }}</span>
        </div>
      </el-card>

      <!-- 右侧：产品列表 -->
      <el-card shadow="never" class="list-card">
        <div class="toolbar">
          <el-input
            v-model="keyword"
            placeholder="搜索编码 / 名称"
            clearable
            style="width: 220px"
            @keyup.enter="load"
            @clear="load"
          />
          <el-select v-model="filterType" placeholder="类型" clearable style="width: 120px" @change="load">
            <el-option label="普通产品" value="normal" />
            <el-option label="组合产品" value="combo" />
          </el-select>
          <el-button type="primary" @click="load">查询</el-button>
          <div class="toolbar__spacer" />
          <el-button @click="openDialog('normal')">+ 普通产品</el-button>
          <el-button type="primary" @click="openDialog('combo')">+ 组合产品</el-button>
        </div>

        <el-table v-loading="loading" :data="rows" border stripe row-key="id">
          <el-table-column type="expand">
            <template #default="{ row }">
              <div v-if="row.product_type === 'combo'" class="bundle-expand">
                <div v-for="item in row.bundle_items" :key="item.id" class="bundle-expand__row">
                  <el-tag size="small">{{ item.item_code }}</el-tag>
                  <span>{{ item.item_name }}</span>
                  <span>× {{ item.quantity }} {{ item.item_unit }}</span>
                  <span class="muted">子品成本 ¥{{ item.item_cost }}</span>
                </div>
                <div v-if="!row.bundle_items.length" class="muted">暂无明细</div>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="code" label="编码" width="110" />
          <el-table-column prop="name" label="名称" min-width="150" />
          <el-table-column label="类型" width="90">
            <template #default="{ row }">
              <el-tag v-if="row.product_type === 'normal'" size="small" type="success">普通</el-tag>
              <el-tag v-else size="small" type="warning">组合</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="category_name" label="分类" width="100" />
          <el-table-column label="来源" width="130">
            <template #default="{ row }">
              <template v-if="row.sources?.length">
                <el-tag
                  v-for="src in row.sources"
                  :key="src.id"
                  size="small"
                  :type="platformTagType(src.platform)"
                  class="source-tag"
                >
                  {{ src.platform_label || src.platform }}
                </el-tag>
              </template>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="unit" label="单位" width="70" />
          <el-table-column label="售价" width="100" align="right">
            <template #default="{ row }">¥{{ row.price }}</template>
          </el-table-column>
          <el-table-column label="成本" width="100" align="right">
            <template #default="{ row }">
              ¥{{ row.cost }}
              <el-tooltip v-if="row.product_type === 'combo'" content="按明细自动汇总" placement="top">
                <span class="muted">↺</span>
              </el-tooltip>
            </template>
          </el-table-column>
          <el-table-column label="库存" width="100" align="right">
            <template #default="{ row }">
              <span :class="{ 'stock-warning': Number(row.stock_qty) <= Number(row.safe_stock_qty) }">
                {{ row.stock_qty }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
                {{ row.status === 'active' ? '启用' : '停用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openDialog(row.product_type, row)">编辑</el-button>
              <el-button link :type="row.status === 'active' ? 'warning' : 'success'" @click="toggleActive(row)">
                {{ row.status === 'active' ? '停用' : '启用' }}
              </el-button>
              <el-popconfirm title="确认删除该产品？" @confirm="remove(row)">
                <template #reference>
                  <el-button link type="danger">删除</el-button>
                </template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>

    <!-- 普通产品弹窗 -->
    <el-dialog v-model="normalVisible" :title="normalForm.id ? '编辑普通产品' : '新增普通产品'" width="560px">
      <el-form :model="normalForm" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="编码" required>
              <el-input v-model="normalForm.code" :disabled="!!normalForm.id" placeholder="如 SP0001" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="名称" required>
              <el-input v-model="normalForm.name" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="所属分类">
              <el-select v-model="normalForm.category_id" clearable style="width: 100%">
                <el-option v-for="c in categoryOptions" :key="c.id" :label="c.name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="单位">
              <el-input v-model="normalForm.unit" placeholder="如 kg / 份" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="售价">
              <el-input-number v-model="normalForm.price" :min="0" :precision="2" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="成本">
              <el-input-number v-model="normalForm.cost" :min="0" :precision="2" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="现有库存">
              <el-input-number v-model="normalForm.stock_qty" :min="0" :precision="3" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="安全库存">
              <el-input-number v-model="normalForm.safe_stock_qty" :min="0" :precision="3" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="线上来源">
          <ProductSourceEditor
            :key="normalSourceKey"
            ref="normalSourceRef"
            :product-id="normalForm.id"
            :initial="normalForm.sources"
          />
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="normalForm.remark" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="normalVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveNormal">保存</el-button>
      </template>
    </el-dialog>

    <!-- 组合产品弹窗 -->
    <el-dialog v-model="comboVisible" :title="comboForm.id ? '编辑组合产品' : '新增组合产品'" width="680px">
      <el-form :model="comboForm" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="编码" required>
              <el-input v-model="comboForm.code" :disabled="!!comboForm.id" placeholder="如 ZH0001" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="名称" required>
              <el-input v-model="comboForm.name" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="所属分类">
              <el-select v-model="comboForm.category_id" clearable style="width: 100%">
                <el-option v-for="c in categoryOptions" :key="c.id" :label="c.name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="单位">
              <el-input v-model="comboForm.unit" placeholder="如 份" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="组合明细" required>
          <div class="bundle-editor">
            <div v-for="(item, idx) in comboForm.items" :key="idx" class="bundle-editor__row">
              <el-select
                v-model="item.item_id"
                filterable
                placeholder="选择普通产品"
                style="flex: 1"
                @change="onItemChange(idx)"
              >
                <el-option
                  v-for="p in normalProductOptions"
                  :key="p.id"
                  :label="`${p.code} ${p.name}`"
                  :value="p.id"
                  :disabled="comboForm.items.some((x, i) => i !== idx && x.item_id === p.id)"
                />
              </el-select>
              <el-input-number v-model="item.quantity" :min="0.001" :precision="3" style="width: 130px" />
              <span class="bundle-editor__unit">{{ unitOf(item.item_id) }}</span>
              <span class="bundle-editor__subtotal">¥{{ subtotalOf(item) }}</span>
              <el-button link type="danger" @click="comboForm.items.splice(idx, 1)">删</el-button>
            </div>
            <el-button size="small" @click="comboForm.items.push({ item_id: 0, quantity: 1 })">
              + 添加子产品
            </el-button>
          </div>
        </el-form-item>

        <div class="combo-summary">
          <div class="combo-summary__cell">
            <div class="combo-summary__label">成本合计（自动）</div>
            <div class="combo-summary__value">¥{{ comboCost.toFixed(2) }}</div>
          </div>
          <div class="combo-summary__cell">
            <div class="combo-summary__label">售价方式</div>
            <el-radio-group v-model="comboForm.price_mode">
              <el-radio value="manual">手动定价</el-radio>
              <el-radio value="auto">按明细加总</el-radio>
            </el-radio-group>
          </div>
          <div class="combo-summary__cell">
            <div class="combo-summary__label">组合售价</div>
            <el-input-number
              v-model="comboForm.price"
              :min="0"
              :precision="2"
              :disabled="comboForm.price_mode === 'auto'"
              style="width: 140px"
            />
            <div v-if="comboForm.price_mode === 'auto'" class="combo-summary__hint">
              自动：¥{{ comboAutoPrice.toFixed(2) }}
            </div>
          </div>
        </div>

        <el-form-item label="现有库存">
          <el-input-number v-model="comboForm.stock_qty" :min="0" :precision="3" style="width: 160px" />
          <span class="muted" style="margin-left: 8px">组合品是独立库存主体</span>
        </el-form-item>
        <el-form-item label="线上来源">
          <ProductSourceEditor
            :key="comboSourceKey"
            ref="comboSourceRef"
            :product-id="comboForm.id"
            :initial="comboForm.sources"
          />
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="comboForm.remark" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="comboVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveCombo">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  createProduct,
  deleteProduct,
  listCategories,
  listProducts,
  updateProduct,
  type BundleItemPayload,
  type Product,
  type ProductCategory,
  type ProductSource,
  type ProductType,
} from '@/api/product'
import ProductSourceEditor from '@/components/ProductSourceEditor.vue'

const router = useRouter()

const loading = ref(false)
const saving = ref(false)
const rows = ref<Product[]>([])
const categories = ref<ProductCategory[]>([])
const normalProducts = ref<Product[]>([])
const keyword = ref('')
const filterType = ref<ProductType | ''>('')
const filterCategoryId = ref<number | null>(null)

const categoryOptions = computed(() => categories.value)
// 可作子品的：启用的普通产品
const normalProductOptions = computed(() =>
  normalProducts.value.filter(
    (p) => p.status === 'active' && p.id !== comboForm.id,
  ),
)

const normalVisible = ref(false)
const comboVisible = ref(false)

// 来源链接编辑器：每次打开弹窗换 key，保证内部状态重新初始化
const normalSourceRef = ref<InstanceType<typeof ProductSourceEditor> | null>(null)
const comboSourceRef = ref<InstanceType<typeof ProductSourceEditor> | null>(null)
const normalSourceKey = ref(0)
const comboSourceKey = ref(0)

const normalForm = reactive({
  id: 0,
  code: '',
  name: '',
  category_id: undefined as number | undefined,
  unit: '',
  price: 0,
  cost: 0,
  stock_qty: 0,
  safe_stock_qty: 0,
  remark: '',
  sources: [] as ProductSource[],
})

const comboForm = reactive({
  id: 0,
  code: '',
  name: '',
  category_id: undefined as number | undefined,
  unit: '',
  price: 0,
  price_mode: 'manual' as 'manual' | 'auto',
  stock_qty: 0,
  remark: '',
  sources: [] as ProductSource[],
  items: [{ item_id: 0, quantity: 1 }] as BundleItemPayload[],
})

const comboCost = computed(() =>
  comboForm.items.reduce((sum, item) => {
    const child = normalProducts.value.find((p) => p.id === item.item_id)
    return child ? sum + Number(child.cost) * Number(item.quantity) : sum
  }, 0),
)

const comboAutoPrice = computed(() =>
  comboForm.items.reduce((sum, item) => {
    const child = normalProducts.value.find((p) => p.id === item.item_id)
    return child ? sum + Number(child.price) * Number(item.quantity) : sum
  }, 0),
)

function unitOf(itemId: number) {
  return normalProducts.value.find((p) => p.id === itemId)?.unit || ''
}

function subtotalOf(item: BundleItemPayload) {
  const child = normalProducts.value.find((p) => p.id === item.item_id)
  if (!child) return '0.00'
  return (Number(child.cost) * Number(item.quantity)).toFixed(2)
}

function platformTagType(platform: string) {
  if (platform === '1688') return 'warning'
  if (platform === 'jd') return 'danger'
  return 'info'
}

function onItemChange(_idx?: number) {
  if (comboForm.price_mode === 'auto') comboForm.price = Number(comboAutoPrice.value.toFixed(2))
}

// --- 加载 ---------------------------------------------------------------

async function loadCategories() {
  categories.value = await listCategories()
}

async function loadNormalProducts() {
  normalProducts.value = await listProducts({ product_type: 'normal', limit: 1000 })
}

async function load() {
  loading.value = true
  try {
    rows.value = await listProducts({
      keyword: keyword.value || undefined,
      product_type: filterType.value || undefined,
      category_id: filterCategoryId.value ?? undefined,
    })
  } finally {
    loading.value = false
  }
}

function toggleCategory(id: number) {
  filterCategoryId.value = filterCategoryId.value === id ? null : id
  load()
}

// --- 分类维护入口（分类即新品项目，统一在新品项目页面维护）----------------

function goManageCategories() {
  router.push('/new-product/projects')
}

// --- 产品弹窗 -----------------------------------------------------------

function openDialog(type: ProductType, row?: Product) {
  if (type === 'normal') {
    normalForm.id = row?.id ?? 0
    normalForm.code = row?.code ?? ''
    normalForm.name = row?.name ?? ''
    normalForm.category_id = row?.category_id ?? undefined
    normalForm.unit = row?.unit ?? ''
    normalForm.price = row ? Number(row.price) : 0
    normalForm.cost = row ? Number(row.cost) : 0
    normalForm.stock_qty = row ? Number(row.stock_qty) : 0
    normalForm.safe_stock_qty = row ? Number(row.safe_stock_qty) : 0
    normalForm.remark = row?.remark ?? ''
    normalForm.sources = row?.sources ?? []
    normalSourceKey.value += 1
    normalVisible.value = true
  } else {
    comboForm.id = row?.id ?? 0
    comboForm.code = row?.code ?? ''
    comboForm.name = row?.name ?? ''
    comboForm.category_id = row?.category_id ?? undefined
    comboForm.unit = row?.unit ?? ''
    comboForm.price = row ? Number(row.price) : 0
    comboForm.price_mode = row?.price_mode ?? 'manual'
    comboForm.stock_qty = row ? Number(row.stock_qty) : 0
    comboForm.remark = row?.remark ?? ''
    comboForm.sources = row?.sources ?? []
    comboForm.items = row?.bundle_items?.length
      ? row.bundle_items.map((i) => ({ item_id: i.item_id, quantity: Number(i.quantity) }))
      : [{ item_id: 0, quantity: 1 }]
    comboSourceKey.value += 1
    comboVisible.value = true
  }
}

async function saveNormal() {
  if (!normalForm.code.trim() || !normalForm.name.trim()) {
    ElMessage.warning('编码和名称必填')
    return
  }
  saving.value = true
  try {
    const payload = {
      code: normalForm.code.trim(),
      name: normalForm.name.trim(),
      category_id: normalForm.category_id ?? null,
      unit: normalForm.unit || null,
      product_type: 'normal' as const,
      price: normalForm.price,
      cost: normalForm.cost,
      stock_qty: normalForm.stock_qty,
      safe_stock_qty: normalForm.safe_stock_qty,
      remark: normalForm.remark || null,
    }
    if (normalForm.id) {
      await updateProduct(normalForm.id, payload)
    } else {
      const created = await createProduct(payload)
      // 新建时来源先暂存，产品落库后再挂上去
      await normalSourceRef.value?.flushPending(created.id)
    }
    ElMessage.success('保存成功')
    normalVisible.value = false
    await Promise.all([load(), loadNormalProducts()])
  } finally {
    saving.value = false
  }
}

async function saveCombo() {
  if (!comboForm.code.trim() || !comboForm.name.trim()) {
    ElMessage.warning('编码和名称必填')
    return
  }
  const items = comboForm.items.filter((i) => i.item_id > 0 && i.quantity > 0)
  if (!items.length) {
    ElMessage.warning('组合产品至少需要一个子产品')
    return
  }
  saving.value = true
  try {
    const payload = {
      code: comboForm.code.trim(),
      name: comboForm.name.trim(),
      category_id: comboForm.category_id ?? null,
      unit: comboForm.unit || null,
      product_type: 'combo' as const,
      price: comboForm.price_mode === 'auto' ? Number(comboAutoPrice.value.toFixed(2)) : comboForm.price,
      price_mode: comboForm.price_mode,
      stock_qty: comboForm.stock_qty,
      bundle_items: items,
      remark: comboForm.remark || null,
    }
    if (comboForm.id) {
      await updateProduct(comboForm.id, payload)
    } else {
      const created = await createProduct(payload)
      await comboSourceRef.value?.flushPending(created.id)
    }
    ElMessage.success('保存成功')
    comboVisible.value = false
    await Promise.all([load(), loadNormalProducts()])
  } finally {
    saving.value = false
  }
}

// --- 行操作 -------------------------------------------------------------

async function toggleActive(row: Product) {
  await updateProduct(row.id, { status: row.status === 'active' ? 'disabled' : 'active' })
  ElMessage.success(row.status === 'active' ? '已停用' : '已启用')
  await Promise.all([load(), loadNormalProducts()])
}

async function remove(row: Product) {
  try {
    await deleteProduct(row.id)
    ElMessage.success('已删除')
    await Promise.all([load(), loadNormalProducts()])
  } catch {
    /* 后端已提示引用原因 */
  }
}

onMounted(async () => {
  await Promise.all([loadCategories(), loadNormalProducts()])
  await load()
})
</script>

<style scoped>
.product-layout {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.category-card {
  width: 200px;
  flex-shrink: 0;
}

.category-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.category-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 7px 10px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
}

.category-item:hover {
  background: var(--el-fill-color-light);
}

.category-item--active {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-weight: 500;
}

.list-card {
  flex: 1;
  min-width: 0;
}

.bundle-expand {
  padding: 4px 12px;
}

.bundle-expand__row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 3px 0;
  font-size: 13px;
}

.bundle-editor {
  width: 100%;
}

.bundle-editor__row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.bundle-editor__unit {
  width: 32px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.bundle-editor__subtotal {
  width: 80px;
  text-align: right;
  font-size: 13px;
}

.combo-summary {
  display: flex;
  align-items: flex-end;
  gap: 24px;
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
  padding: 12px 16px;
  margin: 0 0 16px 90px;
}

.combo-summary__label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-bottom: 6px;
}

.combo-summary__value {
  font-size: 18px;
  font-weight: 500;
}

.combo-summary__hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}

.muted {
  color: var(--el-text-color-secondary);
}

.source-tag {
  margin-right: 4px;
}

.stock-warning {
  color: var(--el-color-danger);
  font-weight: 500;
}
</style>
