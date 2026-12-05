<template>
  <div class="cat-page">
    <header class="cat-head">
      <div class="cat-head__main">
        <h2 class="cat-head__title">亚马逊类目</h2>
        <p class="cat-head__desc">
          按「末级项目 × 站点 × 类目」维护榜单链接：一个项目在一个站点可以挂多个类目，每个类目一行（靠亚马逊节点 id 区分）。
          链接会用在 商品查询 / 品类ASIN库 / 竞品库 的小类 BSR 上。
        </p>
      </div>
      <div class="cat-head__stats">
        <span>末级项目 <b>{{ tree?.leaf_total ?? 0 }}</b></span>
        <span>覆盖站点 <b>{{ tree?.site_total ?? 0 }}</b></span>
        <span>已配 <b class="is-ok">{{ tree?.filled_total ?? 0 }}</b></span>
        <span>待配 <b class="is-warn">{{ (tree?.site_total ?? 0) - (tree?.filled_total ?? 0) }}</b></span>
        <span class="is-muted">未归集 ASIN <b>{{ tree?.unassigned_asin ?? 0 }}</b></span>
      </div>
    </header>

    <div class="cat-body">
      <!-- 左：项目树 -->
      <aside class="cat-tree">
        <div class="cat-tree__search">
          <el-input v-model="keyword" placeholder="搜索项目 / 父级品类" clearable size="small" />
        </div>
        <div v-loading="treeLoading" class="cat-tree__list">
          <div v-for="group in visibleGroups" :key="group.id" class="cat-group">
            <button type="button" class="cat-group__head" @click="toggleGroup(group.id)">
              <span class="cat-caret" :class="{ 'is-closed': closedGroups.has(group.id) }">▾</span>
              <span class="cat-group__name">{{ group.name }}</span>
              <em class="cat-group__count">{{ groupView(group).filled }}/{{ groupView(group).total }}</em>
            </button>
            <div v-show="!closedGroups.has(group.id)" class="cat-group__kids">
              <button
                v-for="leaf in filterLeaves(group)"
                :key="leaf.id"
                type="button"
                class="cat-leaf"
                :class="{ 'is-active': leaf.id === activeId }"
                @click="selectProject(leaf.id)"
              >
                <span class="cat-leaf__name">{{ leaf.name }}</span>
                <em
                  class="cat-leaf__count"
                  :class="leafCountClass(leaf)"
                >{{ leafView(leaf).filled }}/{{ leafView(leaf).total }}</em>
              </button>
            </div>
          </div>
          <div v-if="!visibleGroups.length" class="cat-empty">没有匹配的项目</div>
        </div>
        <div class="cat-tree__foot">
          <button type="button" class="cat-unassigned" @click="openUnassigned">
            <span>未归集 · 按类目路径</span>
            <b>{{ tree?.unassigned_asin ?? 0 }}</b>
          </button>
        </div>
      </aside>

      <!-- 右：站点明细 -->
      <section class="cat-main">
        <div v-loading="detailLoading" class="cat-detail">
          <div class="cat-detail__head">
            <div class="cat-detail__title">
              <template v-if="detail">
                <span class="is-parent">{{ detail.project.parent_name || '—' }}</span>
                <span class="is-sep">/</span>
                <span>{{ detail.project.name }}</span>
                <el-tag size="small" :type="detail.project.is_leaf ? 'primary' : 'info'" effect="plain">
                  {{ detail.project.is_leaf ? '末级' : '父级（只汇总）' }}
                </el-tag>
                <el-tag v-if="statusLabel(detail.project.status)" size="small" effect="plain">
                  {{ statusLabel(detail.project.status) }}
                </el-tag>
              </template>
              <template v-else>选择左侧的末级项目</template>
            </div>
            <div v-if="detail" class="cat-detail__meta">
              <span>ASIN <b>{{ detail.asin_count }}</b></span>
              <span>站点 <b>{{ detail.site_count }}</b></span>
              <span class="is-ok">有链接站点 <b>{{ detail.filled_count }}</b></span>
              <span class="is-muted">类目链接 <b>{{ detail.link_count ?? 0 }}</b></span>
              <span class="is-muted">路径候选 <b>{{ detail.candidate_count }}</b></span>
            </div>
          </div>

          <div class="cat-work">
            <!-- 站点侧边栏：区域分组 → 国家，点即筛选（维表驱动，维表异常时整栏隐藏） -->
            <aside v-if="regions.length" class="cat-sites">
              <div class="cat-sites__head">
                <span>站点</span>
                <em :class="{ 'is-filtering': filtering }">
                  {{ hintStat.filled }}/{{ hintStat.total }}
                </em>
              </div>
              <div class="cat-sites__list">
                <button
                  type="button"
                  class="cat-site cat-site--all"
                  :class="{ 'is-on': activeRegion === 'ALL' && !pickedMarket }"
                  @click="switchRegion('ALL')"
                >
                  <span class="cat-site__name">全部站点</span>
                  <em>{{ regionTabs[0].filled }}/{{ regionTabs[0].total }}</em>
                </button>

                <div v-for="group in siteNav" :key="group.key" class="cat-sites__group">
                  <button
                    type="button"
                    class="cat-site cat-site--region"
                    :class="{ 'is-on': activeRegion === group.key }"
                    @click="switchRegion(group.key)"
                  >
                    <span class="cat-site__name">{{ group.label }}</span>
                    <em>{{ group.filled }}/{{ group.total }}</em>
                  </button>
                  <div v-for="row in group.markets" :key="row.market" class="cat-site-row">
                    <button
                      type="button"
                      class="cat-site cat-site--market"
                      :class="[`is-${row.state}`, { 'is-picked': row.picked }]"
                      :title="`${row.market} ${row.country} · ${stateText(row.state)}`"
                      @click="pickMarketIn(row.market, group.key)"
                    >
                      <span class="cat-site__dot" />
                      <b>{{ row.market }}</b>
                      <span class="cat-site__cn">{{ row.country }}</span>
                    </button>
                    <a
                      v-if="row.homeUrl"
                      class="cat-site__home"
                      :href="row.homeUrl"
                      target="_blank"
                      rel="noopener noreferrer"
                      :title="`打开前台 ${row.homeUrl}`"
                      >↗</a
                    >
                  </div>
                </div>
              </div>
              <div class="cat-sites__foot">
                <button
                  type="button"
                  class="cat-sites__act"
                  :disabled="!filtering"
                  @click="resetSiteFilter"
                >
                  重置筛选
                </button>
              </div>
            </aside>

            <div class="cat-work__main">
          <div class="cat-toolbar">
            <el-checkbox v-model="onlyTodo">只看未配</el-checkbox>
            <el-input
              v-model="siteKeyword"
              placeholder="搜国家 / 站点 / 路径"
              clearable
              size="small"
              class="cat-toolbar__search"
            />
            <span class="cat-toolbar__spacer" />
            <el-button size="small" :disabled="!detail" @click="handleExport">导出未配清单</el-button>
            <el-button size="small" :disabled="!detail?.project.is_leaf" @click="pasteVisible = true">
              批量粘贴
            </el-button>
            <el-button
              size="small"
              type="primary"
              :loading="autoLoading"
              :disabled="!detail"
              @click="runAutoMatch"
            >
              自动匹配链接
            </el-button>
          </div>

          <el-table
            v-loading="detailLoading"
            :data="visibleRows"
            :row-key="(row: CatRow) => row.key"
            :row-class-name="rowClass"
            border
            stripe
            size="small"
            class="cat-table"
            height="calc(100vh - 350px)"
            :empty-text="emptyText"
          >
            <el-table-column label="站点" width="104">
              <template #default="{ row }">
                <div v-if="row.first" class="cat-market-cell">
                  <span class="cat-market">{{ row.market }}</span>
                  <span class="cat-market__cn">{{ row.country }}</span>
                  <em class="cat-market__count">
                    {{ row.groupSize ? row.groupSize + ' 个类目' : '还没有类目' }}
                  </em>
                </div>
                <span v-else class="cat-market__dot">·</span>
              </template>
            </el-table-column>

            <el-table-column label="类目" min-width="190">
              <template #default="{ row }">
                <span v-if="row.isNew" class="cat-muted">
                  {{ row.groupSize ? '再加一个类目 →' : '粘链接新增类目 →' }}
                </span>
                <a
                  v-else-if="row.url"
                  class="cat-leaf-name cat-leaf-link"
                  :href="row.url"
                  target="_blank"
                  rel="noopener"
                  :title="'打开榜单链接：' + (row.category_name || row.category_path || '')"
                >{{ rowName(row) }}</a>
                <span
                  v-else
                  class="cat-leaf-name"
                  :title="row.category_name || row.category_path || ''"
                >{{ rowName(row) }}</span>
              </template>
            </el-table-column>

            <el-table-column label="精准类目" width="104" align="center">
              <template #default="{ row }">
                <el-switch
                  v-if="!row.isNew"
                  :model-value="row.is_precise"
                  size="small"
                  inline-prompt
                  active-text="是"
                  inactive-text="否"
                  @change="(value: string | number | boolean) => togglePrecise(row, value)"
                />
                <span v-else class="cat-muted">—</span>
              </template>
            </el-table-column>

            <el-table-column label="节点" width="112">
              <template #default="{ row }">
                <span v-if="row.node_id" class="cat-node">{{ row.node_id }}</span>
                <span v-else class="cat-muted">—</span>
              </template>
            </el-table-column>

            <el-table-column label="类目路径" min-width="330">
              <template #default="{ row }">
                <div v-if="row.category_path" class="cat-path">
                  <span class="cat-path__leaf">{{ rowLeafName(row) }}</span>
                  <span class="cat-path__up">{{ rowParents(row) }}</span>
                </div>
                <span v-else-if="row.site?.category_path" class="cat-muted">
                  参考：{{ row.site.category_path }}
                </span>
                <span v-else class="cat-muted">—</span>
              </template>
            </el-table-column>

            <el-table-column label="榜单链接" width="100">
              <template #default="{ row }">
                <div class="cat-link">
                  <el-button
                    size="small"
                    :type="row.isNew ? 'primary' : 'default'"
                    :plain="!!row.isNew"
                    @click="openMaintain(row)"
                  >
                    {{ row.isNew ? '新增' : '维护' }}
                  </el-button>
                </div>
              </template>
            </el-table-column>

            <el-table-column label="来源" width="92">
              <template #default="{ row }">
                <span v-if="row.path_source" class="cat-src">{{ sourceLabel(row.path_source) }}</span>
                <span v-else class="cat-muted">—</span>
              </template>
            </el-table-column>

            <el-table-column label="维护人" width="104">
              <template #default="{ row }">
                <div v-if="row.updated_by" class="cat-by">
                  <span>{{ row.updated_by }}</span>
                  <em>{{ formatTime(row.updated_at) }}</em>
                </div>
                <span v-else class="cat-muted">—</span>
              </template>
            </el-table-column>
          </el-table>
            </div>
          </div>
        </div>
      </section>
    </div>

    <!-- 批量粘贴 -->
    <el-dialog v-model="pasteVisible" title="批量粘贴榜单链接" width="720px">
      <p class="cat-tip">
        一行一条：<code>站点 链接</code>，或只粘 <code>链接</code>（站点从域名识别）。
        只在当前项目「{{ detail?.project.name }}」内匹配，不会再跨全库猜。
      </p>
      <el-input
        v-model="pasteText"
        type="textarea"
        :rows="10"
        placeholder="US https://www.amazon.com/gp/bestsellers/kitchen/289851&#10;DE https://www.amazon.de/gp/bestsellers/kitchen/316765031"
      />
      <template #footer>
        <el-button @click="pasteVisible = false">取消</el-button>
        <el-button type="primary" :loading="pasteSaving" @click="submitPaste">解析并保存</el-button>
      </template>
    </el-dialog>

    <!-- 自动匹配结果 -->
    <el-dialog v-model="matchVisible" title="自动匹配榜单链接" width="900px">
      <p class="cat-tip">
        按「参考路径」逐层跟随亚马逊 Best Sellers 类目树：末级命中会自动保存，只匹配到上级的需要你确认后采用。
        <template v-if="matchResult">
          本次尝试 <b>{{ matchResult.tried }}</b> 条，命中
          <b class="is-ok">{{ matchResult.matched }}</b> 条，仅上级
          <b class="is-warn">{{ matchResult.partial }}</b> 条，未找到 {{ matchResult.missed }} 条。
        </template>
      </p>
      <p v-if="matchResult?.blocked_markets?.length" class="cat-warn">
        被亚马逊拦截的站点：{{ matchResult.blocked_markets.join('、') }}。属于限流，隔 20-30 分钟再点一次即可。
      </p>
      <el-table :data="matchResult?.items || []" height="380" border size="small">
        <el-table-column label="项目" min-width="130">
          <template #default="{ row }">{{ row.project_name }}</template>
        </el-table-column>
        <el-table-column prop="market" label="站点" width="70" />
        <el-table-column label="结果" width="86" align="center">
          <template #default="{ row }">
            <el-tag :type="matchTagType(row.status)" size="small">{{ matchTagText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="匹配到的亚马逊类目" min-width="220">
          <template #default="{ row }">
            <span v-if="row.matched_name">
              {{ row.matched_name }}
              <em class="cat-muted">第 {{ row.matched_level }}/{{ row.levels_total }} 层</em>
            </span>
            <span v-else class="cat-muted">{{ row.reason || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="96" align="center">
          <template #default="{ row }">
            <el-button v-if="row.url" link type="primary" size="small" @click="openUrl(row.url)">
              核对
            </el-button>
            <el-button
              v-if="row.status === 'partial'"
              link
              type="warning"
              size="small"
              @click="adoptMatch(row)"
            >
              采用
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="matchVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 未归集 -->
    <!-- 维护榜单链接 -->
    <el-dialog v-model="maintainVisible" :title="maintainTitle" width="560px">
      <div class="maintain">
        <div class="maintain__cur">
          <span class="maintain__label">当前链接</span>
          <a
            v-if="maintainRow?.url"
            :href="maintainRow.url"
            target="_blank"
            rel="noopener"
            class="maintain__url"
          >{{ maintainRow.url }}</a>
          <span v-else class="cat-muted">未配置</span>
        </div>
        <el-input
          v-model="maintainDraft"
          type="textarea"
          :rows="2"
          placeholder="粘贴亚马逊类目榜单链接，保存后自动解析节点"
        />
        <div class="maintain__meta">
          <span v-if="previewNode" class="maintain__chip">节点 {{ previewNode }}</span>
          <span v-else-if="maintainDraft.trim()" class="maintain__chip maintain__chip--warn">
            未解析到节点 ID
          </span>
          <span
            v-if="maintainRow && !maintainRow.isNew && rowLeafName(maintainRow)"
            class="maintain__chip"
          >末级 {{ rowLeafName(maintainRow) }}</span>
        </div>
        <div class="maintain__row">
          <span class="maintain__row-label">精准类目</span>
          <span class="maintain__row-right">
            <el-switch
              v-model="maintainPrecise"
              inline-prompt
              active-text="是"
              inactive-text="否"
            />
            <em class="maintain__hint">否 = 近似/兜底类目；下游取榜单链接时优先精准类目</em>
          </span>
        </div>
        <div v-if="maintainRow?.updated_by" class="maintain__by">
          维护人 {{ maintainRow.updated_by }} · {{ formatTime(maintainRow.updated_at) }}
        </div>
      </div>
      <template #footer>
        <div class="maintain__footer">
          <el-button
            v-if="maintainRow && !maintainRow.isNew && maintainRow.node_id"
            type="danger"
            link
            @click="removeFromDialog"
          >
            清除配置
          </el-button>
          <span class="maintain__btns">
            <el-button @click="maintainVisible = false">取消</el-button>
            <el-button type="primary" :disabled="!maintainDraft.trim()" @click="submitMaintain">
              保存
            </el-button>
          </span>
        </div>
      </template>
    </el-dialog>

    <el-dialog v-model="unassignedVisible" title="没有归到项目的 ASIN" width="760px">
      <p class="cat-tip">
        共 <b class="is-warn">{{ unassigned?.total ?? 0 }}</b> 条 ASIN 还没归到任何项目，下面按「站点 + 类目路径」聚合。
        归集在「商品查询」里做（选中行 → 分类），归完这里会自动少掉。
      </p>
      <el-table :data="unassigned?.rows || []" height="420" border size="small">
        <el-table-column prop="market" label="站点" width="70" />
        <el-table-column label="类目路径" min-width="420">
          <template #default="{ row }">
            <span :class="{ 'is-dirty': row.dirty }">{{ row.category_path }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="asin_count" label="ASIN" width="80" align="right" />
      </el-table>
      <template #footer>
        <el-button @click="unassignedVisible = false">关闭</el-button>
        <el-button type="primary" @click="goUncategorized">去商品查询归集</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  autoMatchAmazonProjects,
  exportAmazonProjects,
  getAmazonProject,
  listAmazonMarkets,
  listAmazonProjectTree,
  listAmazonUnassigned,
  saveAmazonProjectNodes,
  type AmazonMarketMeta,
  type AmazonProjectAutoMatchItem,
  type AmazonProjectAutoMatchResult,
  type AmazonProjectDetail,
  type AmazonProjectGroup,
  type AmazonProjectLeafStat,
  type AmazonProjectNodePayload,
  type AmazonProjectSite,
  type AmazonProjectSiteLink,
  type AmazonProjectTree,
  type AmazonUnassignedPage,
} from '@/api/toolData'

const router = useRouter()

const tree = ref<AmazonProjectTree | null>(null)
const treeLoading = ref(false)
const detail = ref<AmazonProjectDetail | null>(null)
const detailLoading = ref(false)
const activeId = ref<number | null>(null)

const keyword = ref('')
const onlyTodo = ref(false)
const siteKeyword = ref('')
const closedGroups = ref<Set<number>>(new Set())

/* ---------- 站点维表与「区域 → 国家」过滤 ---------- */
const regions = ref<string[]>([])
const marketMeta = ref<Record<string, AmazonMarketMeta>>({})
const marketOrder = ref<string[]>([])
const activeRegion = ref<'ALL' | string>('ALL')
const pickedMarket = ref('')

const countryOf = (market: string) => marketMeta.value[market]?.country_cn || market
const regionOf = (market: string) => marketMeta.value[market]?.region_name || '其他'

/** 该站点下已采的类目链接；老接口只给顶层 url 时降级成一条 */
function siteLinkList(site: AmazonProjectSite): AmazonProjectSiteLink[] {
  const links = (site.links || []).filter((link) => !!link.url)
  if (links.length) return links
  if (site.url) {
    return [
      {
        node_id: site.node_id || '',
        url: site.url,
        category_name: site.category_name,
        category_path: site.category_path,
        path_source: site.path_source,
        path_lang: null,
        is_precise: false,
        updated_at: site.updated_at,
        updated_by: site.updated_by,
      },
    ]
  }
  return []
}

const hasLink = (site: AmazonProjectSite) => siteLinkList(site).length > 0

const filtering = computed(() => activeRegion.value !== 'ALL' || !!pickedMarket.value)

function passMarket(market: string) {
  if (activeRegion.value !== 'ALL' && regionOf(market) !== activeRegion.value) return false
  if (pickedMarket.value && pickedMarket.value !== market) return false
  return true
}

/** 当前项目筛选内计数（含 picked 精确到站点） */
const hintStat = computed(() => {
  const sites = detail.value?.sites || []
  const shown = sites.filter((s) => passMarket(s.market))
  const filled = shown.filter((s) => hasLink(s)).length
  return { total: shown.length, filled, todo: shown.length - filled }
})

const regionTabs = computed(() => {
  const sites = detail.value?.sites || []
  const tabs: { key: string; label: string; filled: number; total: number; badge: string; todo: number }[] = [
    { key: 'ALL', label: '全部', filled: sites.filter((s) => hasLink(s)).length, total: sites.length, badge: '', todo: 0 },
  ]
  for (const region of regions.value) {
    const inRegion = sites.filter((s) => regionOf(s.market) === region)
    const filled = inRegion.filter((s) => hasLink(s)).length
    tabs.push({
      key: region,
      label: region,
      filled,
      total: inRegion.length,
      badge: inRegion.length ? `${filled}/${inRegion.length}` : '—',
      todo: inRegion.length ? inRegion.length - filled : 0,
    })
  }
  tabs[0].badge = `${tabs[0].filled}/${tabs[0].total}`
  tabs[0].todo = tabs[0].total - tabs[0].filled
  return tabs
})

const stateText = (state: string) =>
  state === 'none' ? '无 ASIN' : state === 'done' ? '已配' : '未配'

/** 侧边栏站点导航：区域分组 + 组内国家，状态/计数取自当前项目 */
const siteNav = computed(() => {
  const sites = detail.value?.sites || []
  const byMarket = new Map(sites.map((site) => [site.market, site]))
  return regions.value
    .map((region) => {
      const markets = marketOrder.value
        .filter((market) => regionOf(market) === region)
        .map((market) => {
          const site = byMarket.get(market)
          return {
            market,
            country: countryOf(market),
            state: !site ? 'none' : hasLink(site) ? 'done' : 'todo',
            picked: pickedMarket.value === market,
            homeUrl: marketMeta.value[market]?.home_url || '',
          }
        })
      const present = sites.filter((site) => regionOf(site.market) === region)
      const filled = present.filter((site) => hasLink(site)).length
      return { key: region, label: region, filled, total: present.length, markets }
    })
    .filter((group) => group.markets.length)
})

/** 侧边栏点站点：单选。再点同一个 = 取消；点别的 = 直接切过去（带上它所在区域） */
function pickMarketIn(market: string, region: string) {
  if (pickedMarket.value === market) {
    pickedMarket.value = ''
    return
  }
  activeRegion.value = region
  pickedMarket.value = market
}

function switchRegion(key: string) {
  activeRegion.value = key
  pickedMarket.value = ''
}

function resetSiteFilter() {
  activeRegion.value = 'ALL'
  pickedMarket.value = ''
}

async function loadMarkets() {
  try {
    const out = await listAmazonMarkets()
    regions.value = out.regions
    const meta: Record<string, AmazonMarketMeta> = {}
    for (const row of out.markets) meta[row.market] = row
    marketMeta.value = meta
    marketOrder.value = out.markets.map((m) => m.market)
  } catch {
    /* 维表不可用时页签隐藏，表格不受影响 */
  }
}

/** 右表一行 = 一个类目（按站点分组，组内可多行）；每个站点末尾追加一行「新增」占位 */
interface CatRow {
  key: string
  market: string
  country: string
  node_id: string | null
  url: string | null
  category_name: string | null
  category_path: string | null
  path_source: string | null
  is_precise: boolean
  updated_at: string | null
  updated_by: string | null
  isNew: boolean
  first: boolean
  groupSize: number
  site: AmazonProjectSite | null
}


const pasteVisible = ref(false)
const pasteText = ref('')
const pasteSaving = ref(false)

const autoLoading = ref(false)
const matchVisible = ref(false)
const matchResult = ref<AmazonProjectAutoMatchResult | null>(null)

const unassignedVisible = ref(false)
const unassigned = ref<AmazonUnassignedPage | null>(null)

const statusMap: Record<string, string> = {
  draft: '草稿',
  researching: '调研中',
  approved: '已立项',
  launched: '已上架',
  dropped: '已放弃',
}

const statusLabel = (status?: string | null) => (status ? statusMap[status] || status : '')

const visibleGroups = computed(() => {
  const groups = tree.value?.groups || []
  const text = keyword.value.trim().toLowerCase()
  if (!text) return groups
  return groups
    .map((group) => ({ ...group, leaves: filterLeaves(group) }))
    .filter((group) => group.leaves.length > 0)
})

function filterLeaves(group: { leaves: AmazonProjectLeafStat[]; name: string }) {
  const text = keyword.value.trim().toLowerCase()
  if (!text) return group.leaves
  if (group.name.toLowerCase().includes(text)) return group.leaves
  return group.leaves.filter((leaf) => leaf.name.toLowerCase().includes(text))
}

function leafCountClass(leaf: AmazonProjectLeafStat) {
  const v = leafView(leaf)
  if (!v.total) return 'is-idle'
  if (!v.filled) return ''
  return v.filled >= v.total ? 'is-done' : 'is-partial'
}

/** 筛选内计数：区域页签 + 勾选站点都生效（树计数随筛选联动） */
function viewCount(markets: string[] | undefined, filledMarkets: string[] | undefined) {
  const mks = markets || []
  const filled = filledMarkets || []
  const filtered = mks.filter(passMarket)
  const filteredFilled = filled.filter(passMarket)
  return { total: filtered.length, filled: filteredFilled.length }
}

function leafView(leaf: AmazonProjectLeafStat) {
  return viewCount(leaf.markets, leaf.filled_markets)
}

function groupView(group: AmazonProjectGroup) {
  return viewCount(group.markets, group.filled_markets)
}

function toggleGroup(id: number) {
  const next = new Set(closedGroups.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  closedGroups.value = next
}

/** 站点分组（先按区域/国家、关键字、只看未配过滤站点） */
const siteGroups = computed(() => {
  const text = siteKeyword.value.trim().toLowerCase()
  const out: { market: string; site: AmazonProjectSite; links: AmazonProjectSiteLink[] }[] = []
  for (const site of detail.value?.sites || []) {
    if (!passMarket(site.market)) continue
    const links = siteLinkList(site)
    if (onlyTodo.value && links.length) continue
    if (text) {
      const hit =
        site.market.toLowerCase().includes(text) ||
        countryOf(site.market).toLowerCase().includes(text) ||
        (site.category_path || '').toLowerCase().includes(text) ||
        links.some(
          (link) =>
            (link.category_name || '').toLowerCase().includes(text) ||
            (link.category_path || '').toLowerCase().includes(text) ||
            (link.node_id || '').includes(text),
        )
      if (!hit) continue
    }
    out.push({ market: site.market, site, links })
  }
  return out
})

/** 铺平成表格行：站点下每个类目一行，末尾追加一行「新增」占位 */
const visibleRows = computed<CatRow[]>(() => {
  const rows: CatRow[] = []
  for (const group of siteGroups.value) {
    const base = {
      market: group.market,
      country: countryOf(group.market),
      site: group.site,
      groupSize: group.links.length,
    }
    group.links.forEach((link, index) => {
      rows.push({
        ...base,
        key: `${group.market}:${link.node_id || link.url}`,
        node_id: link.node_id || null,
        url: link.url || null,
        category_name: link.category_name || null,
        category_path: link.category_path || null,
        path_source: link.path_source || null,
        is_precise: !!link.is_precise,
        updated_at: link.updated_at || null,
        updated_by: link.updated_by || null,
        isNew: false,
        first: index === 0,
      })
    })
    rows.push({
      ...base,
      key: `${group.market}:__new__`,
      node_id: null,
      url: null,
      category_name: null,
      category_path: null,
      path_source: null,
      is_precise: false,
      updated_at: null,
      updated_by: null,
      isNew: true,
      first: group.links.length === 0,
    })
  }
  return rows
})

function rowClass({ row }: { row: CatRow }) {
  return row.isNew ? 'cat-row--new' : row.first ? 'cat-row--first' : 'cat-row--cont'
}

const emptyText = computed(() => {
  if (!detail.value) return '先选左侧的末级项目'
  if (!detail.value.sites.length) return '这个项目还没有采集到 ASIN，先在「商品查询」里导入卖家精灵文件'
  if (filtering.value) return '当前筛选下没有站点，切到「全部」恢复'
  return '没有符合条件的站点'
})

const sourceMap: Record<string, string> = {
  tree: '类目树',
  title: '页面标题',
  'name-only': '仅类目名',
  manual: '手工',
}

const sourceLabel = (source?: string | null) => (source ? sourceMap[source] || source : '')

function rowName(row: CatRow) {
  return row.category_name || rowLeafName(row) || '未命名类目'
}

function pathLevels(path?: string | null) {
  return String(path || '')
    .split(/[:：]/)
    .map((part) => part.trim())
    .filter(Boolean)
}

function rowLeafName(row: CatRow) {
  const levels = pathLevels(row.category_path)
  if (levels.length) return levels[levels.length - 1]
  return row.category_name || ''
}

function rowParents(row: CatRow) {
  const levels = pathLevels(row.category_path)
  return levels.length > 1 ? levels.slice(0, -1).join(' › ') : ''
}

function formatTime(value?: string | null) {
  if (!value) return ''
  const date = new Date(String(value).replace(' ', 'T'))
  if (Number.isNaN(date.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function openUrl(url?: string | null) {
  if (!url) return
  window.open(url, '_blank', 'noopener')
}


/* ---------------- 维护弹窗 ---------------- */

const maintainVisible = ref(false)
const maintainRow = ref<CatRow | null>(null)
const maintainDraft = ref('')
const maintainPrecise = ref(false)

const maintainTitle = computed(() => {
  const row = maintainRow.value
  if (!row) return '维护榜单链接'
  const site = row.country ? `${row.country} ${row.market}` : row.market
  return row.isNew
    ? `新增类目 · ${site}`
    : `维护榜单链接 · ${site}${row.category_name ? ` · ${row.category_name}` : ''}`
})

/** 从粘贴内容里解析亚马逊节点 id，纯数字直接当节点 */
const NODE_REGEXPS = [
  /[?&]node=(\d{4,})/,
  /\/gp\/bestsellers\/(?:[^/?#]+\/)?(\d{4,})/,
  /\/zgbs\/(?:[^/?#]+\/)?(\d{4,})/,
]
const previewNode = computed(() => {
  const text = maintainDraft.value.trim()
  if (!text) return maintainRow.value?.node_id || ''
  if (/^\d{4,}$/.test(text)) return text
  for (const re of NODE_REGEXPS) {
    const matched = text.match(re)
    if (matched) return matched[1]
  }
  return ''
})

function openMaintain(row: CatRow) {
  maintainRow.value = row
  maintainDraft.value = row.isNew ? '' : row.url || ''
  maintainPrecise.value = !!row.is_precise
  maintainVisible.value = true
}

async function submitMaintain() {
  const row = maintainRow.value
  if (!row || !detail.value) return
  const value = maintainDraft.value.trim()
  if (!value) {
    ElMessage.warning('先粘贴榜单链接')
    return
  }
  if (!/^https?:\/\//i.test(value)) {
    ElMessage.warning('链接需要以 http:// 或 https:// 开头')
    return
  }
  const ok = await saveNode(
    [
      {
        project_id: detail.value.project.id,
        market: row.market,
        url: value,
        // 新增行不带 node，由后端从链接解析；已有行带原 node，避免重复建行
        node_id: row.node_id || undefined,
        category_path: row.category_path || undefined,
        is_precise: maintainPrecise.value,
      },
    ],
    row.isNew ? `${row.market} 已新增一个类目` : `${row.market} 已保存`,
  )
  if (ok) maintainVisible.value = false
}

async function removeFromDialog() {
  const row = maintainRow.value
  if (!row) return
  await clearRow(row)
  maintainVisible.value = false
}

/* ---------------- 数据加载 ---------------- */

async function loadTree() {
  treeLoading.value = true
  try {
    tree.value = await listAmazonProjectTree()
  } finally {
    treeLoading.value = false
  }
}

async function selectProject(id: number, force = false) {
  if (!force && activeId.value === id) return
  activeId.value = id
  detailLoading.value = true
  try {
    const data = await getAmazonProject(id)
    detail.value = data
  } catch (error) {
    ElMessage.error('项目明细加载失败')
  } finally {
    detailLoading.value = false
  }
}

async function refresh() {
  await loadTree()
  if (activeId.value != null) await selectProject(activeId.value, true)
}

/* ---------------- 保存 ---------------- */

async function saveNode(payloads: AmazonProjectNodePayload[], successText?: string) {
  const result = await saveAmazonProjectNodes(payloads)
  if (result.errors?.length) {
    ElMessage.warning(result.errors[0])
    return false
  }
  if (successText) ElMessage.success(successText)
  await refresh()
  return true
}

/** 表格里直接切「精准类目」：只传 is_precise，改完刷新；失败回滚 */
async function togglePrecise(row: CatRow, value: string | number | boolean) {
  if (!detail.value || row.isNew || !row.url) return
  const next = Boolean(value)
  const prev = row.is_precise
  if (next === prev) return
  row.is_precise = next
  const ok = await saveNode([
    {
      project_id: detail.value.project.id,
      market: row.market,
      url: row.url,
      node_id: row.node_id || undefined,
      is_precise: next,
    },
  ])
  if (!ok) row.is_precise = prev
}

async function clearRow(row: CatRow, silent = false) {
  if (!detail.value || !row.node_id) return
  if (!silent) {
    try {
      await ElMessageBox.confirm(
        `删除 ${row.market} 站「${rowName(row)}」这条类目链接？同站点其他类目不受影响。`,
        '删除类目',
        { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
  }
  await saveNode(
    [
      {
        project_id: detail.value.project.id,
        market: row.market,
        url: '',
        node_id: row.node_id,
      },
    ],
    '已删除该类目',
  )
}

/* ---------------- 批量粘贴 ---------------- */

const hostToMarket: Record<string, string> = {
  com: 'US',
  'co.uk': 'UK',
  de: 'DE',
  fr: 'FR',
  it: 'IT',
  es: 'ES',
  'co.jp': 'JP',
  ca: 'CA',
  'com.mx': 'MX',
  'com.au': 'AU',
  in: 'IN',
  'com.br': 'BR',
  nl: 'NL',
  se: 'SE',
  pl: 'PL',
  'com.tr': 'TR',
  ae: 'AE',
  sa: 'SA',
  'com.sg': 'SG',
}

async function submitPaste() {
  if (!detail.value) return
  const lines = pasteText.value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
  if (!lines.length) {
    ElMessage.warning('先粘贴内容')
    return
  }
  const available = new Map(detail.value.sites.map((site) => [site.market, site]))
  const payloads: AmazonProjectNodePayload[] = []
  const failed: string[] = []
  lines.forEach((line) => {
    const matched = line.match(/https?:\/\/\S+/i)
    if (!matched) {
      failed.push(line)
      return
    }
    const url = matched[0]
    const head = line.slice(0, matched.index).replace(/[\s,;，；|]+$/, '').trim().toUpperCase()
    let market = available.has(head) ? head : ''
    if (!market) {
      const host = (url.match(/amazon\.([a-z.]+)/i) || [])[1] || ''
      market = hostToMarket[host] || ''
    }
    if (!market || !available.has(market)) {
      failed.push(line)
      return
    }
    payloads.push({
      project_id: detail.value!.project.id,
      market,
      url,
    })
  })
  if (!payloads.length) {
    await ElMessageBox.alert(`没有一行能匹配到站点，示例：\n${lines[0]}`, '解析失败', {
      type: 'warning',
    })
    return
  }
  pasteSaving.value = true
  try {
    const result = await saveAmazonProjectNodes(payloads)
    const tips = [`保存 ${result.saved} 条`]
    if (result.cleared) tips.push(`清除 ${result.cleared} 条`)
    if (failed.length) tips.push(`未匹配 ${failed.length} 行`)
    if (result.errors?.length) tips.push(`驳回 ${result.errors.length} 条`)
    ElMessage.success(tips.join('，'))
    pasteText.value = ''
    pasteVisible.value = false
    await refresh()
    if (failed.length) {
      await ElMessageBox.alert(failed.slice(0, 20).join('\n'), '以下几行没匹配到站点（未保存）', {
        type: 'warning',
      })
    }
  } finally {
    pasteSaving.value = false
  }
}

/* ---------------- 自动匹配 ---------------- */

const matchTagMap: Record<string, { text: string; type: 'success' | 'warning' | 'info' | 'danger' }> = {
  matched: { text: '已匹配', type: 'success' },
  partial: { text: '仅上级', type: 'warning' },
  missed: { text: '未找到', type: 'info' },
  blocked: { text: '被拦截', type: 'danger' },
  skipped: { text: '跳过', type: 'info' },
  nopath: { text: '无参考路径', type: 'info' },
}

const matchTagText = (status: string) => matchTagMap[status]?.text || status
const matchTagType = (status: string) => matchTagMap[status]?.type || 'info'

async function runAutoMatch() {
  if (!detail.value) return
  autoLoading.value = true
  try {
    const result = await autoMatchAmazonProjects({
      project_id: detail.value.project.id,
      only_unfilled: true,
      limit: 10,
    })
    matchResult.value = result
    matchVisible.value = true
    if (result.matched) {
      ElMessage.success(`已自动补齐 ${result.matched} 条`)
      await refresh()
    } else if (!result.blocked_markets.length && !result.partial) {
      ElMessage.info('本次没有新的完整命中，看弹窗明细')
    }
  } catch (error) {
    ElMessage.error('自动匹配失败，请稍后再试')
  } finally {
    autoLoading.value = false
  }
}

async function adoptMatch(row: AmazonProjectAutoMatchItem) {
  if (!row.url) return
  await saveNode(
    [
      {
        project_id: row.project_id,
        market: row.market,
        url: row.url,
        category_path: row.category_path,
      },
    ],
    `${row.market} 已采用`,
  )
}

/* ---------------- 导出 / 未归集 ---------------- */

async function handleExport() {
  if (!detail.value) return
  await exportAmazonProjects({ project_id: detail.value.project.id, only_unfilled: true })
}

async function openUnassigned() {
  unassignedVisible.value = true
  unassigned.value = await listAmazonUnassigned({ limit: 300 })
}

function goUncategorized() {
  unassignedVisible.value = false
  router.push({ name: 'tool-data-sellersprite-products', query: { uncategorized: '1' } })
}

onMounted(async () => {
  loadMarkets()
  await loadTree()
  const first =
    tree.value?.groups.flatMap((group) => group.leaves).find((leaf) => leaf.site_count > 0) ||
    tree.value?.groups.flatMap((group) => group.leaves)[0]
  if (first) await selectProject(first.id)
})
</script>

<style scoped>
.cat-page {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
}

.cat-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.cat-head__title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}

.cat-head__desc {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.cat-head__stats {
  display: flex;
  gap: 16px;
  font-size: 13px;
  color: var(--el-text-color-regular);
  white-space: nowrap;
}

.cat-head__stats b {
  font-variant-numeric: tabular-nums;
}

.is-ok {
  color: var(--el-color-success);
}

.is-warn {
  color: var(--el-color-warning);
}

.is-muted {
  color: var(--el-text-color-secondary);
}

.cat-body {
  display: flex;
  gap: 12px;
  min-height: 0;
  flex: 1;
}

.cat-tree {
  display: flex;
  flex-direction: column;
  width: 268px;
  flex: 0 0 268px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  background: var(--el-bg-color);
  overflow: hidden;
}

.cat-tree__search {
  padding: 10px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.cat-tree__list {
  flex: 1;
  overflow-y: auto;
  padding: 6px;
}

.cat-tree__foot {
  padding: 8px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.cat-group__head {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 7px 8px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--el-text-color-primary);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  text-align: left;
}

.cat-group__head:hover {
  background: var(--el-fill-color-light);
}

.cat-group__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cat-group__count {
  font-style: normal;
  font-size: 11px;
  font-weight: 400;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}

.cat-caret {
  font-size: 10px;
  color: var(--el-text-color-secondary);
  transition: transform 0.15s;
}

.cat-caret.is-closed {
  transform: rotate(-90deg);
}

.cat-group__kids {
  margin-left: 8px;
  padding-left: 6px;
  border-left: 1px dashed var(--el-border-color);
}

.cat-leaf {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 7px 8px 7px 10px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--el-text-color-regular);
  font-size: 13px;
  cursor: pointer;
  text-align: left;
}

.cat-leaf:hover {
  background: var(--el-fill-color-light);
}

.cat-leaf.is-active {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-weight: 600;
  box-shadow: inset 3px 0 0 var(--el-color-primary);
}

.cat-leaf__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cat-leaf__count {
  font-style: normal;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}

.cat-leaf__count.is-partial {
  color: var(--el-color-warning);
}

.cat-leaf__count.is-done {
  color: var(--el-color-success);
}

.cat-leaf__count.is-idle {
  color: var(--el-text-color-placeholder);
}

.cat-unassigned {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 9px 10px;
  border: 1px dashed var(--el-border-color);
  border-radius: 4px;
  background: transparent;
  color: var(--el-text-color-regular);
  font-size: 12px;
  cursor: pointer;
  text-align: left;
}

.cat-unassigned:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}

.cat-unassigned b {
  margin-left: auto;
  color: var(--el-color-warning);
  font-variant-numeric: tabular-nums;
}

.cat-main {
  flex: 1;
  min-width: 0;
  display: flex;
}

.cat-detail {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  background: var(--el-bg-color);
  overflow: hidden;
}

.cat-detail__head {
  padding: 12px 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.cat-detail__title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
}

.cat-detail__title .is-parent {
  color: var(--el-text-color-secondary);
  font-weight: 400;
}

.cat-detail__title .is-sep {
  color: var(--el-text-color-placeholder);
}

.cat-detail__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.cat-detail__meta b {
  color: var(--el-text-color-primary);
  font-variant-numeric: tabular-nums;
}

.cat-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.cat-toolbar__search {
  width: 160px;
}

.cat-toolbar__spacer {
  flex: 1;
}

.cat-table {
  padding: 0 14px 12px;
}

/* ---------- 站点侧边栏（区域分组 → 国家） ---------- */
.cat-work {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-height: 0;
}

.cat-work__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.cat-sites {
  display: flex;
  flex-direction: column;
  flex: 0 0 160px;
  width: 160px;
  margin-left: 14px;
  margin-bottom: 12px;
  max-height: calc(100vh - 336px);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  background: var(--el-bg-color);
  overflow: hidden;
}

.cat-sites__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-lighter);
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.cat-sites__head em {
  font-style: normal;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  color: var(--el-text-color-secondary);
}

.cat-sites__head em.is-filtering {
  color: var(--el-color-primary);
  font-weight: 600;
}

.cat-sites__list {
  flex: 1;
  overflow-y: auto;
  padding: 4px;
}

.cat-sites__group {
  margin-top: 2px;
  padding-top: 2px;
  border-top: 1px dashed var(--el-border-color-lighter);
}

.cat-site {
  display: flex;
  align-items: center;
  gap: 5px;
  width: 100%;
  padding: 5px 7px;
  border: 0;
  border-radius: 4px;
  background: none;
  font: inherit;
  font-size: 12px;
  line-height: 1.3;
  color: var(--el-text-color-regular);
  text-align: left;
  cursor: pointer;
}

.cat-site:hover {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}

.cat-site.is-on {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}

.cat-site.is-on em {
  color: var(--el-color-primary);
}

.cat-site__name {
  flex: 1;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.cat-site em {
  font-style: normal;
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  color: var(--el-text-color-secondary);
}

.cat-site--all {
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.cat-site--region {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
  letter-spacing: 0.3px;
}

.cat-site-row {
  display: flex;
  align-items: center;
  gap: 2px;
}

.cat-site-row .cat-site {
  flex: 1;
  min-width: 0;
}

.cat-site__home {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  margin-right: 2px;
  border-radius: 4px;
  font-size: 11px;
  line-height: 1;
  text-decoration: none;
  color: var(--el-text-color-placeholder);
  opacity: 0.75;
}

.cat-site__home:hover {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  opacity: 1;
}

.cat-site--market {
  padding-left: 11px;
}

.cat-site--market b {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.cat-site__cn {
  flex: 1;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  font-size: 11.5px;
  color: var(--el-text-color-secondary);
}

.cat-site__dot {
  flex: 0 0 6px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--el-color-info-light-5);
}

.cat-site--market.is-done .cat-site__dot {
  background: var(--el-color-success);
}

.cat-site--market.is-todo .cat-site__dot {
  background: var(--el-color-warning);
}

.cat-site--market.is-picked {
  background: var(--el-color-primary-light-8);
  color: var(--el-color-primary);
  box-shadow: inset 2px 0 0 var(--el-color-primary);
}

.cat-sites__foot {
  padding: 6px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.cat-sites__act {
  width: 100%;
  padding: 5px 6px;
  border: 1px solid var(--el-border-color);
  border-radius: 4px;
  background: var(--el-bg-color);
  font: inherit;
  font-size: 12px;
  color: var(--el-text-color-regular);
  cursor: pointer;
}

.cat-sites__act:disabled {
  color: var(--el-text-color-disabled);
  border-color: var(--el-border-color-lighter);
  background: var(--el-fill-color-lighter);
  cursor: not-allowed;
}

.cat-sites__act:hover {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary-light-5);
  background: var(--el-color-primary-light-9);
}

/* ---------- 区域 → 国家 过滤页签（旧横向条样式，保留兼容） ---------- */
.cat-fbar {
  margin: 0 14px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
}
.cat-fbar__row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 10px;
  min-height: 38px;
}
.cat-fbar__row + .cat-fbar__row {
  border-top: 1px dashed var(--el-border-color-lighter);
}
.cat-fbar__label {
  flex: 0 0 40px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  letter-spacing: 0.5px;
}
.cat-rtabs {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
}
.cat-rtab {
  border: 0;
  background: none;
  font: inherit;
  font-size: 12.5px;
  color: var(--el-text-color-regular);
  padding: 5px 10px 4px;
  border-radius: 5px;
  cursor: pointer;
  line-height: 1.2;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border-bottom: 2px solid transparent;
}
.cat-rtab:hover {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}
.cat-rtab.is-on {
  color: var(--el-color-primary);
  font-weight: 600;
  background: #fff;
  border-bottom-color: var(--el-color-primary);
}
.cat-rtab em {
  font-style: normal;
  font-size: 11px;
  font-weight: 400;
  padding: 0 5px;
  border-radius: 9px;
  background: var(--el-fill-color);
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}
.cat-rtab.is-on em {
  background: var(--el-color-primary-light-8);
  color: var(--el-color-primary);
}
.cat-rtab em.is-todo {
  color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
}
.cat-mchips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.cat-mchip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font: inherit;
  font-size: 12px;
  padding: 2px 9px 2px 8px;
  border-radius: 13px;
  cursor: pointer;
  line-height: 1.7;
  border: 1px solid var(--el-border-color);
  background: #fff;
  color: var(--el-text-color-regular);
}
.cat-mchip:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}
.cat-mchip.is-picked {
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-weight: 600;
}
.cat-mchip b {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.3px;
}
.cat-mchip em {
  font-style: normal;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}
.cat-mchip.is-picked em {
  color: var(--el-color-primary);
}
.cat-mchip__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--el-fill-color-darker);
  flex: 0 0 auto;
}
.cat-mchip.is-todo .cat-mchip__dot {
  background: var(--el-color-warning);
}
.cat-mchip.is-done .cat-mchip__dot {
  background: var(--el-color-success);
}
.cat-mchip.is-empty {
  opacity: 0.5;
}
.cat-fbar__all {
  font: inherit;
  font-size: 11.5px;
  cursor: pointer;
  border: 0;
  background: none;
  color: var(--el-text-color-secondary);
  padding: 2px 4px;
  white-space: nowrap;
}
.cat-fbar__all:hover {
  color: var(--el-color-primary);
  text-decoration: underline;
}
.cat-fbar__hint {
  margin-left: auto;
  font-size: 11.5px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}
.cat-fbar__hint b {
  color: var(--el-text-color-primary);
  font-variant-numeric: tabular-nums;
}
.cat-fbar__hint b.is-ok {
  color: var(--el-color-success);
}
.cat-fbar__hint i {
  font-style: normal;
  color: var(--el-color-warning);
}

.cat-market {
  display: inline-block;
  min-width: 28px;
  padding: 1px 6px;
  border: 1px solid var(--el-border-color);
  border-radius: 3px;
  background: var(--el-fill-color-light);
  font-size: 11px;
  font-weight: 600;
  text-align: center;
}

.cat-market__cn {
  display: block;
  margin-top: 1px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.cat-market-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 1px;
}

.cat-market__count {
  font-style: normal;
  font-size: 10px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.cat-market__dot {
  color: var(--el-text-color-placeholder);
}

.cat-node {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.cat-src {
  display: inline-block;
  padding: 0 5px;
  border-radius: 3px;
  background: var(--el-fill-color-light);
  font-size: 11px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

/* 同一站点的第 2 行起弱化，让「站点分组」看得出来 */
:deep(.cat-row--cont) .cat-leaf-name {
  font-weight: 500;
  color: var(--el-text-color-primary);
}

/* 每个站点末尾的「新增类目」占位行 */
:deep(.cat-row--new) td {
  background: var(--el-fill-color-lighter);
}

:deep(.cat-row--new) .el-input__wrapper {
  background: var(--el-bg-color);
}

.cat-path-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.cat-path {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
  line-height: 1.35;
}

.cat-path__leaf {
  font-weight: 600;
  color: var(--el-text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cat-path__up {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cat-num {
  font-variant-numeric: tabular-nums;
}

.cat-link {
  display: flex;
  align-items: center;
  gap: 6px;
}

.cat-link :deep(.is-filled .el-input__wrapper) {
  box-shadow: 0 0 0 1px var(--el-color-success-light-7) inset;
  background: var(--el-color-success-light-9);
}

.cat-by {
  display: flex;
  flex-direction: column;
  font-size: 11px;
  color: var(--el-text-color-regular);
  line-height: 1.4;
}

.cat-by em {
  font-style: normal;
  color: var(--el-text-color-secondary);
}

.cat-leaf-link {
  text-decoration: none;
  cursor: pointer;
}

.cat-leaf-link:hover {
  text-decoration: underline;
}

.cat-leaf-name {
  font-weight: 600;
  color: var(--el-color-primary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-all;
}

.cat-muted {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.cat-cand__tip {
  margin: 0 0 8px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.cat-cand__item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 7px 8px;
  border: 1px solid transparent;
  border-radius: 4px;
  background: transparent;
  font-size: 12px;
  color: var(--el-text-color-regular);
  cursor: pointer;
  text-align: left;
}

.cat-cand__item:hover {
  background: var(--el-color-primary-light-9);
}

.cat-cand__item.is-on {
  border-color: var(--el-color-primary-light-7);
  background: var(--el-color-primary-light-9);
}

.cat-cand__item.is-dirty {
  color: var(--el-color-danger);
  cursor: not-allowed;
}

.cat-cand__path {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cat-cand__item em {
  font-style: normal;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.cat-cand__ok {
  color: var(--el-color-primary);
  white-space: nowrap;
}

.cat-cand__bad {
  color: var(--el-color-danger);
  white-space: nowrap;
}

.cat-tip {
  margin: 0 0 10px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--el-text-color-secondary);
}

.cat-tip code {
  padding: 1px 4px;
  border-radius: 3px;
  background: var(--el-fill-color);
}

.cat-warn {
  margin: 0 0 10px;
  padding: 6px 10px;
  border-radius: 4px;
  background: var(--el-color-warning-light-9);
  font-size: 12px;
  color: var(--el-color-warning);
}

.cat-empty {
  padding: 24px 8px;
  text-align: center;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.is-dirty {
  color: var(--el-color-danger);
}

.maintain {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.maintain__cur {
  display: flex;
  flex-direction: column;
  gap: 4px;
  background: var(--el-fill-color-light);
  border-radius: 6px;
  padding: 8px 10px;
}
.maintain__label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.maintain__url {
  font-size: 13px;
  color: var(--el-color-primary);
  word-break: break-all;
}
.maintain__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.maintain__chip {
  font-size: 12px;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-light);
  border-radius: 999px;
  padding: 3px 10px;
}
.maintain__chip--warn {
  color: var(--el-color-warning);
}
.maintain__by {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.maintain__footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}
.maintain__btns {
  display: inline-flex;
  gap: 8px;
}

.maintain__row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.maintain__row-label {
  font-size: 13px;
  color: var(--el-text-color-regular);
  white-space: nowrap;
  padding-top: 2px;
}
.maintain__row-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}
.maintain__hint {
  font-size: 12px;
  font-style: normal;
  color: var(--el-text-color-secondary);
}
</style>
