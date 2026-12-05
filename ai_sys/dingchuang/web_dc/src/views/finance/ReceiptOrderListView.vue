<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <div>
          <span class="card-header__title">收款单</span>
          <span class="card-header__hint">客户回款登记，可同时核销多笔应收</span>
        </div>
        <div class="card-header__actions">
          <el-button type="primary" @click="openCreate">新增收款单</el-button>
          <el-button @click="load">刷新</el-button>
        </div>
      </div>
    </template>

    <div class="filter-row">
      <el-input
        v-model="keyword"
        placeholder="收款单号 / 客户 / 备注"
        clearable
        style="width: 240px"
        @keyup.enter="load"
        @clear="load"
      />
      <el-select v-model="bizType" placeholder="全部业务类型" clearable style="width: 160px" @change="load">
        <el-option label="应收核销" value="receivable" />
        <el-option label="其他收款" value="other" />
      </el-select>
      <el-button @click="load">查询</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" stripe border>
      <el-table-column prop="receipt_no" label="收款单号" width="150" fixed="left" />
      <el-table-column prop="receipt_date" label="收款日期" width="108" />
      <el-table-column prop="customer_name" label="客户/付款方" min-width="150" show-overflow-tooltip />
      <el-table-column label="业务类型" width="100">
        <template #default="{ row }">
          <el-tag size="small" :type="row.biz_type === 'receivable' ? 'primary' : 'info'">
            {{ row.biz_type_label || RECEIPT_BIZ_LABELS[row.biz_type] || row.biz_type }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="收款金额" width="136" align="right">
        <template #default="{ row }">
          <div>
            <span class="amount">{{ money(row.amount) }}</span>
            <span class="currency">{{ row.currency }}</span>
          </div>
          <div v-if="row.currency !== 'CNY'" class="sub-text">≈ ¥{{ money(row.amount_cny) }}</div>
        </template>
      </el-table-column>
      <el-table-column label="已核销" width="118" align="right">
        <template #default="{ row }">
          <span class="amount">¥{{ money(row.settled_cny) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="未核销" width="118" align="right">
        <template #default="{ row }">
          <span :class="['amount', { warn: Number(row.unsettled_cny) > 0 }]">
            ¥{{ money(row.unsettled_cny) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="120">
        <template #default="{ row }">
          <el-tag size="small" :type="RECEIPT_STATUS_TAG[row.status] || 'info'">
            {{ row.status_label || row.status }}
          </el-tag>
          <div v-if="row.status === 'pending'" class="sub-text">{{ row.current_node_name }}</div>
        </template>
      </el-table-column>
      <el-table-column label="收款账户" width="140" show-overflow-tooltip>
        <template #default="{ row }">{{ row.account_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="核销明细" min-width="170">
        <template #default="{ row }">
          <span v-if="!row.settlements.length" class="sub-text">未核销</span>
          <el-tooltip
            v-else
            :content="settlementText(row)"
            placement="top"
          >
            <span>{{ row.settlements.length }} 笔应收</span>
          </el-tooltip>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="230" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="['draft', 'rejected'].includes(row.status)"
            link
            type="primary"
            @click="openEdit(row)"
          >编辑</el-button>
          <el-button
            v-if="['draft', 'rejected'].includes(row.status)"
            link
            type="primary"
            @click="handleSubmit(row)"
          >{{ row.status === 'rejected' ? '重新提交' : '提交' }}</el-button>
          <el-button v-if="row.status === 'pending'" link @click="handleWithdraw(row)">撤回</el-button>
          <el-button link @click="openTrace(row)">轨迹</el-button>
          <el-button
            v-if="['draft', 'rejected'].includes(row.status)"
            link
            type="danger"
            @click="handleDelete(row)"
          >删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div v-if="!loading && !rows.length" class="empty-tip">
      还没有收款单。新增时选择客户与到账金额，可直接勾选应收单完成核销。
    </div>

    <el-drawer v-model="traceVisible" title="审批轨迹" size="480px">
      <ApprovalTrace v-if="traceVisible" biz-type="receipt_order" :biz-id="traceId" />
    </el-drawer>

    <el-dialog
      v-model="formVisible"
      :title="editingId ? '编辑收款单' : '新增收款单'"
      width="840px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-row :gutter="12">
          <el-col :span="10">
            <el-form-item label="客户/付款方" prop="customer_name">
              <el-input v-model="form.customer_name" maxlength="128" placeholder="手工填写" />
            </el-form-item>
          </el-col>
          <el-col :span="7">
            <el-form-item label="收款日期">
              <el-date-picker
                v-model="form.receipt_date"
                type="date"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="7">
            <el-form-item label="业务类型">
              <el-select v-model="form.biz_type" style="width: 100%">
                <el-option label="应收核销" value="receivable" />
                <el-option label="其他收款" value="other" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="收款金额" prop="amount">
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
          <el-col :span="10">
            <el-form-item label="收款账户">
              <el-select v-model="form.account_id" placeholder="不选则不生成流水" clearable style="width: 100%">
                <el-option
                  v-for="item in accounts"
                  :key="item.id"
                  :label="`${item.account_name}（${item.currency}）`"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="7">
            <el-form-item label="收款方式">
              <el-input v-model="form.pay_method" maxlength="32" placeholder="转账/现金" />
            </el-form-item>
          </el-col>
          <el-col :span="7">
            <el-form-item label="折人民币">
              <el-input :model-value="`¥ ${money(amountCny)}`" disabled />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="255" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">
          核销应收（已核销 ¥{{ money(settledCny) }}，剩余 ¥{{ money(remainCny) }}）
        </el-divider>

        <div v-if="!lines.length" class="lines-empty sub-text">
          未选择应收单，本次收款将记为未核销（可后续编辑补核销）。
        </div>

        <div v-for="(line, index) in lines" :key="index" class="settle-line">
          <el-select
            v-model="line.receivable_id"
            filterable
            placeholder="选择应收单"
            style="flex: 1 1 300px"
            @change="onPickReceivable(line)"
          >
            <el-option
              v-for="item in openReceivables"
              :key="item.id"
              :label="`${item.receivable_no}｜${item.customer_name}｜余额 ${item.currency} ${money(
                item.balance_cny,
              )}`"
              :value="item.id"
            />
          </el-select>
          <el-input-number
            v-model="line.amount"
            :precision="2"
            :min="0"
            :controls="false"
            placeholder="核销金额"
            style="width: 150px"
          />
          <span class="sub-text line-currency">{{ lineCurrency(line) }}</span>
          <el-button link type="danger" @click="removeLine(index)">移除</el-button>
        </div>

        <div class="line-actions">
          <el-button size="small" @click="addLine">+ 添加核销行</el-button>
          <span v-if="overLimit" class="over-tip">核销合计 ¥{{ money(settledCny) }} 超过收款金额</span>
        </div>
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
import { listFundAccounts, type FinanceFundAccount } from '@/api/finance'
import ApprovalTrace from '@/components/ApprovalTrace.vue'
import { CURRENCY_OPTIONS } from '@/api/payment-request'
import {
  RECEIPT_BIZ_LABELS,
  createReceipt,
  deleteReceipt,
  listReceipts,
  listReceivables,
  RECEIPT_STATUS_TAG,
  submitReceipt,
  updateReceipt,
  withdrawReceipt,
  type ReceiptOrder,
  type Receivable,
} from '@/api/receivable'

const loading = ref(false)
const saving = ref(false)
const rows = ref<ReceiptOrder[]>([])
const receivables = ref<Receivable[]>([])
const accounts = ref<FinanceFundAccount[]>([])
const keyword = ref('')
const bizType = ref('')

const formVisible = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<FormInstance>()

const traceVisible = ref(false)
const traceId = ref<number | null>(null)

function openTrace(row: ReceiptOrder) {
  traceId.value = row.id
  traceVisible.value = true
}

async function handleSubmit(row: ReceiptOrder) {
  await submitReceipt(row.id)
  ElMessage.success(row.status === 'rejected' ? '已重新提交审批' : '已提交审批')
  await load()
}

async function handleWithdraw(row: ReceiptOrder) {
  try {
    await ElMessageBox.confirm('撤回后收款单回到草稿，可修改后重新提交。确认撤回？', '撤回审批', {
      type: 'warning',
    })
  } catch {
    return
  }
  await withdrawReceipt(row.id)
  ElMessage.success('已撤回')
  await load()
}

interface SettleLine {
  receivable_id: number | undefined
  amount: number | undefined
}

function emptyForm() {
  return {
    customer_name: '',
    receipt_date: new Date().toISOString().slice(0, 10),
    biz_type: 'receivable',
    amount: undefined as number | undefined,
    currency: 'CNY',
    exchange_rate: 1,
    account_id: undefined as number | undefined,
    pay_method: '转账',
    remark: '',
  }
}

const form = reactive(emptyForm())
const lines = ref<SettleLine[]>([])

const rules: FormRules = {
  customer_name: [{ required: true, message: '请填写客户/付款方', trigger: 'blur' }],
  amount: [{ required: true, message: '请填写收款金额', trigger: 'blur' }],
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

const openReceivables = computed(() =>
  receivables.value.filter((r) => r.status !== 'void' && Number(r.balance_cny) > 0),
)

const settledCny = computed(() =>
  lines.value.reduce((sum, line) => {
    const rec = receivables.value.find((r) => r.id === line.receivable_id)
    const rate = rec ? Number(rec.exchange_rate || 1) : 1
    return sum + Number(line.amount || 0) * rate
  }, 0),
)

const remainCny = computed(() => amountCny.value - settledCny.value)
const overLimit = computed(() => settledCny.value > amountCny.value + 0.005)

function settlementText(row: ReceiptOrder): string {
  return row.settlements
    .map((s) => `${s.receivable_no || ''}：${money(s.amount)}`)
    .join('；')
}

function money(value: string | number | null | undefined): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '0.00'
  return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function lineCurrency(line: SettleLine): string {
  const rec = receivables.value.find((r) => r.id === line.receivable_id)
  return rec ? rec.currency : ''
}

function onPickReceivable(line: SettleLine) {
  const rec = receivables.value.find((r) => r.id === line.receivable_id)
  if (rec && !line.amount) {
    // 默认带出应收余额（按应收原币），用户可改小做部分核销
    const rate = Number(rec.exchange_rate || 1)
    line.amount = Number((Number(rec.balance_cny) / (rate || 1)).toFixed(2))
  }
}

function addLine() {
  lines.value.push({ receivable_id: undefined, amount: undefined })
}

function removeLine(index: number) {
  lines.value.splice(index, 1)
}

async function load() {
  loading.value = true
  try {
    const [list, recs] = await Promise.all([
      listReceipts({ keyword: keyword.value || undefined, biz_type: bizType.value || undefined }),
      listReceivables(),
    ])
    rows.value = list
    receivables.value = recs
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  Object.assign(form, emptyForm())
  lines.value = []
  formVisible.value = true
}

function openEdit(row: ReceiptOrder) {
  editingId.value = row.id
  Object.assign(form, {
    customer_name: row.customer_name,
    receipt_date: row.receipt_date,
    biz_type: row.biz_type,
    amount: Number(row.amount),
    currency: row.currency,
    exchange_rate: Number(row.exchange_rate),
    account_id: row.account_id || undefined,
    pay_method: row.pay_method || '转账',
    remark: row.remark || '',
  })
  lines.value = row.settlements.map((s) => ({
    receivable_id: s.receivable_id,
    amount: Number(s.amount),
  }))
  formVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  if (overLimit.value) {
    ElMessage.error('核销合计超过收款金额，请调整')
    return
  }
  const invalid = lines.value.some((l) => !l.receivable_id || !l.amount || Number(l.amount) <= 0)
  if (invalid) {
    ElMessage.error('核销行需要选择应收单并填写大于 0 的金额')
    return
  }

  const payload = {
    customer_name: form.customer_name.trim(),
    receipt_date: form.receipt_date,
    biz_type: form.biz_type,
    amount: form.amount as number,
    currency: form.currency || 'CNY',
    exchange_rate: form.currency === 'CNY' ? 1 : form.exchange_rate,
    account_id: form.account_id || null,
    pay_method: form.pay_method || null,
    remark: form.remark || null,
    settlements: lines.value.map((l) => ({
      receivable_id: l.receivable_id as number,
      amount: l.amount as number,
    })),
  }

  saving.value = true
  try {
    if (editingId.value) {
      await updateReceipt(editingId.value, payload)
      ElMessage.success('已更新收款单')
    } else {
      await createReceipt(payload)
      ElMessage.success('收款登记成功')
    }
    formVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: ReceiptOrder) {
  const tip =
    row.settlements.length || row.transaction_id
      ? `删除会回滚已核销的应收余额${row.transaction_id ? '，并删除关联的资金流水' : ''}，确认删除？`
      : '确认删除该收款单？'
  try {
    await ElMessageBox.confirm(tip, '删除确认', { type: 'warning', confirmButtonText: '删除' })
  } catch {
    return
  }
  await deleteReceipt(row.id)
  ElMessage.success('已删除')
  await load()
}

onMounted(async () => {
  const accountList = await listFundAccounts()
  accounts.value = accountList.filter((a) => a.is_active)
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
  font-weight: 600;
}

.currency {
  margin-left: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.empty-tip {
  margin-top: 16px;
  text-align: center;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.settle-line {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.line-currency {
  width: 36px;
}

.line-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 4px 0 0 2px;
}

.over-tip {
  color: var(--el-color-danger);
  font-size: 12px;
}

.lines-empty {
  padding: 6px 0 10px;
}
</style>
