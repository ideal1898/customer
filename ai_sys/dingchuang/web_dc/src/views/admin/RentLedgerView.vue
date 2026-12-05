<template>
  <div class="rent-page">
    <!-- 页面内嵌侧边栏：办公 / 宿舍 -->
    <aside class="rent-nav">
      <div class="rent-nav__title">租金分类</div>
      <div
        v-for="t in TYPES"
        :key="t.value"
        class="rent-nav__item"
        :class="{ active: current === t.value }"
        @click="switchType(t.value)"
      >
        <el-icon><component :is="t.icon" /></el-icon>
        <span>{{ t.label }}</span>
      </div>
      <div class="rent-nav__foot">同一张表 admin_rent_records<br />按 type 字段过滤<br />月付 = 固定日期自动推算</div>
    </aside>

    <section class="rent-body">
      <div class="page-head">
        <div>
          <h1 class="page-title">办公&宿舍租金 <span class="tag-demo">行政</span></h1>
          <p class="page-desc">登记办公 / 宿舍租金，收款信息登记时填好；加入请款池后生成租金请款申请单，审批通过按收款信息付款。</p>
        </div>
      </div>

      <div class="stats">
        <div class="stat"><div class="ic blue">¥</div><div><div class="lbl">月度租金合计（{{ typeLabel }}）</div><div class="val">¥ {{ totalAmount.toLocaleString('zh-CN') }}</div></div></div>
        <div class="stat"><div class="ic orange">⏰</div><div><div class="lbl">30 天内到期</div><div class="val">{{ dueCount }}<small>笔</small></div></div></div>
        <div class="stat"><div class="ic green">✓</div><div><div class="lbl">已加入请款池</div><div class="val">{{ poolCount }}<small>笔</small></div></div></div>
      </div>

      <el-card shadow="never">
        <template #header>
          <div class="card-header">
            <div>
              <span class="card-header__title">租金登记台账</span>
              <span class="type-tag">type = {{ current }}</span>
              <span class="card-hint">交租日前会高亮提醒</span>
            </div>
            <div class="card-header__actions">
              <el-input v-model="keyword" placeholder="名称 / 物业名称" clearable style="width: 200px" />
              <el-select v-model="statusFilter" placeholder="交租状态" clearable style="width: 120px">
                <el-option label="待交" value="pending" />
                <el-option label="已交" value="paid" />
              </el-select>
              <el-button type="primary" @click="openCreate">＋ 新增登记</el-button>
            </div>
          </div>
        </template>

        <el-table v-loading="loading" :data="filtered" stripe border>
          <el-table-column prop="name" label="名称" min-width="150" />
          <el-table-column prop="property_name" label="物业名称" min-width="130" />
          <el-table-column prop="owner" label="负责人" width="82" />
          <el-table-column label="默认科目" width="120">
            <template #default="{ row }"><span class="code-sub">{{ row.subject_code }}</span></template>
          </el-table-column>
          <el-table-column label="收款信息" min-width="170">
            <template #default="{ row }">
              <div>{{ row.payee }}</div>
              <div class="sub-line">{{ row.payee_account_no || '账号未填（选填）' }}</div>
            </template>
          </el-table-column>
          <el-table-column label="租金" width="100">
            <template #default="{ row }"><span class="money">¥ {{ Number(row.amount).toLocaleString('zh-CN') }}</span></template>
          </el-table-column>
          <el-table-column label="周期" width="96">
            <template #default="{ row }">
              <div>{{ row.cycle_label }}</div>
              <div v-if="row.pay_day" class="sub-blue">每月 {{ row.pay_day }} 号</div>
            </template>
          </el-table-column>
          <el-table-column label="下次交租日" width="126">
            <template #default="{ row }">
              <div :class="dateClass(row)">{{ row.next_pay_date || '—' }}</div>
              <div v-if="row.cycle === 'month'" class="sub-line">自动推算</div>
            </template>
          </el-table-column>
          <el-table-column label="交租状态" width="90">
            <template #default="{ row }">
              <el-tag :type="row.pay_status === 'paid' ? 'success' : 'warning'" size="small">
                {{ row.pay_status === 'paid' ? '已交' : '待交' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="请款池状态" width="140">
            <template #default="{ row }">
              <el-tag v-if="!row.pool_status || row.pool_status === 'none'" type="info" size="small">未入池</el-tag>
              <el-tag v-else-if="row.pool_status === 'pending'" type="warning" size="small">已入池 · 待生成</el-tag>
              <el-tag v-else-if="row.pool_status === 'generated'" type="success" size="small">已生成{{ row.request_no ? ' ' + row.request_no : '' }}</el-tag>
              <el-tag v-else-if="row.pool_status === 'cancelled'" type="info" size="small">已作废</el-tag>
              <el-tag v-else type="info" size="small">{{ row.pool_status }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="170" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
              <el-button v-if="!row.pool_status || row.pool_status === 'none'" type="primary" size="small" @click="openPool(row)">加入请款池</el-button>
              <el-button v-else link type="primary" @click="goPool">查看池内事项</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <div class="flow">
        <b>流程：</b>登记租金（负责人必填、收款方必填；<b>账号/开户行选填</b>；<b>月付只填每月固定交租日，系统自动推算下次交租日</b>） <span class="arr">→</span> 到期前高亮提醒 <span class="arr">→</span> 点「加入请款池」<b>弹出确认弹窗</b> <span class="arr">→</span> 写入<b>财务 › 请款池</b>（类型=<b>租金请款申请单</b>、科目按类型带出、负责人写入申请人） <span class="arr">→</span> 财务勾选生成请款申请单 → 审批通过 → <b>按收款信息自动推送付款</b>
      </div>
    </section>

    <!-- 新增 / 编辑租金登记 -->
    <el-dialog v-model="formVisible" :title="editing ? '编辑租金登记' : '新增租金登记（同一个表单）'" width="560px" destroy-on-close>
      <div class="grp-title">基本信息</div>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="类型" prop="type">
          <el-select v-model="form.type" style="width: 100%" @change="onTypeChange">
            <el-option label="办公租金" value="office" />
            <el-option label="宿舍租金" value="dorm" />
          </el-select>
        </el-form-item>
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="如 总部办公室 2F 201 / A栋301" />
        </el-form-item>
        <el-form-item label="物业名称" prop="property_name">
          <el-input v-model="form.property_name" placeholder="如 云端写字楼 / 员工公寓A区" />
        </el-form-item>
        <el-form-item label="负责人" prop="owner">
          <el-input v-model="form.owner" placeholder="如 张敏 / 陈涛" />
        </el-form-item>
        <el-form-item label="租金" prop="amount">
          <el-input v-model="form.amount" placeholder="如 12000" />
        </el-form-item>
        <el-form-item label="付款周期" prop="cycle">
          <el-select v-model="form.cycle" style="width: 100%" @change="onCycleChange">
            <el-option label="月付（固定日期）" value="month" />
            <el-option label="季付" value="quarter" />
            <el-option label="半年付" value="half" />
            <el-option label="年付" value="year" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="form.cycle === 'month'" label="每月交租日" prop="pay_day">
          <el-input-number v-model="form.pay_day" :min="1" :max="28" controls-position="right" style="width: 120px" />
          <span class="form-tip">号（每月固定这一天交租，系统自动推算下次交租日）</span>
        </el-form-item>
        <el-form-item v-else label="下次交租日" prop="next_pay_date">
          <el-date-picker v-model="form.next_pay_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
        </el-form-item>
        <el-form-item label="默认科目">
          <div class="subject-box"><span class="code-sub">{{ defaultSubject.code }}</span> {{ defaultSubject.name }}（按类型自动带出）</div>
        </el-form-item>
      </el-form>

      <div class="grp-title" style="margin-top: 18px">收款信息（登记时填好）</div>
      <el-form :model="form" label-width="100px">
        <el-form-item label="收款方" prop="payee">
          <el-input v-model="form.payee" placeholder="出租方姓名 / 公司" />
        </el-form-item>
        <el-form-item label="收款账号">
          <el-input v-model="form.payee_account_no" placeholder="选填，银行卡号 / 收款账号" />
        </el-form-item>
        <el-form-item label="开户行/渠道">
          <el-input v-model="form.payee_bank" placeholder="选填，如 招商银行 xx 支行 / 微信" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" placeholder="选填" />
        </el-form-item>
      </el-form>
      <div class="dlg-tip">✓ 付款周期选「月付」时只需填每月固定交租日（如每月 8 号），系统自动推算下次交租日；季付/半年付/年付才需手填下次交租日。收款账号、开户行为选填。</div>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- 加入请款池：确认池内事项（事项信息 + 收款信息只读带出，无付款信息） -->
    <el-dialog v-model="poolVisible" title="加入请款池 · 确认池内事项" width="600px" destroy-on-close>
      <div class="dlg-sub">确认后写入「财务 › 请款池」，状态为「待生成」，由财务勾选后生成请款申请单</div>
      <div class="grp-title" style="margin-top: 16px">事项信息</div>
      <el-form :model="poolForm" :rules="poolRules" ref="poolFormRef" label-width="110px">
        <el-form-item label="事项/用途" prop="title">
          <el-input v-model="poolForm.title" />
        </el-form-item>
        <el-form-item label="负责人（申请人）">
          <div class="ro">{{ poolRow?.owner || '—' }}</div>
        </el-form-item>
        <el-form-item label="会计科目">
          <div class="ro"><span class="code-sub">{{ poolRow?.subject_code }}</span> {{ poolRow?.subject_name }}</div>
        </el-form-item>
        <el-form-item label="请款申请单类型">
          <div class="ro ro-warn">租金请款申请单（本弹窗即录入入口）</div>
        </el-form-item>
        <el-form-item label="请款说明" prop="payment_note">
          <el-input v-model="poolForm.payment_note" type="textarea" :rows="3" />
          <div class="form-tip">请款说明将随单推送给企微审批人，请写清楚用途与背景（必填）</div>
        </el-form-item>
        <el-form-item label="申请日期" prop="apply_date">
          <el-date-picker v-model="poolForm.apply_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="金额">
          <div class="ro money">¥ {{ poolRow ? Number(poolRow.amount).toLocaleString('zh-CN') : '—' }}</div>
        </el-form-item>
        <el-form-item label="付款周期">
          <div class="ro">{{ poolRow?.cycle_label }}<span v-if="poolRow?.pay_day">（每月 {{ poolRow.pay_day }} 号）</span><span v-if="poolRow?.cycle === 'month'"> · 自动推算</span></div>
        </el-form-item>
        <el-form-item label="下次交租日（自动推算）">
          <div class="ro">{{ poolRow?.next_pay_date || '—' }}（期望付款日）</div>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="poolForm.remark" placeholder="选填" />
        </el-form-item>
      </el-form>

      <div class="grp-title" style="margin-top: 16px">收款信息（登记时已填好，自动带出）</div>
      <el-form :model="poolForm" label-width="110px">
        <el-form-item label="收款方"><div class="ro">{{ poolRow?.payee }}</div></el-form-item>
        <el-form-item label="收款账号"><div class="ro">{{ poolRow?.payee_account_no || '未填（选填，付款推送时可能需补）' }}</div></el-form-item>
        <el-form-item label="开户行/渠道"><div class="ro">{{ poolRow?.payee_bank || '未填（选填）' }}</div></el-form-item>
      </el-form>
      <div class="dlg-tip dlg-tip-green">
        ✓ 负责人、会计科目与收款信息均自动带出，无需重复填写：负责人写入请款池「申请人」，科目按类型带出（办公 66020101 / 宿舍 66020105），生成请款申请单时随单带入；期望付款日取「下次交租日」（月付按固定日期自动推算）。<br />
        ✓ <b>付款自动推送：</b>请款单审批通过后，系统按此处收款信息推送付款，无需人工录入付款主体/付款账户等付款信息。
      </div>
      <template #footer>
        <el-button @click="poolVisible = false">取消</el-button>
        <el-button type="primary" :loading="poolSaving" @click="confirmPool">确认加入请款池</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  addRentToPool,
  createRent,
  deleteRent,
  listRents,
  updateRent,
  type RentRecord,
  type RentPayload,
} from '@/api/admin-rent'

const TYPES = [
  { value: 'office', label: '办公租金', icon: 'OfficeBuilding' },
  { value: 'dorm', label: '宿舍租金', icon: 'Bed' },
] as const

const SUBJECT: Record<string, { code: string; name: string }> = {
  office: { code: '66020101', name: '场地租金' },
  dorm: { code: '66020105', name: '员工宿舍' },
}

const router = useRouter()
const current = ref<'office' | 'dorm'>('office')
const rows = ref<RentRecord[]>([])
const loading = ref(false)
const keyword = ref('')
const statusFilter = ref<string>('')

const typeLabel = computed(() => (current.value === 'office' ? '办公' : '宿舍'))
const defaultSubject = computed(() => SUBJECT[form.type] || SUBJECT.office)

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return rows.value.filter((r) => {
    if (statusFilter.value && r.pay_status !== statusFilter.value) return false
    if (!kw) return true
    return [r.name, r.property_name, r.owner, r.payee]
      .filter(Boolean)
      .some((v) => v.toLowerCase().includes(kw))
  })
})

