<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">其他请款申请单</span>
        <div class="card-header__actions">
          <el-select v-model="filterEntity" clearable placeholder="全部主体" style="width: 150px">
            <el-option label="内地公司" value="mainland" />
            <el-option label="香港公司" value="hk" />
          </el-select>
          <el-input v-model="keyword" placeholder="单号 / 用途 / 收款方" clearable style="width: 220px" />
          <el-button type="primary" @click="openCreate">新建其他请款申请单</el-button>
        </div>
      </div>
    </template>

    <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px">
      全手工录入，不走审批流；按「付款主体 + 请款类型」精确匹配分录规则，过账即生成记账凭证。银行转账的收款账号从档案选择（可在弹窗内新增），带出收款姓名与开户行。
    </el-alert>

    <el-table v-loading="loading" :data="filtered" stripe border size="small">
      <el-table-column prop="request_no" label="单号" width="160" />
      <el-table-column label="主体" width="100">
        <template #default="{ row }">
          <el-tag :type="row.entity === 'hk' ? 'warning' : 'primary'" size="small">{{ row.entity_label }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="apply_date" label="申请日期" width="110" />
      <el-table-column prop="purpose" label="用途" min-width="180" show-overflow-tooltip />
      <el-table-column prop="request_type_name" label="请款类型" width="140" />
      <el-table-column label="金额" width="120" align="right">
        <template #default="{ row }">¥ {{ Number(row.amount).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) }}</template>
      </el-table-column>
      <el-table-column label="账号类型" width="110">
        <template #default="{ row }">{{ valueToLabel(row.account_type) }}</template>
      </el-table-column>
      <el-table-column label="收款方" min-width="150">
        <template #default="{ row }">{{ row.payee }}<div class="sub-text">{{ row.rcv_account || '—' }}</div></template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="statusTag(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">详情</el-button>
          <el-button v-if="row.status !== 'paid'" link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button v-if="row.status !== 'paid'" link type="success" @click="handlePost(row)">过账</el-button>
          <el-button v-if="row.status !== 'paid'" link type="danger" @click="handleDelete(row)">删除</el-button>
          <el-button v-if="row.voucher_id" link type="warning" @click="openVoucher(row)">凭证</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 新建/编辑 -->
    <el-dialog v-model="dialogVisible" :title="editing ? '编辑请款申请单' : '新建其他请款申请单'" width="900px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px" size="small">
        <el-divider content-position="left">基本信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="付款主体" prop="entity">
              <el-select v-model="form.entity" @change="onEntityChange" style="width: 100%">
                <el-option label="内地公司（CAS）" value="mainland" />
                <el-option label="香港公司（HKFRS · 万里汇）" value="hk" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="申请人" prop="applicant_name">
              <el-input v-model="form.applicant_name" placeholder="手工填写" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="申请日期" prop="apply_date">
              <el-date-picker v-model="form.apply_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="部门"><el-input v-model="form.department" placeholder="选填" /></el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="用途" prop="purpose">
              <el-input v-model="form.purpose" type="textarea" :rows="2" placeholder="说明款项用途，仅作描述，不参与分录匹配" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">请款类型与金额</el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="请款类型" prop="request_type_id">
              <el-select v-model="form.request_type_id" filterable placeholder="选择请款类型" style="width: 100%" @change="onTypeChange">
                <el-option v-for="t in requestTypes" :key="t.id" :label="`${t.name}（${natureLabel(t.nature)}）`" :value="t.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="借方科目">
              <el-input :model-value="entity === 'hk' ? currentType?.default_debit_subject_hk : currentType?.default_debit_subject" disabled placeholder="由请款类型带出" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="金额" prop="amount"><el-input-number v-model="form.amount" :min="0" :precision="2" style="width: 100%" /></el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="币种">
              <el-select v-model="form.currency" style="width: 100%">
                <el-option label="CNY" value="CNY" />
                <el-option label="USD" value="USD" />
                <el-option label="HKD" value="HKD" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="汇率"><el-input-number v-model="form.exchange_rate" :min="0" :precision="6" style="width: 100%" /></el-form-item>
          </el-col>
          <el-col v-if="entity === 'hk'" :span="8">
            <el-form-item label="手续费"><el-input-number v-model="form.fee" :min="0" :precision="2" style="width: 100%" /></el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">付款账户与收款信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="我司付款账户" prop="pay_account_id">
              <el-select v-model="form.pay_account_id" filterable clearable placeholder="钱从哪个账号出" style="width: 100%" @change="onAccountChange">
                <el-option v-for="a in payAccounts" :key="a.id" :label="`${a.account_name}（${a.account_no || '—'}）`" :value="a.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="账号类型" prop="account_type">
              <el-select v-model="form.account_type" style="width: 100%" @change="onAccountTypeChange">
                <el-option v-for="t in ACCOUNT_TYPES" :key="t" :label="t" :value="ACCOUNT_TYPE_VALUES[t]" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收款账号" prop="rcv_account">
              <el-input v-model="form.rcv_account" :readonly="form.account_type === 'bank'" placeholder="银行转账请从档案选择">
                <template #append>
                  <el-button @click="openPayeePicker">档案选择</el-button>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收款方" prop="payee"><el-input v-model="form.payee" placeholder="收款单位或个人" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收款姓名"><el-input v-model="form.rcv_name" :readonly="form.account_type === 'bank'" placeholder="档案带出 / 手工填写" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="开户行 / 渠道"><el-input v-model="form.rcv_bank" :readonly="form.account_type === 'bank'" placeholder="档案带出 / 手工填写" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收款备注"><el-input v-model="form.rcv_remark" placeholder="转账附言，选填" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="期望付款日">
              <el-date-picker v-model="form.expect_pay_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">分录预览</el-divider>
        <el-alert v-if="!preview.matched" :title="preview.message || '请选择付款账户、金额与请款类型'" type="warning" :closable="false" />
        <el-table v-else :data="preview.lines" size="small" border>
          <el-table-column label="方向" width="60">
            <template #default="{ row }"><el-tag :type="row.direction === 'debit' ? 'success' : 'danger'" size="small">{{ row.direction === 'debit' ? '借' : '贷' }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="subject" label="科目" min-width="240" />
          <el-table-column label="金额" width="130" align="right">
            <template #default="{ row }">¥ {{ Number(row.amount).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) }}</template>
          </el-table-column>
          <el-table-column label="说明" width="100">
            <template #default="{ row }">{{ row.is_fee ? '万里汇手续费' : '' }}</template>
          </el-table-column>
        </el-table>

        <el-form-item label="备注" style="margin-top: 16px"><el-input v-model="form.remark" placeholder="选填" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button :loading="saving" @click="handleSave(false)">保存草稿</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave(true)">保存并过账</el-button>
      </template>
    </el-dialog>

    <!-- 收款账号档案弹窗 -->
    <el-dialog v-model="payeeDialog" title="选择收款账号" width="820px" destroy-on-close>
      <div class="picker-toolbar">
        <el-input v-model="payeeKw" placeholder="搜索账号 / 姓名 / 开户行" clearable style="width: 260px" />
        <el-button type="primary" @click="openPayeeForm">＋ 新增收款账号</el-button>
        <span class="hint-text">当前账号类型：{{ valueToLabel(form.account_type) }}</span>
      </div>
      <el-form v-if="payeeFormVisible" :model="payeeForm" label-width="90px" size="small" class="payee-form">
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="账号类型"><el-select v-model="payeeForm.account_type" style="width: 100%"><el-option v-for="t in ACCOUNT_TYPES" :key="t" :label="t" :value="ACCOUNT_TYPE_VALUES[t]" /></el-select></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="收款账号"><el-input v-model="payeeForm.account_no" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="收款姓名"><el-input v-model="payeeForm.account_name" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="开户行/渠道"><el-input v-model="payeeForm.bank_name" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="备注"><el-input v-model="payeeForm.remark" /></el-form-item></el-col>
        </el-row>
        <div style="text-align: right">
          <el-button size="small" @click="payeeFormVisible = false">取消</el-button>
          <el-button size="small" type="primary" :loading="savingPayee" @click="handleAddPayee">保存并使用</el-button>
        </div>
      </el-form>
      <el-table :data="filteredPayees" size="small" border>
        <el-table-column prop="account_no" label="收款账号" width="170" />
        <el-table-column prop="account_name" label="收款姓名" min-width="160" />
        <el-table-column prop="bank_name" label="开户行 / 渠道" min-width="170">
          <template #default="{ row }">{{ row.bank_name || '—' }}</template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" width="130">
          <template #default="{ row }">{{ row.remark || '—' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }"><el-button link type="primary" @click="pickPayee(row)">选择</el-button></template>
        </el-table-column>
      </el-table>
      <template #footer><el-button @click="payeeDialog = false">关闭</el-button></template>
    </el-dialog>

    <!-- 详情 -->
    <el-drawer v-model="detailVisible" title="请款申请单详情" size="520px">
      <template v-if="detail">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="单号">{{ detail.request_no }}</el-descriptions-item>
          <el-descriptions-item label="主体">{{ detail.entity_label }}</el-descriptions-item>
          <el-descriptions-item label="申请人">{{ detail.applicant_name }}</el-descriptions-item>
          <el-descriptions-item label="部门">{{ detail.department || '—' }}</el-descriptions-item>
          <el-descriptions-item label="申请日期">{{ detail.apply_date }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ statusLabel(detail.status) }}</el-descriptions-item>
          <el-descriptions-item label="用途" :span="2">{{ detail.purpose }}</el-descriptions-item>
          <el-descriptions-item label="请款类型">{{ detail.request_type_name }}</el-descriptions-item>
          <el-descriptions-item label="借方科目">{{ detail.subject_code }} {{ detail.subject_name }}</el-descriptions-item>
          <el-descriptions-item label="金额">¥ {{ detail.amount }}</el-descriptions-item>
          <el-descriptions-item label="币种 / 汇率">{{ detail.currency }} / {{ detail.exchange_rate }}</el-descriptions-item>
          <el-descriptions-item v-if="detail.entity === 'hk'" label="手续费">¥ {{ detail.fee }}</el-descriptions-item>
          <el-descriptions-item label="付款账户">{{ detail.pay_account_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="账号类型">{{ valueToLabel(detail.account_type) }}</el-descriptions-item>
          <el-descriptions-item label="收款方">{{ detail.payee }}</el-descriptions-item>
          <el-descriptions-item label="收款账号">{{ detail.rcv_account || '—' }}</el-descriptions-item>
          <el-descriptions-item label="收款姓名">{{ detail.rcv_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="开户行">{{ detail.rcv_bank || '—' }}</el-descriptions-item>
          <el-descriptions-item label="收款备注" :span="2">{{ detail.rcv_remark || '—' }}</el-descriptions-item>
          <el-descriptions-item label="备注" :span="2">{{ detail.remark || '—' }}</el-descriptions-item>
        </el-descriptions>
      </template>
    </el-drawer>

    <!-- 凭证 -->
    <el-dialog v-model="voucherVisible" title="记账凭证" width="760px">
      <template v-if="voucher">
        <el-descriptions :column="3" border size="small" style="margin-bottom: 12px">
          <el-descriptions-item label="凭证号">{{ voucher.voucher_no }}</el-descriptions-item>
          <el-descriptions-item label="日期">{{ voucher.voucher_date }}</el-descriptions-item>
          <el-descriptions-item label="主体">{{ voucher.entity_label }}</el-descriptions-item>
          <el-descriptions-item label="来源">{{ voucher.source_no }}</el-descriptions-item>
          <el-descriptions-item label="币种">{{ voucher.currency }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ voucher.status }}</el-descriptions-item>
          <el-descriptions-item label="付款账户" :span="3">{{ voucher.pay_account_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="收款信息" :span="3">{{ voucher.rcv_name || '—' }} ｜ {{ valueToLabel(voucher.account_type || '') }} ｜ {{ voucher.rcv_account || '—' }}</el-descriptions-item>
          <el-descriptions-item v-if="voucher.rcv_remark" label="收款备注" :span="3">{{ voucher.rcv_remark }}</el-descriptions-item>
        </el-descriptions>
        <el-table :data="voucher.entries" size="small" border>
          <el-table-column label="方向" width="60">
            <template #default="{ row }"><el-tag :type="row.direction === 'debit' ? 'success' : 'danger'" size="small">{{ row.direction === 'debit' ? '借' : '贷' }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="subject" label="科目" min-width="260" />
          <el-table-column label="借方" width="130" align="right">
            <template #default="{ row }">{{ row.direction === 'debit' ? Number(row.amount).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) : '—' }}</template>
          </el-table-column>
          <el-table-column label="贷方" width="130" align="right">
            <template #default="{ row }">{{ row.direction === 'credit' ? Number(row.amount).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) : '—' }}</template>
          </el-table-column>
        </el-table>
        <div style="text-align: right; margin-top: 12px">合计：借 ¥{{ voucher.total_debit }} ＝ 贷 ¥{{ voucher.total_credit }}</div>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  ACCOUNT_TYPES, ACCOUNT_TYPE_VALUES, VALUE_TO_ACCOUNT_TYPE,
  listRequestTypes, listOtherRequests, createOtherRequest, updateOtherRequest,
  deleteOtherRequest, previewEntry, postOtherRequest, listPayees, createPayee,
  listVouchers, getVoucher,
  type RequestType, type OtherRequest, type Voucher, type PayeeAccount,
} from '@/api/finance_v2'
import { listFundAccounts, type FinanceFundAccount } from '@/api/finance'

const loading = ref(false)
const rows = ref<OtherRequest[]>([])
const keyword = ref('')
const filterEntity = ref('')
const requestTypes = ref<RequestType[]>([])
const payAccounts = ref<FinanceFundAccount[]>([])
const payees = ref<PayeeAccount[]>([])

const dialogVisible = ref(false)
const formRef = ref<FormInstance>()
const saving = ref(false)
const editing = ref(false)
const editingId = ref<number | null>(null)
const entity = ref('mainland')
const payeeDialog = ref(false)
const payeeKw = ref('')
const payeeFormVisible = ref(false)
const savingPayee = ref(false)
const detailVisible = ref(false)
const detail = ref<OtherRequest | null>(null)
const voucherVisible = ref(false)
const voucher = ref<Voucher | null>(null)
const preview = ref<{ matched: boolean; message?: string; lines?: Array<{ direction: string; subject: string; amount: number; is_fee: boolean }> }>({ matched: false })

const blankForm = () => ({
  entity: 'mainland', applicant_name: '', department: '', apply_date: new Date().toISOString().slice(0, 10),
  purpose: '', request_type_id: 0 as number, amount: 0, currency: 'CNY', exchange_rate: 1, fee: 0,
  pay_account_id: null as number | null, account_type: 'bank', payee: '',
  payee_account_id: null as number | null, rcv_account: '', rcv_name: '', rcv_bank: '',
  rcv_remark: '', expect_pay_date: null as string | null, status: 'draft', remark: '',
})
const form = reactive(blankForm())

const rules: FormRules = {
  entity: [{ required: true, message: '请选择付款主体' }],
  applicant_name: [{ required: true, message: '请填写申请人' }],
  purpose: [{ required: true, message: '请填写用途' }],
  request_type_id: [{ required: true, message: '请选择请款类型' }],
  amount: [{ required: true, message: '请填写金额' }],
  pay_account_id: [{ required: true, message: '请选择我司付款账户' }],
  account_type: [{ required: true, message: '请选择账号类型' }],
  payee: [{ required: true, message: '请填写收款方' }],
  rcv_account: [{ required: true, message: '请填写 / 选择收款账号' }],
}

const currentType = computed(() => requestTypes.value.find(t => t.id === form.request_type_id))
const filtered = computed(() => rows.value.filter(r => {
  if (filterEntity.value && r.entity !== filterEntity.value) return false
  if (!keyword.value) return true
  const kw = keyword.value.toLowerCase()
  return [r.request_no, r.purpose, r.payee, r.rcv_account, r.request_type_name].join(' ').toLowerCase().includes(kw)
}))
const filteredPayees = computed(() => payees.value.filter(p =>
  p.account_type === form.account_type &&
  (!payeeKw.value || [p.account_no, p.account_name, p.bank_name, p.remark].join(' ').toLowerCase().includes(payeeKw.value.toLowerCase()))
))

const valueToLabel = (v: string) => VALUE_TO_ACCOUNT_TYPE[v] || v
const natureLabel = (n: string) => ({ expense: '费用', asset: '资产', receipt: '收款' } as Record<string, string>)[n] || n
const statusLabel = (s: string) => ({ draft: '草稿', approved: '已批准', paid: '已过账', cancelled: '已取消' } as Record<string, string>)[s] || s
const statusTag = (s: string) => ({ draft: 'info', approved: 'primary', paid: 'success', cancelled: 'danger' } as Record<string, string>)[s] || 'info'

const load = async () => {
  loading.value = true
  try {
    const [reqs, types, accounts, pees] = await Promise.all([
      listOtherRequests(), listRequestTypes('request'), listFundAccounts(), listPayees(),
    ])
    rows.value = reqs
    requestTypes.value = types
    payAccounts.value = accounts
    payees.value = pees
  } finally {
    loading.value = false
  }
}
onMounted(load)

const resetForm = () => {
  Object.assign(form, blankForm())
  entity.value = 'mainland'
  editingId.value = null
}
const openCreate = () => {
  resetForm(); editing.value = false; dialogVisible.value = true; refreshPreview()
}
const openEdit = (row: OtherRequest) => {
  editing.value = true; editingId.value = row.id; entity.value = row.entity
  Object.assign(form, {
    ...blankForm(),
    entity: row.entity, applicant_name: row.applicant_name, department: row.department || '',
    apply_date: row.apply_date, purpose: row.purpose, request_type_id: row.request_type_id,
    amount: row.amount, currency: row.currency, exchange_rate: row.exchange_rate, fee: row.fee,
    pay_account_id: row.pay_account_id, account_type: row.account_type, payee: row.payee,
    payee_account_id: row.payee_account_id, rcv_account: row.rcv_account || '', rcv_name: row.rcv_name || '',
    rcv_bank: row.rcv_bank || '', rcv_remark: row.rcv_remark || '',
    expect_pay_date: row.expect_pay_date, status: row.status, remark: row.remark || '',
  })
  dialogVisible.value = true
  refreshPreview()
}

const onEntityChange = () => {
  form.account_type = entity.value === 'hk' ? 'bank' : form.account_type
  if (entity.value === 'hk') form.currency = 'USD'
  refreshPreview()
}
const onAccountTypeChange = () => {
  form.rcv_account = ''; form.rcv_name = ''; form.rcv_bank = ''; form.payee_account_id = null
  refreshPreview()
}
const onAccountChange = () => refreshPreview()
const onTypeChange = () => refreshPreview()

watch(() => [form.amount, form.currency, form.exchange_rate, form.fee, form.rcv_account, form.rcv_remark], () => refreshPreview())

const refreshPreview = async () => {
  if (!editingId.value || !form.pay_account_id || !form.amount || !form.request_type_id) {
    preview.value = { matched: false, message: '保存后可预览分录；或先保存草稿' }
    return
  }
  try {
    preview.value = await previewEntry(editingId.value)
  } catch {
    preview.value = { matched: false, message: '预览失败' }
  }
}

const handleSave = async (post: boolean) => {
  if (!formRef.value) return
  await formRef.value.validate(async (ok) => {
    if (!ok) return
    if (form.account_type === 'bank' && !form.payee_account_id) {
      ElMessage.warning('银行转账请从档案选择收款账号'); return
    }
    saving.value = true
    try {
      const payload = { ...form, request_type_id: Number(form.request_type_id) }
      let saved: OtherRequest
      if (editing.value && editingId.value) {
        saved = await updateOtherRequest(editingId.value, payload)
      } else {
        saved = await createOtherRequest(payload)
      }
      editingId.value = saved.id
      if (post) {
        const res = await postOtherRequest(saved.id)
        ElMessage.success(`已过账，生成凭证 ${res.voucher.voucher_no}`)
      } else {
        ElMessage.success('已保存')
      }
      dialogVisible.value = false
      await load()
    } finally {
      saving.value = false
    }
  })
}

const handlePost = async (row: OtherRequest) => {
  try {
    await ElMessageBox.confirm(`确认过账并生成凭证？单号 ${row.request_no}`, '提示', { type: 'warning' })
    const res = await postOtherRequest(row.id)
    ElMessage.success(`已生成凭证 ${res.voucher.voucher_no}`)
    await load()
  } catch { /* 取消 */ }
}
const handleDelete = async (row: OtherRequest) => {
  try {
    await ElMessageBox.confirm(`确认删除 ${row.request_no}？`, '提示', { type: 'warning' })
    await deleteOtherRequest(row.id)
    ElMessage.success('已删除')
    await load()
  } catch { /* 取消 */ }
}

const openPayeePicker = () => { payeeKw.value = ''; payeeFormVisible.value = false; payeeDialog.value = true }
const openPayeeForm = () => { payeeFormVisible.value = true }
const payeeForm = reactive({ account_type: 'bank', account_no: '', account_name: '', bank_name: '', remark: '' })
const handleAddPayee = async () => {
  if (!payeeForm.account_no || !payeeForm.account_name) { ElMessage.warning('请填写收款账号和收款姓名'); return }
  savingPayee.value = true
  try {
    const created = await createPayee({ ...payeeForm })
    payees.value.unshift(created)
    form.account_type = created.account_type
    pickPayee(created)
    payeeFormVisible.value = false
    ElMessage.success('已新增并选用')
  } finally { savingPayee.value = false }
}
const pickPayee = (p: PayeeAccount) => {
  form.payee_account_id = p.id
  form.rcv_account = p.account_no
  form.rcv_name = p.account_name
  form.rcv_bank = p.bank_name || ''
  if (!form.payee) form.payee = p.account_name
  payeeDialog.value = false
  refreshPreview()
}

const openDetail = (row: OtherRequest) => { detail.value = row; detailVisible.value = true }
const openVoucher = async (row: OtherRequest) => {
  const vs = await listVouchers({ keyword: row.request_no })
  const v = vs.find(x => x.id === row.voucher_id) || (await getVoucher(row.voucher_id!))
  voucher.value = v
  voucherVisible.value = true
}
</script>

<style scoped>
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-weight: 600; }
.card-header__actions { display: flex; gap: 8px; align-items: center; }
.sub-text { color: #909399; font-size: 12px; }
.picker-toolbar { display: flex; gap: 8px; align-items: center; margin-bottom: 12px; }
.hint-text { margin-left: auto; color: #909399; font-size: 12px; }
.payee-form { background: #f5f7fa; border: 1px solid #ebeef5; border-radius: 4px; padding: 12px; margin-bottom: 12px; }
</style>
