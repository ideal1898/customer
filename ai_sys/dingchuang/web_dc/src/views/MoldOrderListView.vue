<template>
  <div class="page">
    <el-card shadow="never">
      <div class="toolbar">
        <el-select v-model="supplierId" placeholder="供应商" clearable filterable style="width: 200px" @change="load">
          <el-option v-for="s in suppliers" :key="s.id" :label="s.name" :value="s.id" />
        </el-select>
        <el-input
          v-model="keyword"
          placeholder="搜索订单号 / 模具编号 / 名称"
          clearable
          style="width: 240px"
          @keyup.enter="load"
          @clear="load"
        />
        <el-button type="primary" @click="load">查询</el-button>
        <div class="toolbar__spacer" />
        <el-button type="primary" @click="openCreate">新增模具订单</el-button>
      </div>

      <el-table v-loading="loading" :data="rows" border stripe>
        <el-table-column prop="order_no" label="订单号" width="150" />
        <el-table-column label="供应商" width="140">
          <template #default="{ row }">{{ supplierName(row.supplier_id) }}</template>
        </el-table-column>
        <el-table-column label="产品分类" width="120">
          <template #default="{ row }">{{ row.product_category_name ?? '—' }}</template>
        </el-table-column>
        <el-table-column prop="mold_code" label="模具编号" width="120" />
        <el-table-column prop="mold_name" label="模具名称" min-width="130" />
        <el-table-column prop="cavity_count" label="腔穴数" width="80" align="center" />
        <el-table-column prop="total_price" label="总价" width="110" align="right">
          <template #default="{ row }">¥{{ row.total_price }}</template>
        </el-table-column>
        <el-table-column label="付款进度" width="120">
          <template #default="{ row }">{{ paidCount(row) }}/{{ row.payment_nodes.length }} 期</template>
        </el-table-column>
        <el-table-column prop="expected_delivery" label="预计交模" width="110" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTag[row.status]" size="small">{{ statusText[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="240" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-dropdown v-if="nextStatuses(row.status).length" @command="(t: string) => doStatus(row, t)">
              <el-button link type="warning">
                推进<el-icon><ArrowDown /></el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item v-for="t in nextStatuses(row.status)" :key="t" :command="t">
                    {{ statusText[t] }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
            <el-popconfirm
              v-if="row.status === 'designing'"
              title="确认删除该模具订单？"
              @confirm="remove(row)"
            >
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑模具订单' : '新增模具订单'" width="1100px" top="5vh">
      <el-form :model="form" label-width="100px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="供应商" required>
              <el-select v-model="form.supplier_id" filterable style="width: 100%" :disabled="!!form.id">
                <el-option v-for="s in suppliers" :key="s.id" :label="`${s.code} ${s.name}`" :value="s.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="产品分类">
              <el-select
                v-model="form.product_category_id"
                filterable
                clearable
                placeholder="单选产品分类"
                style="width: 100%"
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
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="下单日期" required>
              <el-date-picker v-model="form.order_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="预计交模">
              <el-date-picker v-model="form.expected_delivery" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="备注"><el-input v-model="form.remark" /></el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="验收标准">
          <el-input v-model="form.acceptance_criteria" type="textarea" :rows="2" />
        </el-form-item>

        <el-divider content-position="left">模具明细</el-divider>
        <el-table :data="form.items" border size="small">
          <el-table-column label="产品分类" width="120">
            <template #default="{ row }">
              <span class="ro-cell">{{ row.product_category_name || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="模具编号" width="130">
            <template #default="{ row }"><el-input v-model="row.mold_code" size="small" placeholder="MJ-2026-001" /></template>
          </el-table-column>
          <el-table-column label="模具名称" min-width="140">
            <template #default="{ row }"><el-input v-model="row.mold_name" size="small" /></template>
          </el-table-column>
          <el-table-column label="腔穴数" width="90">
            <template #default="{ row }"><el-input-number v-model="row.cavity_count" :min="1" size="small" style="width: 100%" /></template>
          </el-table-column>
          <el-table-column label="材质" width="90">
            <template #default="{ row }"><el-input v-model="row.mold_material" size="small" placeholder="S136" /></template>
          </el-table-column>
          <el-table-column label="寿命(模次)" width="110">
            <template #default="{ row }"><el-input-number v-model="row.life_cycles" :min="0" :step="10000" size="small" style="width: 100%" /></template>
          </el-table-column>
          <el-table-column label="开模价格" width="110" align="right">
            <template #default="{ row }">
              <el-input-number v-model="row.price" :min="0" :precision="2" size="small" controls-position="right" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="" width="50" align="center">
            <template #default="{ $index }">
              <el-button link type="danger" size="small" @click="form.items.splice($index, 1)">删</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="items-footer">
          <el-button size="small" @click="addItem()">＋ 添加明细</el-button>
          <span class="items-total">开模总价：¥{{ totalPrice }}</span>
        </div>

        <el-divider content-position="left">付款节点</el-divider>
        <el-table :data="form.payment_nodes" border size="small">
          <el-table-column label="期数" width="80" align="center">
            <template #default="{ row }">{{ row.stage_no }}</template>
          </el-table-column>
          <el-table-column label="比例%" width="120">
            <template #default="{ row }">
              <el-input-number v-model="row.ratio" :min="0" :max="100" :precision="1" size="small" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="金额" width="150">
            <template #default="{ row }">
              <el-input-number v-model="row.amount" :min="0" :precision="2" size="small" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="触发条件" min-width="180">
            <template #default="{ row }">
              <el-input v-model="row.trigger_desc" size="small" placeholder="如：设计确认后 / 试模合格后" />
            </template>
          </el-table-column>
          <el-table-column label="已付" width="70" align="center">
            <template #default="{ row }">
              <el-checkbox v-model="row.is_paid" />
            </template>
          </el-table-column>
          <el-table-column label="" width="60" align="center">
            <template #default="{ $index }">
              <el-button link type="danger" size="small" @click="form.payment_nodes.splice($index, 1)">删</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-button size="small" style="margin-top: 8px" @click="addNode">＋ 添加付款节点</el-button>
      </el-form>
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
import { ArrowDown } from '@element-plus/icons-vue'
import {
  changeMoldStatus,
  createMoldOrder,
  deleteMoldOrder,
  listMoldOrders,
  listSuppliers,
  updateMoldOrder,
  type MoldOrder,
  type MoldOrderItem,
  type MoldPaymentNode,
  type Supplier,
} from '@/api/purchase'
import { listCategories, type ProductCategory } from '@/api/product'

const statusText: Record<string, string> = {
  designing: '设计中', molding: '开模中', trial: '试模', accepted: '已验收', settled: '已结清',
}
const statusTag: Record<string, string> = {
  designing: 'info', molding: 'warning', trial: 'warning', accepted: 'primary', settled: 'success',
}
const FLOW: Record<string, string[]> = {
  designing: ['molding', 'accepted'],
  molding: ['trial', 'accepted'],
  trial: ['accepted'],
  accepted: ['settled'],
  settled: [],
}

const loading = ref(false)
const saving = ref(false)
const rows = ref<MoldOrder[]>([])
const suppliers = ref<Supplier[]>([])
const supplierId = ref<number | undefined>()
const keyword = ref('')
const dialogVisible = ref(false)
const categories = ref<ProductCategory[]>([])

const form = reactive({
  id: 0,
  supplier_id: undefined as number | undefined,
  product_category_id: undefined as number | undefined,
  product_category_name: '' as string,
  mold_code: '',
  mold_name: '',
  cavity_count: undefined as number | undefined,
  mold_material: '',
  life_cycles: undefined as number | undefined,
  total_price: 0,
  acceptance_criteria: '',
  order_date: new Date().toISOString().slice(0, 10),
  expected_delivery: '',
  remark: '',
  items: [] as MoldOrderItem[],
  payment_nodes: [] as MoldPaymentNode[],
})

const totalPrice = computed(() =>
  form.items.reduce((sum, it) => sum + Number(it.price || 0), 0).toFixed(2),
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
    product_category_id: form.product_category_id ?? null,
    product_category_name: form.product_category_name,
    mold_code: '',
    mold_name: '',
    cavity_count: null,
    mold_material: '',
    life_cycles: null,
    price: 0,
  })
}
function nextStatuses(status: string) {
  return FLOW[status] ?? []
}
function paidCount(row: MoldOrder) {
  return row.payment_nodes.filter((n) => n.is_paid).length
}

async function load() {
  loading.value = true
  try {
    rows.value = await listMoldOrders({
      supplier_id: supplierId.value || undefined,
      keyword: keyword.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

function addNode() {
  form.payment_nodes.push({
    stage_no: form.payment_nodes.length + 1,
    ratio: 0,
    amount: 0,
    trigger_desc: '',
    is_paid: false,
  })
}

function openCreate() {
  Object.assign(form, {
    id: 0, supplier_id: supplierId.value || undefined,
    product_category_id: undefined, product_category_name: '',
    mold_code: '', mold_name: '',
    cavity_count: undefined, mold_material: '', life_cycles: undefined, total_price: 0,
    acceptance_criteria: '', order_date: new Date().toISOString().slice(0, 10),
    expected_delivery: '', remark: '', items: [], payment_nodes: [],
  })
  addItem()
  addNode()
  dialogVisible.value = true
}

function openEdit(row: MoldOrder) {
  const items = (row.items ?? []).length
    ? row.items.map((it) => ({ ...it }))
    : [{
        product_category_id: row.product_category_id ?? null,
        product_category_name: row.product_category_name ?? '',
        mold_code: row.mold_code,
        mold_name: row.mold_name,
        cavity_count: row.cavity_count ?? null,
        mold_material: row.mold_material ?? '',
        life_cycles: row.life_cycles ?? null,
        price: Number(row.total_price),
      }]
  Object.assign(form, {
    id: row.id,
    supplier_id: row.supplier_id,
    product_category_id: row.product_category_id ?? undefined,
    product_category_name: row.product_category_name ?? '',
    mold_code: row.mold_code,
    mold_name: row.mold_name,
    cavity_count: row.cavity_count ?? undefined,
    mold_material: row.mold_material ?? '',
    life_cycles: row.life_cycles ?? undefined,
    total_price: Number(row.total_price),
    acceptance_criteria: row.acceptance_criteria ?? '',
    order_date: row.order_date,
    expected_delivery: row.expected_delivery ?? '',
    remark: row.remark ?? '',
    items,
    payment_nodes: row.payment_nodes.map((n) => ({ ...n })),
  })
  dialogVisible.value = true
}

async function save() {
  if (!form.supplier_id) {
    ElMessage.warning('请选择供应商')
    return
  }
  const valid = form.items.filter((it) => it.mold_code && it.mold_name)
  if (!valid.length) {
    ElMessage.warning('请至少添加一条完整明细（模具编号 + 名称）')
    return
  }
  saving.value = true
  try {
    const nodes = form.payment_nodes.map((n, i) => ({
      stage_no: i + 1,
      ratio: n.ratio,
      amount: n.amount,
      trigger_desc: n.trigger_desc || null,
      is_paid: n.is_paid,
    }))
    const items = valid.map((it) => ({
      mold_code: it.mold_code,
      mold_name: it.mold_name,
      cavity_count: it.cavity_count ?? null,
      mold_material: it.mold_material || null,
      life_cycles: it.life_cycles ?? null,
      price: it.price,
    }))
    const first = valid[0]
    const total = Number(totalPrice.value)
    const base = {
      product_category_id: form.product_category_id ?? null,
      product_category_name: form.product_category_name,
      // 主表摘要取第一行，兼容既有列表展示
      mold_code: first.mold_code,
      mold_name: first.mold_name,
      cavity_count: first.cavity_count ?? null,
      mold_material: first.mold_material ?? null,
      life_cycles: first.life_cycles ?? null,
      total_price: total,
      acceptance_criteria: form.acceptance_criteria || null,
      expected_delivery: form.expected_delivery || null,
      remark: form.remark || null,
      items,
      payment_nodes: nodes,
    }
    if (form.id) {
      await updateMoldOrder(form.id, base)
    } else {
      await createMoldOrder({
        ...base,
        supplier_id: form.supplier_id,
        order_date: form.order_date,
      })
    }
    ElMessage.success('保存成功')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function doStatus(row: MoldOrder, target: string) {
  await changeMoldStatus(row.id, target)
  ElMessage.success(`已推进到「${statusText[target]}」`)
  load()
}

async function remove(row: MoldOrder) {
  await deleteMoldOrder(row.id)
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
