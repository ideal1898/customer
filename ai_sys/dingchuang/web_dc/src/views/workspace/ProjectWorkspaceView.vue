<template>
  <div class="workspace">
    <!-- 列 1：项目工作台（父级项目） -->
    <aside class="ws-sidebar">
      <div class="ws-col__head">
        <span class="ws-col__title">项目工作台</span>
        <el-button link type="primary" size="small" @click="load">刷新</el-button>
      </div>
      <el-input
        v-model="keyword"
        placeholder="搜索父级项目"
        clearable
        class="ws-sidebar__search"
      />
      <div v-loading="loading" class="ws-col__list">
        <button
          v-for="item in filtered"
          :key="item.id"
          type="button"
          class="ws-item"
          :class="{ 'is-active': item.id === activeId }"
          @click="activeId = item.id"
        >
          <span class="ws-item__name">{{ item.name }}</span>
          <span class="ws-item__meta">
            <el-tag :type="PROJECT_STATUS_TAG[item.status]" size="small" effect="plain">
              {{ PROJECT_STATUS_LABELS[item.status] }}
            </el-tag>
            <span v-if="item.child_count" class="ws-item__count">{{ item.child_count }} 个子级</span>
          </span>
        </button>
        <el-empty
          v-if="!loading && !filtered.length"
          :image-size="56"
          :description="projects.length ? '没有匹配的父级项目' : '暂无父级项目'"
        />
      </div>
    </aside>

    <!-- 列 2：分析入口（以后新分析页往「数据分析」组加一项即可） -->
    <aside class="ws-col ws-col--entry">
      <div class="ws-col__head"><span class="ws-col__title">数据分析</span></div>
      <div class="ws-col__list">
        <button
          type="button"
          class="ws-entry"
          :class="{ 'is-active': activeAnalysis === 'capacity' }"
          @click="activeAnalysis = 'capacity'"
        >
          硅胶盘容量分析
        </button>
        <button
          type="button"
          class="ws-entry"
          :class="{ 'is-active': activeAnalysis === 'liner' }"
          @click="activeAnalysis = 'liner'"
        >
          空气炸锅内胆分析
        </button>
        <div class="ws-col__hint">新分析页加这里</div>
      </div>
    </aside>

    <!-- 主内容区：顶部两级页签（区域 / 站点）随分析入口联动，下方面板按页签过滤 -->
    <section class="ws-main">
      <div v-loading="activeLoading" class="ws-tabs-bar">
        <!-- 一级：区域 -->
        <div class="ws-tabs ws-tabs--region">
          <span class="ws-tabs__label">区域</span>
          <button
            type="button"
            class="ws-tab"
            :class="{ 'is-active': !selectedRegion && !selectedMarket }"
            @click="selectAll"
          >
            全部 <span class="ws-tab__count">{{ regionGroups.length }}</span>
          </button>
          <button
            v-for="group in regionGroups"
            :key="group.name"
            type="button"
            class="ws-tab"
            :class="{ 'is-active': selectedRegion === group.name && !selectedMarket }"
            @click="selectRegion(group.name)"
          >
            {{ group.name }} <span class="ws-tab__count">{{ group.sites.length }}</span>
          </button>
        </div>
        <!-- 二级：站点（超过上限收进「更多」，选过的站点临时置顶显示） -->
        <div v-if="siteItems.length" class="ws-tabs ws-tabs--site">
          <span class="ws-tabs__label">站点</span>
          <button
            type="button"
            class="ws-tab ws-tab--site"
            :class="{ 'is-active': !selectedMarket }"
            @click="selectAllSites"
          >
            全部站点
          </button>
          <button
            v-for="site in visibleSites"
            :key="site.market"
            type="button"
            class="ws-tab ws-tab--site"
            :class="{ 'is-active': selectedMarket === site.market }"
            @click="selectSite(site.regionName, site.market)"
          >
            {{ site.country_cn }}（{{ site.market }}）
            <span class="ws-tab__count">{{ site.rowCount }}</span>
          </button>
          <el-dropdown v-if="hiddenSites.length" trigger="click" @command="onMoreSite">
            <button type="button" class="ws-tab ws-tab--more">
              更多 <span class="ws-tab__caret">▾</span>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item
                  v-for="site in hiddenSites"
                  :key="site.market"
                  :command="site.market"
                >
                  {{ site.regionName }} · {{ site.country_cn }}（{{ site.market }}）
                  <span class="ws-tab__count">{{ site.rowCount }}</span>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <div class="ws-main__body">
        <AirfryerCapacityPanel
          v-if="activeAnalysis === 'capacity'"
          :rows="capRows"
          :selected-region="selectedRegion"
          :selected-market="selectedMarket"
          :project-name="active?.name"
          @data-changed="loadCapacity"
          @sort-change="onCapacitySortChange"
        />
        <AirfryerLinerPanel
          v-else
          :rows="linerRows"
          :selected-region="selectedRegion"
          :selected-market="selectedMarket"
          :project-name="active?.name"
          @data-changed="loadLiner"
          @sort-change="onLinerSortChange"
        />
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listProjects,
  PROJECT_STATUS_LABELS,
  PROJECT_STATUS_TAG,
  type Project,
} from '@/api/newProduct'
import { fetchAirfryerCapacity, fetchAirfryerLiner, type AirfryerCapacityRow, type AirfryerLinerRow } from '@/api/productAnalysis'
import AirfryerCapacityPanel from '@/views/workspace/components/AirfryerCapacityPanel.vue'
import AirfryerLinerPanel from '@/views/workspace/components/AirfryerLinerPanel.vue'

