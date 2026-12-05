<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">会计分录配置</span>
        <div class="card-header__actions">
          <el-select v-model="filterEntity" clearable placeholder="全部主体" style="width: 150px">
            <el-option label="内地公司" value="mainland" />
            <el-option label="香港公司" value="hk" />
          </el-select>
          <el-select v-model="filterSource" clearable placeholder="全部单据" style="width: 150px">
            <el-option label="其他请款申请单" value="request" />
            <el-option label="请款申请单" value="payment" />
            <el-option label="收款单" value="receipt" />
          </el-select>
          <el-button type="primary" @click="openCreate">＋ 新增规则</el-button>
        </div>
      </div>
    </template>

    <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px">
      规则按「主体 + 单据 + 来源请款池类型」三维精确匹配，优先级数字小者优先。来源请款池类型取自请款池分类（采购款/头程款/海外仓款/运营款），与请款申请单上的分类一致；内地按 CAS、香港按 HKFRS，香港万里汇付款的手续费以额外借方行体现。
    </el-alert>

    <el-table v-loading="loading" :data="filtered" stripe border size="small">
      <el-table-column prop="priority" label="优先级" width="80" />
      <el-table-column label="主体" width="100">
        <template #default="{ row }"><el-tag :type="row.entity === 'hk' ? 'warning' : 'primary'" size="small">{{ row.entity === 'hk' ? '香港' : '内地' }}</el-tag></template>
      </el-table-column>
      <el-table-column label="来源请款池类型" width="150">
        <template #default="{ row }">{{ poolCatLabel(row.pool_cat) }}</template>
      </el-table-column>
      <el-table-column label="来源单据" width="110">
        <template #default="{ row }">{{ srcLabel(row.source) }}</template>
      </el-table-column>
      <el-table-column label="触发条件" min-width="180">
        <template #default="{ row }">来源请款池类型 = {{ poolCatLabel(row.pool_cat) }}</template>
      </el-table-column>
      <el-table-column prop="debit_subject" label="借方科目" min-width="220" show-overflow-tooltip />
      <el-table-column label="贷方科目" min-width="200">
        <template #default="{ row }">{{ row.credit_mode === 'account' ? '按付款账户带出（动态）' : row.credit_subject }}</template>
      </el-table-column>
      <el-table-column label="状态" width="80">
        <template #default="{ row }"><el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '停用' }}</el-tag></template>
      </el-table-column>
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="toggle(row)">{{ row.is_active ? '停用' : '启用' }}</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-divider content-position="left">规则测试器</el-divider>
    <el-row :gutter="16" style="max-width: 900px">
      <el-col :span="8">
        <el-form-item label="主体">
          <el-select v-model="test.entity" style="width: 100%">
            <el-option label="内地公司（CAS）" value="mainland" />
            <el-option label="香港公司（HKFRS）" value="hk" />
          </el-select>
        </el-form-item>
      </el-col>
      <el-col :span="8">
        <el-form-item label="来源单据">
          <el-select v-model="test.source" style="width: 100%">
            <el-option label="其他请款申请单" value="request" />
            <el-option label="请款申请单" value="payment" />
            <el-option label="收款单" value="receipt" />
          </el-select>
        </el-form-item>
      </el-col>
      <el-col :span="8">
        <el-form-item label="来源请款池类型">
          <el-select v-model="test.pool_cat" style="width: 100%">
            <el-option v-for="c in POOL_CATS" :key="c.value" :label="c.label" :value="c.value" />
          </el-select>
        </el-form-item>
      </el-col>
    </el-row>
    <el-button type="primary" size="small" @click="runTest">测试匹配</el-button>
    <el-alert v-if="testResult && testResult.matched" type="success" :closable="false" style="margin-top: 12px">
      命中规则：{{ testResult.rule?.name }} ｜ 借 {{ testResult.debit_subject }} ｜ 贷 {{ testResult.credit_subject }}<template v-if="testResult.fee_subject"> ｜ 手续费 {{ testResult.fee_subject }}</template>
    </el-alert>
    <el-alert v-else-if="testResult" type="warning" :closable="false" style="margin-top: 12px">{{ testResult.message }}</el-alert>

    <!-- 编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="editing ? '编辑分录规则' : '新增分录规则'" width="720px" destroy-on-close>
      <el-form :model="form" label-width="120px" size="small">
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="规则名称"><el-input v-model="form.name" placeholder="如：采购款-内地" /></el-form-item></el-col>
          <el-col :span="12">
            <el-form-item label="付款主体">
              <el-select v-model="form.entity" @change="onFormEntityChange" style="width: 100%">
                <el-option label="内地公司（CAS）" value="mainland" />
                <el-option label="香港公司（HKFRS）" value="hk" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="来源单据">
              <el-select v-model="form.source" style="width: 100%">
                <el-option label="其他请款申请单" value="request" />
                <el-option label="请款申请单" value="payment" />
                <el-option label="收款单" value="receipt" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="来源请款池类型" required>
              <el-select v-model="form.pool_cat" filterable style="width: 100%" @change="onTypeChange">
                <el-option v-for="c in POOL_CATS" :key="c.value" :label="c.label" :value="c.value" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-divider content-position="left">分录模板</el-divider>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="借方科目">
              <el-input v-model="form.debit_subject" placeholder="点击右侧按钮选择，或直接输入">
                <template #append>
                  <el-button @click="openSubjectPicker">选择科目</el-button>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="贷方模式">
              <el-select v-model="form.credit_mode" style="width: 100%">
                <el-option label="按付款账户动态带出" value="account" />
                <el-option label="固定科目" value="fixed" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="form.credit_mode === 'fixed'" :span="12"><el-form-item label="固定贷方科目"><el-input v-model="form.credit_subject" /></el-form-item></el-col>
          <el-col v-if="form.entity === 'hk'" :span="12"><el-form-item label="手续费科目"><el-input v-model="form.fee_subject" placeholder="5200 银行手续费 Bank charges" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="优先级"><el-input-number v-model="form.priority" :min="1" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="状态"><el-switch v-model="form.is_active" active-text="启用" inactive-text="停用" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="备注"><el-input v-model="form.remark" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- 借方科目选择弹窗（单选） -->
    <el-dialog v-model="subjectPickerVisible" title="选择借方科目" width="640px" append-to-body destroy-on-close>
      <el-input v-model="subjectKeyword" placeholder="搜索科目编码 / 名称" clearable style="margin-bottom: 12px" />
      <el-table
        :data="filteredSubjects"
        height="420"
        stripe
        border
        size="small"
        highlight-current-row
        @row-click="onSubjectRowClick"
      >
        <el-table-column prop="code" label="编码" width="110" />
        <el-table-column prop="name" label="科目名称" min-width="180" />
        <el-table-column prop="category" label="类别" width="90">
          <template #default="{ row }">{{ subjectCategoryLabel(row.category) }}</template>
        </el-table-column>
        <el-table-column prop="direction" label="方向" width="70">
          <template #default="{ row }">{{ row.direction === 'debit' ? '借' : '贷' }}</template>
        </el-table-column>
        <el-table-column label="辅助核算" min-width="160">
          <template #default="{ row }">{{ row.auxiliary_codes?.join('、') || '—' }}</template>
        </el-table-column>
      </el-table>
      <template #footer>
        <span style="float: left; color: #909399; font-size: 12px; line-height: 32px">
          仅列启用科目；选中后回填「编码 名称」，也可直接手工输入表里没有的科目（如香港英文科目）
        </span>
        <el-button @click="subjectPickerVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!pickedSubject" @click="confirmSubject">确定</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  listRules, createRule, updateRule, deleteRule, testRule,
  type AccountingRule,
} from '@/api/finance_v2'
import { listSubjects, SUBJECT_CATEGORY_LABELS, type AccountingSubject, type SubjectCategory } from '@/api/accounting'

