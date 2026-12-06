<template>
  <el-card shadow="never" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div>
          <span class="card-header__title">部门管理</span>
          <span class="card-header__hint">指定部门主管</span>
        </div>
        <div class="card-header__actions">
          <el-button @click="load">刷新</el-button>
          <el-button type="primary" @click="openCreate">新增部门</el-button>
        </div>
      </div>
    </template>

    <el-table :data="rows" stripe border>
      <el-table-column prop="code" label="编码" width="130" />
      <el-table-column prop="name" label="部门名称" min-width="160" />
      <el-table-column label="部门主管" width="160">
        <template #default="{ row }">
          <span v-if="row.leader_name">{{ row.leader_name }}</span>
          <el-tag v-else type="warning" size="small" effect="plain">未配置</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="member_count" label="成员数" width="90" align="center" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag size="small" :type="row.is_active ? 'success' : 'info'">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
      <el-table-column label="操作" width="130" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div v-if="!loading && !rows.length" class="empty-tip">
      还没有部门。可以先建部门并指定主管。
    </div>

    <el-dialog v-model="formVisible" :title="editingId ? '编辑部门' : '新增部门'" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="部门编码" prop="code">
          <el-input v-model="form.code" maxlength="32" placeholder="如 FIN" />
        </el-form-item>
        <el-form-item label="部门名称" prop="name">
          <el-input v-model="form.name" maxlength="64" placeholder="如 财务部" />
        </el-form-item>
        <el-form-item label="部门主管">
          <el-select v-model="form.leader_user_id" filterable clearable placeholder="选择主管" style="width: 100%">
            <el-option v-for="u in users" :key="u.id" :label="u.full_name || u.username" :value="u.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="上级部门">
          <el-select v-model="form.parent_id" clearable placeholder="无" style="width: 100%">
            <el-option
              v-for="d in rows.filter((item) => item.id !== editingId)"
              :key="d.id"
              :label="d.name"
              :value="d.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort" :min="0" :controls="false" style="width: 120px" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.is_active" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="255" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSubmit">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import {
  createDepartment,
  deleteDepartment,
  listDepartments,
  updateDepartment,
  type Department,
  type DepartmentPayload,
} from '@/api/department'
import { listUsers } from '@/api/user'

const rows = ref<Department[]>([])
const users = ref<{ id: number; full_name: string | null }[]>([])
const loading = ref(false)
const saving = ref(false)
const formVisible = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<FormInstance>()

const form = reactive<DepartmentPayload>({
  code: '',
  name: '',
  parent_id: null,
  leader_user_id: null,
  sort: 0,
  is_active: true,
  remark: '',
})

const rules: FormRules = {
  code: [{ required: true, message: '请填写部门编码', trigger: 'blur' }],
  name: [{ required: true, message: '请填写部门名称', trigger: 'blur' }],
}

function resetForm() {
  Object.assign(form, {
    code: '',
    name: '',
    parent_id: null,
    leader_user_id: null,
    sort: 0,
    is_active: true,
    remark: '',
  })
}

async function load() {
  loading.value = true
  try {
    rows.value = await listDepartments()
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  resetForm()
  formVisible.value = true
}

function openEdit(row: Department) {
  editingId.value = row.id
  Object.assign(form, {
    code: row.code,
    name: row.name,
    parent_id: row.parent_id,
    leader_user_id: row.leader_user_id,
    sort: row.sort,
    is_active: row.is_active,
    remark: row.remark || '',
  })
  formVisible.value = true
}

async function handleSubmit() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  saving.value = true
  try {
    if (editingId.value) {
      await updateDepartment(editingId.value, { ...form })
      ElMessage.success('已保存')
    } else {
      await createDepartment({ ...form })
      ElMessage.success('已新增')
    }
    formVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: Department) {
  try {
    await ElMessageBox.confirm(`确定删除部门「${row.name}」吗？`, '删除部门', { type: 'warning' })
  } catch {
    return
  }
  await deleteDepartment(row.id)
  ElMessage.success('已删除')
  await load()
}

onMounted(async () => {
  await load()
  users.value = await listUsers()
})
</script>

<style scoped>
.empty-tip {
  padding: 32px 0;
  text-align: center;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
</style>
