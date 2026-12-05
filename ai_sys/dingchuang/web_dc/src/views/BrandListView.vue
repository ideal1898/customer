<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">品牌管理</span>
        <div class="card-header__actions">
          <el-select
            v-model="filterStatus"
            placeholder="全部状态"
            clearable
            style="width: 120px"
            @change="loadBrands"
          >
            <el-option label="正常" value="active" />
            <el-option label="停用" value="disabled" />
          </el-select>
          <el-input
            v-model="keyword"
            placeholder="品牌名称 / 编码"
            clearable
            style="width: 200px"
            @keyup.enter="loadBrands"
            @clear="loadBrands"
          />
          <el-button type="primary" @click="openCreate">新建品牌</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="brands" row-key="id" stripe border>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="name" label="品牌名称" min-width="140" />
      <el-table-column prop="code" label="品牌编码" min-width="120">
        <template #default="{ row }">{{ row.code || '—' }}</template>
      </el-table-column>
      <el-table-column prop="sort" label="排序" width="80" align="center" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
            {{ row.status === 'active' ? '正常' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="150">
        <template #default="{ row }">{{ row.remark || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="140" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="handleToggle(row)">
            {{ row.status === 'active' ? '停用' : '启用' }}
          </el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 品牌 新建/编辑 弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editing ? '编辑品牌' : '新建品牌'"
      width="460px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="品牌名称" prop="name">
          <el-input v-model="form.name" placeholder="如：Anker" />
        </el-form-item>
        <el-form-item label="品牌编码">
          <el-input v-model="form.code" placeholder="选填，如：ANK" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort" :min="0" style="width: 100%" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">确定</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  createBrand,
  deleteBrand,
  listBrands,
  updateBrand,
  type Brand,
  type BrandStatus,
} from '@/api/brand'

const loading = ref(false)
const saving = ref(false)
const brands = ref<Brand[]>([])
const filterStatus = ref<BrandStatus | ''>('')
const keyword = ref('')

const dialogVisible = ref(false)
const editing = ref<Brand | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({
  name: '',
  code: '',
  sort: 0,
  remark: '',
})
const rules: FormRules = {
  name: [{ required: true, message: '请输入品牌名称', trigger: 'blur' }],
}

async function loadBrands() {
  loading.value = true
  try {
    brands.value = await listBrands({
      limit: 200,
      status: filterStatus.value || undefined,
      keyword: keyword.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  Object.assign(form, { name: '', code: '', sort: 0, remark: '' })
  dialogVisible.value = true
}

function openEdit(row: Brand) {
  editing.value = row
  Object.assign(form, {
    name: row.name,
    code: row.code || '',
    sort: row.sort,
    remark: row.remark || '',
  })
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const data = {
      name: form.name,
      code: form.code || null,
      sort: form.sort,
      remark: form.remark || null,
    }
    if (editing.value) {
      await updateBrand(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createBrand(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadBrands()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: Brand) {
  await updateBrand(row.id, { status: row.status === 'active' ? 'disabled' : 'active' })
  ElMessage.success(row.status === 'active' ? '已停用' : '已启用')
  await loadBrands()
}

async function handleDelete(row: Brand) {
  try {
    await ElMessageBox.confirm(`确定删除品牌「${row.name}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteBrand(row.id)
  ElMessage.success('删除成功')
  await loadBrands()
}

onMounted(() => {
  loadBrands()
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
</style>
