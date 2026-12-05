<template>
  <div class="page">
    <el-card shadow="never">
      <div class="toolbar">
        <el-select v-model="supplierId" placeholder="供应商" clearable filterable style="width: 200px" @change="load">
          <el-option v-for="s in suppliers" :key="s.id" :label="s.name" :value="s.id" />
        </el-select>
        <el-input
          v-model="keyword"
          placeholder="搜索物料编码 / 名称"
          clearable
          style="width: 220px"
          @keyup.enter="load"
          @clear="load"
        />
        <el-button type="primary" @click="load">查询</el-button>
        <div class="toolbar__spacer" />
        <el-button type="primary" @click="openCreate">新增价目</el-button>
      </div>

      <el-table v-loading="loading" :data="rows" border stripe>
        <el-table-column label="供应商" width="160">
          <template #default="{ row }">{{ supplierName(row.supplier_id) }}</template>
        </el-table-column>
        <el-table-column prop="material_code" label="物料编码" width="130" />
        <el-table-column prop="material_name" label="物料名称" min-width="150" />
        <el-table-column prop="unit" label="单位" width="70" />
        <el-table-column prop="current_price" label="当前价" width="110" align="right">
          <template #default="{ row }">¥{{ row.current_price }}</template>
        </el-table-column>
        <el-table-column prop="tax_rate" label="税率%" width="80" align="right" />
        <el-table-column prop="effective_from" label="生效日期" width="110" />
        <el-table-column prop="effective_to" label="失效日期" width="110" />
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '生效' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openChange(row)">调价</el-button>
            <el-button link type="primary" @click="openLogs(row)">调价记录</el-button>
            <el-button link @click="openEdit(row)">编辑</el-button>
            <el-popconfirm title="确认删除该价目行？" @confirm="remove(row)">
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增 / 编辑 -->
    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑价目' : '新增价目'" width="520px">
      <el-form :model="form" label-width="90px">
        <el-form-item label="供应商" required>
          <el-select v-model="form.supplier_id" filterable :disabled="!!form.id" style="width: 100%">
            <el-option v-for="s in suppliers" :key="s.id" :label="`${s.code} ${s.name}`" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="物料编码" required>
              <el-input v-model="form.material_code" :disabled="!!form.id" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="物料名称" required>
              <el-input v-model="form.material_name" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="单位"><el-input v-model="form.unit" /></el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="税率%">
              <el-input-number v-model="form.tax_rate" :min="0" :max="100" :precision="2" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="价格" required>
              <el-input-number v-model="form.current_price" :min="0" :precision="4" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="生效日期">
              <el-date-picker v-model="form.effective_from" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="失效日期">
              <el-date-picker v-model="form.effective_to" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="备注"><el-input v-model="form.remark" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <!-- 调价 -->
    <el-dialog v-model="changeVisible" title="调价" width="440px">
      <el-alert
        v-if="changeTarget"
        :title="`${supplierName(changeTarget.supplier_id)} · ${changeTarget.material_name} 当前价 ¥${changeTarget.current_price}`"
        type="info"
        :closable="false"
        style="margin-bottom: 14px"
      />
      <el-form label-width="90px">
        <el-form-item label="新价格" required>
          <el-input-number v-model="changeForm.new_price" :min="0" :precision="4" style="width: 100%" />
        </el-form-item>
        <el-form-item label="调整原因">
          <el-input v-model="changeForm.reason" type="textarea" :rows="2" placeholder="如：原材料涨价 / 年度议价" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="changeVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="doChange">确认调价</el-button>
      </template>
    </el-dialog>

    <!-- 调价记录 -->
    <el-drawer v-model="logsVisible" title="调价记录" size="420px">
      <el-timeline v-if="logs.length">
        <el-timeline-item
          v-for="log in logs"
          :key="log.id"
          :timestamp="log.changed_at?.replace('T', ' ').slice(0, 19)"
          type="primary"
        >
          <div class="log-price">
            ¥{{ log.old_price }} → <span class="log-price__new">¥{{ log.new_price }}</span>
          </div>
          <div class="log-reason">{{ log.reason || '（未填写原因）' }}</div>
        </el-timeline-item>
      </el-timeline>
      <el-empty v-else description="暂无调价记录" />
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  changePrice,
  createPriceList,
  listPriceChanges,
  listPriceList,
  listSuppliers,
  updatePriceList,
  deletePriceList,
  type PriceChange,
  type PriceList,
  type Supplier,
} from '@/api/purchase'