const totalAmount = computed(() =>
  rows.value.reduce((s, r) => s + Number(r.amount || 0), 0),
)
const dueCount = computed(() => rows.value.filter((r) => r.pay_status === 'pending').length)
const poolCount = computed(() =>
  rows.value.filter((r) => r.pool_status && r.pool_status !== 'none').length,
)

function dateClass(row: RentRecord) {
  if (!row.next_pay_date || row.pay_status === 'paid') return ''
  const days = (new Date(row.next_pay_date).getTime() - Date.now()) / 86400000
  if (days <= 7) return 'date-soon'
  if (days <= 30) return 'date-warn'
  return ''
}

async function load() {
  loading.value = true
  try {
    rows.value = await listRents(current.value)
  } finally {
    loading.value = false
  }
}

function switchType(t: 'office' | 'dorm') {
  current.value = t
  form.type = t
  load()
}

// ---------- 新增 / 编辑 ----------
const formVisible = ref(false)
const saving = ref(false)
const editing = ref<RentRecord | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({
  type: 'office' as 'office' | 'dorm',
  name: '',
  property_name: '',
  owner: '',
  payee: '',
  payee_account_no: '',
  payee_bank: '',
  amount: '',
  cycle: 'month' as 'month' | 'quarter' | 'half' | 'year',
  pay_day: 8 as number | undefined,
  next_pay_date: '',
  remark: '',
})