const POOL_CATS = [
  { value: 'purchase', label: '采购款' },
  { value: 'first_leg', label: '头程款' },
  { value: 'overseas_warehouse', label: '海外仓款' },
  { value: 'operation', label: '运营款' },
]
const poolCatLabel = (c: string) => POOL_CATS.find(x => x.value === c)?.label || c || '—'

const loading = ref(false)
const rules = ref<AccountingRule[]>([])
const filterEntity = ref('')
const filterSource = ref('')
const dialogVisible = ref(false)
const editing = ref(false)
const editingId = ref<number | null>(null)
const saving = ref(false)
const form = reactive({
  name: '', entity: 'mainland', source: 'request', pool_cat: 'purchase',
  debit_subject: '', credit_mode: 'account', credit_subject: '' as string | null,
  fee_subject: '' as string | null, priority: 99, is_active: true, remark: '' as string | null,
})
const test = reactive({ entity: 'mainland', source: 'request', pool_cat: 'purchase' })
const testResult = ref<{ matched: boolean; message?: string; rule?: AccountingRule; debit_subject?: string; credit_subject?: string; fee_subject?: string | null } | null>(null)

// 借方科目选择弹窗
const subjects = ref<AccountingSubject[]>([])
const subjectPickerVisible = ref(false)
const subjectKeyword = ref('')
const pickedSubject = ref<AccountingSubject | null>(null)
const subjectCategoryLabel = (c: SubjectCategory) => SUBJECT_CATEGORY_LABELS[c] || c
const filteredSubjects = computed(() => {
  const kw = subjectKeyword.value.trim().toLowerCase()
  return subjects.value.filter((s) =>
    s.is_active && (!kw || s.code.toLowerCase().includes(kw) || s.name.toLowerCase().includes(kw))
  )
})

