<template>
  <el-tabs v-model="activeTab" class="pool-page-tabs">
    <el-tab-pane label="请款池" name="pool">
    <div class="pool-layout">
    <aside class="pool-side">
      <div class="pool-side__head">款项分类</div>
      <div
        class="pool-side__item"
        :class="{ 'is-active': !filters.category }"
        @click="selectCategory('')"
      >
        <span class="pool-side__name">全部</span>
        <span class="pool-side__count">{{ categoryTotal.pending_count }}</span>
      </div>
      <div
        v-for="item in categoryStats"
        :key="item.code"
        class="pool-side__item"
        :class="{ 'is-active': filters.category === item.code }"
        @click="selectCategory(item.code)"
      >
        <span class="pool-side__name">{{ item.label }}</span>
        <span class="pool-side__count">{{ item.pending_count }}</span>
      </div>
      <div class="pool-side__foot">
        <div class="pool-side__foot-label">待生成折人民币</div>
        <div class="pool-side__foot-amount">¥ {{ money(categoryTotal.pending_amount_cny) }}</div>
      </div>
    </aside>

    <el-card shadow="never" class="pool-main">
      <template #header>
        <div class="card-header">
          <div>
            <span class="card-header__title">
              {{ filters.category ? categoryLabel(filters.category) : '请款池' }}
            </span>
            <span class="card-header__hint">
              新增 → 勾选生成请款申请单 → 审批完成生成凭证
            </span>
          </div>
          <div class="card-header__actions">
            <el-button type="primary" @click="openCreate">新增</el-button>
            <el-button
              type="success"
              :disabled="!selection.length"
              :loading="generating"
              @click="openGenerate"
            >
              生成请款申请单（{{ selection.length }}）
            </el-button>
            <el-button @click="load">刷新</el-button>
          </div>
        </div>
      </template>

      <div class="summary-row">
        <div class="summary-card">
          <div class="summary-card__label">待生成笔数</div>
          <div class="summary-card__value">{{ summary?.count ?? 0 }}</div>
        </div>
        <div class="summary-card">
          <div class="summary-card__label">待生成折人民币合计</div>
          <div class="summary-card__value">¥ {{ money(summary?.total_cny) }}</div>
        </div>
        <div class="summary-card">
          <div class="summary-card__label">已生成请款申请单</div>
          <div class="summary-card__value">{{ summary?.generated_count ?? 0 }}</div>
        </div>
        <div class="summary-card summary-card--wide">
          <div class="summary-card__label">按币种</div>
          <div class="summary-card__value">
            <span v-if="!summary?.by_currency.length" class="sub-text">暂无</span>
            <el-tag
              v-for="item in summary?.by_currency || []"
              :key="item.currency"
              size="small"
              type="info"
              class="currency-tag"
            >
              {{ item.currency }} {{ money(item.amount) }} × {{ item.count }} 笔
            </el-tag>
          </div>
        </div>
      </div>

      <div class="filter-row">
        <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 150px" @change="load">
          <el-option label="待生成" value="pending" />
          <el-option label="已生成请款申请单" value="generated" />
          <el-option label="已作废" value="cancelled" />
        </el-select>
        <el-input
          v-model="filters.keyword"
          placeholder="事项 / 收款方 / 编号 / 部门"
          clearable
          style="width: 240px"
          @keyup.enter="load"
          @clear="load"
        />
        <el-button @click="load">查询</el-button>
      </div>

      <el-table
        ref="tableRef"
        v-loading="loading"
        :data="rows"
        stripe
        border
        row-key="id"
        @selection-change="onSelectionChange"
      >
        <el-table-column type="selection" width="46" fixed="left" :selectable="canGenerate" />
        <el-table-column label="状态" width="96">
          <template #default="{ row }">
            <el-tag :type="POOL_STATUS_TAG[row.status] || 'info'" size="small">
              {{ row.status_label || POOL_STATUS_LABELS[row.status] || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="来源池类型" width="100">
          <template #default="{ row }">
            <span class="category-text">
              {{ row.category_label || POOL_CATEGORY_LABELS[row.category] || '—' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="产品分类" width="100">
          <template #default="{ row }">{{ row.product_cat || '—' }}</template>
        </el-table-column>
        <el-table-column label="请款池单号" width="150">
          <template #default="{ row }"><span style="font-size:12px">{{ row.item_no }}</span></template>
        </el-table-column>
        <el-table-column label="事项/用途" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="cell-main">{{ row.title }}</div>
            <div class="sub-text">
              {{ row.item_no }}
              <template v-if="row.expense_type_name || row.subject_code">
                · {{ [row.expense_type_name, row.subject_name || row.subject_code].filter(Boolean).join(' · ') }}
              </template>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="申请人" width="104">
          <template #default="{ row }">
            <div>{{ row.applicant_name || '—' }}</div>
            <div class="sub-text">{{ row.department || '' }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="payee" label="收款方" min-width="130" show-overflow-tooltip />
        <el-table-column label="金额" width="134" align="right">
          <template #default="{ row }">
            <div>
              <span class="amount">{{ money(row.amount) }}</span>
              <span class="currency">{{ row.currency }}</span>
            </div>
            <div v-if="row.currency !== 'CNY'" class="sub-text">≈ ¥{{ money(row.amount_cny) }}</div>
            <div v-if="row.settle_type === 'deposit'" class="deposit-text">保证金/押金</div>
          </template>
        </el-table-column>
        <el-table-column label="期望付款日" width="102">
          <template #default="{ row }">
            <span :class="{ overdue: isOverdue(row.expect_pay_date) }">
              {{ row.expect_pay_date || '—' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="请款申请单号" width="144">
          <template #default="{ row }">
            <el-link
              v-if="row.request_no"
              type="primary"
              :underline="false"
              @click="gotoRequest(row.request_no)"
            >
              {{ row.request_no }}
            </el-link>
            <span v-else class="sub-text">—</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="166" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'pending'" link type="primary" @click="openEdit(row)">
              编辑
            </el-button>
            <el-button v-if="row.status === 'pending'" link type="warning" @click="handleCancel(row)">
              作废
            </el-button>
            <el-button
              v-if="row.status !== 'generated'"
              link
              type="danger"
              @click="handleDelete(row)"
            >
              删除
            </el-button>
            <span v-if="row.status === 'generated'" class="sub-text">已转请款申请单</span>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="!loading && !rows.length" class="empty-tip">
        {{
          filters.category
            ? `「${categoryLabel(filters.category)}」下还没有数据，点右上角「新增」添加。`
            : '池子里还没有数据。点右上角「新增」把付款需求录进来，勾选后即可生成请款申请单。'
        }}
      </div>

      <!-- 登记 / 编辑 -->
      <el-dialog
        v-model="formVisible"
        :title="editingId ? '编辑事项' : '新增'"
        width="720px"
        destroy-on-close
      >
        <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
          <el-row :gutter="12">
            <el-col :span="24">
              <el-form-item label="事项/用途" prop="title">
                <el-input v-model="form.title" maxlength="255" placeholder="如：11月亚马逊广告费" />
              </el-form-item>
            </el-col>
            <el-col :span="24">
              <el-form-item label="来源池类型" prop="category">
                <el-radio-group v-model="form.category">
                  <el-radio-button
                    v-for="item in POOL_CATEGORY_OPTIONS"
                    :key="item.value"
                    :value="item.value"
                  >
                    {{ item.label }}
                  </el-radio-button>
                </el-radio-group>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="请款说明" prop="payment_note">
                <el-input v-model="form.payment_note" type="textarea" :rows="3" maxlength="2000"
                  placeholder="请款说明将随单推送给企微审批人，请写清楚用途与背景" />
              </el-form-item>
              <el-form-item label="是否已付款">
                <el-radio-group v-model="form.is_paid">
                  <el-radio :value="false">否</el-radio>
                  <el-radio :value="true">是</el-radio>
                </el-radio-group>
              </el-form-item>
              <el-form-item label="申请日期" prop="apply_date">
                <el-date-picker v-model="form.apply_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="产品分类" prop="product_cat">
                <el-select v-model="form.product_cat" placeholder="选父级（辅助核算）" style="width: 100%">
                  <el-option v-for="c in PRODUCT_CATS" :key="c" :label="c" :value="c" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="申请部门">
                <el-input v-model="form.department" maxlength="64" placeholder="手工填写" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="申请人">
                <el-input v-model="form.applicant_name" maxlength="64" placeholder="手工填写" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="费用类型">
                <el-select v-model="form.expense_type_id" placeholder="可选" clearable style="width: 100%">
                  <el-option
                    v-for="item in expenseTypes"
                    :key="item.id"
                    :label="item.name"
                    :value="item.id"
                  />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="会计科目">
                <el-select
                  v-model="form.subject_id"
                  placeholder="可选，仅末级"
                  clearable
                  filterable
                  style="width: 100%"
                >
                  <el-option
                    v-for="item in leafSubjects"
                    :key="item.id"
                    :label="`${item.code} ${item.name}`"
                    :value="item.id"
                  />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="金额" prop="amount">
                <el-input-number
                  v-model="form.amount"
                  :precision="2"
                  :min="0.01"
                  :controls="false"
                  style="width: 100%"
                />
              </el-form-item>
            </el-col>
            <el-col :span="6">
              <el-form-item label="币种" label-width="60px">
                <el-select v-model="form.currency" filterable allow-create style="width: 100%">
                  <el-option v-for="c in CURRENCY_OPTIONS" :key="c" :label="c" :value="c" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="6">
              <el-form-item label="汇率" label-width="60px" prop="exchange_rate">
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
              <el-form-item label="付款主体">
                <el-select v-model="form.entity" style="width: 100%">
                  <el-option label="内地公司（CAS）" value="mainland" />
                  <el-option label="香港公司（HKFRS/万里汇）" value="hk" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="账号类型">
                <el-select v-model="form.account_type" style="width: 100%">
                  <el-option v-for="a in ACCOUNT_TYPES" :key="a.value" :label="a.label" :value="a.value" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="收款方" prop="payee">
                <el-input v-model="form.payee" maxlength="128" placeholder="收款单位/个人" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="期望付款日">
                <el-date-picker
                  v-model="form.expect_pay_date"
                  type="date"
                  value-format="YYYY-MM-DD"
                  style="width: 100%"
                />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="收款账号">
                <el-input v-model="form.rcv_account" maxlength="64" placeholder="收款账号" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="收款姓名">
                <el-input v-model="form.rcv_name" maxlength="128" placeholder="收款姓名" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="开户行/渠道">
                <el-input v-model="form.rcv_bank" maxlength="128" placeholder="开户行或渠道" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="手续费">
                <el-input-number v-model="form.fee" :precision="2" :min="0" :controls="false" style="width: 100%" />
              </el-form-item>
            </el-col>
            <el-col :span="24">
              <el-form-item label="收款备注">
                <el-input v-model="form.rcv_remark" maxlength="255" placeholder="转账附言，如：11月房租" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="款项性质">
                <el-radio-group v-model="form.settle_type">
                  <el-radio value="normal">普通付款</el-radio>
                  <el-radio value="deposit">保证金/押金</el-radio>
                </el-radio-group>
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

      <!-- 生成请款申请单 -->
      <el-dialog v-model="generateVisible" title="生成请款申请单" width="520px" destroy-on-close>
        <div class="gen-summary">
          <div>本次选中 <b>{{ selection.length }}</b> 条待付事项</div>
          <div>折人民币合计 <b>¥ {{ money(selectedTotalCny) }}</b></div>
          <div v-if="depositCount" class="gen-warn">
            其中 {{ depositCount }} 条为保证金/押金，付款后需另行核销。
          </div>
        </div>
        <el-checkbox v-model="generateSubmit">生成后直接提交审批</el-checkbox>
        <div class="sub-text" style="margin-top: 8px">
          不勾选则生成为草稿，可到「请款申请单」里核对后再提交。
        </div>
        <template #footer>
          <el-button @click="generateVisible = false">取消</el-button>
          <el-button type="primary" :loading="generating" @click="handleGenerate">确认生成</el-button>
        </template>
      </el-dialog>
    </el-card>
    </div>
    </el-tab-pane>
    <el-tab-pane label="其他请款申请单" name="other">
      <OtherPaymentRequestView />
    </el-tab-pane>
  </el-tabs>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import OtherPaymentRequestView from "./OtherPaymentRequestView.vue"
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { listExpenseTypes, type ExpenseType } from '@/api/finance'
import { listSubjects, type AccountingSubject } from '@/api/accounting'
import { CURRENCY_OPTIONS } from '@/api/payment-request'
import {
  POOL_CATEGORY_LABELS,
  POOL_CATEGORY_OPTIONS,
  POOL_STATUS_LABELS,
  POOL_STATUS_TAG,
  cancelPoolItem,
  createPoolItem,
  deletePoolItem,
  generateRequests,
  getPoolCategoryStats,
  getPoolSummary,
  listPoolItems,
  updatePoolItem,
  type PoolCategoryStat,
  type PoolCategoryStats,
  type PoolItem,
  type PoolItemPayload,
  type PoolSummary,
} from '@/api/payment-pool'

const PRODUCT_CATS = ['沙发', '硅胶盘', '空气炸锅配件', '厨房电器', '户外用品', '公摊费用', '其他']
const ACCOUNT_TYPES = [
  { value: 'bank', label: '银行转账' },
  { value: 'wechat', label: '微信' },
  { value: 'alipay', label: '支付宝' },
  { value: 'jd', label: '京东购买' },
  { value: 'taobao', label: '淘宝购买' },
  { value: 'xianyu', label: '咸鱼购买' },
]
const router = useRouter()
const activeTab = ref("pool")

const loading = ref(false)
const saving = ref(false)
const generating = ref(false)
const rows = ref<PoolItem[]>([])
const summary = ref<PoolSummary | null>(null)
const selection = ref<PoolItem[]>([])
const expenseTypes = ref<ExpenseType[]>([])
const subjects = ref<AccountingSubject[]>([])
const tableRef = ref()

/** 左侧分类栏：先铺满固定分类，接口返回后覆盖 */
const categoryStats = ref<PoolCategoryStat[]>(
  POOL_CATEGORY_OPTIONS.map((o) => ({
    code: o.value,
    label: o.label,
    pending_count: 0,
    pending_amount_cny: 0,
    generated_count: 0,
  })),
)
const categoryTotal = ref<PoolCategoryStats['total']>({
  pending_count: 0,
  pending_amount_cny: 0,
  generated_count: 0,
})

const filters = reactive<{ status: string; category: string; keyword: string }>({
  status: '',
  category: '',
  keyword: '',
})

const formVisible = ref(false)
const generateVisible = ref(false)
const generateSubmit = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<FormInstance>()

function emptyForm() {
  return {
    title: '',
    category: 'purchase',
    apply_date: null as string | null,
    product_cat: '' as string,
    payment_note: '',
    is_paid: false as boolean,
    entity: 'mainland',
    account_type: 'bank',
    rcv_account: '',
    rcv_name: '',
    rcv_bank: '',
    rcv_remark: '',
    fee: 0 as number,
    department: '',
    applicant_name: '',
    expense_type_id: undefined as number | undefined,
    subject_id: undefined as number | undefined,
    amount: undefined as number | undefined,
    currency: 'CNY',
    exchange_rate: 1 as number | undefined,
    payee: '',
    payee_account_no: '',
    payee_bank: '',
    expect_pay_date: null as string | null,
    settle_type: 'normal',
    remark: '',
  }
}

const form = reactive(emptyForm())

const rules: FormRules = {
  title: [{ required: true, message: '请填写事项/用途', trigger: 'blur' }],
  category: [{ required: true, message: '请选择款项分类', trigger: 'change' }],
  product_cat: [{ required: true, message: '请选择产品分类', trigger: 'change' }],
  payment_note: [{ required: true, message: '请填写请款说明（将推送企微审批）', trigger: 'blur' }],
  payee: [{ required: true, message: '请填写收款方', trigger: 'blur' }],
  amount: [{ required: true, message: '请填写金额', trigger: 'blur' }],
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

const leafSubjects = computed(() =>
  subjects.value.filter((s) => s.is_leaf && s.is_active),
)
const selectedTotalCny = computed(() =>
  selection.value.reduce((sum, r) => sum + Number(r.amount_cny || 0), 0),
)
const depositCount = computed(
  () => selection.value.filter((r) => r.settle_type === 'deposit').length,
)

function money(value: string | number | null | undefined): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '0.00'
  return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function categoryLabel(code: string): string {
  return POOL_CATEGORY_LABELS[code] || '请款池'
}

function isOverdue(date: string | null): boolean {
  if (!date) return false
  return date < new Date().toISOString().slice(0, 10)
}

function canGenerate(row: PoolItem): boolean {
  return row.status === 'pending'
}

function onSelectionChange(picked: PoolItem[]) {
  selection.value = picked
}

function selectCategory(code: string) {
  if (filters.category === code) return
  filters.category = code
  selection.value = []
  tableRef.value?.clearSelection?.()
  load()
}

async function load() {
  loading.value = true
  try {
    const [list, sum, stats] = await Promise.all([
      listPoolItems({
        status: filters.status || undefined,
        category: filters.category || undefined,
        keyword: filters.keyword || undefined,
      }),
      getPoolSummary(filters.category || undefined),
      getPoolCategoryStats(),
    ])
    rows.value = list
    summary.value = sum
    if (stats?.categories?.length) categoryStats.value = stats.categories
    if (stats?.total) categoryTotal.value = stats.total
    const alive = new Set(list.filter((r) => r.status === 'pending').map((r) => r.id))
    selection.value = selection.value.filter((r) => alive.has(r.id))
  } finally {
    loading.value = false
  }
}

async function loadOptions() {
  const [ets, subs] = await Promise.all([listExpenseTypes(), listSubjects({ is_active: true })])
  expenseTypes.value = ets
  subjects.value = subs
}

function resetForm(data?: Partial<ReturnType<typeof emptyForm>>) {
  Object.assign(form, emptyForm(), data || {})
}

function openCreate() {
  editingId.value = null
  resetForm({ category: filters.category || 'purchase', apply_date: new Date().toISOString().slice(0, 10) })
  formVisible.value = true
}

function openEdit(row: PoolItem) {
  editingId.value = row.id
  resetForm({
    title: row.title,
    category: row.category || 'purchase',
    apply_date: row.apply_date,
    product_cat: row.product_cat || '',
    payment_note: (row as any).payment_note || '',
    is_paid: (row as any).is_paid || false,
    entity: row.entity || 'mainland',
    account_type: row.account_type || 'bank',
    rcv_account: row.rcv_account || '',
    rcv_name: row.rcv_name || '',
    rcv_bank: row.rcv_bank || '',
    rcv_remark: row.rcv_remark || '',
    fee: Number(row.fee || 0),
    department: row.department || '',
    applicant_name: row.applicant_name || '',
    expense_type_id: row.expense_type_id || undefined,
    subject_id: row.subject_id || undefined,
    amount: Number(row.amount),
    currency: row.currency,
    exchange_rate: Number(row.exchange_rate),
    payee: row.payee,
    payee_account_no: row.payee_account_no || '',
    payee_bank: row.payee_bank || '',
    expect_pay_date: row.expect_pay_date,
    settle_type: row.settle_type,
    remark: row.remark || '',
  })
  formVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const payload: PoolItemPayload = {
    title: form.title.trim(),
    category: form.category,
    apply_date: form.apply_date || null,
    product_cat: form.product_cat || null,
    payment_note: form.payment_note.trim() || null,
    is_paid: form.is_paid,
    entity: form.entity,
    account_type: form.account_type,
    rcv_account: form.rcv_account || null,
    rcv_name: form.rcv_name || null,
    rcv_bank: form.rcv_bank || null,
    rcv_remark: form.rcv_remark || null,
    fee: form.fee || 0,
    department: form.department || null,
    applicant_name: form.applicant_name || null,
    expense_type_id: form.expense_type_id || null,
    subject_id: form.subject_id || null,
    amount: form.amount as number,
    currency: form.currency || 'CNY',
    exchange_rate: form.currency === 'CNY' ? 1 : form.exchange_rate ?? null,
    payee: form.payee.trim(),
    payee_account_no: form.payee_account_no || null,
    payee_bank: form.payee_bank || null,
    expect_pay_date: form.expect_pay_date || null,
    settle_type: form.settle_type,
    remark: form.remark || null,
  }

  saving.value = true
  try {
    if (editingId.value) {
      await updatePoolItem(editingId.value, payload)
      ElMessage.success('已更新')
    } else {
      await createPoolItem(payload)
      ElMessage.success('已登记到请款池')
    }
    formVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

function openGenerate() {
  if (!selection.value.length) {
    ElMessage.warning('请先勾选待生成的事项')
    return
  }
  generateSubmit.value = false
  generateVisible.value = true
}

async function handleGenerate() {
  generating.value = true
  try {
    const result = await generateRequests({
      ids: selection.value.map((r) => r.id),
      submit: generateSubmit.value,
    })
    if (result.generated.length) {
      ElMessage.success(
        `已生成 ${result.generated.length} 张请款申请单：${result.generated
          .map((g) => g.request_no)
          .join('、')}`,
      )
    }
    if (result.skipped.length) {
      ElMessage.warning(
        `跳过 ${result.skipped.length} 条：${result.skipped
          .map((s) => `${s.item_no || s.pool_id}（${s.message}）`)
          .join('；')}`,
      )
    }
    generateVisible.value = false
    selection.value = []
    tableRef.value?.clearSelection?.()
    await load()
  } finally {
    generating.value = false
  }
}

async function handleCancel(row: PoolItem) {
  try {
    await ElMessageBox.confirm(`确认作废事项「${row.title}」？`, '作废确认', {
      type: 'warning',
      confirmButtonText: '作废',
    })
  } catch {
    return
  }
  await cancelPoolItem(row.id)
  ElMessage.success('已作废')
  await load()
}

async function handleDelete(row: PoolItem) {
  try {
    await ElMessageBox.confirm(`确认删除事项「${row.title}」？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
    })
  } catch {
    return
  }
  await deletePoolItem(row.id)
  ElMessage.success('已删除')
  await load()
}

function gotoRequest(requestNo: string | null) {
  if (!requestNo) return
  router.push({ path: '/finance/payment-requests', query: { keyword: requestNo } })
}

onMounted(async () => {
  await Promise.all([load(), loadOptions()])
})
</script>

<style scoped>
.pool-layout {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.pool-side {
  flex: 0 0 176px;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 8px 0 0;
  position: sticky;
  top: 12px;
}

.pool-side__head {
  padding: 0 14px 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.pool-side__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 0 14px;
  height: 38px;
  font-size: 13px;
  color: var(--el-text-color-regular);
  cursor: pointer;
  border-left: 3px solid transparent;
  transition: background-color 0.15s, color 0.15s;
}

.pool-side__item:hover {
  background: var(--el-fill-color-light);
}

.pool-side__item.is-active {
  background: var(--el-color-primary-light-9);
  border-left-color: var(--el-color-primary);
  color: var(--el-color-primary);
  font-weight: 600;
}

.pool-side__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pool-side__count {
  flex: 0 0 auto;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}

.pool-side__item.is-active .pool-side__count {
  color: var(--el-color-primary);
}

.pool-side__foot {
  margin-top: 8px;
  padding: 10px 14px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.pool-side__foot-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.pool-side__foot-amount {
  margin-top: 2px;
  font-size: 14px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.pool-main {
  flex: 1 1 auto;
  min-width: 0;
}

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
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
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

.category-text {
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.deposit-text {
  font-size: 12px;
  color: var(--el-color-warning);
}

.summary-row {
  display: flex;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.summary-card {
  flex: 1 1 160px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 10px 14px;
  background: var(--el-fill-color-lighter);
}

.summary-card--wide {
  flex: 2 1 320px;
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
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.currency-tag {
  font-weight: 400;
  font-variant-numeric: normal;
}

.amount {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.cell-main {
  line-height: 1.4;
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

.gen-summary {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  border-radius: 6px;
  background: var(--el-fill-color-lighter);
  margin-bottom: 14px;
  font-size: 13px;
}

.gen-warn {
  color: var(--el-color-warning);
}
</style>
