<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <div class="card-header__left">
          <span class="card-header__title">{{ config.title }}</span>
          <el-tooltip :content="config.tip" placement="bottom">
            <el-icon class="hint-icon"><InfoFilled /></el-icon>
          </el-tooltip>
        </div>
        <div class="card-header__actions">
          <el-select
            v-model="filterStatus"
            placeholder="全部状态"
            clearable
            style="width: 120px"
            @change="loadDocs"
          >
            <el-option label="草稿" value="draft" />
            <el-option label="已审核" value="approved" />
            <el-option label="已作废" value="cancelled" />
          </el-select>
          <el-select
            v-model="filterWarehouse"
            placeholder="全部仓库"
            clearable
            style="width: 150px"
            @change="loadDocs"
          >
            <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
          </el-select>
          <el-input
            v-model="keyword"
            placeholder="单号 / 来源单号 / 备注"
            clearable
            style="width: 200px"
            @keyup.enter="loadDocs"
            @clear="loadDocs"
          />
          <el-button type="primary" @click="openCreate">新建{{ config.title }}</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="docs" row-key="id" stripe border>
      <el-table-column type="expand">
        <template #default="{ row }">
          <div class="items-panel">
            <el-table :data="row.items" size="small" border>
              <el-table-column prop="line_no" label="#" width="50" />
              <el-table-column prop="product_code" label="产品编码" width="130" />
              <el-table-column prop="product_name" label="产品名称" min-width="160" />
              <el-table-column prop="batch_no" label="批次号" width="130">
                <template #default="{ row: it }">{{ it.batch_no || '无批次' }}</template>
              </el-table-column>
              <el-table-column
                v-if="config.itemMode === 'stocktake'"
                prop="book_quantity"
                label="账面数"
                width="100"
              />
              <el-table-column
                v-if="config.itemMode === 'stocktake'"
                prop="actual_quantity"
                label="实盘数"
                width="100"
              />
              <el-table-column
                v-else-if="config.itemMode === 'inspection'"
                prop="quantity"
                label="送检数"
                width="100"
              />
              <el-table-column
                v-if="config.itemMode === 'inspection'"
                prop="qualified_quantity"
                label="合格数"
                width="100"
              />
              <el-table-column
                v-if="config.itemMode === 'inspection'"
                prop="unqualified_quantity"
                label="不合格数"
                width="100"
              />
              <el-table-column
                v-if="config.itemMode === 'qty'"
                prop="quantity"
                :label="config.qtyLabel"
                width="110"
              />
              <el-table-column prop="unit" label="单位" width="70" />
              <el-table-column prop="remark" label="备注" min-width="140" />
            </el-table>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="doc_no" label="单据号" width="150" />
      <el-table-column prop="warehouse_name" label="仓库" min-width="130" />
      <el-table-column v-if="config.needTarget" :label="config.targetLabel" min-width="130">
        <template #default="{ row }">{{ row.target_warehouse_name || '—' }}</template>
      </el-table-column>
      <el-table-column v-if="config.sourceKind" label="来源单据" width="150">
        <template #default="{ row }">{{ row.source_doc_no || '—' }}</template>
      </el-table-column>
      <el-table-column prop="biz_date" label="业务日期" width="115" />
      <el-table-column prop="total_quantity" label="合计数量" width="100" />
      <el-table-column label="状态" width="95">
        <template #default="{ row }">
          <el-tag :type="statusTagType(row.status)" size="small">
            {{ DOC_STATUS_LABELS[row.status as DocStatus] }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="creator_name" label="制单人" width="100">
        <template #default="{ row }">{{ row.creator_name || '—' }}</template>
      </el-table-column>
      <el-table-column prop="approver_name" label="审核人" width="100">
        <template #default="{ row }">{{ row.approver_name || '—' }}</template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="140" show-overflow-tooltip>
        <template #default="{ row }">{{ row.remark || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button v-if="row.status === 'draft'" link type="primary" @click="openEdit(row)">
            编辑
          </el-button>
          <el-button v-if="row.status === 'draft'" link type="success" @click="handleApprove(row)">
            审核
          </el-button>
          <el-button v-if="row.status !== 'cancelled'" link type="warning" @click="handleCancel(row)">
            作废
          </el-button>
          <el-button v-if="row.status === 'draft'" link type="danger" @click="handleDelete(row)">
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog
      v-model="dialogVisible"
      :title="editing ? `编辑${config.title}` : `新建${config.title}`"
      width="1080px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-row :gutter="12">
          <el-col :span="config.needTarget ? 8 : 12">
            <el-form-item label="仓库" prop="warehouse_id">
              <el-select v-model="form.warehouse_id" filterable placeholder="选择仓库" style="width: 100%">
                <el-option v-for="w in warehouses" :key="w.id" :label="`${w.name}（${w.code}）`" :value="w.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="config.needTarget" :span="8">
            <el-form-item :label="config.targetLabel" prop="target_warehouse_id">
              <el-select v-model="form.target_warehouse_id" filterable placeholder="选择仓库" style="width: 100%">
                <el-option v-for="w in warehouses" :key="w.id" :label="`${w.name}（${w.code}）`" :value="w.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="业务日期" prop="biz_date">
              <el-date-picker
                v-model="form.biz_date"
                type="date"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item v-if="config.sourceKind" :label="config.sourceKind === 'po' ? '采购订单' : '收货单'">
          <el-select
            v-model="sourceDocId"
            filterable
            clearable
            :placeholder="config.sourceKind === 'po' ? '可不关联，手工录入' : '选择待质检的收货单'"
            style="width: 100%"
            @change="handleSourceChange"
          >
            <el-option
              v-for="opt in sourceOptions"
              :key="opt.id"
              :label="sourceLabel(opt)"
              :value="opt.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="明细">
          <div class="items-editor">
            <div class="items-editor__bar">
              <el-button size="small" @click="addItem">添加行</el-button>
              <el-button
                v-if="config.itemMode === 'stocktake'"
                size="small"
                type="primary"
                plain
                :disabled="!form.warehouse_id"
                @click="loadBookStock"
              >
                载入账面库存
              </el-button>
              <span class="items-editor__total">合计：{{ itemsTotal }}</span>
            </div>
            <el-table :data="form.items" size="small" border>
              <el-table-column label="产品" min-width="230">
                <template #default="{ row }">
                  <el-select
                    v-model="row.product_id"
                    filterable
                    placeholder="搜索编码/名称"
                    style="width: 100%"
                  >
                    <el-option
                      v-for="p in products"
                      :key="p.id"
                      :label="`${p.code} ${p.name}`"
                      :value="p.id"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="批次号" width="140">
                <template #default="{ row }">
                  <el-input v-model="row.batch_no" placeholder="可空=无批次" />
                </template>
              </el-table-column>
              <el-table-column
                v-if="config.itemMode !== 'stocktake'"
                label="生产日期"
                width="150"
              >
                <template #default="{ row }">
                  <el-date-picker
                    v-model="row.production_date"
                    type="date"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                  />
                </template>
              </el-table-column>
              <template v-if="config.itemMode === 'stocktake'">
                <el-table-column label="账面数" width="100">
                  <template #default="{ row }">
                    <el-input-number v-model="row.book_quantity" :min="0" :controls="false" style="width: 100%" />
                  </template>
                </el-table-column>
                <el-table-column label="实盘数" width="110">
                  <template #default="{ row }">
                    <el-input-number v-model="row.actual_quantity" :min="0" :controls="false" style="width: 100%" />
                  </template>
                </el-table-column>
                <el-table-column label="差异" width="80">
                  <template #default="{ row }">
                    <span :class="diffClass(row)">{{ diffText(row) }}</span>
                  </template>
                </el-table-column>
              </template>
              <template v-else-if="config.itemMode === 'inspection'">
                <el-table-column label="送检数" width="100">
                  <template #default="{ row }">
                    <el-input-number v-model="row.quantity" :min="0" :controls="false" style="width: 100%" />
                  </template>
                </el-table-column>
                <el-table-column label="合格数" width="100">
                  <template #default="{ row }">
                    <el-input-number v-model="row.qualified_quantity" :min="0" :controls="false" style="width: 100%" />
                  </template>
                </el-table-column>
                <el-table-column label="不合格数" width="100">
                  <template #default="{ row }">
                    <el-input-number
                      v-model="row.unqualified_quantity"
                      :min="0"
                      :controls="false"
                      style="width: 100%"
                    />
                  </template>
                </el-table-column>
              </template>
              <el-table-column v-else :label="config.qtyLabel" width="120">
                <template #default="{ row }">
                  <el-input-number v-model="row.quantity" :min="0" :controls="false" style="width: 100%" />
                </template>
              </el-table-column>
              <el-table-column label="备注" min-width="140">
                <template #default="{ row }">
                  <el-input v-model="row.remark" placeholder="选填" />
                </template>
              </el-table-column>
              <el-table-column label="" width="60">
                <template #default="{ $index }">
                  <el-button link type="danger" @click="form.items.splice($index, 1)">删除</el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-form-item>

        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存草稿</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { InfoFilled } from '@element-plus/icons-vue'
import { listProducts, type Product } from '@/api/product'
import { listInventories, listWarehouses, type InventoryRow, type Warehouse } from '@/api/warehouse'
import {
  DOC_STATUS_LABELS,
  approveDoc,
  cancelDoc,
  createDoc,
  deleteDoc,
  listDocs,
  listPoOptions,
  listReceiptOptions,
  updateDoc,
  type DocItemPayload,
  type DocStatus,
  type DocType,
  type PoOption,
  type WarehouseDoc,
} from '@/api/warehouseDoc'
import { DOC_CONFIGS } from './docConfig'

interface FormItem {
  product_id: number | null
  batch_no: string
  production_date: string | null
  quantity: number
  book_quantity: number | null
  actual_quantity: number | null
  qualified_quantity: number | null
  unqualified_quantity: number | null
  remark: string
}

const route = useRoute()
const docType = computed(() => (route.meta.docType as DocType) || 'inbound')
const config = computed(() => DOC_CONFIGS[docType.value])

const loading = ref(false)
const saving = ref(false)
const docs = ref<WarehouseDoc[]>([])
const warehouses = ref<Warehouse[]>([])
const products = ref<Product[]>([])
const poOptions = ref<PoOption[]>([])
const receipts = ref<WarehouseDoc[]>([])

const filterStatus = ref<DocStatus | ''>('')
const filterWarehouse = ref<number | ''>('')
const keyword = ref('')

const dialogVisible = ref(false)
const editing = ref<WarehouseDoc | null>(null)
const formRef = ref<FormInstance>()
const sourceDocId = ref<number | null>(null)

const emptyItem = (): FormItem => ({
  product_id: null,
  batch_no: '',
  production_date: null,
  quantity: 0,
  book_quantity: null,
  actual_quantity: null,
  qualified_quantity: null,
  unqualified_quantity: null,
  remark: '',
})

const form = reactive({
  warehouse_id: null as number | null,
  target_warehouse_id: null as number | null,
  biz_date: new Date().toISOString().slice(0, 10),
  remark: '',
  items: [] as FormItem[],
})

const rules: FormRules = {
  warehouse_id: [{ required: true, message: '请选择仓库', trigger: 'change' }],
  target_warehouse_id: [{ required: true, message: '请选择目标仓库', trigger: 'change' }],
  biz_date: [{ required: true, message: '请选择业务日期', trigger: 'change' }],
}

const statusTagType = (status: string) =>
  status === 'approved' ? 'success' : status === 'cancelled' ? 'info' : 'warning'

const itemsTotal = computed(() => {
  if (config.value.itemMode === 'stocktake') {
    return form.items.reduce((sum, it) => sum + (Number(it.actual_quantity) || 0), 0)
  }
  return form.items.reduce((sum, it) => sum + (Number(it.quantity) || 0), 0)
})

const diffText = (row: FormItem) => {
  if (row.actual_quantity == null || row.book_quantity == null) return '—'
  const diff = Number(row.actual_quantity) - Number(row.book_quantity)
  return diff > 0 ? `+${diff}` : String(diff)
}
const diffClass = (row: FormItem) => {
  if (row.actual_quantity == null || row.book_quantity == null) return ''
  const diff = Number(row.actual_quantity) - Number(row.book_quantity)
  return diff > 0 ? 'diff-up' : diff < 0 ? 'diff-down' : ''
}

const sourceOptions = computed(() =>
  config.value.sourceKind === 'po' ? poOptions.value : receipts.value,
)
const sourceLabel = (opt: PoOption | WarehouseDoc) =>
  'order_no' in opt
    ? `${opt.order_no}${opt.supplier_name ? ` · ${opt.supplier_name}` : ''}`
    : `${opt.doc_no} · ${opt.warehouse_name || ''}`

async function loadDocs() {
  loading.value = true
  try {
    docs.value = await listDocs({
      doc_type: docType.value,
      status: filterStatus.value || undefined,
      warehouse_id: filterWarehouse.value || undefined,
      keyword: keyword.value || undefined,
      limit: 200,
    })
  } finally {
    loading.value = false
  }
}

async function loadBasics() {
  const [ws, ps] = await Promise.all([
    listWarehouses(),
    listProducts({ limit: 500, status: 'active' }),
  ])
  warehouses.value = ws
  products.value = ps
}

function resetForm() {
  Object.assign(form, {
    warehouse_id: null,
    target_warehouse_id: null,
    biz_date: new Date().toISOString().slice(0, 10),
    remark: '',
    items: [emptyItem()],
  })
  sourceDocId.value = null
}

function openCreate() {
  editing.value = null
  resetForm()
  dialogVisible.value = true
  ensureSources()
}

async function openEdit(row: WarehouseDoc) {
  editing.value = row
  resetForm()
  Object.assign(form, {
    warehouse_id: row.warehouse_id,
    target_warehouse_id: row.target_warehouse_id ?? null,
    biz_date: row.biz_date,
    remark: row.remark || '',
    items: row.items.map((it) => ({
      product_id: it.product_id,
      batch_no: it.batch_no || '',
      production_date: it.production_date ?? null,
      quantity: Number(it.quantity) || 0,
      book_quantity: it.book_quantity == null ? null : Number(it.book_quantity),
      actual_quantity: it.actual_quantity == null ? null : Number(it.actual_quantity),
      qualified_quantity: it.qualified_quantity == null ? null : Number(it.qualified_quantity),
      unqualified_quantity:
        it.unqualified_quantity == null ? null : Number(it.unqualified_quantity),
      remark: it.remark || '',
    })),
  })
  sourceDocId.value = row.source_doc_id ?? null
  dialogVisible.value = true
  ensureSources()
}

async function ensureSources() {
  if (!config.value.sourceKind) return
  try {
    if (config.value.sourceKind === 'po') {
      if (!poOptions.value.length) poOptions.value = await listPoOptions()
    } else if (!receipts.value.length) {
      receipts.value = await listReceiptOptions()
    }
  } catch {
    /* 选项加载失败不阻塞手工录入 */
  }
}

function addItem() {
  form.items.push(emptyItem())
}

function handleSourceChange(id: number | null) {
  if (!id) return
  if (config.value.sourceKind === 'po') {
    const po = poOptions.value.find((o) => o.id === id)
    if (!po) return
    form.items = po.items.map((it) => {
      const remain = Number(it.quantity) - Number(it.received_qty)
      return {
        ...emptyItem(),
        product_id: it.product_id ?? null,
        quantity: remain > 0 ? remain : 0,
        remark: it.product_id ? '' : `物料 ${it.material_code} 未匹配产品，请手动选择`,
      }
    })
  } else {
    const receipt = receipts.value.find((r) => r.id === id)
    if (!receipt) return
    form.warehouse_id = form.warehouse_id || receipt.warehouse_id
    form.items = receipt.items.map((it) => ({
      ...emptyItem(),
      product_id: it.product_id,
      batch_no: it.batch_no || '',
      production_date: it.production_date ?? null,
      quantity: Number(it.quantity) || 0,
      qualified_quantity: Number(it.quantity) || 0,
      unqualified_quantity: 0,
    }))
  }
}

async function loadBookStock() {
  if (!form.warehouse_id) return
  const rows: InventoryRow[] = await listInventories({
    warehouse_id: form.warehouse_id,
    only_in_stock: true,
    limit: 1000,
  })
  form.items = rows.map((row) => ({
    ...emptyItem(),
    product_id: row.product_id,
    batch_no: row.batch_no || '',
    production_date: row.production_date ?? null,
    book_quantity: Number(row.quantity) || 0,
    actual_quantity: Number(row.quantity) || 0,
  }))
  if (!form.items.length) ElMessage.warning('该仓库暂无库存可盘点，可手工添加行')
  else ElMessage.success(`已载入 ${form.items.length} 行账面库存`)
}

function buildPayload(): { items: DocItemPayload[]; ok: boolean } {
  const mode = config.value.itemMode
  const items: DocItemPayload[] = []
  for (const it of form.items) {
    if (!it.product_id) {
      ElMessage.error('明细中存在未选择产品的行')
      return { items: [], ok: false }
    }
    if (mode === 'stocktake') {
      if (it.actual_quantity == null) {
        ElMessage.error('盘点行必须填写实盘数')
        return { items: [], ok: false }
      }
      items.push({
        product_id: it.product_id,
        batch_no: it.batch_no || '',
        production_date: it.production_date,
        quantity: Number(it.actual_quantity),
        book_quantity: it.book_quantity,
        actual_quantity: Number(it.actual_quantity),
        remark: it.remark || null,
      })
    } else if (mode === 'inspection') {
      const qualified = Number(it.qualified_quantity) || 0
      const unqualified = Number(it.unqualified_quantity) || 0
      if (qualified + unqualified <= 0) {
        ElMessage.error('质检行必须填写合格或不合格数量')
        return { items: [], ok: false }
      }
      items.push({
        product_id: it.product_id,
        batch_no: it.batch_no || '',
        production_date: it.production_date,
        quantity: Number(it.quantity) || qualified + unqualified,
        qualified_quantity: qualified,
        unqualified_quantity: unqualified,
        remark: it.remark || null,
      })
    } else {
      if (!(Number(it.quantity) > 0)) {
        ElMessage.error('明细数量必须大于 0')
        return { items: [], ok: false }
      }
      items.push({
        product_id: it.product_id,
        batch_no: it.batch_no || '',
        production_date: it.production_date,
        quantity: Number(it.quantity),
        remark: it.remark || null,
      })
    }
  }
  return { items, ok: items.length > 0 }
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  const { items, ok } = buildPayload()
  if (!ok) return

  const sourceDoc =
    config.value.sourceKind && sourceDocId.value
      ? config.value.sourceKind === 'po'
        ? poOptions.value.find((o) => o.id === sourceDocId.value)
        : receipts.value.find((r) => r.id === sourceDocId.value)
      : undefined

  const payload = {
    warehouse_id: form.warehouse_id as number,
    target_warehouse_id: config.value.needTarget ? form.target_warehouse_id : null,
    biz_date: form.biz_date,
    remark: form.remark || null,
    items,
    source_doc_type: sourceDoc
      ? config.value.sourceKind === 'po'
        ? 'purchase_order'
        : 'receipt'
      : null,
    source_doc_id: sourceDoc ? sourceDoc.id : null,
    source_doc_no: sourceDoc
      ? 'order_no' in sourceDoc
        ? sourceDoc.order_no
        : sourceDoc.doc_no
      : null,
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateDoc(editing.value.id, payload)
      ElMessage.success('保存成功')
    } else {
      await createDoc({ ...payload, doc_type: docType.value })
      ElMessage.success('创建成功，可继续审核')
    }
    dialogVisible.value = false
    await loadDocs()
  } finally {
    saving.value = false
  }
}