// ---------- 列 1：父级项目 ----------
const loading = ref(false)
const projects = ref<Project[]>([])
const keyword = ref('')
const activeId = ref<number | null>(null)

// 只取父级项目（level = 1），排序由后端按 sort、id 保证
const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return projects.value
  return projects.value.filter((item) => item.name.toLowerCase().includes(kw))
})

const active = computed(() => projects.value.find((item) => item.id === activeId.value) ?? null)

async function load() {
  loading.value = true
  try {
    const rows = await listProjects({ level: 1 })
    projects.value = rows
    // 选中项已被删除或首次进入时，回落到第一个父级项目
    if (!rows.some((item) => item.id === activeId.value)) {
      activeId.value = rows[0]?.id ?? null
    }
  } catch {
    ElMessage.error('父级项目加载失败')
  } finally {
    loading.value = false
  }
}

// ---------- 列 2：分析入口 ----------
type AnalysisKey = 'capacity' | 'liner'
// 默认选中硅胶盘容量分析（以后新增分析页扩展此联合类型并加按钮）
const activeAnalysis = ref<AnalysisKey>('capacity')

// ---------- 区域/站点两级页签 + 分析数据（上提到工作台，面板只做展示） ----------
const selectedRegion = ref('')
const selectedMarket = ref('')
/** 从「更多」下拉里选过的站点：即使排名超出上限也临时留在可见页签里 */
const pinnedSite = ref('')
/** 站点页签最多平铺几个，其余收进「更多」 */
const SITE_TAB_LIMIT = 8

const capLoading = ref(false)
const capRows = ref<AirfryerCapacityRow[]>([])
/** 容量分析的服务端排序状态（由面板列设置变更） */
const capSort = ref<{ sortBy: string | null; sortOrder: 'asc' | 'desc' | null }>({
  sortBy: null,
  sortOrder: null,
})

async function loadCapacity() {
  capLoading.value = true
  try {
    const data = await fetchAirfryerCapacity({
      sort_by: capSort.value.sortBy ?? undefined,
      sort_order: capSort.value.sortOrder ?? undefined,
    })
    capRows.value = data.rows
  } catch {
    ElMessage.error('容量统计数据加载失败')
  } finally {
    capLoading.value = false
  }
}

