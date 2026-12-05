<template>
  <div class="page">
    <el-card shadow="never" class="card">
      <template #header>
        <div class="card-header">
          <span class="card-header__title">评论查询</span>
          <span class="card-header__count">已入库 {{ total }} 条</span>
          <div class="card-header__actions">
            <el-button type="primary" @click="importVisible = true">
              <el-icon><Upload /></el-icon>导入评论
            </el-button>
            <el-button :loading="exporting" @click="handleExport">
              <el-icon><Download /></el-icon>导出
            </el-button>
          </div>
        </div>
      </template>

      <div class="workspace">
        <aside class="sidebar">
          <div class="sidebar__title">站点</div>
          <ul class="nav-list">
            <li
              class="nav-item"
              :class="{ 'nav-item--active': !query.market }"
              @click="pickMarket('')"
            >
              <span class="nav-item__label">全部</span>
              <span class="nav-item__count">{{ options.total }}</span>
            </li>
            <li
              v-for="item in options.market_options"
              :key="item.market"
              class="nav-item"
              :class="{ 'nav-item--active': query.market === item.market }"
              @click="pickMarket(item.market)"
            >
              <span class="nav-item__label">{{ marketLabel(item.market) }}</span>
              <span class="nav-item__count">{{ item.count }}</span>
            </li>
          </ul>
        </aside>

        <div class="workspace__main">
          <div class="stats">
            <div class="stat">
              <span class="stat__label">已入库评论</span>
              <span class="stat__value">{{ stats.total }}</span>
              <span class="stat__sub">{{ stats.asin_count }} 个 ASIN · {{ stats.market_count }} 个站点</span>
            </div>
            <div class="stat">
              <span class="stat__label">平均星级</span>
              <span class="stat__value">{{ stats.avg_rating ?? '—' }}</span>
              <span class="stat__sub">
                <el-rate :model-value="stats.avg_rating ?? 0" disabled size="small" />
              </span>
            </div>
            <div class="stat stat--danger">
              <span class="stat__label">差评率（1-2 星）</span>
              <span class="stat__value">{{ (stats.negative_rate * 100).toFixed(1) }}%</span>
              <span class="stat__sub">{{ stats.negative }} 条</span>
            </div>
            <div class="stat">
              <span class="stat__label">有图 / 有视频</span>
              <span class="stat__value">{{ stats.with_image }}</span>
              <span class="stat__sub">视频 {{ stats.with_video }} 条 · VP {{ stats.vp }} 条</span>
            </div>
          </div>

          <div class="filters">
            <el-input
              v-model="query.keyword"
              placeholder="标题 / 内容 / 评论人"
              clearable
              style="width: 220px"
              @keyup.enter="handleFilterChange"
              @clear="handleFilterChange"
            />
            <el-select
              v-model="query.asin"
              placeholder="全部 ASIN"
              clearable
              filterable
              style="width: 190px"
              @change="handleFilterChange"
            >
              <el-option
                v-for="item in options.asins"
                :key="item.asin"
                :label="`${item.asin}（${item.count}）`"
                :value="item.asin"
              />
            </el-select>
            <el-select
              v-model="query.rating"
              multiple
              collapse-tags
              placeholder="全部星级"
              style="width: 150px"
              @change="handleFilterChange"
            >
              <el-option v-for="star in [5, 4, 3, 2, 1]" :key="star" :label="`${star} 星`" :value="star" />
            </el-select>
            <el-date-picker
              v-model="dateRange"
              type="daterange"
              value-format="YYYY-MM-DD"
              range-separator="至"
              start-placeholder="评论起始日"
              end-placeholder="结束日"
              style="width: 240px"
              @change="handleFilterChange"
            />
            <el-checkbox v-model="query.only_negative" @change="handleFilterChange">
              只看差评（1-2 星）
            </el-checkbox>
            <el-checkbox v-model="query.only_image" @change="handleFilterChange">只看有图</el-checkbox>
            <el-checkbox v-model="query.only_vp" @change="handleFilterChange">只看 VP</el-checkbox>
            <el-button type="primary" @click="handleFilterChange">查询</el-button>
            <el-button @click="resetFilters">重置</el-button>
          </div>

          <el-table
            v-loading="loading"
            :data="rows"
            row-key="id"
            border
            stripe
            :height="tableHeight"
            empty-text="暂无评论数据，点右上角「导入评论」上传卖家精灵评论导出文件"
            @sort-change="onSortChange"
          >
            <el-table-column label="星级" width="132" prop="rating" sortable="custom">
              <template #default="{ row }">
                <el-rate :model-value="row.rating ?? 0" disabled size="small" />
              </template>
            </el-table-column>
            <el-table-column label="站点" width="88">
              <template #default="{ row }">{{ marketLabel(row.market) }}</template>
            </el-table-column>
            <el-table-column label="ASIN" width="120">
              <template #default="{ row }">
                <el-link
                  v-if="row.review_url"
                  :href="row.review_url"
                  target="_blank"
                  rel="noopener"
                  type="primary"
                  :underline="true"
                >
                  {{ row.asin }}
                </el-link>
                <span v-else>{{ row.asin }}</span>
              </template>
            </el-table-column>
            <el-table-column label="评论内容" min-width="320">
              <template #default="{ row }">
                <div class="cell-review">
                  <div class="cell-review__title">
                    {{ row.title || '（无标题）' }}
                    <el-tag v-if="row.is_vp" size="small" type="success" effect="plain">VP</el-tag>
                    <el-tag v-if="row.is_vine" size="small" type="warning" effect="plain">Vine</el-tag>
                  </div>
                  <div class="cell-review__body">{{ row.content }}</div>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="图" width="70" align="center">
              <template #default="{ row }">
                <el-image
                  v-if="row.image_urls.length"
                  :src="row.image_urls[0]"
                  :preview-src-list="row.image_urls"
                  :initial-index="0"
                  preview-teleported
                  fit="cover"
                  class="thumb"
                />
                <span v-else class="muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="评论人" width="130" show-overflow-tooltip>
              <template #default="{ row }">{{ row.reviewer_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="国家" width="72">
              <template #default="{ row }">{{ row.country || '—' }}</template>
            </el-table-column>
            <el-table-column
              label="赞同"
              width="76"
              prop="helpful_count"
              sortable="custom"
              align="center"
            />
            <el-table-column label="规格" width="150" show-overflow-tooltip>
              <template #default="{ row }">
                {{ [row.size_name, row.colour_name].filter(Boolean).join(' / ') || row.variation || '—' }}
              </template>
            </el-table-column>
            <el-table-column
              label="评论时间"
              width="112"
              prop="review_date"
              sortable="custom"
            >
              <template #default="{ row }">{{ row.review_date || '—' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="112" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openDetail(row)">详情</el-button>
                <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>

          <div class="pager">
            <el-pagination
              v-model:current-page="query.page"
              v-model:page-size="query.page_size"
              :total="total"
              :page-sizes="[20, 50, 100, 200]"
              layout="total, sizes, prev, pager, next, jumper"
              background
              @size-change="load"
              @current-change="load"
            />
          </div>
        </div>
      </div>
    </el-card>

    <ReviewImportDialog v-model="importVisible" @imported="reloadAll" />

    <el-drawer v-model="drawerVisible" size="54%">
      <template #header>
        <div class="drawer-head">
          <span class="drawer-head__title">评论详情</span>
          <template v-if="current">
            <el-tag size="small" type="info">{{ marketLabel(current.market) }}</el-tag>
            <el-tag size="small">{{ current.asin }}</el-tag>
            <el-tag v-if="current.is_vp" size="small" type="success">VP</el-tag>
            <el-tag v-if="current.is_vine" size="small" type="warning">Vine</el-tag>
          </template>
          <div class="drawer-head__actions">
            <el-link
              v-if="current?.review_url"
              :href="current.review_url"
              target="_blank"
              rel="noopener"
              type="primary"
              :underline="false"
            >
              查看亚马逊原文
            </el-link>
          </div>
        </div>
      </template>

      <div v-if="current" class="detail">
        <div class="detail__head">
          <el-rate :model-value="current.rating ?? 0" disabled />
          <span class="detail__date">{{ current.review_date || '—' }}</span>
          <span class="detail__reviewer">
            {{ current.reviewer_name || '匿名' }}
            <span v-if="current.country" class="muted">· {{ current.country }}</span>
          </span>
          <span class="muted">赞同 {{ current.helpful_count }}</span>
        </div>

        <div class="detail__block">
          <div class="detail__label">标题</div>
          <div class="detail__title">{{ current.title || '（无标题）' }}</div>
          <div v-if="current.title_translated" class="detail__trans">
            {{ current.title_translated }}
          </div>
        </div>

        <div class="detail__block">
          <div class="detail__label">内容</div>
          <div class="detail__content">{{ current.content || '（无内容）' }}</div>
          <div v-if="current.content_translated" class="detail__content detail__content--trans">
            {{ current.content_translated }}
          </div>
        </div>

        <div v-if="current.image_urls.length" class="detail__block">
          <div class="detail__label">评论图片（{{ current.image_urls.length }}）</div>
          <div class="detail__images">
            <el-image
              v-for="(url, idx) in current.image_urls"
              :key="url"
              :src="url"
              :preview-src-list="current.image_urls"
              :initial-index="idx"
              preview-teleported
              fit="cover"
            />
          </div>
        </div>

        <div v-if="current.video_urls.length" class="detail__block">
          <div class="detail__label">评论视频</div>
          <video
            v-for="url in current.video_urls"
            :key="url"
            :src="url"
            controls
            class="detail__video"
          />
        </div>

        <el-descriptions :column="2" border size="small" class="detail__desc">
          <el-descriptions-item label="站点">{{ marketLabel(current.market) }}</el-descriptions-item>
          <el-descriptions-item label="ASIN">{{ current.asin }}</el-descriptions-item>
          <el-descriptions-item label="尺寸规格">{{ current.size_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="颜色规格">{{ current.colour_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="型号原文" :span="2">
            {{ current.variation || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="评论ID">{{ current.review_id }}</el-descriptions-item>
          <el-descriptions-item label="图片/视频">
            {{ current.image_count }} 张 / {{ current.has_video ? '有视频' : '无视频' }}
          </el-descriptions-item>
          <el-descriptions-item label="首次入库">{{ current.created_at }}</el-descriptions-item>
          <el-descriptions-item label="最近更新">{{ current.updated_at }}</el-descriptions-item>
        </el-descriptions>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Download, Upload } from '@element-plus/icons-vue'
import { marketLabel } from '@/api/toolData'
import {
  deleteReview,
  exportReviews,
  getReviewFilterOptions,
  getReviewStats,
  listReviews,
  saveBlob,
  type ReviewFilterOptions,
  type ReviewItem,
  type ReviewQuery,
  type ReviewStats,
} from '@/api/sellerReview'
import ReviewImportDialog from './ReviewImportDialog.vue'

const rows = ref<ReviewItem[]>([])
const total = ref(0)
const loading = ref(false)
const exporting = ref(false)
const importVisible = ref(false)
const drawerVisible = ref(false)
const current = ref<ReviewItem | null>(null)
const dateRange = ref<[string, string] | null>(null)
const tableHeight = ref(520)

const options = reactive<ReviewFilterOptions>({
  markets: [],
  market_options: [],
  asins: [],
  ratings: [],
  total: 0,
})

const stats = ref<ReviewStats>({
  total: 0,
  avg_rating: null,
  negative: 0,
  negative_rate: 0,
  with_image: 0,
  with_video: 0,
  vp: 0,
  vine: 0,
  asin_count: 0,
  market_count: 0,
  ratings: [],
})

const query = reactive<ReviewQuery>({
  page: 1,
  page_size: 50,
  order_by: 'review_date',
  order: 'desc',
  rating: [],
})

/** 把日期区间合并进查询参数（后端要的是 date_from / date_to） */
const buildQuery = (): ReviewQuery => {
  const payload: ReviewQuery = { ...query }
  if (dateRange.value && dateRange.value.length === 2) {
    payload.date_from = dateRange.value[0]
    payload.date_to = dateRange.value[1]
  }
  return payload
}

const load = async () => {
  loading.value = true
  try {
    const [page, stat] = await Promise.all([
      listReviews(buildQuery()),
      getReviewStats(buildQuery()),
    ])
    rows.value = page.items
    total.value = page.total
    stats.value = stat
  } catch (err) {
    ElMessage.error((err as Error)?.message || '评论列表加载失败')
  } finally {
    loading.value = false
  }
}

const loadOptions = async () => {
  try {
    const data = await getReviewFilterOptions()
    Object.assign(options, data)
  } catch {
    /* 筛选候选拉取失败不阻塞列表 */
  }
}

const reloadAll = () => {
  loadOptions()
  load()
}

const handleFilterChange = () => {
  query.page = 1
  load()
}

const pickMarket = (market: string) => {
  query.market = market
  handleFilterChange()
}

const resetFilters = () => {
  query.market = ''
  query.asin = ''
  query.keyword = ''
  query.rating = []
  query.only_negative = false
  query.only_image = false
  query.only_vp = false
  query.page = 1
  dateRange.value = null
  load()
}

const onSortChange = (payload: { prop: string; order: string | null }) => {
  if (!payload.order) {
    query.order_by = 'review_date'
    query.order = 'desc'
  } else {
    query.order_by = payload.prop
    query.order = payload.order === 'ascending' ? 'asc' : 'desc'
  }
  load()
}

const openDetail = (row: ReviewItem) => {
  current.value = row
  drawerVisible.value = true
}

const handleDelete = async (row: ReviewItem) => {
  try {
    await ElMessageBox.confirm(
      `确定删除 ${marketLabel(row.market)} 站 ASIN ${row.asin} 的这条评论吗？删除后重新导入该文件可恢复。`,
      '删除评论',
      { type: 'warning' }
    )
  } catch {
    return
  }
  try {
    await deleteReview(row.id)
    ElMessage.success('已删除')
    reloadAll()
  } catch (err) {
    ElMessage.error((err as Error)?.message || '删除失败')
  }
}

const handleExport = async () => {
  exporting.value = true
  try {
    const blob = await exportReviews(buildQuery())
    const scope = query.market || '全部站点'
    saveBlob(blob, `卖家精灵评论_${scope}_${Date.now()}.xlsx`)
  } catch (err) {
    ElMessage.error((err as Error)?.message || '导出失败')
  } finally {
    exporting.value = false
  }
}

const syncTableHeight = () => {
  tableHeight.value = Math.max(320, window.innerHeight - 330)
}

onMounted(() => {
  syncTableHeight()
  window.addEventListener('resize', syncTableHeight)
  reloadAll()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', syncTableHeight)
})
</script>

<style scoped>
.page {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.card {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding-top: 12px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.card-header__title {
  font-size: 15px;
  font-weight: 500;
}

.card-header__count {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.card-header__actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

.workspace {
  flex: 1;
  display: flex;
  gap: 12px;
  min-height: 0;
}

.sidebar {
  width: 168px;
  flex-shrink: 0;
  border-right: 1px solid var(--el-border-color-lighter);
  padding-right: 8px;
  overflow: auto;
}

.sidebar__title {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  padding: 4px 8px 8px;
}

.nav-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 8px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.nav-item:hover {
  background: var(--el-fill-color-light);
}

.nav-item--active {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}

.nav-item__label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-item__count {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.workspace__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  margin-bottom: 12px;
}

.stat {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 10px 14px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  background: var(--el-fill-color-blank);
}

.stat__label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.stat__value {
  font-size: 22px;
  font-weight: 500;
  line-height: 1.2;
  color: var(--el-text-color-primary);
}

.stat__sub {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.stat--danger .stat__value {
  color: var(--el-color-danger);
}

.filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.cell-review__title {
  font-size: 13px;
  font-weight: 500;
  color: var(--el-text-color-primary);
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 2px;
}

.cell-review__body {
  font-size: 12px;
  color: var(--el-text-color-regular);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.thumb {
  width: 36px;
  height: 36px;
  border-radius: 4px;
}

.muted {
  color: var(--el-text-color-secondary);
}

.pager {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}

.drawer-head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.drawer-head__title {
  font-size: 15px;
  font-weight: 500;
  margin-right: 4px;
}

.drawer-head__actions {
  margin-left: auto;
}

.detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.detail__head {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.detail__reviewer {
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.detail__block {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.detail__label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.detail__title {
  font-size: 15px;
  font-weight: 500;
  color: var(--el-text-color-primary);
  line-height: 1.5;
}

.detail__trans {
  font-size: 13px;
  color: var(--el-color-primary);
}

.detail__content {
  font-size: 13px;
  line-height: 1.8;
  color: var(--el-text-color-primary);
  white-space: pre-wrap;
  word-break: break-word;
}

.detail__content--trans {
  color: var(--el-text-color-secondary);
  border-left: 2px solid var(--el-border-color-light);
  padding-left: 10px;
}

.detail__images {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
  gap: 8px;
}

.detail__images :deep(.el-image) {
  width: 100%;
  height: 96px;
  border-radius: 6px;
  border: 1px solid var(--el-border-color-lighter);
}

.detail__video {
  width: 100%;
  max-height: 320px;
  border-radius: 6px;
  background: #000;
}

.detail__desc {
  margin-top: 4px;
}
</style>
