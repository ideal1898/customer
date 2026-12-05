<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">资金账号类型</span>
        <div class="card-header__actions">
          <el-input
            v-model="keyword"
            placeholder="类型名称 / 备注"
            clearable
            style="width: 220px"
          />
          <el-button type="primary" @click="openCreate">新建资金账号类型</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="filtered" stripe border>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="name" label="类型名称" min-width="180" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="备注" min-width="200" show-overflow-tooltip>
        <template #default="{ row }">{{ row.remark || '—' }}</template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="170">
        <template #default="{ row }">{{ (row.created_at || '').replace('T', ' ').slice(0, 19) }}</template>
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
      :title="editing ? '编辑资金账号类型' : '新建资金账号类型'"
      width="440px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="类型名称" prop="name">
          <el-input v-model="form.name" placeholder="手工填写，如 银行账号 / 微信 / 证券账户" />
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
  createFundAccountType,
  deleteFundAccountType,
  listFundAccountTypes,
  updateFundAccountType,
  type FundAccountType,
} from '@/api/finance'

const loading = ref(false)
const saving = ref(false)
const types = ref<FundAccountType[]>([])
const keyword = ref('')
const dialogVisible = ref(false)
const editing = ref<FundAccountType | null>(null)
const formRef = ref<FormInstance>()

const form = ref({ name: '', remark: '' })

const rules: FormRules = {
  name: [{ required: true, message: '请填写类型名称', trigger: 'blur' }],
}

// 数据量小，关键字过滤走前端本地
const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return types.value
  return types.value.filter((row) =>
    [row.name, row.remark]
      .filter((value): value is string => Boolean(value))
      .some((value) => value.toLowerCase().includes(kw)),
  )
})

async function loadTypes() {
  loading.value = true
  try {
    types.value = await listFundAccountTypes()
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = { name: '', remark: '' }
  dialogVisible.value = true
}

function openEdit(row: FundAccountType) {
  editing.value = row
  form.value = { name: row.name, remark: row.remark || '' }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const data = {
    name: form.value.name.trim(),
    remark: form.value.remark.trim() || null,
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateFundAccountType(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createFundAccountType(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadTypes()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: FundAccountType) {
  await updateFundAccountType(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadTypes()
}

async function handleDelete(row: FundAccountType) {
  try {
    await ElMessageBox.confirm(`确定删除资金账号类型「${row.name}」吗？删除后不可恢复。`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteFundAccountType(row.id)
  ElMessage.success('删除成功')
  await loadTypes()
}

onMounted(loadTypes)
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
