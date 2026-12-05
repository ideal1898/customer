<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <div class="card-header__title-wrap">
          <el-button link @click="goBack">
            <el-icon><ArrowLeft /></el-icon>
            返回汇总
          </el-button>
          <span class="card-header__title">评论明细</span>
          <el-tag v-if="ownerName" size="small">{{ ownerName }}</el-tag>
        </div>
        <div class="card-header__actions">
          <el-input
            v-model="filterAsin"
            placeholder="ASIN"
            clearable
            style="width: 140px"
            @keyup.enter="loadAll"
            @clear="loadAll"
          />
          <el-select
            v-model="filterSentiment"
            placeholder="全部情感"
            clearable
            style="width: 120px"
            @change="loadAll"
          >
            <el-option
              v-for="item in sentimentOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-select
            v-model="filterPainTag"
            placeholder="全部痛点"
            clearable
            style="width: 120px"
            @change="loadAll"
          >
            <el-option
              v-for="item in painOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-button @click="loadAll">查询</el-button>
          <el-button type="primary" @click="openCreate">录入评论</el-button>
        </div>
      </div>
    </template>

    <div class="stats">
      <div class="stats__item">
        <div class="stats__label">评论总数</div>
        <div class="stats__value">{{ stats.total }}</div>
      </div>
      <div class="stats__item">
        <div class="stats__label">平均评分</div>
        <div class="stats__value">{{ stats.avg_rating }}</div>
      </div>
      <div class="stats__item">
        <div class="stats__label">好评率</div>
        <div class="stats__value">{{ stats.positive_rate }}%</div>
      </div>
      <div class="stats__item">
        <div class="stats__label">差评数</div>
        <div class="stats__value stats__value--danger">{{ stats.negative }}</div>
      </div>
    </div>

    <div v-if="stats.pain_tags.length" class="pain-bar">
      <span class="pain-bar__label">痛点分布：</span>
      <el-tag
        v-for="item in stats.pain_tags"
        :key="item.tag"
        size="small"
        type="warning"
        class="pain-bar__tag"
      >
        {{ painLabel(item.tag) }} {{ item.count }}
      </el-tag>
    </div>

    <el-table v-loading="loading" :data="rows" row-key="id" stripe border empty-text="该新品下暂无评论">
      <el-table-column prop="asin" label="ASIN" width="130">
        <template #default="{ row }">{{ row.asin || '—' }}</template>
      </el-table-column>
      <el-table-column label="评分" width="130">
        <template #default="{ row }">
          <el-rate :model-value="Number(row.rating) || 0" disabled size="small" />
        </template>
      </el-table-column>
      <el-table-column label="评论" min-width="320">
        <template #default="{ row }">
          <div v-if="row.title" class="review-title">{{ row.title }}</div>
          <div class="review-content">{{ row.content || '—' }}</div>
        </template>
      </el-table-column>
      <el-table-column label="日期" width="110">
        <template #default="{ row }">{{ row.review_date || '—' }}</template>
      </el-table-column>
      <el-table-column label="有用" width="80" align="right">
        <template #default="{ row }">{{ row.helpful_votes }}</template>
      </el-table-column>
      <el-table-column label="情感" width="90">
        <template #default="{ row }">
          <el-tag :type="sentimentTag(row.sentiment)" size="small">
            {{ sentimentLabel(row.sentiment) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="痛点" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.pain_tag" size="small" type="warning">{{ painLabel(row.pain_tag) }}</el-tag>
          <span v-else class="muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="130" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑评论' : '录入评论'" width="680px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="ASIN">
              <el-input v-model="form.asin" placeholder="如：B0XXXXXXXX" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="所属项目">
              <el-select v-model="form.project_id" clearable filterable style="width: 100%">
                <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id" />
              </el-select>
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
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import {
  createReview,
  deleteReview,
  getReviewStats,
  listProjects,
  listReviews,
  updateReview,
  MARKET_OPTIONS,
  PAIN_TAG_LABELS,
  SENTIMENT_LABELS,
  SENTIMENT_TAG,
  type PainTag,
  type Project,
  type Review,
  type ReviewStats,
  type Sentiment,
} from '@/api/newProduct'

const route = useRoute()
const router = useRouter()

// 页面由汇总页带 project_id / unassigned 跳进来
const projectId = computed(() => {
  const raw = route.query.project_id
  const value = Array.isArray(raw) ? raw[0] : raw
  const num = value ? Number(value) : 0
  return Number.isFinite(num) && num > 0 ? num : null
})
const unassigned = computed(() => route.query.unassigned === '1')

const loading = ref(false)
const saving = ref(false)
const rows = ref<Review[]>([])
const projects = ref<Project[]>([])
const stats = ref<ReviewStats>({
  total: 0,
  avg_rating: 0,
  positive: 0,
  neutral: 0,
  negative: 0,
  positive_rate: 0,
  pain_tags: [],
})

const filterAsin = ref('')
const filterSentiment = ref<Sentiment | ''>('')
const filterPainTag = ref<PainTag | ''>('')

const sentimentOptions = (Object.keys(SENTIMENT_LABELS) as Sentiment[]).map((value) => ({
  value,
  label: SENTIMENT_LABELS[value],
}))
const painOptions = (Object.keys(PAIN_TAG_LABELS) as PainTag[]).map((value) => ({
  value,
  label: PAIN_TAG_LABELS[value],
}))

const ownerName = computed(() => {
  if (unassigned.value) return '未归档评论'
  const hit = projects.value.find((p) => p.id === projectId.value)
  return hit ? `${hit.name}（ID ${hit.id}）` : ''
})

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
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

function sentimentLabel(value: string) {
  return SENTIMENT_LABELS[value as Sentiment] || value
}

function sentimentTag(value: string) {
  return SENTIMENT_TAG[value as Sentiment] || 'info'
}

function painLabel(value: string) {
  return PAIN_TAG_LABELS[value as PainTag] || value
}

function goBack() {
  router.push({ name: 'new-product-reviews' })
}

async function loadProjects() {
  projects.value = await listProjects()
}

async function loadAll() {
  loading.value = true
  try {
    const [list, summary] = await Promise.all([
      listReviews({
        project_id: projectId.value || undefined,
        unassigned: unassigned.value || undefined,
        asin: filterAsin.value || undefined,
        sentiment: filterSentiment.value || undefined,
        pain_tag: filterPainTag.value || undefined,
      }),
      getReviewStats({
        project_id: projectId.value || undefined,
        unassigned: unassigned.value || undefined,
        asin: filterAsin.value || undefined,
      }),
    ])
    rows.value = list
    stats.value = summary
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  Object.assign(form, {
    asin: filterAsin.value || '',
    project_id: projectId.value,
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

function openEdit(row: Review) {
  editingId.value = row.id
  Object.assign(form, {
    asin: row.asin || '',
    project_id: row.project_id ?? null,
    market: row.market,
    rating: row.rating,
    title: row.title || '',
    content: row.content || '',
    review_date: row.review_date || '',
    helpful_votes: row.helpful_votes,
    sentiment: row.sentiment,
    pain_tag: row.pain_tag || '',
    verified: row.verified,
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
    }
    if (editingId.value) {
      await updateReview(editingId.value, data)
      ElMessage.success('保存成功')
    } else {
      await createReview(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadAll()
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: Review) {
  try {
    await ElMessageBox.confirm('确定删除该条评论吗？', '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteReview(row.id)
  ElMessage.success('删除成功')
  await loadAll()
}

onMounted(async () => {
  await loadProjects()
  await loadAll()
})
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-header__title-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
}

.card-header__title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.stats__item {
  background: #f5f7fa;
  border-radius: 6px;
  padding: 12px 16px;
}

.stats__label {
  color: #909399;
  font-size: 12px;
}

.stats__value {
  font-size: 22px;
  font-weight: 500;
  margin-top: 4px;
}

.stats__value--danger {
  color: #f56c6c;
}

.pain-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.pain-bar__label {
  color: #606266;
  font-size: 13px;
}

.muted {
  color: #909399;
}

.review-title {
  font-weight: 500;
  margin-bottom: 2px;
}

.review-content {
  color: #606266;
  font-size: 13px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
