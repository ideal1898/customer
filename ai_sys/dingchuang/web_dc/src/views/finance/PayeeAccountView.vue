<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">收款账号档案</span>
        <div class="card-header__actions">
          <el-select v-model="filterType" clearable placeholder="全部账号类型" style="width: 170px">
            <el-option v-for="t in ACCOUNT_TYPES" :key="t" :label="t" :value="ACCOUNT_TYPE_VALUES[t]" />
          </el-select>
          <el-input v-model="keyword" placeholder="账号 / 姓名 / 开户行" clearable style="width: 220px" />
          <el-button type="primary" @click="openCreate">＋ 新增收款账号</el-button>
        </div>
      </div>
    </template>

    <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px">
      收款账号是我司付钱给对方的账号档案，供其他请款申请单弹窗选择；与我司付款账户（决定分录贷方科目）是两回事。银行转账请在档案里填开户行。
    </el-alert>

    <el-table v-loading="loading" :data="filtered" stripe border size="small">
      <el-table-column label="账号类型" width="120">
        <template #default="{ row }"><el-tag size="small">{{ valueToLabel(row.account_type) }}</el-tag></template>
      </el-table-column>
      <el-table-column prop="account_no" label="收款账号" width="180" />
      <el-table-column prop="account_name" label="收款姓名" min-width="180" />
      <el-table-column label="开户行 / 渠道" min-width="180">
        <template #default="{ row }">{{ row.bank_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="备注" width="160">
        <template #default="{ row }">{{ row.remark || '—' }}</template>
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

    <el-dialog v-model="dialogVisible" :title="editing ? '编辑收款账号' : '新增收款账号'" width="560px" destroy-on-close>
      <el-form :model="form" label-width="100px" size="small">
        <el-form-item label="账号类型" required>
          <el-select v-model="form.account_type" style="width: 100%">
            <el-option v-for="t in ACCOUNT_TYPES" :key="t" :label="t" :value="ACCOUNT_TYPE_VALUES[t]" />
          </el-select>
        </el-form-item>
        <el-form-item label="收款账号" required><el-input v-model="form.account_no" placeholder="账号 / 微信号 / 店铺账号" /></el-form-item>
        <el-form-item label="收款姓名" required><el-input v-model="form.account_name" placeholder="个人姓名 / 公司全称" /></el-form-item>
        <el-form-item label="开户行 / 渠道"><el-input v-model="form.bank_name" placeholder="银行转账必填，如 招行广州天河支行" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="form.remark" /></el-form-item>
        <el-form-item label="状态"><el-switch v-model="form.is_active" active-text="启用" inactive-text="停用" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ACCOUNT_TYPES, ACCOUNT_TYPE_VALUES, VALUE_TO_ACCOUNT_TYPE,
  listPayees, createPayee, updatePayee, deletePayee, type PayeeAccount,
} from '@/api/finance_v2'

const loading = ref(false)
const rows = ref<PayeeAccount[]>([])
const keyword = ref('')
const filterType = ref('')
const dialogVisible = ref(false)
const editing = ref(false)
const editingId = ref<number | null>(null)
const saving = ref(false)
const form = reactive({
  account_type: 'bank', account_no: '', account_name: '',
  bank_name: '' as string | null, remark: '' as string | null, is_active: true,
})

const valueToLabel = (v: string) => VALUE_TO_ACCOUNT_TYPE[v] || v
const filtered = computed(() => rows.value.filter(p => {
  if (filterType.value && p.account_type !== filterType.value) return false
  if (!keyword.value) return true
  const kw = keyword.value.toLowerCase()
  return [p.account_no, p.account_name, p.bank_name, p.remark].join(' ').toLowerCase().includes(kw)
}))

const load = async () => {
  loading.value = true
  try { rows.value = await listPayees() } finally { loading.value = false }
}
onMounted(load)

const openCreate = () => {
  editing.value = false; editingId.value = null
  Object.assign(form, { account_type: filterType.value || 'bank', account_no: '', account_name: '', bank_name: null, remark: null, is_active: true })
  dialogVisible.value = true
}
const openEdit = (row: PayeeAccount) => {
  editing.value = true; editingId.value = row.id
  Object.assign(form, { ...row })
  dialogVisible.value = true
}
const handleSave = async () => {
  if (!form.account_no || !form.account_name) { ElMessage.warning('请填写收款账号和收款姓名'); return }
  if (form.account_type === 'bank' && !form.bank_name) { ElMessage.warning('银行转账请填写开户行'); return }
  saving.value = true
  try {
    const payload = { ...form }
    if (editing.value && editingId.value) await updatePayee(editingId.value, payload)
    else await createPayee(payload)
    ElMessage.success('已保存')
    dialogVisible.value = false
    await load()
  } finally { saving.value = false }
}
const toggle = async (row: PayeeAccount) => {
  await updatePayee(row.id, { ...row, is_active: !row.is_active })
  await load()
}
const handleDelete = async (row: PayeeAccount) => {
  try {
    await ElMessageBox.confirm(`确认删除「${row.account_name}」？`, '提示', { type: 'warning' })
    await deletePayee(row.id)
    ElMessage.success('已删除')
    await load()
  } catch { /* 取消 */ }
}
</script>

<style scoped>
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-weight: 600; }
.card-header__actions { display: flex; gap: 8px; align-items: center; }
</style>