async function handleApprove(row: WarehouseDoc) {
  try {
    await ElMessageBox.confirm(
      `审核后将立即${stockEffectText()}，确定审核「${row.doc_no}」吗？`,
      '审核确认',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await approveDoc(row.id)
  ElMessage.success('审核成功')
  await loadDocs()
}

function stockEffectText() {
  switch (docType.value) {
    case 'receipt':
      return '进入待质检状态（暂不影响库存）'
    case 'inspection':
      return '按合格数生成入库单并增加库存'
    case 'inbound':
    case 'sales_return':
    case 'removal':
      return '增加库存'
    case 'outbound':
      return '扣减库存'
    case 'transfer':
    case 'overseas_stocking':
      return '调出仓扣减、目标仓增加库存'
    case 'stocktake':
      return '按实盘数调整库存'
    default:
      return '影响库存'
  }
}

async function handleCancel(row: WarehouseDoc) {
  try {
    await ElMessageBox.confirm(
      row.status === 'approved'
        ? `「${row.doc_no}」已审核，作废将按原流水反向冲销库存，确定吗？`
        : `确定作废「${row.doc_no}」吗？`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await cancelDoc(row.id)
  ElMessage.success('已作废')
  await loadDocs()
}

async function handleDelete(row: WarehouseDoc) {
  try {
    await ElMessageBox.confirm(`确定删除草稿「${row.doc_no}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteDoc(row.id)
  ElMessage.success('删除成功')
  await loadDocs()
}

watch(
  () => route.meta.docType,
  () => {
    filterStatus.value = ''
    keyword.value = ''
    loadDocs()
  },
)

onMounted(async () => {
  await loadBasics()
  await loadDocs()
  await ensureSources()
})
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-header__left {
  display: flex;
  align-items: center;
  gap: 6px;
}

.card-header__title {
  font-weight: 600;
}

.hint-icon {
  color: #909399;
  cursor: help;
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.items-panel {
  padding: 4px 16px 12px 48px;
}

.items-editor {
  width: 100%;
}

.items-editor__bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.items-editor__total {
  margin-left: auto;
  color: #606266;
  font-size: 13px;
}

.diff-up {
  color: #f56c6c;
  font-weight: 600;
}

.diff-down {
  color: #67c23a;
  font-weight: 600;
}
</style>
