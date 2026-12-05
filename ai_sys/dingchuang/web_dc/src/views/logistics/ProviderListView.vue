<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">物流商</span>
        <div class="card-header__actions">
          <el-input
            v-model="keyword"
            placeholder="名称 / 编码 / 联系人"
            clearable
            style="width: 220px"
            @change="loadProviders"
          />
          <el-select
            v-model="activeFilter"
            placeholder="全部状态"
            clearable
            style="width: 130px"
            @change="loadProviders"
          >
            <el-option label="启用" :value="true" />
            <el-option label="停用" :value="false" />
          </el-select>
          <el-button type="primary" @click="openCreate">新建物流商</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="providers" stripe border>
      <el-table-column prop="name" label="物流商名称" min-width="170" show-overflow-tooltip />
      <el-table-column label="编码" width="110">
        <template #default="{ row }">{{ row.code || '—' }}</template>
      </el-table-column>
      <el-table-column label="类型" width="100">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ row.provider_type }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="联系人" width="120">
        <template #default="{ row }">{{ row.contact_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="联系电话" width="140">
        <template #default="{ row }">{{ row.contact_phone || '—' }}</template>
      </el-table-column>
      <el-table-column label="结算周期" width="130">
        <template #default="{ row }">{{ row.settlement_cycle || '—' }}</template>
      </el-table-column>
      <el-table-column prop="currency" label="币种" width="80" />
      <el-table-column label="渠道数" width="90">
        <template #default="{ row }">
          <el-link type="primary" :underline="false" @click="goChannels(row)">
            {{ row.channel_count }}
          </el-link>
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
      :title="editing ? '编辑物流商' : '新建物流商'"
      width="560px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="如 顺丰国际 / 燕文" />
        </el-form-item>
        <el-form-item label="编码">
          <el-input v-model="form.code" placeholder="选填，如 SF / YW" />
        </el-form-item>
        <el-form-item label="类型" prop="provider_type">
          <el-select v-model="form.provider_type" allow-create filterable style="width: 100%">
            <el-option v-for="item in providerTypes" :key="item" :label="item" :value="item" />
          </el-select>
        </el-form-item>
        <el-form-item label="联系人">
          <el-input v-model="form.contact_name" placeholder="选填" />
        </el-form-item>
        <el-form-item label="联系电话">
          <el-input v-model="form.contact_phone" placeholder="选填" />
        </el-form-item>
        <el-form-item label="联系邮箱">
          <el-input v-model="form.contact_email" placeholder="选填" />
        </el-form-item>
        <el-form-item label="地址">
          <el-input v-model="form.address" placeholder="选填" />
        </el-form-item>
        <el-form-item label="结算周期">
          <el-input v-model="form.settlement_cycle" placeholder="如 月结30天 / 预付 / 现结" />
        </el-form-item>
        <el-form-item label="结算币种">
          <el-select v-model="form.currency" filterable allow-create style="width: 100%">
            <el-option v-for="item in currencies" :key="item" :label="item" :value="item" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.is_active" active-text="启用" inactive-text="停用" />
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
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  createProvider,
  deleteProvider,
  listProviders,
  updateProvider,
  type LogisticsProvider,
} from '@/api/logistics'

const router = useRouter()
const loading = ref(false)
const saving = ref(false)
const providers = ref<LogisticsProvider[]>([])
const keyword = ref('')
const activeFilter = ref<boolean | undefined>(undefined)
const dialogVisible = ref(false)
const editing = ref<LogisticsProvider | null>(null)
const formRef = ref<FormInstance>()

const providerTypes = ['快递', '空运', '海运', '铁运', '卡航', '海外仓', '其他']
const currencies = ['CNY', 'USD', 'EUR', 'GBP', 'JPY', 'HKD']

const form = ref({
  name: '',
  code: '',
  provider_type: '快递',
  contact_name: '',
  contact_phone: '',
  contact_email: '',
  address: '',
  settlement_cycle: '',
  currency: 'CNY',
  is_active: true,
  remark: '',
})

const rules: FormRules = {
  name: [{ required: true, message: '请填写物流商名称', trigger: 'blur' }],
}

async function loadProviders() {
  loading.value = true
  try {
    providers.value = await listProviders({
      keyword: keyword.value.trim() || undefined,
      is_active: activeFilter.value,
    })
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = {
    name: '',
    code: '',
    provider_type: '快递',
    contact_name: '',
    contact_phone: '',
    contact_email: '',
    address: '',
    settlement_cycle: '',
    currency: 'CNY',
    is_active: true,
    remark: '',
  }
  dialogVisible.value = true
}

function openEdit(row: LogisticsProvider) {
  editing.value = row
  form.value = {
    name: row.name,
    code: row.code || '',
    provider_type: row.provider_type,
    contact_name: row.contact_name || '',
    contact_phone: row.contact_phone || '',
    contact_email: row.contact_email || '',
    address: row.address || '',
    settlement_cycle: row.settlement_cycle || '',
    currency: row.currency,
    is_active: row.is_active,
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const data = {
    name: form.value.name.trim(),
    code: form.value.code.trim() || null,
    provider_type: form.value.provider_type,
    contact_name: form.value.contact_name.trim() || null,
    contact_phone: form.value.contact_phone.trim() || null,
    contact_email: form.value.contact_email.trim() || null,
    address: form.value.address.trim() || null,
    settlement_cycle: form.value.settlement_cycle.trim() || null,
    currency: form.value.currency,
    is_active: form.value.is_active,
    remark: form.value.remark.trim() || null,
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateProvider(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createProvider(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadProviders()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: LogisticsProvider) {
  await updateProvider(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadProviders()
}

async function handleDelete(row: LogisticsProvider) {
  try {
    await ElMessageBox.confirm(`确定删除物流商「${row.name}」吗？删除后不可恢复。`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteProvider(row.id)
  ElMessage.success('删除成功')
  await loadProviders()
}

function goChannels(row: LogisticsProvider) {
  router.push({ name: 'logistics-channels', query: { provider_id: String(row.id) } })
}

onMounted(loadProviders)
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
</style>
