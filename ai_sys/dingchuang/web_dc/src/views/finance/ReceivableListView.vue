<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <div>
          <span class="card-header__title">应收台账</span>
          <span class="card-header__hint">登记客户应收，收款单核销时按此扣减余额</span>
        </div>
        <div class="card-header__actions">
          <el-button type="primary" @click="openCreate">登记应收</el-button>
          <el-button @click="load">刷新</el-button>
        </div>
      </div>
    </template>

    <div class="summary-row">
      <div class="summary-card">
        <div class="summary-card__label">应收笔数</div>
        <div class="summary-card__value">{{ summary?.count ?? 0 }}</div>
      </div>
      <div class="summary-card">
        <div class="summary-card__label">应收合计（折人民币）</div>
        <div class="summary-card__value">¥ {{ money(summary?.total_cny) }}</div>
      </div>
      <div class="summary-card">
        <div class="summary-card__label">已收合计</div>
        <div class="summary-card__value">¥ {{ money(summary?.received_cny) }}</div>
      </div>
      <div class="summary-card">
        <div class="summary-card__label">未收余额</div>
        <div class="summary-card__value warn">¥ {{ money(summary?.balance_cny) }}</div>
      </div>
      <div class="summary-card">
        <div class="summary-card__label">已逾期笔数</div>
        <div class="summary-card__value danger">{{ summary?.overdue_count ?? 0 }}</div>
      </div>
    </div>

    <div class="filter-row">
      <el-input
        v-model="keyword"
        placeholder="应收单号 / 客户 / 来源单号"
        clearable
        style="width: 240px"
        @keyup.enter="load"
        @clear="load"
      />
      <el-select v-model="status" placeholder="全部状态" clearable style="width: 150px" @change="load">
        <el-option label="未收款" value="open" />
        <el-option label="部分收款" value="partial" />
        <el-option label="已收清" value="settled" />
      </el-select>
      <el-button @click="load">查询</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" stripe border>
      <el-table-column prop="receivable_no" label="应收单号" width="150" fixed="left" />
      <el-table-column prop="customer_name" label="客户" min-width="150" show-overflow-tooltip />
      <el-table-column label="来源" min-width="160" show-overflow-tooltip>
        <template #default="{ row }">
          <div>{{ row.source_type || '—' }}</div>
          <div v-if="row.source_no" class="sub-text">{{ row.source_no }}</div>
        </template>
      </el-table-column>
      <el-table-column label="应收金额" width="130" align="right">
        <template #default="{ row }">
          <div>
            <span class="amount">{{ money(row.amount) }}</span>
            <span class="currency">{{ row.currency }}</span>
          </div>
          <div v-if="row.currency !== 'CNY'" class="sub-text">≈ ¥{{ money(row.amount_cny) }}</div>
        </template>
      </el-table-column>
      <el-table-column label="已收" width="116" align="right">
        <template #default="{ row }">
          <span class="amount">¥{{ money(row.received_cny) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="未收余额" width="122" align="right">
        <template #default="{ row }">
          <span :class="['amount', { warn: Number(row.balance_cny) > 0 }]">
            ¥{{ money(row.balance_cny) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="到期日" width="108">
        <template #default="{ row }">
          <span :class="{ overdue: isOverdue(row) }">{{ row.due_date || '—' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="RECEIVABLE_STATUS_TAG[row.status] || 'info'" size="small">
            {{ row.status_label || RECEIVABLE_STATUS_LABELS[row.status] || row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="140" show-overflow-tooltip />
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div v-if="!loading && !rows.length" class="empty-tip">
      还没有应收记录。点右上角「登记应收」录入客户应收，之后在收款单里核销。
    </div>

    <el-dialog
      v-model="formVisible"
      :title="editingId ? '编辑应收' : '登记应收'"
      width="680px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="客户" prop="customer_name">
              <el-input v-model="form.customer_name" maxlength="128" placeholder="手工填写" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="业务日期">
              <el-date-picker
                v-model="form.biz_date"
                type="date"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="来源类型">
              <el-select
                v-model="form.source_type"
                filterable
                allow-create
                clearable
                placeholder="销售订单/平台结算/其他"
                style="width: 100%"
              >
                <el-option label="销售订单" value="销售订单" />
                <el-option label="平台结算" value="平台结算" />
                <el-option label="其他" value="其他" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="来源单号">
              <el-input v-model="form.source_no" maxlength="64" placeholder="可选" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="应收金额" prop="amount">
              <el-input-number
                v-model="form.amount"
                :precision="2"
                :min="0.01"
                :controls="false"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="币种">
              <el-select v-model="form.currency" filterable allow-create style="width: 100%">
                <el-option v-for="c in CURRENCY_OPTIONS" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="汇率" prop="exchange_rate">
              <el-input-number
                v-model="form.exchange_rate"
                :precision="6"
                :min="0.000001"
                :controls="false"
                :disabled="form.currency === 'CNY'"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="折人民币">
              <el-input :model-value="`¥ ${money(amountCny)}`" disabled />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="到期日">
              <el-date-picker
                v-model="form.due_date"
                type="date"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="255" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { CURRENCY_OPTIONS } from '@/api/payment-request'
import {
  RECEIVABLE_STATUS_LABELS,
  RECEIVABLE_STATUS_TAG,
  createReceivable,
  deleteReceivable,
  getReceivableSummary,
  listReceivables,
  updateReceivable,
  type Receivable,
  type ReceivablePayload,
  type ReceivableSummary,
} from '@/api/receivable'

const loading = ref(false)
const saving = ref(false)
const rows = ref<Receivable[]>([])
const summary = ref<ReceivableSummary | null>(null)
const keyword = ref('')
const status = ref('')

const formVisible = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<FormInstance>()

function emptyForm() {
  return {
    customer_name: '',
    source_type: '',
    source_no: '',
    biz_date: new Date().toISOString().slice(0, 10) as string | null,
    amount: undefined as number | undefined,
    currency: 'CNY',
    exchange_rate: 1,
    due_date: null as string | null,
    remark: '',
  }
}

const form = reactive(emptyForm())

const rules: FormRules = {
  customer_name: [{ required: true, message: '请填写客户', trigger: 'blur' }],
  amount: [{ required: true, message: '请填写应收金额', trigger: 'blur' }],
  exchange_rate: [
    {
      validator: (_rule, value, callback) => {
        if (form.currency !== 'CNY' && (!value || Number(value) <= 0)) {
          callback(new Error('非人民币币种必须填写汇率'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

const amountCny = computed(() =>
  Number(form.amount || 0) * (form.currency === 'CNY' ? 1 : Number(form.exchange_rate || 0)),
)

function money(value: string | number | null | undefined): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '0.00'
  return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function isOverdue(row: Receivable): boolean {
  if (!row.due_date || Number(row.balance_cny) <= 0) return false
  return row.due_date < new Date().toISOString().slice(0, 10)
}

async function load() {
  loading.value = true
  try {
    const [list, sum] = await Promise.all([
      listReceivables({ keyword: keyword.value || undefined, status: status.value || undefined }),
      getReceivableSummary(),
    ])
    rows.value = list
    summary.value = sum
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  Object.assign(form, emptyForm())
  formVisible.value = true
}

function openEdit(row: Receivable) {
  editingId.value = row.id
  Object.assign(form, {
    customer_name: row.customer_name,
    source_type: row.source_type || '',
    source_no: row.source_no || '',
    biz_date: row.biz_date,
    amount: Number(row.amount),
    currency: row.currency,
    exchange_rate: Number(row.exchange_rate),
    due_date: row.due_date,
    remark: row.remark || '',
  })
  formVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const payload: ReceivablePayload = {
    customer_name: form.customer_name.trim(),
    source_type: form.source_type || null,
    source_no: form.source_no || null,
    biz_date: form.biz_date,
    amount: form.amount as number,
    currency: form.currency || 'CNY',
    exchange_rate: form.currency === 'CNY' ? 1 : form.exchange_rate,
    due_date: form.due_date,
    remark: form.remark || null,
  }

  saving.value = true
  try {
    if (editingId.value) {
      await updateReceivable(editingId.value, payload)
      ElMessage.success('已更新')
    } else {
      await createReceivable(payload)
      ElMessage.success('应收已登记')
    }
    formVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: Receivable) {
  try {
    await ElMessageBox.confirm(
      `确认删除应收单 ${row.receivable_no}？已有核销记录的应收单无法删除。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除' },
    )
  } catch {
    return
  }
  await deleteReceivable(row.id)
  ElMessage.success('已删除')
  await load()
}

onMounted(load)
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
  font-size: 16px;
  font-weight: 600;
}

.card-header__hint {
  margin-left: 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.card-header__actions {
  display: flex;
  gap: 8px;
}

.filter-row {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.summary-row {
  display: flex;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.summary-card {
  flex: 1 1 140px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 10px 14px;
  background: var(--el-fill-color-lighter);
}

.summary-card__label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-bottom: 4px;
}

.summary-card__value {
  font-size: 18px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.summary-card__value.warn {
  color: var(--el-color-warning);
}

.summary-card__value.danger {
  color: var(--el-color-danger);
}

.sub-text {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.amount {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.amount.warn {
  color: var(--el-color-warning);
}

.currency {
  margin-left: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.overdue {
  color: var(--el-color-danger);
  font-weight: 600;
}

.empty-tip {
  margin-top: 16px;
  text-align: center;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
</style>