function onCapacitySortChange(payload: {
  sortBy: string | null
  sortOrder: 'asc' | 'desc' | null
}) {
  capSort.value = payload
  void loadCapacity()
}

// 内胆分析数据（与容量分析共用同一套区域/站点页签）
const linerLoading = ref(false)
const linerRows = ref<AirfryerLinerRow[]>([])
/** 内胆分析的服务端排序状态（由面板列设置变更） */
const linerSort = ref<{ sortBy: string | null; sortOrder: 'asc' | 'desc' | null }>({
  sortBy: null,
  sortOrder: null,
})

async function loadLiner() {
  linerLoading.value = true
  try {
    const data = await fetchAirfryerLiner({
      sort_by: linerSort.value.sortBy ?? undefined,
      sort_order: linerSort.value.sortOrder ?? undefined,
    })
    linerRows.value = data.rows
  } catch {
    ElMessage.error('内胆统计数据加载失败')
  } finally {
    linerLoading.value = false
  }
}

function onLinerSortChange(payload: {
  sortBy: string | null
  sortOrder: 'asc' | 'desc' | null
}) {
  linerSort.value = payload
  void loadLiner()
}

/** 当前分析的加载状态：页签条的 v-loading 按此切换 */
const activeLoading = computed(() =>
  activeAnalysis.value === 'capacity' ? capLoading.value : linerLoading.value,
)

/** 当前分析的数据源：页签按此切换 */
const activeRows = computed(() => (activeAnalysis.value === 'capacity' ? capRows.value : linerRows.value))

type SiteItem = { market: string; country_cn: string; rowCount: number; regionName: string }

// 后端已按 区域 → 站点 → 容量 排序返回，保持顺序分组
const regionGroups = computed(() => {
  const map = new Map<string, SiteItem[]>()
  for (const row of activeRows.value) {
    const sites = map.get(row.region_name) ?? []
    const hit = sites.find((site) => site.market === row.market)
    if (hit) hit.rowCount += 1
    else sites.push({ market: row.market, country_cn: row.country_cn, rowCount: 1, regionName: row.region_name })
    map.set(row.region_name, sites)
  }
  return [...map.entries()].map(([name, sites]) => ({ name, sites }))
})

/** 二级站点页签的数据源：选了区域就只看该区域，否则平铺所有站点 */
const siteItems = computed(() => {
  if (selectedRegion.value) {
    return regionGroups.value.find((g) => g.name === selectedRegion.value)?.sites ?? []
  }
  return regionGroups.value.flatMap((g) => g.sites)
})

/** 平铺在前 SITE_TAB_LIMIT 个的站点 + 用户从「更多」选过的站点 */
const visibleSites = computed(() => {
  const list = siteItems.value
  const base = list.slice(0, SITE_TAB_LIMIT)
  if (!pinnedSite.value) return base
  const idx = list.findIndex((site) => site.market === pinnedSite.value)
  if (idx < 0 || idx < SITE_TAB_LIMIT) return base
  return [...base, list[idx]]
})

/** 被折叠进「更多」下拉的站点 */
const hiddenSites = computed(() => {
  const visible = new Set(visibleSites.value.map((site) => site.market))
  return siteItems.value.filter((site) => !visible.has(site.market))
})

function selectAll() {
  selectedRegion.value = ''
  selectedMarket.value = ''
  pinnedSite.value = ''
}

function selectRegion(name: string) {
  selectedRegion.value = name
  selectedMarket.value = ''
  pinnedSite.value = ''
}

function selectAllSites() {
  selectedMarket.value = ''
  pinnedSite.value = ''
}

function selectSite(regionName: string, market: string) {
  selectedRegion.value = regionName
  selectedMarket.value = market
}

function onMoreSite(market: string) {
  const site = siteItems.value.find((item) => item.market === market)
  if (!site) return
  pinnedSite.value = market
  selectSite(site.regionName, market)
}

