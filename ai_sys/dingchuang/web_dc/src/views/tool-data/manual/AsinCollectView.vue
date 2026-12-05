<template>
  <div class="mac-page">
    <header class="mac-head">
      <div>
        <h2 class="mac-head__title">asin采集</h2>
        <p class="mac-head__desc">
          数据由紫鸟插件采集上报，此处仅查看 / 删除（不再提供手工录入与 HTML 解析预览）。
          同一站点同一 ASIN 重复采集会覆盖更新。
        </p>
      </div>
    </header>

    <!-- 数据列表：v1.14.22 起数据只从插件 /ingest 上报，页面只读 -->
    <el-card shadow="never" class="mac-card mac-list">
      <template #header>
        <div class="mac-card__hd">
          <span>asin采集</span>
          <div class="mac-filters">
            <el-input v-model="fKeyword" size="small" placeholder="ASIN / 品牌 / 类目" clearable class="f-kw" @keyup.enter="loadList" />
            <el-select v-model="fMarket" size="small" placeholder="全部站点" clearable class="f-mk" @change="loadList">
              <el-option v-for="m in markets" :key="m.code" :label="m.label" :value="m.code" />
            </el-select>
            <el-button size="small" @click="loadList">查询</el-button>
          </div>
        </div>
      </template>
      <el-table :data="rows" size="small" v-loading="loading" stripe border>
        <el-table-column prop="market" label="站点" width="72" align="center" />
        <el-table-column prop="asin" label="ASIN" width="130">
          <template #default="{ row }">
            <a
              v-if="asinHref(row)"
              class="mac-asin-link"
              :href="asinHref(row)"
              target="_blank"
              rel="noopener noreferrer"
              :title="`打开 ${row.market} 商品页：${row.asin}`"
            >{{ row.asin }}</a>
            <span v-else>{{ row.asin }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="brand" label="品牌" min-width="120" show-overflow-tooltip />
        <el-table-column prop="category_large" label="大类目" min-width="130" show-overflow-tooltip />
        <el-table-column prop="category_large_bsr" label="大类BSR" width="100" align="right" />
        <el-table-column prop="category_small" label="小类目" min-width="150" show-overflow-tooltip />
        <el-table-column prop="category_small_bsr" label="小类BSR" width="100" align="right" />
        <el-table-column prop="source" label="来源" width="110" />
        <el-table-column prop="updated_at" label="更新时间" width="150" />
        <el-table-column label="操作" width="70" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="danger" size="small" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="mac-pager">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next"
          :total="total"
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :page-sizes="[20, 50, 100]"
          @current-change="loadList"
          @size-change="loadList"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  deleteAsinDetail, listAsinDetail,
  type ManualAsinRow,
} from '@/api/manualAsinDetail'
import { SPR_MARKETS } from '@/api/toolData'

const markets = SPR_MARKETS

/** ASIN 列链接：优先用采集上报的原始商品 URL，否则按站点域名拼接 */
function asinHref(row: ManualAsinRow): string {
  if (!row.asin) return ''
  const rawUrl = (row.url || '').trim()
  if (/^https?:\/\//i.test(rawUrl)) return rawUrl
  const domain = markets.find((m) => m.code === row.market)?.domain
  return domain ? `https://www.${domain}/dp/${encodeURIComponent(row.asin)}` : ''
}

// 列表筛选
const fKeyword = ref('')
const fMarket = ref('')
const rows = ref<ManualAsinRow[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)

async function loadList() {
  loading.value = true
  try {
    const res = await listAsinDetail({
      page: page.value,
      page_size: pageSize.value,
      keyword: fKeyword.value || undefined,
      market: fMarket.value || undefined,
    })
    rows.value = res.items || []
    total.value = res.total || 0
  } finally {
    loading.value = false
  }
}

async function remove(row: ManualAsinRow) {
  await ElMessageBox.confirm(`确认删除 ${row.market} / ${row.asin}？`, '提示', { type: 'warning' })
  await deleteAsinDetail(row.id)
  ElMessage.success('已删除')
  await loadList()
}

onMounted(loadList)
</script>

<style scoped>
.mac-page { padding: 4px 2px; }
.mac-head { margin-bottom: 14px; }
.mac-head__title { margin: 0 0 4px; font-size: 18px; font-weight: 600; }
.mac-head__desc { margin: 0; font-size: 12px; color: var(--el-text-color-secondary); line-height: 1.6; }
.mac-card { border-radius: 8px; }
.mac-card__hd { display: flex; align-items: center; gap: 8px; font-weight: 600; }
.mac-list { margin-top: 4px; }
.mac-filters { display: flex; gap: 8px; align-items: center; }
.f-kw { width: 200px; }
.f-mk { width: 130px; }
.mac-pager { display: flex; justify-content: flex-end; margin-top: 12px; }
.mac-asin-link { color: var(--el-color-primary); text-decoration: none; }
.mac-asin-link:hover { text-decoration: underline; }
</style>
