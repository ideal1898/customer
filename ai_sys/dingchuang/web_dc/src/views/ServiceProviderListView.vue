<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">服务商</span>
        <div class="card-header__actions">
          <el-input
            v-model="filters.keyword"
            placeholder="搜索编码 / 名称 / 联系人 / 收款账号"
            clearable
            style="width: 250px"
            @keyup.enter="reload"
            @clear="reload"
          />
          <el-select v-model="filters.type_flag" placeholder="全部服务类型" clearable style="width: 160px" @change="reload">
            <el-option v-for="t in SERVICE_TYPES" :key="t" :label="t" :value="t" />
          </el-select>
          <el-select v-model="filters.is_active" placeholder="全部状态" clearable style="width: 120px" @change="reload">
            <el-option label="启用" :value="true" />
            <el-option label="停用" :value="false" />
          </el-select>
          <el-button type="primary" @click="reload">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
          <el-button type="primary" @click="openCreate">新增服务商</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="tableRows" border stripe row-key="id" @row-click="openDetail">
      <el-table-column prop="code" label="编码" width="100" />
      <el-table-column prop="name" label="服务商名称" min-width="180" show-overflow-tooltip />
      <el-table-column label="服务类型" min-width="180">
        <template #default="{ row }">
          <el-tag v-for="t in typeList(row.types)" :key="t" :type="typeTag(t)" size="small" style="margin-right:4px;margin-bottom:2px">
            {{ t }}
          </el-tag>
          <span v-if="!typeList(row.types).length" class="text-muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="收款账号" min-width="140" show-overflow-tooltip>
        <template #default="{ row }">{{ row.account || '—' }}</template>
      </el-table-column>
      <el-table-column label="微信名备注" min-width="110" show-overflow-tooltip>
        <template #default="{ row }">{{ row.wechat || '—' }}</template>
      </el-table-column>
      <el-table-column label="联系人" width="90">
        <template #default="{ row }">{{ row.contact_person || '—' }}</template>
      </el-table-column>
      <el-table-column label="电话" width="130">
        <template #default="{ row }">{{ row.phone || '—' }}</template>
      </el-table-column>
      <el-table-column label="结算方式" width="100">
        <template #default="{ row }">{{ row.settle_type || '—' }}</template>
      </el-table-column>
      <el-table-column label="账期(天)" width="86">
        <template #default="{ row }">{{ row.payment_days ?? 0 }}</template>
      </el-table-column>
      <el-table-column label="状态" width="84">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '停用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click.stop="openEdit(row)">编辑</el-button>
          <el-button link :type="row.is_active ? 'warning' : 'success'" @click.stop="toggleActive(row)">
            {{ row.is_active ? '停用' : '启用' }}
          </el-button>
          <el-popconfirm title="确认删除该服务商？" @confirm="handleDelete(row)">
            <template #reference>
              <el-button link type="danger" @click.stop>删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <div class="pager-bar">
      <span class="total">共 {{ total }} 条</span>
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :page-sizes="[10, 20, 50, 100]"
        layout="sizes, prev, pager, next"
        :total="total"
        @size-change="page = 1"
      />
    </div>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑服务商' : '新增服务商'" width="640px">
      <el-form :model="form" label-width="100px" size="small">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="编码">
              <el-input v-model="form.code" disabled :placeholder="editingId ? '' : '保存时自动生成'" />
              <div v-if="!editingId" class="form-tip">保存时自动生成 SP + 5 位流水（如 SP00001）</div>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="服务商名称" required><el-input v-model="form.name" /></el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="服务类型">
          <el-checkbox-group v-model="form.typeList">
            <el-checkbox v-for="t in SERVICE_TYPES" :key="t" :value="t">{{ t }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item label="收款账号">
          <el-input v-model="form.account" type="textarea" :rows="2" placeholder="手工填写，支持多行（开户行、账号等）" />
        </el-form-item>
        <el-form-item label="微信名备注">
          <el-input v-model="form.wechat" placeholder="微信昵称 / 备注名" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="联系人"><el-input v-model="form.contact_person" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="电话"><el-input v-model="form.phone" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="邮箱"><el-input v-model="form.email" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="税号"><el-input v-model="form.tax_no" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="地址"><el-input v-model="form.address" /></el-form-item></el-col>
          <el-col :span="12">
            <el-form-item label="结算方式">
              <el-select v-model="form.settle_type" clearable style="width: 100%">
                <el-option v-for="s in SETTLE_TYPES" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="账期(天)"><el-input-number v-model="form.payment_days" :min="0" style="width: 100%" /></el-form-item>
          </el-col>
          <el-col :span="24"><el-form-item label="备注"><el-input v-model="form.remark" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="状态"><el-switch v-model="form.is_active" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="detailVisible" title="服务商详情" size="520px">
      <template v-if="detail">
        <el-descriptions :column="2" border size="small" title="基本信息" style="margin-bottom:16px">
          <el-descriptions-item label="服务商名称">{{ detail.name }}</el-descriptions-item>
          <el-descriptions-item label="编码">{{ detail.code }}</el-descriptions-item>
          <el-descriptions-item label="服务类型" :span="2">{{ detail.types || '—' }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ detail.is_active ? '启用' : '停用' }}</el-descriptions-item>
          <el-descriptions-item label="收款账号">{{ detail.account || '—' }}</el-descriptions-item>
          <el-descriptions-item label="微信名备注" :span="2">{{ detail.wechat || '—' }}</el-descriptions-item>
        </el-descriptions>
        <el-descriptions :column="2" border size="small" title="联系人与地址" style="margin-bottom:16px">
          <el-descriptions-item label="联系人">{{ detail.contact_person || '—' }}</el-descriptions-item>
          <el-descriptions-item label="电话">{{ detail.phone || '—' }}</el-descriptions-item>
          <el-descriptions-item label="邮箱">{{ detail.email || '—' }}</el-descriptions-item>
          <el-descriptions-item label="税号">{{ detail.tax_no || '—' }}</el-descriptions-item>
          <el-descriptions-item label="地址" :span="2">{{ detail.address || '—' }}</el-descriptions-item>
        </el-descriptions>
        <el-descriptions :column="2" border size="small" title="结算信息">
          <el-descriptions-item label="结算方式">{{ detail.settle_type || '—' }}</el-descriptions-item>
          <el-descriptions-item label="账期(天)">{{ detail.payment_days ?? 0 }}</el-descriptions-item>
          <el-descriptions-item label="备注" :span="2">{{ detail.remark || '—' }}</el-descriptions-item>
        </el-descriptions>
      </template>
    </el-drawer>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  SERVICE_TYPES, SETTLE_TYPES,
  createServiceProvider, deleteServiceProvider, listServiceProviders,
  updateServiceProvider, type ServiceProvider,
} from '@/api/serviceProvider'

