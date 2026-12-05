<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">辅助核算</span>
        <div class="card-header__actions">
          <el-input v-model="keyword" placeholder="维度编码 / 名称" clearable style="width: 200px" />
          <el-button type="primary" @click="openCreate">新建维度</el-button>
        </div>
      </div>
    </template>

    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="维度定义核算口径（客户/供应商/部门/店铺/项目…）；具体档案在各业务模块维护，凭证记账时按科目勾选的维度填写。"
      style="margin-bottom: 12px"
    />

    <el-table v-loading="loading" :data="filtered" stripe border>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="code" label="维度编码" width="150" />
      <el-table-column prop="name" label="维度名称" min-width="160" />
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

    <el-dialog v-model="dialogVisible" :title="editing ? '编辑维度' : '新建维度'" width="440px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="维度编码" prop="code">
          <el-input v-model="form.code" placeholder="如 customer / warehouse" :disabled="!!editing" />
        </el-form-item>
        <el-form-item label="维度名称" prop="name">
          <el-input v-model="form.name" placeholder="如 客户 / 仓库" />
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
  createDimension,
  deleteDimension,
  listDimensions,
  updateDimension,
  type AuxiliaryDimension,
} from '@/api/accounting'

const loading = ref(false)
const saving = ref(false)
const dimensions = ref<AuxiliaryDimension[]>([])
const keyword = ref('')
const dialogVisible = ref(false)
const editing = ref<AuxiliaryDimension | null>(null)
const formRef = ref<FormInstance>()

const form = ref({ code: '', name: '', remark: '' })

const rules: FormRules = {
  code: [{ required: true, message: '请填写维度编码', trigger: 'blur' }],
  name: [{ required: true, message: '请填写维度名称', trigger: 'blur' }],
}

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return dimensions.value
  return dimensions.value.filter((row) =>
    [row.code, row.name]
      .filter((value): value is string => Boolean(value))
      .some((value) => value.toLowerCase().includes(kw)),
  )
})

async function loadAll() {
  loading.value = true
  try {
    dimensions.value = await listDimensions()
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = { code: '', name: '', remark: '' }
  dialogVisible.value = true
}

function openEdit(row: AuxiliaryDimension) {
  editing.value = row
  form.value = { code: row.code, name: row.name, remark: row.remark || '' }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const data = {
      code: form.value.code.trim(),
      name: form.value.name.trim(),
      remark: form.value.remark.trim() || null,
    }
    if (editing.value) {
      await updateDimension(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createDimension(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadAll()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: AuxiliaryDimension) {
  await updateDimension(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadAll()
}

async function handleDelete(row: AuxiliaryDimension) {
  try {
    await ElMessageBox.confirm(
      `确定删除维度「${row.name}」吗？科目上已启用的该维度会一并移除。`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await deleteDimension(row.id)
  ElMessage.success('删除成功')
  await loadAll()
}

onMounted(loadAll)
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