const loading = ref(false)
const saving = ref(false)
const rows = ref<PriceList[]>([])
const suppliers = ref<Supplier[]>([])
const supplierId = ref<number | undefined>()
const keyword = ref('')
const dialogVisible = ref(false)
const changeVisible = ref(false)
const logsVisible = ref(false)
const logs = ref<PriceChange[]>([])
const changeTarget = ref<PriceList | null>(null)

const form = reactive({
  id: 0,
  supplier_id: undefined as number | undefined,
  material_code: '',
  material_name: '',
  unit: '',
  tax_rate: 13,
  current_price: 0,
  effective_from: '',
  effective_to: '',
  remark: '',
})

const changeForm = reactive({ new_price: 0, reason: '' })

function supplierName(id: number) {
  return suppliers.value.find((s) => s.id === id)?.name ?? `#${id}`
}

async function load() {
  loading.value = true
  try {
    rows.value = await listPriceList({
      supplier_id: supplierId.value || undefined,
      keyword: keyword.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, {
    id: 0, supplier_id: supplierId.value, material_code: '', material_name: '', unit: '',
    tax_rate: 13, current_price: 0, effective_from: '', effective_to: '', remark: '',
  })
  dialogVisible.value = true
}

function openEdit(row: PriceList) {
  Object.assign(form, {
    id: row.id,
    supplier_id: row.supplier_id,
    material_code: row.material_code,
    material_name: row.material_name,
    unit: row.unit ?? '',
    tax_rate: Number(row.tax_rate),
    current_price: Number(row.current_price),
    effective_from: row.effective_from ?? '',
    effective_to: row.effective_to ?? '',
    remark: row.remark ?? '',
  })
  dialogVisible.value = true
}

async function save() {
  if (!form.supplier_id || !form.material_code || !form.material_name) {
    ElMessage.warning('请填写供应商、物料编码和名称')
    return
  }
  saving.value = true
  try {
    const payload = {
      supplier_id: form.supplier_id,
      material_code: form.material_code,
      material_name: form.material_name,
      unit: form.unit || null,
      tax_rate: form.tax_rate,
      current_price: form.current_price,
      effective_from: form.effective_from || null,
      effective_to: form.effective_to || null,
      remark: form.remark || null,
    }
    if (form.id) {
      // 编辑不允许改价格，价格必须走调价接口留痕
      const { current_price: _p, ...rest } = payload
      await updatePriceList(form.id, rest)
    } else {
      await createPriceList(payload)
    }
    ElMessage.success('保存成功')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

function openChange(row: PriceList) {
  changeTarget.value = row
  changeForm.new_price = Number(row.current_price)
  changeForm.reason = ''
  changeVisible.value = true
}

async function doChange() {
  if (!changeTarget.value) return
  saving.value = true
  try {
    await changePrice(changeTarget.value.id, {
      new_price: changeForm.new_price,
      reason: changeForm.reason || undefined,
    })
    ElMessage.success('调价成功')
    changeVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function openLogs(row: PriceList) {
  logs.value = await listPriceChanges(row.id)
  logsVisible.value = true
}

async function remove(row: PriceList) {
  await deletePriceList(row.id)
  ElMessage.success('已删除')
  load()
}

onMounted(async () => {
  suppliers.value = await listSuppliers({ is_active: true })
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
.log-price {
  font-size: 14px;
}
.log-price__new {
  color: var(--el-color-primary);
  font-weight: 500;
}
.log-reason {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  margin-top: 2px;
}
</style>