const rules: FormRules = {
  type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  name: [{ required: true, message: '请填写名称', trigger: 'blur' }],
  property_name: [{ required: true, message: '请填写物业名称', trigger: 'blur' }],
  owner: [{ required: true, message: '请填写负责人', trigger: 'blur' }],
  payee: [{ required: true, message: '请填写收款方', trigger: 'blur' }],
  amount: [{ required: true, message: '请填写租金', trigger: 'blur' }],
  cycle: [{ required: true, message: '请选择付款周期', trigger: 'change' }],
  pay_day: [{ required: true, message: '请填写每月固定交租日', trigger: 'blur' }],
  next_pay_date: [{ required: true, message: '请选择下次交租日', trigger: 'change' }],
}

function onCycleChange() {
  if (form.cycle === 'month' && form.pay_day == null) form.pay_day = 8
}

function onTypeChange() {
  // 科目按类型自动带出，仅用于展示（提交不传科目）
}

function resetForm() {
  form.type = current.value
  form.name = ''
  form.property_name = ''
  form.owner = ''
  form.payee = ''
  form.payee_account_no = ''
  form.payee_bank = ''
  form.amount = ''
  form.cycle = 'month'
  form.pay_day = 8
  form.next_pay_date = ''
  form.remark = ''
}

function openCreate() {
  editing.value = null
  resetForm()
  formVisible.value = true
}

