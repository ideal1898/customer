<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">请款申请单</span>
        <div class="card-header__actions">
          <el-select
            v-model="filters.status"
            multiple
            collapse-tags
            clearable
            placeholder="全部状态"
            style="width: 190px"
          >
            <el-option
              v-for="(label, value) in REQUEST_STATUS_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </el-select>
          <el-input
            v-model="filters.keyword"
            placeholder="单号 / 用途 / 收款方 / 申请人"
            clearable
            style="width: 240px"
            @keyup.enter="load"
          />
          <el-button @click="load">查询</el-button>
          <el-select
            v-model="batchPayForm.account_id"
            placeholder="付款账户"
            clearable
            style="width: 190px"
          >
            <el-option
              v-for="item in accounts"
              :key="item.id"
              :label="`${item.account_name}（${item.currency}）`"
              :value="item.id"
            />
          </el-select>
          <el-button
            type="success"
            :disabled="!selection.length || !batchPayForm.account_id"
            :loading="paying"
            @click="handleBatchPay"
          >
            批量付款（{{ selection.length }}）
          </el-button>
          <el-button type="primary" @click="openCreate">新建请款</el-button>
        </div>
      </div>
    </template>

    <el-table
      v-loading="loading"
      :data="rows"
      stripe
      border
      row-key="id"
      @selection-change="onSelectionChange"
    >
      <el-table-column type="selection" width="46" fixed="left" :selectable="canPay" />
      <el-table-column prop="request_no" label="单号" width="152" fixed="left" />
        <el-table-column label="来源池类型" width="100"><template #default="{ row }">{{ row.pool_cat || '—' }}</template></el-table-column>
        <el-table-column label="产品分类" width="100"><template #default="{ row }">{{ row.product_cat || '—' }}</template></el-table-column>
      <el-table-column label="状态" width="110" fixed="left">
        <template #default="{ row }">
          <el-tag :type="REQUEST_STATUS_TAG[row.status] || 'info'" size="small">
            {{ row.status_label || REQUEST_STATUS_LABELS[row.status] || row.status }}
          </el-tag>
          <div v-if="row.status === 'pending' && row.current_node_name" class="sub-text">
            {{ row.current_node_name }}
          </div>
        </template>
      </el-table-column>
      <el-table-column label="申请人" width="100">
        <template #default="{ row }">
          <div>{{ row.applicant_name || '—' }}</div>
          <div class="sub-text">{{ row.department || '' }}</div>
        </template>
      </el-table-column>
      <el-table-column label="用途/事由" min-width="170" show-overflow-tooltip>
        <template #default="{ row }">
          <div class="cell-main">{{ row.purpose }}</div>
          <div class="sub-text">
            {{ [row.expense_type_name, row.subject_code].filter(Boolean).join(' · ') }}
            <span v-if="row.attachments && row.attachments.length" class="attach-mark">
              📎{{ row.attachments.length }}
            </span>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="金额" width="145" align="right">
        <template #default="{ row }">
          <div>
            <span class="amount">{{ money(row.amount) }}</span>
            <span class="currency">{{ row.currency }}</span>
          </div>
          <div v-if="row.currency !== 'CNY'" class="sub-text">≈ ¥{{ money(row.amount_cny) }}</div>
        </template>
      </el-table-column>
      <el-table-column label="款项性质" width="104">
        <template #default="{ row }">
          <el-tag v-if="row.settle_type === 'deposit'" size="small" type="warning">保证金/押金</el-tag>
          <span v-else class="sub-text">普通付款</span>
        </template>
      </el-table-column>
      <el-table-column prop="payee" label="收款方" min-width="120" show-overflow-tooltip />
      <el-table-column label="期望付款日" width="105">
        <template #default="{ row }">
          <span :class="{ overdue: isOverdue(row) }">{{ row.expect_pay_date || '—' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="248" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">详情</el-button>
          <el-button v-if="canEdit(row)" link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button
            v-if="['draft', 'rejected', 'cancelled'].includes(row.status)"
            link
            type="primary"
            @click="handleSubmit(row)"
          >
            提交
          </el-button>
          <template v-if="row.wecom_sp_no">
            <el-tag v-if="row.status === 'pending'" type="warning" size="small" effect="plain">企微审批中</el-tag>
            <el-button v-if="row.status === 'pending'" link type="danger" @click="handleWithdraw(row)">撤回</el-button>
            <el-button v-if="row.status === 'pending'" link type="info" @click="handleSync(row)">同步状态</el-button>
          </template>
          <template v-else>
            <el-button v-if="row.status === 'pending'" link type="success" @click="handleApprove(row)">
              通过
            </el-button>
            <el-button v-if="row.status === 'pending'" link type="warning" @click="handleReject(row)">
              驳回
            </el-button>
            <el-button
              v-if="['pending', 'approved'].includes(row.status)"
              link
              type="info"
              @click="handleCancel(row)"
            >
              取消
            </el-button>
          </template>
          <el-button v-if="row.status === 'approved'" link type="success" @click="handlePay(row)">
            付款
          </el-button>
          <el-button
            v-if="
              row.settle_type === 'deposit' &&
              row.status === 'paid' &&
              Number(row.settle_balance_cny) > 0
            "
            link
            type="warning"
            @click="openSettle(row)"
          >
            核销
          </el-button>
          <el-button v-if="canEdit(row)" link type="danger" @click="handleDelete(row)">
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 保证金/押金核销 -->
    <el-dialog v-model="settleVisible" title="保证金/押金核销" width="560px" destroy-on-close>
      <div v-if="settleTarget" class="settle-box">
        <div class="settle-box__title">{{ settleTarget.request_no }} · {{ settleTarget.purpose }}</div>
        <div class="sub-text">
          付款 ¥{{ money(settleTarget.amount_cny) }} ｜ 已核销 ¥{{ money(settleTarget.settled_cny) }}
          ｜ 待核销
          <b class="settle-balance">¥{{ money(settleTarget.settle_balance_cny) }}</b>
        </div>
        <div v-if="settleTarget.settlements?.length" class="settle-list">
          <div v-for="s in settleTarget.settlements" :key="s.id" class="settle-list__row">
            <span class="settle-list__date">{{ (s.settled_at || '').slice(0, 10) }}</span>
            <span>{{ s.settle_way_label }}</span>
            <span>{{ money(s.amount) }} {{ settleTarget.currency }}</span>
            <el-button link type="danger" size="small" @click="handleDeleteSettlement(s.id)">
              删除
            </el-button>
          </div>
        </div>
      </div>
      <el-form :model="settleForm" label-width="90px" style="margin-top: 14px">
        <el-form-item label="核销方式">
          <el-select v-model="settleForm.settle_way" style="width: 100%">
            <el-option
              v-for="(label, value) in SETTLE_WAY_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="核销金额">
          <el-input-number
            v-model="settleForm.amount"
            :precision="2"
            :min="0.01"
            :controls="false"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="核销日期">
          <el-date-picker
            v-model="settleForm.settled_at"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="关联单号">
          <el-input v-model="settleForm.ref_no" maxlength="64" placeholder="可选" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="settleForm.remark" maxlength="255" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="settleVisible = false">取消</el-button>
        <el-button type="primary" :loading="settling" @click="handleSettle">确认核销</el-button>
      </template>
    </el-dialog>

    <!-- 新建 / 编辑 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editing ? `编辑请款申请单 ${editing.request_no}` : '新建请款申请单'"
      width="820px"
      :close-on-click-modal="false"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="申请日期">
              <el-date-picker
                v-model="form.apply_date"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="默认今天"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="申请部门">
              <el-input v-model="form.department" placeholder="可选，手工填写" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="用途/事由" prop="purpose">
          <el-input v-model="form.purpose" placeholder="这笔钱用来干什么" />
        </el-form-item>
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

        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="费用类型">
              <el-select v-model="form.expense_type_id" clearable filterable style="width: 100%">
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
                clearable
                filterable
                placeholder="仅末级科目可记账"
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
        </el-row>

        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="金额" prop="amount">
              <el-input-number
                v-model="form.amount"
                :min="0.01"
                :precision="2"
                :step="100"
                controls-position="right"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="币种" prop="currency">
              <el-select
                v-model="form.currency"
                allow-create
                filterable
                default-first-option
                style="width: 100%"
                @change="onCurrencyChange"
              >
                <el-option
                  v-for="code in CURRENCY_OPTIONS"
                  :key="code"
                  :label="`${code} ${CURRENCY_LABELS[code] || ''}`"
                  :value="code"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="汇率" prop="exchange_rate">
              <el-input-number
                v-model="form.exchange_rate"
                :min="0.000001"
                :precision="6"
                :step="0.01"
                :disabled="form.currency === 'CNY'"
                controls-position="right"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="折人民币">
          <span class="amount-preview">¥ {{ money(amountCny) }}</span>
          <span class="sub-text" style="margin-left: 8px">
            {{ form.currency === 'CNY' ? '人民币无需折算' : `按汇率 ${form.exchange_rate} 折算` }}
          </span>
        </el-form-item>

        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="收款方" prop="payee">
              <el-input v-model="form.payee" placeholder="供应商 / 个人姓名" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="期望付款日">
              <el-date-picker
                v-model="form.expect_pay_date"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="可选"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="收款账号">
              <el-input v-model="form.payee_account_no" placeholder="可选" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收款开户行">
              <el-input v-model="form.payee_bank" placeholder="可选" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="可留空" />
        </el-form-item>

        <el-form-item label="附件">
          <div v-if="editing" class="attach-box">
            <div class="attach-tip">发票 / 合同 / 报价单，单文件 ≤ 20MB</div>
            <el-upload
              :show-file-list="false"
              :http-request="handleUpload"
              :before-upload="beforeUpload"
            >
              <el-button size="small" :loading="uploading">上传附件</el-button>
            </el-upload>
            <div v-for="att in editing.attachments" :key="att.id" class="attach-row">
              <el-link type="primary" @click="handleDownload(att)">{{ att.file_name }}</el-link>
              <span class="sub-text">{{ fileSize(att.file_size) }}</span>
              <el-button link type="danger" size="small" @click="handleRemoveAttachment(att)">
                删除
              </el-button>
            </div>
            <div v-if="!editing.attachments.length" class="sub-text">暂无附件</div>
          </div>
          <span v-else class="sub-text">先「保存草稿」，再上传附件</span>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <template v-if="editing">
          <el-button type="primary" :loading="saving" @click="handleSave(false)">保存</el-button>
        </template>
        <template v-else>
          <el-button :loading="saving" @click="handleSave(false)">保存草稿</el-button>
          <el-button type="primary" :loading="saving" @click="handleSave(true)">
            保存并提交
          </el-button>
        </template>
      </template>
    </el-dialog>

    <!-- 详情 -->
    <el-drawer
      v-model="detailVisible"
      :title="detail ? `请款申请单 ${detail.request_no}` : '请款申请单详情'"
      size="560px"
    >
      <template v-if="detail">
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="状态">
            <el-tag :type="REQUEST_STATUS_TAG[detail.status] || 'info'" size="small">
              {{ detail.status_label || detail.status }}
            </el-tag>
            <span v-if="detail.reject_reason" class="reject-reason">
              驳回原因：{{ detail.reject_reason }}
            </span>
          </el-descriptions-item>
          <el-descriptions-item label="申请人">
            {{ detail.applicant_name }} {{ detail.department ? `（${detail.department}）` : '' }}
          </el-descriptions-item>
          <el-descriptions-item label="申请日期">{{ detail.apply_date }}</el-descriptions-item>
          <el-descriptions-item label="用途">{{ detail.purpose }}</el-descriptions-item>
          <el-descriptions-item label="费用类型">
            {{ detail.expense_type_name || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="会计科目">
            {{ detail.subject_code ? `${detail.subject_code} ${detail.subject_name}` : '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="金额">
            {{ money(detail.amount) }} {{ detail.currency }}
            <span v-if="detail.currency !== 'CNY'" class="sub-text">
              × {{ detail.exchange_rate }} = ¥ {{ money(detail.amount_cny) }}
            </span>
          </el-descriptions-item>
          <el-descriptions-item label="收款方">{{ detail.payee }}</el-descriptions-item>
          <el-descriptions-item label="收款账号">
            {{ detail.payee_account_no || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="收款开户行">
            {{ detail.payee_bank || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="期望付款日">
            {{ detail.expect_pay_date || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="审批人">
            {{ detail.approved_by_name || '—' }}
            {{ detail.approved_at ? ` · ${fmtTime(detail.approved_at)}` : '' }}
          </el-descriptions-item>
          <el-descriptions-item v-if="detail.status === 'paid'" label="付款信息">
            {{ detail.pay_account_name }} · {{ detail.pay_method }} ·
            {{ fmtTime(detail.paid_at) }}
            <span class="sub-text">（流水 #{{ detail.transaction_id }}）</span>
          </el-descriptions-item>
          <el-descriptions-item label="备注">{{ detail.remark || '—' }}</el-descriptions-item>
        </el-descriptions>

        <div class="detail-section">
          <div class="detail-section__title">
            <span>附件</span>
            <el-upload
              v-if="canEdit(detail)"
              :show-file-list="false"
              :http-request="handleUpload"
              :before-upload="beforeUpload"
            >
              <el-button link type="primary" size="small" :loading="uploading">上传</el-button>
            </el-upload>
          </div>
          <div v-for="att in detail.attachments" :key="att.id" class="attach-row">
            <el-link type="primary" @click="handleDownload(att)">{{ att.file_name }}</el-link>
            <span class="sub-text">{{ fileSize(att.file_size) }}</span>
            <el-button
              v-if="canEdit(detail)"
              link
              type="danger"
              size="small"
              @click="handleRemoveAttachment(att)"
            >
              删除
            </el-button>
          </div>
          <div v-if="!detail.attachments.length" class="sub-text">暂无附件</div>
        </div>

        <div class="detail-section">
          <div class="detail-section__title"><span>审批轨迹</span></div>
          <ApprovalTrace biz-type="payment_request" :biz-id="detail.id" />
        </div>
      </template>
    </el-drawer>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { syncWecomStatus, withdrawPaymentRequest } from '@/api/payment-request'
import {
  ElMessage,
  ElMessageBox,
  type FormInstance,
  type FormItemRule,
  type FormRules,
  type UploadRequestOptions,
} from 'element-plus'
import {
  CURRENCY_LABELS,
  CURRENCY_OPTIONS,
  REQUEST_STATUS_LABELS,
  REQUEST_STATUS_TAG,
  approvePaymentRequest,
  cancelPaymentRequest,
  createPaymentRequest,
  deleteAttachment,
  deletePaymentRequest,
  downloadAttachment,
  getPaymentRequest,
  listPaymentRequests,
  rejectPaymentRequest,
  SETTLE_WAY_LABELS,
  batchPayPool,
  deleteDepositSettlement,
  payPaymentRequest,
  settleDeposit,
  submitPaymentRequest,
  updatePaymentRequest,
  uploadAttachment,
  type PaymentAttachment,
  type PaymentRequest,
  type PaymentRequestPayload,
} from '@/api/payment-request'
import { listFundAccounts, listExpenseTypes, type ExpenseType, type FinanceFundAccount } from '@/api/finance'
import ApprovalTrace from '@/components/ApprovalTrace.vue'
import { listSubjects, type AccountingSubject } from '@/api/accounting'

interface RequestForm {
  apply_date: string | null
  department: string
  purpose: string
  payment_note: string
  is_paid: boolean
  expense_type_id: number | null
  subject_id: number | null
  amount: number
  currency: string
  exchange_rate: number
  payee: string
  payee_account_no: string
  payee_bank: string
  expect_pay_date: string | null
  remark: string
}

const loading = ref(false)
const saving = ref(false)
const uploading = ref(false)
const rows = ref<PaymentRequest[]>([])
const expenseTypes = ref<ExpenseType[]>([])
const subjects = ref<AccountingSubject[]>([])
const accounts = ref<FinanceFundAccount[]>([])
const selection = ref<PaymentRequest[]>([])
const paying = ref(false)

const batchPayForm = reactive<{ account_id: number | undefined; pay_method: string }>({
  account_id: undefined,
  pay_method: '转账',
})

const settleVisible = ref(false)
const settling = ref(false)
const settleTarget = ref<PaymentRequest | null>(null)
const settleForm = reactive<{
  settle_way: string
  amount: number | undefined
  settled_at: string | null
  ref_no: string
  remark: string
}>({ settle_way: 'refund', amount: undefined, settled_at: null, ref_no: '', remark: '' })

const filters = reactive<{ status: string[]; keyword: string }>({ status: [], keyword: '' })

const dialogVisible = ref(false)
const detailVisible = ref(false)
const detail = ref<PaymentRequest | null>(null)
const editing = ref<PaymentRequest | null>(null)
const formRef = ref<FormInstance>()

function emptyForm(): RequestForm {
  return {
    apply_date: null,
    department: '',
    purpose: '',
    payment_note: '',
    is_paid: false,
    expense_type_id: null,
    subject_id: null,
    amount: 0.01,
    currency: 'CNY',
    exchange_rate: 1,
    payee: '',
    payee_account_no: '',
    payee_bank: '',
    expect_pay_date: null,
    remark: '',
  }
}

const form = ref<RequestForm>(emptyForm())

const rateValidator: FormItemRule = {
  trigger: 'blur',
  validator: (_rule, value, callback) => {
    if (form.value.currency !== 'CNY' && !Number(value)) {
      callback(new Error('非人民币币种必须填写汇率'))
      return
    }
    callback()
  },
}

const rules: FormRules = {
  purpose: [{ required: true, message: '请填写用途', trigger: 'blur' }],
  payment_note: [{ required: true, message: '请填写请款说明（推送企微审批）', trigger: 'blur' }],
  payee: [{ required: true, message: '请填写收款方', trigger: 'blur' }],
  amount: [{ required: true, message: '请填写金额', trigger: 'blur' }],
  currency: [{ required: true, message: '请选择币种', trigger: 'change' }],
  exchange_rate: [rateValidator],
}

const leafSubjects = computed(() => subjects.value.filter((s) => s.is_leaf && s.is_active))

const amountCny = computed(() => {
  const amount = Number(form.value.amount || 0)
  const rate = form.value.currency === 'CNY' ? 1 : Number(form.value.exchange_rate || 0)
  return amount * rate
})

function money(value: string | number | null | undefined): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '0.00'
  return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function fmtTime(value: string | null | undefined): string {
  if (!value) return '—'
  return value.replace('T', ' ').slice(0, 16)
}

function fileSize(size: number): string {
  if (!size) return '0 KB'
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

function canEdit(row: { status: string }): boolean {
  return ['draft', 'rejected'].includes(row.status)
}

function isOverdue(row: { expect_pay_date: string | null; status: string }): boolean {
  if (!row.expect_pay_date) return false
  if (['paid', 'cancelled', 'rejected'].includes(row.status)) return false
  return row.expect_pay_date < new Date().toISOString().slice(0, 10)
}

async function load() {
  loading.value = true
  try {
    rows.value = await listPaymentRequests({
      status: filters.status,
      keyword: filters.keyword.trim() || undefined,
    })
  } finally {
    loading.value = false
  }
}

async function loadDicts() {
  const [types, subjectList] = await Promise.all([listExpenseTypes(), listSubjects()])
  expenseTypes.value = types.filter((t) => t.is_active)
  subjects.value = subjectList
}

async function refreshDetail(id: number) {
  const fresh = await getPaymentRequest(id)
  detail.value = fresh
  if (editing.value && editing.value.id === id) {
    editing.value = fresh
  }
}

function onCurrencyChange(code: string) {
  if (code === 'CNY') {
    form.value.exchange_rate = 1
  }
}

function openCreate() {
  editing.value = null
  form.value = emptyForm()
  dialogVisible.value = true
}

function openEdit(row: PaymentRequest) {
  editing.value = row
  form.value = {
    apply_date: row.apply_date,
    department: row.department || '',
    purpose: row.purpose,
    payment_note: (row as any).payment_note || '',
    is_paid: (row as any).is_paid || false,
    expense_type_id: row.expense_type_id,
    subject_id: row.subject_id,
    amount: Number(row.amount),
    currency: row.currency,
    exchange_rate: Number(row.exchange_rate),
    payee: row.payee,
    payee_account_no: row.payee_account_no || '',
    payee_bank: row.payee_bank || '',
    expect_pay_date: row.expect_pay_date,
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

async function openDetail(row: PaymentRequest) {
  detailVisible.value = true
  detail.value = row
  await refreshDetail(row.id)
}

async function handleSave(withSubmit: boolean) {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const payload: PaymentRequestPayload = {
    ...form.value,
    department: form.value.department.trim() || null,
    payee_account_no: form.value.payee_account_no.trim() || null,
    payee_bank: form.value.payee_bank.trim() || null,
    remark: form.value.remark.trim() || null,
    exchange_rate: form.value.currency === 'CNY' ? 1 : form.value.exchange_rate,
  }

  saving.value = true
  try {
    if (editing.value) {
      const updated = await updatePaymentRequest(editing.value.id, payload)
      ElMessage.success('保存成功')
      editing.value = updated
      if (detail.value && detail.value.id === updated.id) detail.value = updated
      dialogVisible.value = false
    } else if (withSubmit) {
      await createPaymentRequest(payload, true)
      ElMessage.success('已创建并提交审批')
      dialogVisible.value = false
    } else {
      const created = await createPaymentRequest(payload, false)
      ElMessage.success('已保存草稿，现在可以上传附件')
      editing.value = created
      detail.value = created
    }
    await load()
  } finally {
    saving.value = false
  }
}

async function handleWithdraw(row: PaymentRequest) {
  try {
    await ElMessageBox.confirm(
      '企微审批没有接口撤销：点确定后请到企业微信「我发起的 → 该审批单 → 撤销」手动撤销，撤销后状态会自动同步。',
      '撤回申请', { type: 'warning', confirmButtonText: '我知道了，去企微撤销' },
    )
  } catch { return }
  try {
    await withdrawPaymentRequest(row.id)
    ElMessage.success('已撤回')
    await load()
  } catch (e: any) {
    const d = e?.response?.data?.detail
    if (d?.code === 'WECOM_STILL_RUNNING' || String(d?.message || '').includes('企微审批仍在进行')) {
      ElMessage.warning(d?.message || '请先在企微客户端撤销该审批单')
      await handleSync(row)
    } else {
      ElMessage.error(d?.message || '撤回失败')
    }
  }
}

async function handleSync(row: PaymentRequest) {
  try {
    await syncWecomStatus(row.id)
    ElMessage.success('已同步企微状态')
    await load()
    if (detail.value && detail.value.id === row.id) await refreshDetail(row.id)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail?.message || '同步失败')
  }
}

async function handleSubmit(row: PaymentRequest) {
  await submitPaymentRequest(row.id)
  ElMessage.success('已提交审批')
  await load()
}

async function handleApprove(row: PaymentRequest) {
  await approvePaymentRequest(row.id)
  ElMessage.success('已审批通过，已进入请款池')
  await load()
  if (detail.value && detail.value.id === row.id) await refreshDetail(row.id)
}

async function handleReject(row: PaymentRequest) {
  let reason = ''
  try {
    const result = await ElMessageBox.prompt('请输入驳回原因', '驳回请款申请单', {
      inputPlaceholder: '如：金额与合同不符',
      inputValidator: (value: string) => (value && value.trim() ? true : '驳回原因不能为空'),
    })
    reason = result.value.trim()
  } catch {
    return
  }
  await rejectPaymentRequest(row.id, reason)
  ElMessage.success('已驳回')
  await load()
  if (detail.value && detail.value.id === row.id) await refreshDetail(row.id)
}

async function handleCancel(row: PaymentRequest) {
  try {
    await ElMessageBox.confirm(`确定取消请款申请单「${row.request_no}」吗？`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await cancelPaymentRequest(row.id)
  ElMessage.success('已取消')
  await load()
  if (detail.value && detail.value.id === row.id) await refreshDetail(row.id)
}

async function handleDelete(row: PaymentRequest) {
  try {
    await ElMessageBox.confirm(
      `确定删除请款申请单「${row.request_no}」吗？附件一并删除且不可恢复。`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await deletePaymentRequest(row.id)
  ElMessage.success('删除成功')
  await load()
}

function beforeUpload(file: File): boolean {
  if (file.size > 20 * 1024 * 1024) {
    ElMessage.error('单个附件不能超过 20MB')
    return false
  }
  return true
}

async function handleUpload(options: UploadRequestOptions) {
  const target = editing.value || detail.value
  if (!target) {
    ElMessage.warning('请先保存单据再上传附件')
    return
  }
  uploading.value = true
  try {
    await uploadAttachment(target.id, options.file as File)
    ElMessage.success('附件已上传')
    await refreshDetail(target.id)
    await load()
  } finally {
    uploading.value = false
  }
}

async function handleRemoveAttachment(att: PaymentAttachment) {
  try {
    await ElMessageBox.confirm(`确定删除附件「${att.file_name}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteAttachment(att.id)
  ElMessage.success('附件已删除')
  const target = editing.value || detail.value
  if (target) await refreshDetail(target.id)
  await load()
}

async function handleDownload(att: PaymentAttachment) {
  await downloadAttachment(att.id, att.file_name)
}

function canPay(row: PaymentRequest): boolean {
  return row.status === 'approved'
}

function onSelectionChange(picked: PaymentRequest[]) {
  selection.value = picked
}

async function handlePay(row: PaymentRequest) {
  if (!batchPayForm.account_id) {
    ElMessage.warning('请先在右上角选择付款账户')
    return
  }
  const account = accounts.value.find((a) => a.id === batchPayForm.account_id)
  try {
    await ElMessageBox.confirm(
      `确认付款 ${row.currency} ${money(row.amount)} 给「${row.payee}」？\n付款账户：${account?.account_name || ''}`,
      '确认付款',
      { type: 'warning', confirmButtonText: '确认付款' },
    )
  } catch {
    return
  }
  paying.value = true
  try {
    await payPaymentRequest(row.id, {
      account_id: batchPayForm.account_id,
      pay_method: batchPayForm.pay_method || '转账',
    })
    ElMessage.success('付款成功，资金流水已生成')
    await load()
  } finally {
    paying.value = false
  }
}

async function handleBatchPay() {
  if (!batchPayForm.account_id || !selection.value.length) return
  const account = accounts.value.find((a) => a.id === batchPayForm.account_id)
  const totalCny = selection.value.reduce((sum, r) => sum + Number(r.amount_cny || 0), 0)
  try {
    await ElMessageBox.confirm(
      `本次共 ${selection.value.length} 笔，折人民币合计 ¥${money(totalCny)}。\n付款账户：${account?.account_name || ''}`,
      '批量付款确认',
      { type: 'warning', confirmButtonText: '确认付款' },
    )
  } catch {
    return
  }
  paying.value = true
  try {
    const result = await batchPayPool({
      ids: selection.value.map((r) => r.id),
      account_id: batchPayForm.account_id,
      pay_method: batchPayForm.pay_method || '转账',
    })
    if (result.paid.length) ElMessage.success(`已付款 ${result.paid.length} 笔`)
    if (result.skipped.length) {
      ElMessage.warning(
        `跳过 ${result.skipped.length} 笔：${result.skipped
          .map((s) => s.request_no || s.id)
          .join('、')}`,
      )
    }
    selection.value = []
    await load()
  } finally {
    paying.value = false
  }
}

function openSettle(row: PaymentRequest) {
  settleTarget.value = row
  settleForm.settle_way = 'refund'
  settleForm.amount = Number(row.settle_balance_cny) || undefined
  settleForm.settled_at = null
  settleForm.ref_no = ''
  settleForm.remark = ''
  settleVisible.value = true
}

async function handleSettle() {
  if (!settleTarget.value || !settleForm.amount || settleForm.amount <= 0) {
    ElMessage.warning('请填写核销金额')
    return
  }
  settling.value = true
  try {
    const updated = await settleDeposit(settleTarget.value.id, {
      settle_way: settleForm.settle_way,
      amount: settleForm.amount,
      settled_at: settleForm.settled_at ? `${settleForm.settled_at}T00:00:00` : null,
      ref_no: settleForm.ref_no || null,
      remark: settleForm.remark || null,
    })
    ElMessage.success('核销成功')
    settleTarget.value = updated
    settleForm.amount = Number(updated.settle_balance_cny) || undefined
    await load()
  } finally {
    settling.value = false
  }
}

async function handleDeleteSettlement(settlementId: number) {
  if (!settleTarget.value) return
  try {
    await ElMessageBox.confirm('确认删除该条核销记录？', '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
    })
  } catch {
    return
  }
  const updated = await deleteDepositSettlement(settleTarget.value.id, settlementId)
  settleTarget.value = updated
  ElMessage.success('已删除核销记录')
  await load()
}

onMounted(async () => {
  await Promise.all([loadDicts(), load()])
  const accountList = await listFundAccounts()
  accounts.value = accountList.filter((a) => a.is_active)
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

.settle-box {
  padding: 10px 12px;
  border-radius: 6px;
  background: var(--el-fill-color-lighter);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.settle-box__title {
  font-weight: 600;
}

.settle-balance {
  color: var(--el-color-warning);
}

.settle-list {
  margin-top: 4px;
  border-top: 1px dashed var(--el-border-color);
  padding-top: 6px;
}

.settle-list__row {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  padding: 2px 0;
}

.settle-list__date {
  color: var(--el-text-color-secondary);
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 8px;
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

.cell-main {
  line-height: 1.4;
}

.overdue {
  color: var(--el-color-danger);
  font-weight: 600;
}

.currency {
  margin-left: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.amount-preview {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.attach-box {
  width: 100%;
}

.attach-tip {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  margin-bottom: 6px;
}

.attach-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 6px;
}

.detail-section {
  margin-top: 18px;
}

.detail-section__title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 600;
  margin-bottom: 8px;
}

.reject-reason {
  margin-left: 10px;
  color: var(--el-color-danger);
  font-size: 12px;
}
</style>
