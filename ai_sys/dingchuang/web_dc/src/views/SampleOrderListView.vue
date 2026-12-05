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
          placeholder="搜索样品单号 / 名称"
          clearable
          style="width: 200px"
          @keyup.enter="load"
          @clear="load"
        />
        <el-button type="primary" @click="load">查询</el-button>
        <div class="toolbar__spacer" />
        <el-button type="primary" @click="openCreate">新增样品单</el-button>
      </div>

      <el-table v-loading="loading" :data="rows" border stripe>
        <el-table-column prop="sample_no" label="样品单号" width="150" />
        <el-table-column label="供应商" width="150">
          <template #default="{ row }">{{ supplierName(row.supplier_id) }}</template>
        </el-table-column>
        <el-table-column label="产品分类" width="120">
          <template #default="{ row }">{{ row.product_category_name ?? '—' }}</template>
        </el-table-column>
        <el-table-column prop="sample_name" label="样品名称" min-width="140" />
        <el-table-column label="数量" width="90" align="right">
          <template #default="{ row }">{{ row.quantity }}{{ row.unit ?? '' }}</template>
        </el-table-column>
        <el-table-column label="金额" width="100" align="right">
          <template #default="{ row }">¥{{ row.amount }}</template>
        </el-table-column>
        <el-table-column label="费用承担" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="bearerTag[row.fee_bearer]">{{ bearerText[row.fee_bearer] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="用途" width="100">
          <template #default="{ row }">{{ purposeText[row.purpose] ?? row.purpose }}</template>
        </el-table-column>
        <el-table-column prop="order_date" label="申请日期" width="110" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTag[row.status]" size="small">{{ statusText[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'draft'" link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button v-if="row.status === 'draft'" link type="success" @click="doStatus(row, 'received')">收样</el-button>
            <template v-if="row.status === 'received'">
              <el-button link type="success" @click="doStatus(row, 'accepted')">认可</el-button>
              <el-button link type="danger" @click="doStatus(row, 'rejected')">不认可</el-button>
            </template>
            <el-popconfirm v-if="row.status === 'draft'" title="确认删除该样品单？" @confirm="remove(row)">
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑样品单' : '新增样品单'" width="760px" top="5vh">
      <el-form :model="form" label-width="100px" inline>
        <el-form-item label="供应商" required>
          <el-select v-model="form.supplier_id" filterable style="width: 200px" :disabled="!!form.id">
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
      </el-form>
      <el-form :model="form" label-width="100px" inline>
        <el-form-item label="费用承担方">
          <el-select v-model="form.fee_bearer" style="width: 190px">
            <el-option label="我方" value="ours" />
            <el-option label="供应商" value="supplier" />
            <el-option label="客户" value="customer" />
          </el-select>
        </el-form-item>
        <el-form-item label="用途">
          <el-select v-model="form.purpose" style="width: 190px">
            <el-option label="产品认可" value="approval" />
            <el-option label="测试" value="test" />
            <el-option label="客户送样" value="customer" />
          </el-select>
        </el-form-item>
        <el-form-item label="申请日期" required>
          <el-date-picker v-model="form.order_date" type="date" value-format="YYYY-MM-DD" style="width: 190px" />
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="form.remark" style="width: 190px" /></el-form-item>
      </el-form>

      <el-divider content-position="left">样品明细</el-divider>
      <el-table :data="form.items" border size="small">
        <el-table-column label="产品分类" width="120">
          <template #default="{ row }">
            <span class="ro-cell">{{ row.product_category_name || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="样品名称" min-width="160">
          <template #default="{ row }">
            <el-input v-model="row.sample_name" size="small" placeholder="样品名称" />
          </template>
        </el-table-column>
        <el-table-column label="数量" width="100">
          <template #default="{ row }">
            <el-input-number v-model="row.quantity" :min="0.01" :precision="2" size="small" style="width: 100%" @change="calc" />
          </template>
        </el-table-column>
        <el-table-column label="单位" width="80">
          <template #default="{ row }"><el-input v-model="row.unit" size="small" placeholder="个/件" /></template>
        </el-table-column>
        <el-table-column label="单价" width="110">
          <template #default="{ row }">
            <el-input-number v-model="row.unit_price" :min="0" :precision="4" size="small" style="width: 100%" @change="calc" />
          </template>
        </el-table-column>
        <el-table-column label="金额" width="100" align="right">
          <template #default="{ row }">¥{{ row.amount }}</template>
        </el-table-column>
        <el-table-column label="" width="50" align="center">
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
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  changeSampleStatus,
  createSampleOrder,
  deleteSampleOrder,
  listSampleOrders,
  listSuppliers,
  updateSampleOrder,
  type SampleOrder,
  type SampleOrderItem,
  type Supplier,
} from '@/api/purchase'
import { listCategories, type ProductCategory } from '@/api/product'

const statusText: Record<string, string> = {
  draft: '草稿', received: '已收样', accepted: '已认可', rejected: '不认可',
}
const statusTag: Record<string, string> = {
  draft: 'info', received: 'warning', accepted: 'success', rejected: 'danger',
}
const bearerText: Record<string, string> = { ours: '我方', supplier: '供应商', customer: '客户' }
const bearerTag: Record<string, string> = { ours: 'primary', supplier: 'warning', customer: 'success' }
const purposeText: Record<string, string> = { approval: '产品认可', test: '测试', customer: '客户送样' }

const loading = ref(false)
const saving = ref(false)
const rows = ref<SampleOrder[]>([])
const suppliers = ref<Supplier[]>([])
const supplierId = ref<number | undefined>()
const status = ref('')
const keyword = ref('')
const dialogVisible = ref(false)
const categories = ref<ProductCategory[]>([])

const form = reactive({
  id: 0,
  supplier_id: undefined as number | undefined,
  product_category_id: undefined as number | undefined,
  product_category_name: '' as string,
  sample_name: '',
  quantity: 1,
  unit: '',
  unit_price: 0,
  fee_bearer: 'ours',
  purpose: 'approval',
  order_date: new Date().toISOString().slice(0, 10),
  remark: '',
  items: [] as SampleOrderItem[],
})

const totalAmount = computed(() =>
  form.items.reduce((sum, it) => sum + Number(it.amount || 0), 0).toFixed(2),
)

function supplierName(id: number) {
  return suppliers.value.find((s) => s.id === id)?.name ?? `#${id}`
}

function categoryName(id: number | undefined) {
  return categories.value.find((c) => c.id === id)?.name ?? ''
}

// 表头产品分类变更时强制同步到所有明细行（明细行分类只读）
function onCategoryChange(id: number | undefined) {
  form.product_category_name = categoryName(id)
  for (const it of form.items) {
    it.product_category_id = id ?? null
    it.product_category_name = form.product_category_name
  }
}

function addItem() {
  form.items.push({
    sample_name: '',
    product_category_id: form.product_category_id ?? null,
    product_category_name: form.product_category_name,
    quantity: 1,
    unit: '',
    unit_price: 0,
    amount: 0,
  })
}

async function load() {
  loading.value = true
  try {
    rows.value = await listSampleOrders({
      supplier_id: supplierId.value || undefined,
      status: status.value || undefined,
      keyword: keyword.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

function calc(row: SampleOrderItem) {
  row.amount = Number((Number(row.quantity) * Number(row.unit_price)).toFixed(2))
}

function openCreate() {
  Object.assign(form, {
    id: 0, supplier_id: supplierId.value || undefined,
    product_category_id: undefined, product_category_name: '',
    sample_name: '', quantity: 1, unit: '', unit_price: 0,
    fee_bearer: 'ours', purpose: 'approval',
    order_date: new Date().toISOString().slice(0, 10), remark: '', items: [],
  })
  addItem()
  dialogVisible.value = true
}

function openEdit(row: SampleOrder) {
  const items = (row.items ?? []).length
    ? row.items.map((it) => ({ ...it }))
    : [{
        sample_name: row.sample_name,
        product_category_id: row.product_category_id ?? null,
        product_category_name: row.product_category_name ?? '',
        quantity: Number(row.quantity), unit: row.unit ?? '',
        unit_price: Number(row.unit_price), amount: Number(row.amount || 0),
      }]
  Object.assign(form, {
    id: row.id,
    supplier_id: row.supplier_id,
    product_category_id: row.product_category_id ?? undefined,
    product_category_name: row.product_category_name ?? '',
    sample_name: row.sample_name,
    quantity: Number(row.quantity),
    unit: row.unit ?? '',
    unit_price: Number(row.unit_price),
    fee_bearer: row.fee_bearer,
    purpose: row.purpose,
    order_date: row.order_date,
    remark: row.remark ?? '',
    items,
  })
  dialogVisible.value = true
}

async function save() {
  if (!form.supplier_id) {
    ElMessage.warning('请选择供应商')
    return
  }
  const valid = form.items.filter((it) => it.sample_name && Number(it.quantity) > 0)
  if (!valid.length) {
    ElMessage.warning('请至少添加一条完整明细（样品名称 + 数量）')
    return
  }
  saving.value = true
  try {
    const items = valid.map((it) => ({
      sample_name: it.sample_name,
      product_category_id: form.product_category_id ?? null,
      product_category_name: form.product_category_name,
      quantity: it.quantity,
      unit: it.unit || null,
      unit_price: it.unit_price,
    }))
    // 主表摘要字段取第一行，兼容既有列表展示
    const first = valid[0]
    const payload = {
      supplier_id: form.supplier_id,
      product_category_id: form.product_category_id ?? null,
      product_category_name: form.product_category_name,
      sample_name: first.sample_name,
      quantity: first.quantity,
      unit: first.unit || null,
      unit_price: first.unit_price,
      fee_bearer: form.fee_bearer,
      purpose: form.purpose,
      order_date: form.order_date,
      remark: form.remark || null,
      items,
    }
    if (form.id) await updateSampleOrder(form.id, payload)
    else await createSampleOrder(payload)
    ElMessage.success('保存成功')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function doStatus(row: SampleOrder, target: string) {
  await changeSampleStatus(row.id, target)
  ElMessage.success(`已更新为「${statusText[target]}」`)
  load()
}

async function remove(row: SampleOrder) {
  await deleteSampleOrder(row.id)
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
.ro-cell {
  color: var(--el-text-color-regular);
  font-size: 12px;
}
</style>