function openEdit(row: RentRecord) {
  editing.value = row
  form.type = row.type
  form.name = row.name
  form.property_name = row.property_name
  form.owner = row.owner
  form.payee = row.payee
  form.payee_account_no = row.payee_account_no || ''
  form.payee_bank = row.payee_bank || ''
  form.amount = String(row.amount)
  form.cycle = row.cycle
  form.pay_day = row.pay_day ?? 8
  form.next_pay_date = row.next_pay_date || ''
  form.remark = row.remark || ''
  formVisible.value = true
}

async function handleSave() {
  // 手动校验：月付只校验 pay_day，非月付只校验 next_pay_date，
  // 避免 v-if 切换字段时 Element Plus 对隐藏字段残留的必填规则误报。
  const activeRules = form.cycle === 'month'
    ? Object.fromEntries(Object.entries(rules).filter(([k]) => k !== 'next_pay_date'))
    : Object.fromEntries(Object.entries(rules).filter(([k]) => k !== 'pay_day'))
  if (!manualValidate(activeRules)) return

  saving.value = true
  try {
    const payload: RentPayload = {
      type: form.type,
      name: form.name.trim(),
      property_name: form.property_name.trim(),
      owner: form.owner.trim(),
      payee: form.payee.trim(),
      payee_account_no: form.payee_account_no.trim() || null,
      payee_bank: form.payee_bank.trim() || null,
      amount: form.amount,
      cycle: form.cycle,
      pay_day: form.cycle === 'month' ? Number(form.pay_day) : null,
      next_pay_date: form.cycle !== 'month' ? form.next_pay_date : null,
      pay_status: editing.value?.pay_status || 'pending',
      remark: form.remark.trim() || null,
    }
    if (editing.value) await updateRent(editing.value.id, payload)
    else await createRent(payload)
    ElMessage.success(editing.value ? '修改成功' : '登记成功')
    formVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

function manualValidate(ruleSet: FormRules) {
  const map: Record<string, string> = {
    type: form.type,
    name: form.name,
    property_name: form.property_name,
    owner: form.owner,
    payee: form.payee,
    amount: form.amount,
    cycle: form.cycle,
    pay_day: form.pay_day != null ? String(form.pay_day) : '',
    next_pay_date: form.next_pay_date,
  }
  for (const key of Object.keys(ruleSet)) {
    if (!String(map[key] ?? '').trim()) {
      const first = (ruleSet as any)[key]?.[0]
      ElMessage.warning(first?.message || '请填写完整信息')
      return false
    }
  }
  return true
}

// ---------- 加入请款池 ----------
const poolVisible = ref(false)
const poolSaving = ref(false)
const poolRow = ref<RentRecord | null>(null)
const poolFormRef = ref<FormInstance>()
const poolForm = reactive({
  title: '',
  payment_note: '',
  apply_date: new Date().toISOString().slice(0, 10),
  remark: '',
})
const poolRules: FormRules = {
  title: [{ required: true, message: '请填写事项/用途', trigger: 'blur' }],
  payment_note: [{ required: true, message: '请填写请款说明', trigger: 'blur' }],
}

function openPool(row: RentRecord) {
  poolRow.value = row
  const ym = new Date().toISOString().slice(0, 7)
  poolForm.title = `${ym} ${row.property_name} ${row.name} 租金`
  poolForm.payment_note = `申请支付「${row.property_name} - ${row.name}」租金，金额 ¥${Number(row.amount).toLocaleString('zh-CN')}，收款方 ${row.payee}，交租日 ${row.next_pay_date || '按约定'}。`
  poolForm.apply_date = new Date().toISOString().slice(0, 10)
  poolForm.remark = `${row.property_name} · ${row.cycle_label}`
  poolVisible.value = true
}

async function confirmPool() {
  if (!poolRow.value || !poolFormRef.value) return
  const valid = await poolFormRef.value.validate().catch(() => false)
  if (!valid) return
  poolSaving.value = true
  try {
    await addRentToPool(poolRow.value.id, {
      title: poolForm.title.trim(),
      payment_note: poolForm.payment_note.trim(),
      apply_date: poolForm.apply_date,
      expect_pay_date: poolRow.value.next_pay_date,
      remark: poolForm.remark.trim() || null,
    })
    ElMessage.success('已加入请款池「租金请款申请单」分类，状态=待生成')
    poolVisible.value = false
    await load()
  } finally {
    poolSaving.value = false
  }
}

function goPool() {
  router.push('/finance/payment-pool')
}

onMounted(load)
</script>

<style scoped>
.rent-page { display: flex; gap: 12px; align-items: flex-start; }
.rent-nav { width: 172px; flex: none; background: #fff; border: 1px solid var(--el-border-color-lighter); border-radius: 8px; overflow: hidden; }
.rent-nav__title { font-size: 12px; color: var(--el-text-color-secondary); padding: 14px 16px 8px; }
.rent-nav__item { height: 44px; display: flex; align-items: center; gap: 9px; padding: 0 16px; cursor: pointer; color: var(--el-text-color-regular); font-size: 13px; border-left: 3px solid transparent; }
.rent-nav__item:hover { background: var(--el-fill-color-light); }
.rent-nav__item.active { background: var(--el-color-primary-light-9); color: var(--el-color-primary); font-weight: 600; border-left-color: var(--el-color-primary); }
.rent-nav__foot { padding: 12px 16px; border-top: 1px solid var(--el-border-color-lighter); font-size: 11px; color: var(--el-text-color-placeholder); line-height: 1.6; }
.rent-body { flex: 1; min-width: 0; }
.page-head { margin-bottom: 16px; }
.page-title { font-size: 20px; font-weight: 600; margin: 0 0 6px; }
.page-desc { color: var(--el-text-color-secondary); font-size: 13px; margin: 0; }
.tag-demo { display: inline-block; background: #fdf6ec; color: #d48806; border: 1px solid #ffd591; border-radius: 4px; font-size: 12px; padding: 2px 8px; margin-left: 10px; vertical-align: middle; font-weight: 400; }
.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 16px; }
.stat { background: #fff; border: 1px solid var(--el-border-color-lighter); border-radius: 8px; padding: 16px 20px; display: flex; align-items: center; gap: 14px; }
.stat .ic { width: 44px; height: 44px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 20px; flex: none; }
.stat .ic.blue { background: #ecf5ff; color: #409eff; }
.stat .ic.orange { background: #fdf6ec; color: #e6a23c; }
.stat .ic.green { background: #f0f9eb; color: #67c23a; }
.stat .lbl { color: var(--el-text-color-secondary); font-size: 13px; margin-bottom: 6px; }
.stat .val { font-size: 22px; font-weight: 600; line-height: 1; }
.stat .val small { font-size: 13px; color: var(--el-text-color-secondary); font-weight: 400; margin-left: 3px; }
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-size: 15px; font-weight: 600; }
.card-header__actions { display: flex; align-items: center; gap: 8px; }
.type-tag { display: inline-block; background: #ecf5ff; color: #409eff; border-radius: 4px; font-size: 12px; padding: 2px 8px; margin-left: 8px; }
.card-hint { font-size: 12px; color: var(--el-text-color-secondary); margin-left: 10px; }
.sub-line { font-size: 11px; color: var(--el-text-color-placeholder); margin-top: 2px; }
.sub-blue { font-size: 11px; color: #409eff; margin-top: 2px; }
.code-sub { font-family: ui-monospace, Menlo, Consolas, monospace; color: #8a63d2; background: #f4ecff; border-radius: 4px; padding: 2px 7px; font-size: 12px; }
.money { font-weight: 600; font-family: ui-monospace, Menlo, Consolas, monospace; }
.date-soon { color: #f56c6c; font-weight: 600; }
.date-warn { color: #e6a23c; font-weight: 600; }
.flow { margin-top: 16px; background: #f0f7ff; border: 1px solid #d9ecff; border-radius: 6px; padding: 12px 18px; font-size: 13px; color: #5a7fa8; line-height: 1.8; }
.flow b { color: #337ecc; }
.flow .arr { margin: 0 6px; color: #a0c0e0; }
.grp-title { font-size: 13px; font-weight: 600; margin: 4px 0 14px; padding-left: 9px; border-left: 3px solid var(--el-color-primary); }
.form-tip { font-size: 12px; color: var(--el-text-color-secondary); margin-left: 8px; }
.subject-box { font-size: 13px; color: var(--el-text-color-regular); }
.ro { background: var(--el-fill-color-light); border: 1px solid var(--el-border-color-lighter); border-radius: 5px; height: 32px; display: flex; align-items: center; padding: 0 10px; font-size: 13px; color: var(--el-text-color-regular); width: 100%; }
.ro-warn { border-color: #ffd591; background: #fff7e6; color: #d48806; }
.dlg-sub { font-size: 12px; color: var(--el-text-color-secondary); }
.dlg-tip { margin-top: 16px; background: #fdf6ec; border: 1px solid #ffd591; border-radius: 5px; padding: 10px 12px; font-size: 12px; color: #b88230; line-height: 1.7; }
.dlg-tip-green { background: #f0f9eb; border-color: #e1f3d8; color: #5daf34; }
@media (max-width: 1100px) { .stats { grid-template-columns: 1fr 1fr; } }
@media (max-width: 900px) { .rent-page { flex-direction: column; } .rent-nav { width: 100%; display: flex; flex-wrap: wrap; align-items: center; } .rent-nav__title, .rent-nav__foot { display: none; } .rent-nav__item { flex: 1; justify-content: center; } }
</style>
