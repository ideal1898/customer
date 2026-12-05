<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">新品销量分析</span>
        <div class="card-header__actions">
          <el-tree-select
            v-model="filterProject"
            :data="projectOptions"
            placeholder="全部项目"
            clearable
            check-strictly
            :render-after-expand="false"
            style="width: 200px"
            @change="load"
          />
          <el-select
            v-model="filterMarket"
            placeholder="全部站点"
            clearable
            style="width: 110px"
            @change="load"
          >
            <el-option v-for="m in MARKET_OPTIONS" :key="m" :label="m" :value="m" />
          </el-select>
          <el-input
            v-model="filterAsin"
            placeholder="搜索 ASIN"
            clearable
            style="width: 180px"
            @keyup.enter="load"
            @clear="load"
          />
          <el-button @click="load">查询</el-button>
          <el-button type="primary" @click="openCreate">新增记录</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="rows" row-key="id" stripe border>
      <el-table-column prop="asin" label="ASIN" width="130" />
      <el-table-column prop="market" label="站点" width="80" align="center" />
      <el-table-column prop="project_name" label="所属项目" min-width="140">
        <template #default="{ row }">{{ row.project_name || '未归档' }}</template>
      </el-table-column>
      <el-table-column prop="category_large_name" label="大类名称" min-width="140">
        <template #default="{ row }">{{ row.category_large_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="大类排名" width="110" align="right">
        <template #default="{ row }">{{ numText(row.category_large_rank) }}</template>
      </el-table-column>
      <el-table-column prop="category_small_name" label="小类名称" min-width="140">
        <template #default="{ row }">{{ row.category_small_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="小类排名" width="110" align="right">
        <template #default="{ row }">{{ numText(row.category_small_rank) }}</template>
      </el-table-column>
      <el-table-column label="卖家精灵销量" width="130" align="right">
        <template #default="{ row }">{{ numText(row.seller_sprite_sales) }}</template>
      </el-table-column>
      <el-table-column label="Url" min-width="200">
        <template #default="{ row }">
          <el-link
            v-if="row.url"
            :href="row.url"
            target="_blank"
            type="primary"
            style="font-size: 12px"
          >
            {{ row.url }}
          </el-link>
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="130" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="editing ? '编辑销量记录' : '新增销量记录'" width="640px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="ASIN" prop="asin">
              <el-input v-model="form.asin" placeholder="如：B0C1234ABC" maxlength="20" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="站点">
              <el-select v-model="form.market" style="width: 100%">
                <el-option v-for="m in MARKET_OPTIONS" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="所属项目">
          <el-tree-select
            v-model="form.project_id"
            :data="projectOptions"
            clearable
            check-strictly
            :render-after-expand="false"
            placeholder="选择项目（建议选子级）"
            style="width: 100%"
          />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="大类名称">
              <el-input v-model="form.category_large_name" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="大类排名">
              <el-input-number
                v-model="form.category_large_rank"
                :min="0"
                :controls="false"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="小类名称">
              <el-input v-model="form.category_small_name" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="小类排名">
              <el-input-number
                v-model="form.category_small_rank"
                :min="0"
                :controls="false"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="卖家精灵销量">
          <el-input-number
            v-model="form.seller_sprite_sales"
            :min="0"
            :controls="false"
            style="width: 240px"
          />
        </el-form-item>
        <el-form-item label="Url 预览">
          <span class="url-preview">{{ urlPreview || '—' }}</span>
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
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  AMAZON_DOMAINS,
  MARKET_OPTIONS,
  buildProjectTreeOptions,
  createSalesAnalysis,
  deleteSalesAnalysis,
  isParentProject,
  listProjects,
  listSalesAnalysis,
  updateSalesAnalysis,
  type Project,
  type SalesAnalysis,
} from '@/api/newProduct'

const loading = ref(false)
const saving = ref(false)
const rows = ref<SalesAnalysis[]>([])
const projects = ref<Project[]>([])
const filterProject = ref<number | ''>('')
const projectOptions = computed(() => buildProjectTreeOptions(projects.value))
const filterMarket = ref('')
const filterAsin = ref('')

const dialogVisible = ref(false)
const editing = ref<SalesAnalysis | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({
  asin: '',
  market: 'US',
  project_id: null as number | null,
  category_large_name: '',
  category_large_rank: undefined as number | undefined,
  category_small_name: '',
  category_small_rank: undefined as number | undefined,
  seller_sprite_sales: undefined as number | undefined,
  remark: '',
})
const rules: FormRules = {
  asin: [
    { required: true, message: '请输入 ASIN', trigger: 'blur' },
    { min: 10, max: 20, message: 'ASIN 长度 10-20 位', trigger: 'blur' },
  ],
}

const urlPreview = computed(() => {
  if (!form.asin) return ''
  const domain = AMAZON_DOMAINS[form.market] || AMAZON_DOMAINS.US
  return `https://${domain}/dp/${form.asin}`
})

function numText(value: number | null | undefined) {
  return value === null || value === undefined ? '—' : value
}

async function loadProjects() {
  projects.value = await listProjects()
}

async function load() {
  loading.value = true
  try {
    rows.value = await listSalesAnalysis({
      project_id: filterProject.value || undefined,
      // 选中父级时一并带出子级销量，后端按 ASIN+站点 去重取最新
      include_children: isParentProject(projects.value, filterProject.value) || undefined,
      asin: filterAsin.value || undefined,
      market: filterMarket.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

function resetForm() {
  Object.assign(form, {
    asin: '',
    market: filterMarket.value || 'US',
    project_id: filterProject.value || null,
    category_large_name: '',
    category_large_rank: undefined,
    category_small_name: '',
    category_small_rank: undefined,
    seller_sprite_sales: undefined,
    remark: '',
  })
}

function openCreate() {
  editing.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(row: SalesAnalysis) {
  editing.value = row
  Object.assign(form, {
    asin: row.asin,
    market: row.market,
    project_id: row.project_id ?? null,
    category_large_name: row.category_large_name || '',
    category_large_rank: row.category_large_rank ?? undefined,
    category_small_name: row.category_small_name || '',
    category_small_rank: row.category_small_rank ?? undefined,
    seller_sprite_sales: row.seller_sprite_sales ?? undefined,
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
      asin: form.asin.trim(),
      market: form.market,
      project_id: form.project_id || null,
      category_large_name: form.category_large_name || null,
      category_large_rank: form.category_large_rank ?? null,
      category_small_name: form.category_small_name || null,
      category_small_rank: form.category_small_rank ?? null,
      seller_sprite_sales: form.seller_sprite_sales ?? null,
      remark: form.remark || null,
    }
    if (editing.value) {
      await updateSalesAnalysis(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createSalesAnalysis(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: SalesAnalysis) {
  try {
    await ElMessageBox.confirm(`确定删除 ASIN「${row.asin}」的销量记录吗？`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteSalesAnalysis(row.id)
  ElMessage.success('删除成功')
  await load()
}

onMounted(async () => {
  await loadProjects()
  await load()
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

.url-preview {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  word-break: break-all;
}
</style>
