<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">资金账号</span>
        <div class="card-header__actions">
          <el-input
            v-model="keyword"
            placeholder="资金账号 / 银行名称 / 简称 / 持有主体"
            clearable
            style="width: 260px"
          />
          <el-button type="primary" @click="openCreate">新建资金账号</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="filtered" stripe border>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column label="类型" width="110">
        <template #default="{ row }">{{ typeName(row.account_type) }}</template>
      </el-table-column>
      <el-table-column label="资金账号" min-width="190" show-overflow-tooltip>
        <template #default="{ row }">{{ row.account_no || '—' }}</template>
      </el-table-column>
      <el-table-column label="银行名称" min-width="170" show-overflow-tooltip>
        <template #default="{ row }">{{ row.bank_name || '—' }}</template>
      </el-table-column>
      <el-table-column prop="account_name" label="银行卡简称" min-width="150" />
      <el-table-column label="持有主体" min-width="180" show-overflow-tooltip>
        <template #default="{ row }">
          <span v-if="row.owner_entity">
            <el-tag :type="row.account_nature === 'personal' ? 'warning' : 'primary'" size="small" effect="plain">
              {{ row.account_nature === 'personal' ? '个人' : '公司' }}
            </el-tag>
            <span class="owner-name">{{ row.owner_entity }}</span>
          </span>
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="备注" min-width="130" show-overflow-tooltip>
        <template #default="{ row }">{{ row.remark || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="170" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="handleToggle(row)">
            {{ row.is_active ? '停用' : '启用' }}
          </el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog
      v-model="dialogVisible"
      :title="editing ? '编辑资金账号' : '新建资金账号'"
      width="520px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="账号类型" prop="account_type">
          <el-select
            v-model="form.account_type"
            filterable
            allow-create
            default-first-option
            placeholder="选择或输入类型"
            style="width: 100%"
            @change="onTypeChange"
          >
            <el-option
              v-for="t in typeOptions.filter((x) => x.is_active)"
              :key="t.id"
              :label="t.name"
              :value="t.name"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="资金账号" prop="account_no">
          <el-input v-model="form.account_no" placeholder="手工填写，如 6222 0212 3456 7890" />
        </el-form-item>
        <el-form-item label="银行名称" prop="bank_name">
          <el-input v-model="form.bank_name" placeholder="手工填写，如 招商银行深圳分行" />
        </el-form-item>
        <el-form-item label="银行卡简称" prop="account_name">
          <el-input v-model="form.account_name" placeholder="手工填写，如 招行-运营卡" />
        </el-form-item>
        <el-form-item label="持有主体类型" prop="account_nature">
          <el-radio-group v-model="form.account_nature" @change="onNatureChange">
            <el-radio value="company">公司</el-radio>
            <el-radio value="personal">个人</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.account_nature === 'personal'" label="姓名" prop="owner_entity">
          <el-input v-model="form.owner_entity" placeholder="手工填写持卡人姓名" />
        </el-form-item>
        <el-form-item v-else label="公司主体" prop="owner_entity">
          <el-select
            v-model="form.owner_entity"
            filterable
            allow-create
            default-first-option
            clearable
            placeholder="选择或输入公司主体名称"
            :loading="companyLoading"
            style="width: 100%"
          >
            <el-option
              v-for="c in companyOptions"
              :key="c.id"
              :label="c.company_name"
              :value="c.company_name"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="可留空" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  createFundAccount,
  createFundAccountType,
  listFundAccountTypes,
  type FundAccountType,
  deleteFundAccount,
  listFundAccounts,
  updateFundAccount,
  type FinanceFundAccount,
} from '@/api/finance'
import { listCompanies, type Company } from '@/api/company'

const loading = ref(false)
const saving = ref(false)
const accounts = ref<FinanceFundAccount[]>([])
const keyword = ref('')
const dialogVisible = ref(false)
const editing = ref<FinanceFundAccount | null>(null)
const formRef = ref<FormInstance>()
const form = ref({
  account_type: '',
  account_name: '',
  bank_name: '',
  account_no: '',
  account_nature: 'company' as 'personal' | 'company',
  owner_entity: '',
  remark: '',
})

