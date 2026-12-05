<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">评论分析</span>
        <div class="card-header__actions">
          <el-input
            v-model="summaryKeyword"
            placeholder="搜索新品名称"
            clearable
            style="width: 200px"
            @keyup.enter="loadSummary"
            @clear="loadSummary"
          />
          <el-button @click="loadSummary">查询</el-button>
          <el-button type="primary" @click="openCreate">录入评论</el-button>
        </div>
      </div>
    </template>

    <el-table
      v-loading="summaryLoading"
      :data="summaries"
      row-key="project_id"
      border
      empty-text="暂无新品"
      class="summary-table"
      @row-click="goDetail"
    >
      <el-table-column label="新品ID" width="90" align="center">
        <template #default="{ row }">{{ row.project_id ?? '—' }}</template>
      </el-table-column>
      <el-table-column label="新品名称" min-width="180">
        <template #default="{ row }">{{ row.project_name || '未归档' }}</template>
      </el-table-column>
      <el-table-column label="评论数" width="90" align="right">
        <template #default="{ row }">{{ row.total }}</template>
      </el-table-column>
      <el-table-column label="平均评分" width="100" align="right">
        <template #default="{ row }">
          {{ row.total ? row.avg_rating.toFixed(2) : '—' }}
        </template>
      </el-table-column>
      <el-table-column label="好评率" width="90" align="right">
        <template #default="{ row }">
          {{ row.total ? `${row.positive_rate}%` : '—' }}
        </template>
      </el-table-column>
      <el-table-column label="差评数" width="90" align="right">
        <template #default="{ row }">
          <span :class="{ 'text-danger': row.negative > 0 }">{{ row.negative }}</span>
        </template>
      </el-table-column>
      <el-table-column label="覆盖ASIN" width="100" align="right">
        <template #default="{ row }">{{ row.asin_count }}</template>
      </el-table-column>
      <el-table-column label="主要痛点" min-width="230">
        <template #default="{ row }">
          <template v-if="row.pain_tags.length">
            <el-tag
              v-for="item in row.pain_tags.slice(0, 3)"
              :key="item.tag"
              size="small"
              type="warning"
              class="pain-tag"
            >
              {{ painLabel(item.tag) }} {{ item.count }}
            </el-tag>
          </template>
          <span v-else class="muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="最近评论" width="110">
        <template #default="{ row }">{{ row.last_review_date || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click.stop="goDetail(row)">评论明细</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" title="录入评论" width="680px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="ASIN">
              <el-input v-model="form.asin" placeholder="如：B0XXXXXXXX" />
            </el-form-item>
          </el-col>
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
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="站点">
              <el-select v-model="form.market" style="width: 100%">
                <el-option v-for="m in MARKET_OPTIONS" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="评分">
              <el-rate v-model="form.rating" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="标题">
          <el-input v-model="form.title" placeholder="选填" />
        </el-form-item>
        <el-form-item label="内容" prop="content">
          <el-input v-model="form.content" type="textarea" :rows="4" placeholder="粘贴买家评论原文" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="评论日期">
              <el-date-picker
                v-model="form.review_date"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择日期"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="有用票数">
              <el-input-number v-model="form.helpful_votes" :min="0" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="情感倾向">
              <el-select v-model="form.sentiment" style="width: 100%">
                <el-option
                  v-for="item in sentimentOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="痛点标签">
              <el-select v-model="form.pain_tag" clearable style="width: 100%">
                <el-option
                  v-for="item in painOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="已验证购买">
          <el-switch v-model="form.verified" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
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
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import {
  buildProjectTreeOptions,
  createReview,
  getReviewSummaryByProject,
  listProjects,
  MARKET_OPTIONS,
  PAIN_TAG_LABELS,
  SENTIMENT_LABELS,
  type PainTag,
  type Project,
  type ProjectReviewSummary,
  type Sentiment,
} from '@/api/newProduct'

const router = useRouter()

const saving = ref(false)
const summaryLoading = ref(false)
const summaries = ref<ProjectReviewSummary[]>([])
const summaryKeyword = ref('')
const projects = ref<Project[]>([])
const projectOptions = computed(() => buildProjectTreeOptions(projects.value))

const sentimentOptions = (Object.keys(SENTIMENT_LABELS) as Sentiment[]).map((value) => ({
  value,
  label: SENTIMENT_LABELS[value],
}))
const painOptions = (Object.keys(PAIN_TAG_LABELS) as PainTag[]).map((value) => ({
  value,
  label: PAIN_TAG_LABELS[value],
}))

const dialogVisible = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  asin: '',
  project_id: null as number | null,
  market: 'US',
  rating: 5,
  title: '',
  content: '',
  review_date: '' as string | null,
  helpful_votes: 0,
  sentiment: 'neutral' as Sentiment,
  pain_tag: '' as PainTag | '',
  verified: false,
  remark: '',
})
const rules: FormRules = {
  content: [{ required: true, message: '请输入评论内容', trigger: 'blur' }],
}

function painLabel(value: string) {
  return PAIN_TAG_LABELS[value as PainTag] || value
}

async function loadProjects() {
  projects.value = await listProjects()
}

async function loadSummary() {
  summaryLoading.value = true
  try {
    summaries.value = await getReviewSummaryByProject({
      keyword: summaryKeyword.value || undefined,
    })
  } finally {
    summaryLoading.value = false
  }
}

function goDetail(row: ProjectReviewSummary) {
  if (row.project_id == null) {
    router.push({ name: 'new-product-review-detail', query: { unassigned: '1' } })
    return
  }
  router.push({ name: 'new-product-review-detail', query: { project_id: String(row.project_id) } })
}

function openCreate() {
  Object.assign(form, {
    asin: '',
    project_id: null,
    market: 'US',
    rating: 5,
    title: '',
    content: '',
    review_date: '',
    helpful_votes: 0,
    sentiment: 'neutral',
    pain_tag: '',
    verified: false,
    remark: '',
  })
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    await createReview({
      asin: form.asin || null,
      project_id: form.project_id || null,
      market: form.market,
      rating: form.rating,
      title: form.title || null,
      content: form.content,
      review_date: form.review_date || null,
      helpful_votes: form.helpful_votes,
      sentiment: form.sentiment,
      pain_tag: form.pain_tag || null,
      verified: form.verified,
      remark: form.remark || null,
    })
    ElMessage.success('创建成功')
    dialogVisible.value = false
    await loadSummary()
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  await loadProjects()
  await loadSummary()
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

.summary-table :deep(.el-table__row) {
  cursor: pointer;
}

.pain-tag {
  margin-right: 6px;
}

.text-danger {
  color: #f56c6c;
}

.muted {
  color: #909399;
}
</style>