const loading = ref(false)
const rows = ref<ServiceProvider[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const filters = reactive<{ keyword: string; type_flag: string; is_active: boolean | '' }>({
  keyword: '', type_flag: '', is_active: '',
})
const detailVisible = ref(false)
const detail = ref<ServiceProvider | null>(null)
const dialogVisible = ref(false)
const editingId = ref<number | null>(null)

interface FormState {
  code: string
  name: string
  typeList: string[]
  account: string
  wechat: string
  contact_person: string
  phone: string
  email: string
  tax_no: string
  address: string
  settle_type: string
  payment_days: number
  remark: string
  is_active: boolean
}
const emptyForm = (): FormState => ({
  code: '', name: '', typeList: [], account: '', wechat: '',
  contact_person: '', phone: '', email: '', tax_no: '', address: '',
  settle_type: '', payment_days: 0, remark: '', is_active: true,
})
const form = reactive<FormState>(emptyForm())

function typeList(types: string | null): string[] {
  return types ? types.split(',').filter(Boolean) : []
}
function typeTag(t: string): string {
  const map: Record<string, string> = {
    财税服务商: 'success', 商标服务商: 'warning', 营业执照: 'info',
    地址服务商: 'warning', 亚马逊技术服务商: 'primary', VAT服务商: 'primary', EPR服务商: 'danger',
  }
  return map[t] || 'info'
}

async function reload() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {}
    if (filters.keyword) params.keyword = filters.keyword
    if (filters.type_flag) params.type_flag = filters.type_flag
    if (filters.is_active !== '') params.is_active = filters.is_active === true
    const res = await listServiceProviders(params)
    rows.value = res || []
    total.value = res?.length || 0
    page.value = 1
  } catch { /* request 层已提示 */ }
  finally { loading.value = false }
}
onMounted(reload)

const tableRows = computed(() =>
  rows.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value)
)

function resetFilters() {
  filters.keyword = ''
  filters.type_flag = ''
  filters.is_active = ''
  reload()
}

function openCreate() {
  editingId.value = null
  Object.assign(form, emptyForm())
  dialogVisible.value = true
}
function openEdit(row: ServiceProvider) {
  editingId.value = row.id
  Object.assign(form, {
    code: row.code, name: row.name, typeList: typeList(row.types),
    account: row.account || '', wechat: row.wechat || '',
    contact_person: row.contact_person || '', phone: row.phone || '',
    email: row.email || '', tax_no: row.tax_no || '', address: row.address || '',
    settle_type: row.settle_type || '', payment_days: row.payment_days ?? 0,
    remark: row.remark || '', is_active: row.is_active,
  })
  dialogVisible.value = true
}
async function save() {
  if (!form.name.trim()) { ElMessage.warning('服务商名称必填'); return }
  const payload = {
    name: form.name.trim(),
    types: form.typeList.join(','),
    account: form.account.trim() || null,
    wechat: form.wechat.trim() || null,
    contact_person: form.contact_person.trim() || null,
    phone: form.phone.trim() || null,
    email: form.email.trim() || null,
    tax_no: form.tax_no.trim() || null,
    address: form.address.trim() || null,
    settle_type: form.settle_type || null,
    payment_days: form.payment_days,
    remark: form.remark.trim() || null,
    is_active: form.is_active,
  }
  try {
    if (editingId.value) {
      await updateServiceProvider(editingId.value, payload)
      ElMessage.success('已更新')
    } else {
      await createServiceProvider(payload)
      ElMessage.success('新增成功')
    }
    dialogVisible.value = false
    reload()
  } catch { /* request 层已提示 */ }
}
async function toggleActive(row: ServiceProvider) {
  try {
    await updateServiceProvider(row.id, { is_active: !row.is_active })
    ElMessage.success(row.is_active ? '已停用' : '已启用')
    reload()
  } catch { /* request 层已提示 */ }
}
async function handleDelete(row: ServiceProvider) {
  try {
    await deleteServiceProvider(row.id)
    ElMessage.success('已删除')
    reload()
  } catch { /* request 层已提示 */ }
}
function openDetail(row: ServiceProvider) { detail.value = row; detailVisible.value = true }
</script>

<style scoped>
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-weight: 600; }
.card-header__actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.pager-bar { display: flex; align-items: center; justify-content: flex-end; gap: 16px; margin-top: 12px; }
.pager-bar .total { margin-right: auto; color: #606266; font-size: 13px; }
.form-tip { color: #909399; font-size: 11px; }
.text-muted { color: #c0c4cc; }
</style>