const srcLabel = (s: string) => ({ request: '其他请款申请单', payment: '请款申请单', receipt: '收款单' } as Record<string, string>)[s] || s
const filtered = computed(() => rules.value.filter(r =>
  (!filterEntity.value || r.entity === filterEntity.value) && (!filterSource.value || r.source === filterSource.value)
))

const load = async () => {
  loading.value = true
  try {
    const [rs, ss] = await Promise.all([listRules(), listSubjects({ is_active: true })])
    rules.value = rs
    subjects.value = ss
  } finally { loading.value = false }
}
onMounted(load)

const openCreate = () => {
  editing.value = false; editingId.value = null
  Object.assign(form, {
    name: '', entity: filterEntity.value || 'mainland', source: 'request', pool_cat: 'purchase',
    debit_subject: '', credit_mode: 'account', credit_subject: null,
    fee_subject: null, priority: rules.value.length + 1, is_active: true, remark: null,
  })
  onTypeChange()
  dialogVisible.value = true
}
const openEdit = (row: AccountingRule) => {
  editing.value = true; editingId.value = row.id
  Object.assign(form, { ...row })
  dialogVisible.value = true
}
const onFormEntityChange = () => { if (form.entity !== 'hk') form.fee_subject = null }
const onTypeChange = () => {
  if (!form.name) form.name = `${poolCatLabel(form.pool_cat)}-${form.entity === 'hk' ? '香港' : '内地'}`
}

const openSubjectPicker = () => {
  subjectKeyword.value = ''
  pickedSubject.value = subjects.value.find((s) => `${s.code} ${s.name}` === form.debit_subject.trim()) || null
  subjectPickerVisible.value = true
}
const onSubjectRowClick = (row: AccountingSubject) => { pickedSubject.value = row }
const confirmSubject = () => {
  if (!pickedSubject.value) return
  const s = pickedSubject.value
  form.debit_subject = `${s.code} ${s.name}`
  subjectPickerVisible.value = false
}

const handleSave = async () => {
  if (!form.pool_cat) { ElMessage.warning('请选择来源请款池类型'); return }
  saving.value = true
  try {
    const payload = { ...form }
    if (editing.value && editingId.value) await updateRule(editingId.value, payload)
    else await createRule(payload)
    ElMessage.success('已保存')
    dialogVisible.value = false
    await load()
  } finally { saving.value = false }
}
const toggle = async (row: AccountingRule) => {
  await updateRule(row.id, { ...row, is_active: !row.is_active })
  await load()
}
const handleDelete = async (row: AccountingRule) => {
  try {
    await ElMessageBox.confirm(`确认删除规则「${row.name}」？`, '提示', { type: 'warning' })
    await deleteRule(row.id)
    ElMessage.success('已删除')
    await load()
  } catch { /* 取消 */ }
}
const runTest = async () => {
  testResult.value = await testRule({ ...test })
}
</script>

<style scoped>
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-weight: 600; }
.card-header__actions { display: flex; gap: 8px; align-items: center; }
</style>