// 类型下拉数据（字典表）
const typeOptions = ref<FundAccountType[]>([])

// 公司主体下拉数据
const companyOptions = ref<Company[]>([])
const companyLoading = ref(false)

const rules: FormRules = {
  account_name: [{ required: true, message: '请填写银行卡简称', trigger: 'blur' }],
  owner_entity: [
    {
      required: true,
      message: () => (form.value.account_nature === 'personal' ? '请填写姓名' : '请选择公司主体'),
      trigger: 'blur',
    },
  ],
}

// 后端账户列表接口没有关键字参数，前端本地过滤即可（数据量很小）
const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return accounts.value
  return accounts.value.filter((row) =>
    [row.account_no, row.bank_name, row.account_name, row.owner_entity]
      .filter((value): value is string => Boolean(value))
      .some((value) => value.toLowerCase().includes(kw)),
  )
})

async function loadAccounts() {
  loading.value = true
  try {
    accounts.value = await listFundAccounts()
  } finally {
    loading.value = false
  }
}

async function loadTypes() {
  try {
    typeOptions.value = await listFundAccountTypes()
  } catch (e) {
    console.error('加载账号类型失败', e)
  }
}

async function loadCompanies() {
  companyLoading.value = true
  try {
    // 后端 /companies 的 limit 上限为 500，传 1000 会 422；配合 allow-create，500 已够用
    companyOptions.value = await listCompanies({ limit: 500 })
  } catch (e) {
    // 下拉加载失败不阻断页面，用户仍可手工输入公司主体名称；同时避免未处理的 Promise 异常
    console.error('加载公司主体失败', e)
    ElMessage.warning('公司主体列表加载失败，可手工输入公司主体名称')
  } finally {
    companyLoading.value = false
  }
}

async function onTypeChange(val: string) {
  const name = (val || '').trim()
  if (!name) return
  // 手工输入的新类型：不存在于字典则自动建档，供所有人共享
  if (!typeOptions.value.some((t) => t.name === name)) {
    try {
      const created = await createFundAccountType({ name })
      typeOptions.value.push(created)
      ElMessage.success(`已新增类型「${name}」`)
    } catch (e) {
      console.error('新增类型失败', e)
      ElMessage.warning('新类型保存失败，请到「资金账号类型」页面手工添加')
    }
  }
}

function typeName(accountType: string): string {
  return accountType || '银行账号'
}

function onNatureChange() {
  // 切换持有主体类型时清空已填名称，避免个人/公司数据串用
  form.value.owner_entity = ''
}

function openCreate() {
  editing.value = null
  form.value = {
    account_type: '银行账号',
    account_name: '',
    bank_name: '',
    account_no: '',
    account_nature: 'company',
    owner_entity: '',
    remark: '',
  }
  dialogVisible.value = true
}

function openEdit(row: FinanceFundAccount) {
  editing.value = row
  form.value = {
    account_type: row.account_type || '银行账号',
    account_name: row.account_name,
    bank_name: row.bank_name || '',
    account_no: row.account_no || '',
    account_nature: row.account_nature === 'personal' ? 'personal' : 'company',
    owner_entity: row.owner_entity || '',
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const data = {
    account_name: form.value.account_name.trim(),
    bank_name: form.value.bank_name.trim() || null,
    account_no: form.value.account_no.trim() || null,
    account_nature: form.value.account_nature,
    owner_entity: form.value.owner_entity.trim() || null,
    remark: form.value.remark.trim() || null,
    account_type: form.value.account_type.trim() || '银行账号',
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateFundAccount(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createFundAccount(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadAccounts()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: FinanceFundAccount) {
  await updateFundAccount(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadAccounts()
}

async function handleDelete(row: FinanceFundAccount) {
  try {
    await ElMessageBox.confirm(
      `确定删除资金账号「${row.account_name}」吗？删除后不可恢复。`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await deleteFundAccount(row.id)
  ElMessage.success('删除成功')
  await loadAccounts()
}

onMounted(() => {
  loadTypes()
  loadAccounts()
  loadCompanies()
})
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.owner-name {
  margin-left: 6px;
}
</style>