// 切换分析入口或数据刷新后，若当前选中项已不存在则回落到「全部」，避免页签显示成空白选中
watch([activeAnalysis, activeRows], () => {
  const groups = regionGroups.value
  if (selectedRegion.value && !groups.some((g) => g.name === selectedRegion.value)) {
    selectAll()
    return
  }
  if (selectedMarket.value && !siteItems.value.some((site) => site.market === selectedMarket.value)) {
    selectAllSites()
  }
  if (pinnedSite.value && !siteItems.value.some((site) => site.market === pinnedSite.value)) {
    pinnedSite.value = ''
  }
})

onMounted(() => {
  load()
  loadCapacity()
  loadLiner()
})
</script>

<style scoped>
.workspace {
  display: flex;
  gap: 12px;
  height: 100%;
  min-height: 480px;
}

/* --- 列公共样式 --- */
.ws-sidebar,
.ws-col {
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 12px;
  box-sizing: border-box;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 4px;
}

.ws-sidebar {
  flex: 0 0 220px;
  width: 220px;
}

.ws-col--entry {
  flex: 0 0 170px;
  width: 170px;
}

.ws-col__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.ws-col__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.ws-col__list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.ws-col__hint {
  padding: 4px 10px;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

/* --- 列 1：父级项目 --- */
.ws-sidebar__search {
  margin-bottom: 2px;
}

.ws-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
  padding: 8px 10px;
  margin-bottom: 4px;
  font: inherit;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: none;
  border-radius: 4px;
  transition: background-color 0.15s ease;
}

.ws-item:hover {
  background: var(--el-fill-color-light);
}

.ws-item.is-active {
  background: var(--el-color-primary-light-9);
}

.ws-item__name {
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.ws-item.is-active .ws-item__name {
  font-weight: 600;
  color: var(--el-color-primary);
}

.ws-item__meta {
  display: flex;
  gap: 8px;
  align-items: center;
}

.ws-item__count {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

/* --- 列 2：分析入口 --- */
.ws-entry {
  width: 100%;
  padding: 8px 10px;
  margin-bottom: 4px;
  font: inherit;
  font-size: 13px;
  text-align: left;
  color: var(--el-text-color-primary);
  cursor: pointer;
  background: transparent;
  border: none;
  border-radius: 4px;
  transition: background-color 0.15s ease;
}

.ws-entry:hover {
  background: var(--el-fill-color-light);
}

.ws-entry.is-active {
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

/* --- 主内容区 --- */
.ws-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  padding: 14px;
  box-sizing: border-box;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 4px;
}

.ws-tabs-bar {
  flex: none;
  margin-bottom: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.ws-tabs {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  min-height: 30px;
}

.ws-tabs--site {
  margin-top: 8px;
}

.ws-tabs__label {
  flex: none;
  margin-right: 2px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.ws-tab {
  display: inline-flex;
  gap: 5px;
  align-items: center;
  flex: none;
  padding: 5px 10px;
  font: inherit;
  font-size: 12px;
  line-height: 1.2;
  color: var(--el-text-color-regular);
  white-space: nowrap;
  cursor: pointer;
  background: var(--el-fill-color-light);
  border: 1px solid transparent;
  border-radius: 4px;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.ws-tab:hover {
  color: var(--el-color-primary);
}

.ws-tab.is-active {
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-5);
}

.ws-tab--more {
  color: var(--el-text-color-secondary);
  background: transparent;
  border: 1px dashed var(--el-border-color);
}

.ws-tab__caret {
  font-size: 10px;
}

.ws-tab__count {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.ws-tab.is-active .ws-tab__count {
  color: var(--el-color-primary);
}

.ws-main__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

/* --- 手机端（≤768px）：列改上下堆叠，各列限高可滚 --- */
@media (max-width: 768px) {
  .workspace {
    flex-direction: column;
  }

  .ws-sidebar,
  .ws-col--entry {
    flex: none;
    width: 100%;
  }

  .ws-col__list {
    max-height: 180px;
  }

  .ws-main {
    flex: none;
    min-height: 420px;
  }
}
</style>
