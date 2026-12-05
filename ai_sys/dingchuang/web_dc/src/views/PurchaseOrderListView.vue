<template>
  <div class="page">
    <el-card shadow="never">
      <div class="toolbar">
        <el-select v-model="supplierId" placeholder="供应商" clearable filterable style="width: 200px" @change="load">
          <el-option v-for="s in suppliers" :key="s.id" :label="s.name" :value="s.id" />
        </el-select>
        <el-select v-model="status" placeholder="状态" clearable style="width: 130px" @change="load">
          <el-option v-for="(v, k) in statusText" :key="k" :label="v" :value="k" />
        </el-select>
        <el-input
          v-model="keyword"
          placeholder="搜索订单号"
          clearable
          style="width: 200px"
          @keyup.enter="load"
          @clear="load"
        />
        <el-button type="primary" @click="load">查询</el-button>
        <div class="toolbar__spacer" />
        <el-button type="primary" @click="openCreate">新增订单</el-button>
      </div>

      <el-table v-loading="loading" :data="rows" border stripe>
        <el-table-column prop="order_no" label="订单号" width="150" />
        <el-table-column label="供应商" width="150">
          <template #default="{ row }">{{ supplierName(row.supplier_id) }}</template>
        </el-table-column>
        <el-table-column label="产品分类" width="120">
          <template #default="{ row }">{{ row.product_category_name ?? '—' }}</template>
        </el-table-column>
        <el-table-column prop="order_date" label="下单日期" width="110" />
        <el-table-column prop="delivery_date" label="交货日期" width="110" />
        <el-table-column label="总金额" width="120" align="right">
          <template #default="{ row }">¥{{ row.total_amount }}</template>
        </el-table-column>
        <el-table-column label="明细" width="80" align="center">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">{{ row.items.length }} 行</el-button>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTag[row.status]" size="small">{{ statusText[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'draft'" link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button v-if="row.status === 'draft'" link type="success" @click="doSubmit(row)">提交</el-button>
            <el-button v-if="row.status === 'submitted'" link type="success" @click="doApprove(row)">审核</el-button>
            <el-button
              v-if="['approved', 'partial', 'completed'].includes(row.status)"
              link type="warning"
              @click="doClose(row)"
            >关闭</el-button>
            <el-popconfirm v-if="row.status === 'draft'" title="确认删除该订单？" @confirm="remove(row)">
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增 / 编辑 -->
    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑订单' : '新增订单'" width="900px" top="5vh">
      <el-form :model="form" label-width="90px" inline>
        <el-form-item label="供应商" required>
          <el-select
            v-model="form.supplier_id"
            filterable
            style="width: 220px"
            :disabled="!!form.id"
            @change="loadPriceOptions"
          >
            <el-option v-for="s in suppliers" :key="s.id" :label="`${s.code} ${s.name}`" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="产品分类">
          <el-select
            v-model="form.product_category_id"
            filterable
            clearable
            placeholder="单选产品分类"
            style="width: 200px"
            @change="onCategoryChange"
          >
            <el-option
              v-for="c in categories"
              :key="c.id"
              :label="c.name"
              :value="c.id"
              :disabled="c.status && c.status !== 'active' && c.status !== 'enabled'"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="下单日期" required>
          <el-date-picker v-model="form.order_date" type="date" value-format="YYYY-MM-DD" style="width: 150px" />
        </el-form-item>
        <el-form-item label="交货日期">
          <el-date-picker v-model="form.delivery_date" type="date" value-format="YYYY-MM-DD" style="width: 150px" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" style="width: 200px" />
        </el-form-item>
      </el-form>

      <el-alert
        v-if="!form.supplier_id"
        title="请先选择供应商，添加明细时将自动带出该供应商的价目表价格"
        type="info"
        :closable="false"
        style="margin-bottom: 10px"
      />

      <el-table :data="form.items" border size="small">
        <el-table-column label="物料" min-width="200">
          <template #default="{ row, $index }">
            <el-select
              v-model="row.price_list_id"
              filterable
              allow-create
              default-first-option
              placeholder="从价目表选择或手填"
              size="small"
              style="width: 100%"
              @change="(v: number | string) => onMaterialPick(row, v)"
            >
              <el-option
                v-for="p in priceOptions"
                :key="p.id"
                :label="`${p.material_code} ${p.material_name}（¥${p.current_price}）`"
                :value="p.id"
              />
            </el-select>
            <div v-if="!row.price_list_id && row.material_name" class="custom-tip">手工议价（无价目来源）</div>
            <div v-else-if="row.material_name" class="custom-tip">{{ row.material_name }}</div>
          </template>
        </el-table-column>
        <el-table-column label="产品分类" width="120">
          <template #default="{ row }">
            <span class="ro-cell">{{ row.product_category_name || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="编码" width="110">
          <template #default="{ row }">
            <el-input v-model="row.material_code" size="small" />
          </template>
        </el-table-column>
        <el-table-column label="数量" width="110">
          <template #default="{ row }">
            <el-input-number v-model="row.quantity" :min="0.01" :precision="2" size="small" style="width: 100%" @change="calc(row)" />
          </template>
        </el-table-column>
        <el-table-column label="单价" width="120">
          <template #default="{ row }">
            <el-input-number v-model="row.unit_price" :min="0" :precision="4" size="small" style="width: 100%" @change="calc(row)" />
          </template>
        </el-table-column>
        <el-table-column label="税率%" width="100">
          <template #default="{ row }">
            <el-input-number v-model="row.tax_rate" :min="0" :max="100" :precision="2" size="small" style="width: 100%" />
          </template>
        </el-table-column>
        <el-table-column label="金额" width="110" align="right">
          <template #default="{ row }">¥{{ row.amount }}</template>
        </el-table-column>
        <el-table-column label="" width="60" align="center">
          <template #default="{ $index }">
            <el-button link type="danger" size="small" @click="form.items.splice($index, 1)">删</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="items-footer">
        <el-button size="small" @click="addItem()">＋ 添加明细</el-button>
        <span class="items-total">合计：¥{{ totalAmount }}</span>
      </div>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存草稿</el-button>
      </template>
    </el-dialog>

    <!-- 明细详情 -->
    <el-drawer v-model="detailVisible" :title="detail?.order_no" size="640px">
      <el-descriptions v-if="detail" :column="2" border size="small" style="margin-bottom: 14px">
        <el-descriptions-item label="供应商">{{ supplierName(detail.supplier_id) }}</el-descriptions-item>
        <el-descriptions-item label="产品分类">{{ detail.product_category_name ?? '—' }}</el-descriptions-item>
        <el-descriptions-item label="总金额">¥{{ detail.total_amount }}</el-descriptions-item>
        <el-descriptions-item label="下单日期">{{ detail.order_date }}</el-descriptions-item>
        <el-descriptions-item label="交货日期">{{ detail.delivery_date ?? '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="detail?.items ?? []" border size="small">
        <el-table-column prop="material_code" label="编码" width="110" />
        <el-table-column prop="material_name" label="名称" min-width="130" />
        <el-table-column prop="quantity" label="数量" width="80" align="right" />
        <el-table-column prop="unit_price" label="单价快照" width="90" align="right" />
        <el-table-column label="价格来源" width="90">
          <template #default="{ row }">
            <el-tag :type="row.price_list_id ? 'success' : 'warning'" size="small">
              {{ row.price_list_id ? '价目表' : '手填' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="amount" label="金额" width="100" align="right" />
      </el-table>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  approveOrder,
  closeOrder,
  createOrder,
  deleteOrder,
  listOrders,
  listPriceList,
  listSuppliers,
  submitOrder,
  updateOrder,
  type OrderItem,
  type PriceList,
  type PurchaseOrder,
  type Supplier,
} from '@/api/purchase'
import { listCategories, type ProductCategory } from '@/api/product'

const statusText: Record<string, string> = {
  draft: '草稿', submitted: '已提交', approved: '已审核',
  partial: '部分入库', completed: '已完成', closed: '已关闭',
}
const statusTag: Record<string, string> = {
  draft: 'info', submitted: 'warning', approved: 'primary',
  partial: 'warning', completed: 'success', closed: 'info',
}

const loading = ref(false)
const saving = ref(false)
const rows = ref<PurchaseOrder[]>([])
const suppliers = ref<Supplier[]>([])
const supplierId = ref<number | undefined>()
const status = ref('')
const keyword = ref('')
const dialogVisible = ref(false)
const detailVisible = ref(false)
const detail = ref<PurchaseOrder | null>(null)
const priceOptions = ref<PriceList[]>([])
const categories = ref<ProductCategory[]>([])

const form = reactive({
  id: 0,
  supplier_id: undefined as number | undefined,
  product_category_id: undefined as number | undefined,
  product_category_name: '' as string,
  order_date: new Date().toISOString().slice(0, 10),
  delivery_date: '',
  remark: '',
  items: [] as OrderItem[],
})

const totalAmount = computed(() =>
  form.items.reduce((sum, it) => sum + Number(it.amount || 0), 0).toFixed(2),
)

function supplierName(id: number) {
  return suppliers.value.find((s) => s.id === id)?.name ?? `#${id}`
}

async function load() {
  loading.value = true
  try {
    rows.value = await listOrders({
      supplier_id: supplierId.value || undefined,
      status: status.value || undefined,
      keyword: keyword.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

async function loadPriceOptions() {
  priceOptions.value = []
  if (!form.supplier_id) return
  priceOptions.value = await listPriceList({ supplier_id: form.supplier_id, is_active: true })
}

function onMaterialPick(row: OrderItem, value: number | string) {
  const p = priceOptions.value.find((it) => it.id === value)
  if (p) {
    row.material_code = p.material_code
    row.material_name = p.material_name
    row.unit = p.unit
    row.unit_price = Number(p.current_price)
    row.tax_rate = Number(p.tax_rate)
    row.price_list_id = p.id
  } else {
    // 手填物料：清空价目来源
    row.material_code = String(value ?? '')
    row.material_name = row.material_name || ''
    row.price_list_id = null
  }
  calc(row)
}

function categoryName(id: number | undefined) {
  return categories.value.find((c) => c.id === id)?.name ?? ''
}

// 表头产品分类变更时，强制同步到所有明细行（明细行分类只读、不可单独修改）
function onCategoryChange(id: number | undefined) {
  form.product_category_name = categoryName(id)
  for (const it of form.items) {
    it.product_category_id = id ?? null
    it.product_category_name = form.product_category_name
  }
}

function addItem() {
  form.items.push({
    material_code: '',
    material_name: '',
    product_category_id: form.product_category_id ?? null,
    product_category_name: form.product_category_name,
    unit: '',
    quantity: 1,
    unit_price: 0,
    tax_rate: 13,
    price_list_id: null,
    amount: 0,
  })
}

function calc(row: OrderItem) {
  row.amount = Number((Number(row.quantity) * Number(row.unit_price)).toFixed(2))
}

async function openCreate() {
  Object.assign(form, {
    id: 0,
    supplier_id: supplierId.value || undefined,
    product_category_id: undefined,
    product_category_name: '',
    order_date: new Date().toISOString().slice(0, 10),
    delivery_date: '',
    remark: '',
    items: [],
  })
  await loadPriceOptions()
  addItem()
  dialogVisible.value = true
}

async function openEdit(row: PurchaseOrder) {
  Object.assign(form, {
    id: row.id,
    supplier_id: row.supplier_id,
    product_category_id: row.product_category_id ?? undefined,
    product_category_name: row.product_category_name ?? '',
    order_date: row.order_date,
    delivery_date: row.delivery_date ?? '',
    remark: row.remark ?? '',
    items: row.items.map((it) => ({ ...it })),
  })
  await loadPriceOptions()
  dialogVisible.value = true
}

async function save() {
  if (!form.supplier_id) {
    ElMessage.warning('请选择供应商')
    return
  }
  const valid = form.items.filter((it) => it.material_code && Number(it.quantity) > 0)
  if (!valid.length) {
    ElMessage.warning('请至少添加一条完整明细（物料 + 数量）')
    return
  }
  saving.value = true
  try {
    const items = valid.map((it) => ({
      material_code: it.material_code,
      material_name: it.material_name || it.material_code,
      product_category_id: form.product_category_id ?? null,
      product_category_name: form.product_category_name,
      unit: it.unit || null,
      quantity: it.quantity,
      unit_price: it.unit_price,
      tax_rate: it.tax_rate,
      price_list_id: it.price_list_id,
    }))
    const payload = {
      supplier_id: form.supplier_id,
      product_category_id: form.product_category_id ?? null,
      product_category_name: form.product_category_name,
      order_date: form.order_date,
      delivery_date: form.delivery_date || null,
      remark: form.remark || null,
      items,
    }
    if (form.id) await updateOrder(form.id, payload)
    else await createOrder(payload)
    ElMessage.success('保存成功')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function openDetail(row: PurchaseOrder) {
  detail.value = row
  detailVisible.value = true
}

async function doSubmit(row: PurchaseOrder) {
  await submitOrder(row.id)
  ElMessage.success('已提交')
  load()
}

async function doApprove(row: PurchaseOrder) {
  await approveOrder(row.id)
  ElMessage.success('审核通过')
  load()
}

async function doClose(row: PurchaseOrder) {
  await closeOrder(row.id)
  ElMessage.success('已关闭')
  load()
}

async function remove(row: PurchaseOrder) {
  await deleteOrder(row.id)
  ElMessage.success('已删除')
  load()
}

onMounted(async () => {
  suppliers.value = await listSuppliers({ is_active: true })
  categories.value = await listCategories()
  load()
})
</script>

<style scoped>
.toolbar {
  display: flex;
  gap: 10px;
  margin-bottom: 14px;
}
.toolbar__spacer {
  flex: 1;
}
.items-footer {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-top: 10px;
}
.items-total {
  font-weight: 500;
  color: var(--el-color-danger);
}
.custom-tip {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.4;
  margin-top: 2px;
}
.ro-cell {
  color: var(--el-text-color-regular);
  font-size: 12px;
}
</style>
