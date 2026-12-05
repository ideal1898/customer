<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">新品关键词</span>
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
            v-model="keyword"
            placeholder="搜索关键词"
            clearable
            style="width: 200px"
            @keyup.enter="load"
            @clear="load"
          />
          <el-button @click="load">查询</el-button>
          <el-button type="primary" @click="openCreate">新增关键词</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="rows" row-key="id" stripe border>
      <el-table-column prop="keyword" label="关键词" min-width="180" />
      <el-table-column prop="market" label="站点" width="80" align="center" />
      <el-table-column prop="project_name" label="所属项目" min-width="150">
        <template #default="{ row }">{{ row.project_name || '未归档' }}</template>
      </el-table-column>
      <el-table-column label="月搜索量" width="110" align="right">
        <template #default="{ row }">{{ numText(row.search_volume) }}</template>
      </el-table-column>
      <el-table-column label="竞品数" width="100" align="right">
        <template #default="{ row }">{{ numText(row.competition) }}</template>
      </el-table-column>
      <el-table-column label="CPC" width="90" align="right">
        <template #default="{ row }">{{ row.cpc === null || row.cpc === undefined ? '—' : `$${row.cpc}` }}</template>
      </el-table-column>
      <el-table-column label="转化率" width="100" align="right">
        <template #default="{ row }">
          {{ row.conversion_rate === null || row.conversion_rate === undefined ? '—' : `${row.conversion_rate}%` }}
        </template>
      </el-table-column>
      <el-table-column label="相关性" width="140">
        <template #default="{ row }">
          <el-rate :model-value="Number(row.relevance) || 0" disabled size="small" />
        </template>
      </el-table-column>
      <el-table-column label="来源" width="110">
        <template #default="{ row }">{{ sourceLabel(row.source) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="130" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="editing ? '编辑关键词' : '新增关键词'" width="620px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="关键词" prop="keyword">
          <el-input v-model="form.keyword" placeholder="如：collapsible storage box" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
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
          </el-col>
          <el-col :span="12">
            <el-form-item label="站点">
              <el-select v-model="form.market" style="width: 100%">
                <el-option v-for="m in MARKET_OPTIONS" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="月搜索量">
              <el-input-number v-model="form.search_volume" :min="0" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="竞品数">
              <el-input-number v-model="form.competition" :min="0" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="CPC (USD)">
              <el-input-number v-model="form.cpc" :min="0" :precision="2" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="转化率 %">
              <el-input-number
                v-model="form.conversion_rate"
                :min="0"
                :max="100"
                :precision="2"
                :controls="false"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="相关性">
          <el-rate v-model="form.relevance" />
        </el-form-item>
        <el-form-item label="来源">
          <el-select v-model="form.source" style="width: 100%">
            <el-option
              v-for="item in sourceOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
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
  buildProjectTreeOptions,
  createKeyword,
  deleteKeyword,
  isParentProject,
  listKeywords,
  listProjects,
  updateKeyword,
  MARKET_OPTIONS,
  SOURCE_LABELS,
  type Keyword,
  type KeywordSource,
  type Project,
} from '@/api/newProduct'

const loading = ref(false)
const saving = ref(false)
const rows = ref<Keyword[]>([])
const projects = ref<Project[]>([])
const projectOptions = computed(() => buildProjectTreeOptions(projects.value))
const keyword = ref('')
const filterProject = ref<number | ''>('')
const filterMarket = ref('')

const sourceOptions = (Object.keys(SOURCE_LABELS) as KeywordSource[]).map((value) => ({
  value,
  label: SOURCE_LABELS[value],
}))

const dialogVisible = ref(false)
const editing = ref<Keyword | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({
  keyword: '',
  project_id: null as number | null,
  market: 'US',
  search_volume: undefined as number | undefined,
  competition: undefined as number | undefined,
  cpc: undefined as number | undefined,
  conversion_rate: undefined as number | undefined,
  relevance: 0,
  source: 'manual' as KeywordSource,
  remark: '',
})
const rules: FormRules = {
  keyword: [{ required: true, message: '请输入关键词', trigger: 'blur' }],
}

function numText(value: number | null | undefined) {
  return value === null || value === undefined ? '—' : value
}

function sourceLabel(value: string) {
  return SOURCE_LABELS[value as KeywordSource] || value
}

async function loadProjects() {
  projects.value = await listProjects()
}

async function load() {
  loading.value = true
  try {
    rows.value = await listKeywords({
      project_id: filterProject.value || undefined,
      // 选中父级时一并带出子级数据，后端按 关键词+站点 去重
      include_children: isParentProject(projects.value, filterProject.value) || undefined,
      keyword: keyword.value || undefined,
      market: filterMarket.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  Object.assign(form, {
    keyword: '',
    project_id: filterProject.value || null,
    market: filterMarket.value || 'US',
    search_volume: undefined,
    competition: undefined,
    cpc: undefined,
    conversion_rate: undefined,
    relevance: 0,
    source: 'manual',
    remark: '',
  })
  dialogVisible.value = true
}

function openEdit(row: Keyword) {
  editing.value = row
  Object.assign(form, {
    keyword: row.keyword,
    project_id: row.project_id ?? null,
    market: row.market,
    search_volume: row.search_volume ?? undefined,
    competition: row.competition ?? undefined,
    cpc: row.cpc === null || row.cpc === undefined ? undefined : Number(row.cpc),
    conversion_rate:
      row.conversion_rate === null || row.conversion_rate === undefined
        ? undefined
        : Number(row.conversion_rate),
    relevance: row.relevance || 0,
    source: row.source,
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
      keyword: form.keyword,
      project_id: form.project_id || null,
      market: form.market,
      search_volume: form.search_volume ?? null,
      competition: form.competition ?? null,
      cpc: form.cpc ?? null,
      conversion_rate: form.conversion_rate ?? null,
      relevance: form.relevance || null,
      source: form.source,
      remark: form.remark || null,
    }
    if (editing.value) {
      await updateKeyword(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createKeyword(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: Keyword) {
  try {
    await ElMessageBox.confirm(`确定删除关键词「${row.keyword}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteKeyword(row.id)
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
</style>
