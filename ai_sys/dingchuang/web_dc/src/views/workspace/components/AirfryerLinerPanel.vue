<template>
  <div class="cap-panel">
    <div class="cap-head">
      <div>
        <div class="cap-title">{{ title }}</div>
        <div class="cap-sub">分类「硅胶盘-空气炸锅」：站点 × 内胆容量(qt) × 单/双胆 → ASIN 数 + 月销量/月销售额/佣金/FBA费用（销售额为站点本地币种，费用取淡季 nonPeak 均值；双胆 ASIN 两个内胆各计一行；无数据显示 —）</div>
      </div>
    </div>

    <div class="cap-content">
      <div class="cap-content__head">
        <div class="cap-content__title">{{ selectionLabel }}</div>
        <div class="cap-head__actions">
          <ColumnSettingsPopover
            :columns="items"
            :sort-by="sortBy"
            :sort-order="sortOrder"
            @toggle="toggleColumn"
            @move="moveColumn"
            @reset="resetColumns"
            @sort-change="handleSortChange"
          />
          <el-button size="small" :loading="exporting" :disabled="filteredRows.length === 0" @click="handleExport">
            <el-icon><Download /></el-icon>导出 Excel
          </el-button>
        </div>
      </div>
      <div class="cap-stats">
        <div class="cap-stat">
          <span class="cap-stat__label">容量值个数</span>
          <span class="cap-stat__value">{{ stat.rows }}</span>
        </div>
        <div class="cap-stat">
          <span class="cap-stat__label">ASIN 总数</span>
          <span class="cap-stat__value">{{ stat.total }}</span>
        </div>
        <div class="cap-stat">
          <span class="cap-stat__label">已标注容量 ASIN</span>
          <span class="cap-stat__value is-ok">{{ stat.labeled }}</span>
        </div>
        <div class="cap-stat">
          <span class="cap-stat__label">未标注占比</span>
          <span class="cap-stat__value is-warn">{{ stat.unlabeledRate }}</span>
        </div>
        <div class="cap-stat">
          <el-tooltip content="有销售额数据 / 有费用采集数据的 ASIN 占比（基于卖家精灵快照与 FBA 费用采集）" placement="top">
            <span class="cap-stat__label">数据覆盖（销/费）</span>
          </el-tooltip>
          <span class="cap-stat__value">{{ coverage }}</span>
        </div>
        <div class="cap-stat">
          <el-tooltip content="有第二内胆容量（airfryer_qt2）的 ASIN 数，在规格弹窗手工维护；双胆 ASIN 会在两个容量行各计一次" placement="top">
            <span class="cap-stat__label">双胆 ASIN 数</span>
          </el-tooltip>
          <span class="cap-stat__value">{{ stat.dual }}</span>
        </div>
      </div>

      <el-table :data="filteredRows" size="small" class="cap-table" border height="100%">
        <el-table-column
          v-for="col in visibleItems"
          :key="col.key"
          :label="col.label"
          :width="meta(col.key).width"
          :min-width="meta(col.key).minWidth"
          :align="meta(col.key).align"
        >
          <template v-if="meta(col.key).tip" #header>
            <el-tooltip :content="meta(col.key).tip" placement="top">
              <span>{{ col.label }}</span>
            </el-tooltip>
          </template>
          <template #default="{ row }">
            <template v-if="col.key === 'site'">{{ row.country_cn }}（{{ row.market }}）</template>
            <span v-else-if="col.key === 'capacity'" :class="{ 'is-unlabeled': row.capacity_l === '未标注' }">{{ row.capacity_l }}</span>
            <span v-else-if="col.key === 'basket'" class="cap-basket" :class="row.basket_type === '双胆' ? 'is-dual' : 'is-single'">{{ row.basket_type }}</span>
            <el-link v-else-if="col.key === 'asin_count'" type="primary" :underline="false" class="cap-link" @click="openDialog(row)">{{ row.asin_count }}</el-link>
            <span v-else-if="col.key === 'sales_total'" :class="{ 'is-na': row.sales_total == null }">{{ fmtNum(row.sales_total, 0) }}</span>
            <span v-else-if="col.key === 'sales_qty_total'" :class="{ 'is-na': row.sales_qty_total == null }">{{ fmtNum(row.sales_qty_total, 0) }}</span>
            <span v-else-if="col.key === 'avg_referral'" :class="{ 'is-na': row.avg_referral == null }">{{ fmtNum(row.avg_referral) }}</span>
            <span v-else-if="col.key === 'avg_fulfillment'" :class="{ 'is-na': row.avg_fulfillment == null }">{{ fmtNum(row.avg_fulfillment) }}</span>
            <span v-else-if="col.key === 'avg_storage'" :class="{ 'is-na': row.avg_storage == null }">{{ fmtNum(row.avg_storage) }}</span>
            <span v-else-if="col.key === 'samples'" class="cap-sample">{{ row.sales_sample ?? 0 }} / {{ row.fee_sample ?? 0 }}</span>
          </template>
        </el-table-column>
      </el-table>
        <div class="cap-note">
          口径：数据源为分类「硅胶盘-空气炸锅」（品类ASIN库归类）；单胆 = 仅有内胆容量1；
          双胆 = 有第二内胆容量（规格弹窗手工维护），两个内胆容量各计一行。
          双胆 ASIN 会在两个容量行重复出现，跨行加总 ASIN 数/销售额/销量时需按 ASIN 去重；
          销售额跨站点不可加总（币种不同）。
        </div>
    </div>

    <!-- ASIN 清单弹窗：点击表格 ASIN 数弹出（站点+容量双重过滤，服务端分页） -->
    <el-dialog
      v-model="dialog.visible"
      :title="dialogTitle"
      :width="dialogWidth"
      :append-to-body="true"
      top="6vh"
      destroy-on-close
    >
      <div v-loading="dialog.loading" class="cap-dialog">
        <el-table :data="dialog.rows" size="small" border height="100%">
          <el-table-column label="图片" width="68">
            <template #default="{ row }">
              <el-image
                v-if="row.image_url"
                :src="row.image_url"
                :preview-src-list="[row.image_url]"
                preview-teleported
                fit="cover"
                class="cap-dialog__img"
              />
              <span v-else class="is-na">—</span>
            </template>
          </el-table-column>
          <el-table-column label="ASIN" width="125">
            <template #default="{ row }">
              <el-link
                v-if="row.amazon_url"
                :href="row.amazon_url"
                target="_blank"
                rel="noopener"
                type="primary"
                :underline="false"
              >
                {{ row.asin }}
              </el-link>
              <span v-else>{{ row.asin }}</span>
            </template>
          </el-table-column>
          <el-table-column label="标题" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">{{ row.title || '—' }}</template>
          </el-table-column>
          <el-table-column label="品牌" width="120" show-overflow-tooltip>
            <template #default="{ row }">{{ row.brand || '—' }}</template>
          </el-table-column>
          <el-table-column label="价格" width="96" align="right">
            <template #default="{ row }">
              <span v-if="row.price != null">{{ row.currency }} {{ row.price }}</span>
              <span v-else class="is-na">—</span>
            </template>
          </el-table-column>
          <el-table-column label="月销量" width="86" align="right">
            <template #default="{ row }">
              <span v-if="row.monthly_sales != null">{{ row.monthly_sales }}</span>
              <span v-else class="is-na">—</span>
            </template>
          </el-table-column>
          <el-table-column label="评分/评分数" width="110" align="right">
            <template #default="{ row }">
              <span v-if="row.rating != null">{{ row.rating }} / {{ row.rating_count ?? 0 }}</span>
              <span v-else class="is-na">—</span>
            </template>
          </el-table-column>
          <el-table-column label="小类BSR" width="90" align="right">
            <template #default="{ row }">
              <span v-if="row.category_small_bsr != null">{{ row.category_small_bsr }}</span>
              <span v-else class="is-na">—</span>
            </template>
          </el-table-column>
          <el-table-column label="容量（qt）" width="96">
            <template #default="{ row }">
              <span :class="{ 'is-unlabeled': row.capacity_note === '未标注' }">
                {{ row.capacity_note }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="112" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openCategory(row)">分类</el-button>
              <el-button link type="primary" size="small" @click="openSpec(row)">规格</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination
          v-model:current-page="dialog.page"
          :page-size="dialog.pageSize"
          :total="dialog.total"
          layout="total, prev, pager, next"
          small
          class="cap-dialog__pager"
          @current-change="loadAsins"
        />
      </div>
    </el-dialog>

    <!-- 分类弹窗：复用品类ASIN库同款接口（PATCH /sellersprite-products/{id}/category） -->
    <el-dialog
      v-model="catDialog.visible"
      title="设置产品分类"
      width="420px"
      :append-to-body="true"
    >
      <div class="cap-tip">
        {{ catDialog.asin }}（{{ catDialog.market }}）
      </div>
      <el-tree-select
        v-model="catDialog.value"
        :data="categoryTree"
        placeholder="选择子分类"
        clearable
        check-strictly
        :render-after-expand="false"
        style="width: 100%"
      />
      <div class="cap-hint">
        分类来自「新品开发 → 新品项目」，清除分类后该 ASIN 会从品类ASIN库和本统计中移除。
        父级只做汇总，商品请归到子分类。
      </div>
      <template #footer>
        <el-button @click="catDialog.visible = false">取消</el-button>
        <el-button :loading="catDialog.saving" @click="saveCategory(null, true)">清除分类</el-button>
        <el-button type="primary" :loading="catDialog.saving" @click="saveCategory(catDialog.value)">
          确定归类
        </el-button>
      </template>
    </el-dialog>

    <!-- 规格弹窗：复用品类ASIN库同款接口（PUT/DELETE /new-product-competitors/{market}/{asin}/spec） -->
    <el-dialog
      v-model="specDialog.visible"
      title="ASIN 规格（自维护）"
      width="600px"
      :append-to-body="true"
    >
      <div class="cap-tip">
        {{ specDialog.asin }}（{{ specDialog.market }}）· {{ specDialog.title || '无标题' }}
      </div>
      <div v-loading="specDialog.loading">
        <el-form label-width="118px" size="small">
          <el-form-item label="单产品长宽高">
            <div class="cap-spec__row">
              <el-input-number v-model="specForm.length_cm" :min="0" :controls="false" placeholder="长 cm" style="width: 90px" />
              <el-input-number v-model="specForm.width_cm" :min="0" :controls="false" placeholder="宽 cm" style="width: 90px" />
              <el-input-number v-model="specForm.height_cm" :min="0" :controls="false" placeholder="高 cm" style="width: 90px" />
              <span class="cap-spec__unit">cm</span>
            </div>
          </el-form-item>
          <el-form-item label="单产品重量">
            <div class="cap-spec__row">
              <el-input-number v-model="specForm.weight_g" :min="0" :controls="false" placeholder="重量" style="width: 120px" />
              <span class="cap-spec__unit">g</span>
            </div>
          </el-form-item>
          <el-form-item label="套装件数">
            <el-input-number v-model="specForm.qty_per_set" :min="1" :controls="false" placeholder="一套几个" style="width: 120px" />
          </el-form-item>
          <el-form-item label="内胆容量1">
            <div class="cap-spec__row">
              <el-input-number
                v-model="capacityInput"
                :min="0"
                :controls="false"
                :placeholder="specForm.capacity_unit === 'l' ? 'L' : 'qt'"
                style="width: 120px"
              />
              <el-radio-group v-model="specForm.capacity_unit" size="small" style="margin-left: 8px">
                <el-radio-button value="qt">qt</el-radio-button>
                <el-radio-button value="l">L</el-radio-button>
              </el-radio-group>
              <span v-if="specForm.airfryer_qt != null" class="cap-spec__convert">
                折算：{{ Number(specForm.airfryer_qt).toFixed(2) }} qt ＝
                {{ (Number(specForm.airfryer_qt) * LITRE_PER_QT).toFixed(2) }} L
              </span>
            </div>
          </el-form-item>
          <el-form-item label="内胆容量2">
            <div class="cap-spec__row">
              <el-input-number
                v-model="capacityInput2"
                :min="0"
                :controls="false"
                :placeholder="specForm.capacity_unit === 'l' ? 'L' : 'qt'"
                style="width: 120px"
              />
            </div>
          </el-form-item>
          <el-form-item label="容量原文">
            <el-input v-model="specForm.capacity_raw" placeholder="如 for 4 to 8 QT" clearable />
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model="specForm.remark" placeholder="备注" clearable />
          </el-form-item>
        </el-form>
        <div class="cap-spec-preview">
          <span>体积：{{ specPreview.volume }}</span>
          <span>体积重：{{ specPreview.volumetric }}</span>
          <span>整套重量：{{ specPreview.setWeight }}</span>
        </div>
      </div>
      <template #footer>
        <el-button @click="specDialog.visible = false">取消</el-button>
        <el-button :loading="specDialog.saving" @click="clearSpec">清除规格</el-button>
        <el-button type="primary" :loading="specDialog.saving" @click="saveSpec">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Download } from '@element-plus/icons-vue'
import { getFilterOptions, setProductCategory, type CategoryOption } from '@/api/toolData'
import {
  deleteCompetitorSpec,
  getCompetitorSpec,
  saveCompetitorSpec,
  type CompetitorSpecPayload,
} from '@/api/newProduct'
import {
  AIRFRYER_LINER_CATEGORY,
  fetchProductAsins,
  type AirfryerLinerRow,
  type ProductAsinRow,
} from '@/api/productAnalysis'
import { useColumnSettings, type SortPayload } from '@/composables/useColumnSettings'
import { datedFileName, exportToXlsx, type ExportNote } from '@/utils/analysisExport'
import ColumnSettingsPopover from './ColumnSettingsPopover.vue'

/**
 * 展示组件：数据与「区域/站点」选中范围由项目工作台三列布局传入
 * （区域/站点两级导航在 ProjectWorkspaceView 的列 3，本组件做统计卡 + 表格 + ASIN 弹窗）
 */
const props = defineProps<{
  /** 内胆统计数据（后端已按 区域 → 站点 → 容量 → 胆数 排序） */
  rows: AirfryerLinerRow[]
  /** 列 3 选中的区域名（空 = 全部） */
  selectedRegion?: string
  /** 列 3 选中的站点代码（空 = 未选站点） */
  selectedMarket?: string
  /** 当前选中的父级项目名（工作台联动入口传入），仅用于标题展示；数据是全局口径 */
  projectName?: string
}>()

const emit = defineEmits<{ 'data-changed': []; 'sort-change': [payload: SortPayload] }>()

const UNLABELED = '未标注'

/** 1 qt = 0.9463529 L：容量统一按 qt 落库，输入/展示时按所选单位换算（与品类ASIN库一致） */
const LITRE_PER_QT = 0.9463529

const title = computed(() =>
  props.projectName ? `${props.projectName} · 空气炸锅内胆分析` : '空气炸锅内胆分析',
)

const filteredRows = computed(() => {
  if (props.selectedMarket) {
    return props.rows.filter((row) => row.market === props.selectedMarket)
  }
  if (props.selectedRegion) {
    return props.rows.filter((row) => row.region_name === props.selectedRegion)
  }
  return props.rows
})

const selectionLabel = computed(() => {
  if (props.selectedMarket) {
    const row = props.rows.find((item) => item.market === props.selectedMarket)
    const region = row?.region_name ?? props.selectedRegion
    return `${region} · ${row?.country_cn ?? ''}（${props.selectedMarket}）`
  }
  if (props.selectedRegion) return props.selectedRegion
  return '全部区域'
})

const stat = computed(() => {
  const list = filteredRows.value
  const total = list.reduce((sum, row) => sum + Number(row.asin_count), 0)
  const labeled = list
    .filter((row) => row.capacity_l !== UNLABELED)
    .reduce((sum, row) => sum + Number(row.asin_count), 0)
  const rate = total ? ((total - labeled) / total) * 100 : 0
  return {
    rows: list.length,
    total,
    labeled,
    unlabeledRate: `${rate.toFixed(1)}%`,
    /** 双胆 ASIN 数（同一双胆 ASIN 在两个容量行各计一次，此处不去重，仅看体量） */
    dual: list
      .filter((row) => row.basket_type === '双胆')
      .reduce((sum, row) => sum + Number(row.asin_count), 0),
  }
})

/** 数据覆盖：销售额样本 / 费用样本 占当前范围 ASIN 总数的比例 */
const coverage = computed(() => {
  const list = filteredRows.value
  const total = list.reduce((sum, row) => sum + Number(row.asin_count), 0)
  const pct = (n: number) => (total ? `${((n / total) * 100).toFixed(0)}%` : '0%')
  const sales = list.reduce((sum, row) => sum + Number(row.sales_sample ?? 0), 0)
  const fee = list.reduce((sum, row) => sum + Number(row.fee_sample ?? 0), 0)
  return `${pct(sales)} / ${pct(fee)}`
})

// ---------- 列设置：显隐 + 顺序拖拽 + 排序依据（共用 composable） ----------
interface ColumnMeta {
  key: string
  label: string
  width?: string
  minWidth?: string
  align?: 'right' | 'left' | 'center'
  tip?: string
}

/** 全部列（含站点、ASIN 数）统一参与显隐与拖拽；顺序即默认展示顺序 */
const COLUMN_DEFS: ColumnMeta[] = [
  { key: 'site', label: '站点', minWidth: '150' },
  { key: 'capacity', label: '容量（qt）', width: '105' },
  { key: 'basket', label: '胆数', width: '82' },
  { key: 'asin_count', label: 'ASIN 数', width: '90', align: 'right' },
  {
    key: 'sales_total',
    label: '月销售额合计',
    width: '150',
    align: 'right',
    tip: '卖家精灵月销售额（monthly_revenue）合计，站点本地币种——跨站点不可加总',
  },
  {
    key: 'sales_qty_total',
    label: '月销量合计',
    width: '110',
    align: 'right',
    tip: '卖家精灵月销量（monthly_sales）合计，与月销售额同源同口径',
  },
  {
    key: 'avg_referral',
    label: '平均佣金',
    width: '100',
    align: 'right',
    tip: '淡季（nonPeak 1-9月）平均佣金 referral，来自 FBA 费用采集',
  },
  {
    key: 'avg_fulfillment',
    label: '平均配送费',
    width: '110',
    align: 'right',
    tip: '淡季平均 FBA 配送费 fulfillment，来自 FBA 费用采集',
  },
  {
    key: 'avg_storage',
    label: '平均仓储费',
    width: '95',
    align: 'right',
    tip: '淡季平均仓储费 storage，来自 FBA 费用采集',
  },
  {
    key: 'samples',
    label: '样本（销/费）',
    width: '110',
    align: 'right',
    tip: '该容量+胆数行有数据的 ASIN 数：销售额样本 / 费用样本',
  },
]
const columnMeta = Object.fromEntries(COLUMN_DEFS.map((col) => [col.key, col])) as Record<
  string,
  ColumnMeta
>

const {
  items,
  visibleItems,
  sortBy,
  sortOrder,
  toggleColumn,
  moveColumn,
  resetColumns: resetColumnSettings,
  setSort,
} = useColumnSettings({
  storageKey: 'airfryer-liner-columns-v2',
  columns: COLUMN_DEFS.map(({ key, label }) => ({ key, label })),
  onSortChange: (payload) => emit('sort-change', payload),
})

// 供模板取 width/align/tip（visibleItems 只带 key/label/visible）
function meta(key: string): ColumnMeta {
  return columnMeta[key]
}

function handleSortChange(by: string | null, order: 'asc' | 'desc') {
  setSort(by, order)
}

function resetColumns() {
  resetColumnSettings()
}

// ---------- 导出 Excel（所见即所得：当前筛选/排序/列显隐与顺序） ----------
const exporting = ref(false)

function buildExportNotes(): ExportNote[] {
  const notes: ExportNote[] = COLUMN_DEFS.filter((col) => col.tip).map((col) => ({
    label: col.label,
    text: col.tip as string,
  }))
  notes.push({
    label: '数据范围',
    text: '本表为当前站点组/站点筛选后的结果，排序与页面一致。数据源为分类「硅胶盘-空气炸锅」（品类ASIN库归类）。',
  })
  notes.push({
    label: '内胆口径',
    text: '单胆 = 仅有内胆容量1；双胆 = 有第二内胆容量（规格弹窗手工维护），两个内胆容量各计一行。双胆 ASIN 会在两个容量行重复出现，跨行加总 ASIN 数/销售额/销量时需按 ASIN 去重。容量单位为 qt。',
  })
  notes.push({
    label: '金额/费用',
    text: '月销售额为站点本地币种，跨站点不可加总；佣金/配送费/仓储费取淡季（nonPeak 1-9月）均值，来自 FBA 费用采集。无数据显示 —。',
  })
  return notes
}

function handleExport() {
  if (exporting.value || filteredRows.value.length === 0) return
  exporting.value = true
  try {
    // 单元格取值与表格模板逐列对齐
    const getCell = (row: AirfryerLinerRow, key: string): number | string | null => {
      switch (key) {
        case 'site':
          return `${row.country_cn}（${row.market}）`
        case 'capacity':
          return row.capacity_l
        case 'basket':
          return row.basket_type
        case 'asin_count':
          return row.asin_count
        case 'sales_total':
        case 'sales_qty_total':
        case 'avg_referral':
        case 'avg_fulfillment':
        case 'avg_storage': {
          const value = row[key as 'sales_total' | 'sales_qty_total' | 'avg_referral' | 'avg_fulfillment' | 'avg_storage']
          return value == null ? '—' : value
        }
        case 'samples':
          return `${row.sales_sample ?? 0} / ${row.fee_sample ?? 0}`
        default:
          return ''
      }
    }

    exportToXlsx<AirfryerLinerRow>({
      rows: filteredRows.value,
      columns: visibleItems.value.map((col) => ({
        key: col.key,
        label: col.label,
        width: col.key === 'site' ? 22 : col.key === 'samples' ? 16 : 14,
      })),
      getCell,
      sheetName: '内胆分析',
      title: `${selectionLabel.value}｜空气炸锅内胆分析`,
      fileName: datedFileName(`空气炸锅内胆分析_${props.projectName ?? ''}`.replace(/[\\/:*?"<>|]/g, '_')),
      notes: buildExportNotes(),
    })
    ElMessage.success(`已导出 ${filteredRows.value.length} 行`)
  } catch (error) {
    console.error(error)
    ElMessage.error('导出失败，请重试')
  } finally {
    exporting.value = false
  }
}

// 已持久化的排序在组件挂载时回抛给父组件，保证 UI 与数据一致
onMounted(() => {
  if (sortBy.value) {
    emit('sort-change', { sortBy: sortBy.value, sortOrder: sortOrder.value })
  }
})

/** 数值格式化：null → '—'，千分位，最多 digits 位小数 */
function fmtNum(value: number | null | undefined, digits = 2) {
  if (value == null) return '—'
  return Number(value).toLocaleString('zh-CN', {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  })
}

// ---------- ASIN 清单弹窗 ----------
// 手机端全屏，桌面居中宽弹窗（列参考品类ASIN库）
const dialogWidth = window.innerWidth <= 768 ? '100%' : '1200px'

const dialog = reactive({
  visible: false,
  market: '',
  country: '',
  capacity: '',
  basket: '' as '单胆' | '双胆' | '',
  loading: false,
  rows: [] as ProductAsinRow[],
  total: 0,
  page: 1,
  pageSize: 20,
})

const dialogTitle = computed(() => {
  const basketText = dialog.basket ? ` · ${dialog.basket}` : ''
  return `${dialog.country}（${dialog.market}）· 容量 ${dialog.capacity}${basketText} · ASIN 清单`
})

function openDialog(row: AirfryerLinerRow) {
  dialog.market = row.market
  dialog.country = row.country_cn
  dialog.capacity = row.capacity_l
  dialog.basket = row.basket_type
  dialog.page = 1
  dialog.rows = []
  dialog.total = 0
  dialog.visible = true
  loadAsins()
}

/** 胆数中文 → 接口参数：单胆=single（容量2为空）/ 双胆=dual（容量2有值，容量匹配 qt1 或 qt2） */
function basketParam(basket: '单胆' | '双胆' | ''): 'single' | 'dual' | undefined {
  if (basket === '单胆') return 'single'
  if (basket === '双胆') return 'dual'
  return undefined
}

async function loadAsins() {
  dialog.loading = true
  try {
    const data = await fetchProductAsins({
      market: dialog.market,
      capacity: dialog.capacity,
      basket: basketParam(dialog.basket),
      category: AIRFRYER_LINER_CATEGORY,
      page: dialog.page,
      page_size: dialog.pageSize,
    })
    dialog.rows = data.rows
    dialog.total = data.total
  } catch {
    ElMessage.error('ASIN 清单加载失败')
  } finally {
    dialog.loading = false
  }
}

// ---------- 分类弹窗 ----------
const catDialog = reactive({
  visible: false,
  id: 0,
  asin: '',
  market: '',
  value: null as number | null,
  saving: false,
})

const categoryOptions = ref<CategoryOption[]>([])
const categoryOptionsLoaded = ref(false)

/** 分类树：父级只做分组、不可选，ASIN 必须归到具体子分类（同品类ASIN库口径） */
const categoryTree = computed(() => {
  const all = categoryOptions.value
  const ids = new Set(all.map((item) => item.id))
  const roots = all.filter((item) => !item.parent_id || !ids.has(item.parent_id))
  return roots.map((root) => {
    const children = all.filter((item) => item.parent_id === root.id)
    return {
      value: root.id,
      label: children.length ? `${root.name}（父级，仅汇总）` : root.name,
      disabled: children.length > 0,
      children: children.length
        ? children.map((child) => ({ value: child.id, label: child.name }))
        : undefined,
    }
  })
})

async function ensureCategoryOptions() {
  if (categoryOptionsLoaded.value) return
  try {
    const options = await getFilterOptions()
    categoryOptions.value = options.categories
    categoryOptionsLoaded.value = true
  } catch {
    ElMessage.error('产品分类加载失败')
  }
}

function openCategory(row: ProductAsinRow) {
  catDialog.id = row.id
  catDialog.asin = row.asin
  catDialog.market = row.market
  catDialog.value = null
  catDialog.visible = true
  ensureCategoryOptions()
}

/** categoryId 为 null 且 clearing 时表示清除分类；确定归类未选择时警告 */
async function saveCategory(categoryId: number | null, clearing = false) {
  if (!clearing && categoryId == null) {
    ElMessage.warning('请先选择产品分类')
    return
  }
  catDialog.saving = true
  try {
    const res = await setProductCategory(catDialog.id, categoryId)
    if (res.category_id) {
      ElMessage.success(`已归入「${res.category_name}」`)
    } else {
      ElMessage.success('已清除分类，该 ASIN 已移出品类ASIN库')
    }
    catDialog.visible = false
    await loadAsins()
    emit('data-changed')
  } catch {
    ElMessage.error('分类保存失败')
  } finally {
    catDialog.saving = false
  }
}

// ---------- 规格弹窗 ----------
const specDialog = reactive({
  visible: false,
  market: '',
  asin: '',
  title: '',
  loading: false,
  saving: false,
  /** 打开时的原始容量值与来源：值没改动就沿用原来源，避免把自动提取误标成手工 */
  originQt: null as number | null,
  originSource: null as string | null,
})

const specForm = reactive({
  length_cm: undefined as number | undefined,
  width_cm: undefined as number | undefined,
  height_cm: undefined as number | undefined,
  weight_g: undefined as number | undefined,
  qty_per_set: undefined as number | undefined,
  airfryer_qt: undefined as number | undefined,
  airfryer_qt2: undefined as number | undefined,
  capacity_unit: 'qt' as 'qt' | 'l',
  capacity_raw: '',
  remark: '',
})

/** 数字 / 字符串 / null → 表单可用的 number | undefined */
function toNum(value: number | string | null | undefined): number | undefined {
  if (value === null || value === undefined || value === '') return undefined
  const n = Number(value)
  return Number.isFinite(n) ? n : undefined
}

function round2(value: number): number {
  return Math.round(value * 100) / 100
}

/** 容量输入框：按当前单位显示，写回时统一折成 qt（切单位只改显示，不动基准值） */
const capacityInput = computed<number | undefined>({
  get() {
    const qt = specForm.airfryer_qt
    if (qt == null) return undefined
    return round2(specForm.capacity_unit === 'l' ? qt * LITRE_PER_QT : qt)
  },
  set(value) {
    if (value == null) {
      specForm.airfryer_qt = undefined
      return
    }
    specForm.airfryer_qt = round2(specForm.capacity_unit === 'l' ? value / LITRE_PER_QT : value)
  },
})

/** 内胆容量2 输入框：单位与容量1 共用同一个选择，写回时统一折成 qt */
const capacityInput2 = computed<number | undefined>({
  get() {
    const qt = specForm.airfryer_qt2
    if (qt == null) return undefined
    return round2(specForm.capacity_unit === 'l' ? qt * LITRE_PER_QT : qt)
  },
  set(value) {
    if (value == null) {
      specForm.airfryer_qt2 = undefined
      return
    }
    specForm.airfryer_qt2 = round2(specForm.capacity_unit === 'l' ? value / LITRE_PER_QT : value)
  },
})

/** 弹窗底部实时派生：体积 / 体积重（÷6000）/ 整套重量 */
const specPreview = computed(() => {
  const { length_cm: l, width_cm: w, height_cm: h, weight_g: g, qty_per_set: q } = specForm
  const sizeReady = l != null && w != null && h != null
  const volume = sizeReady ? l * w * h : null
  const setWeight = g != null && q ? g * q : null
  return {
    volume: volume != null ? `${volume.toFixed(2)} cm³` : '—',
    volumetric: volume != null ? `${(volume / 6000).toFixed(3)} kg` : '—',
    setWeight: setWeight != null ? `${round2(setWeight)} g` : '—',
  }
})

async function openSpec(row: ProductAsinRow) {
  specDialog.market = row.market
  specDialog.asin = row.asin
  specDialog.title = row.title || ''
  specDialog.visible = true
  specDialog.loading = true
  try {
    const spec = await getCompetitorSpec(row.market, row.asin)
    specForm.length_cm = toNum(spec?.length_cm)
    specForm.width_cm = toNum(spec?.width_cm)
    specForm.height_cm = toNum(spec?.height_cm)
    specForm.weight_g = toNum(spec?.weight_g)
    specForm.qty_per_set = toNum(spec?.qty_per_set)
    specForm.airfryer_qt = toNum(spec?.airfryer_qt)
    specForm.airfryer_qt2 = toNum(spec?.airfryer_qt2)
    specForm.capacity_unit = spec?.capacity_unit === 'l' ? 'l' : 'qt'
    specForm.capacity_raw = spec?.capacity_raw || ''
    specDialog.originSource = spec?.capacity_source ?? null
    specDialog.originQt = specForm.airfryer_qt ?? null
    specForm.remark = spec?.remark || ''
  } catch {
    ElMessage.error('规格详情加载失败')
    specDialog.visible = false
  } finally {
    specDialog.loading = false
  }
}

async function saveSpec() {
  specDialog.saving = true
  try {
    const qt = specForm.airfryer_qt ?? null
    // 值没改动就沿用原来源，避免把自动提取误标成手工
    const untouched = qt === specDialog.originQt && specDialog.originSource
    const source = qt == null ? null : untouched ? specDialog.originSource : 'manual'
    const payload: CompetitorSpecPayload = {
      length_cm: specForm.length_cm ?? null,
      width_cm: specForm.width_cm ?? null,
      height_cm: specForm.height_cm ?? null,
      weight_g: specForm.weight_g ?? null,
      qty_per_set: specForm.qty_per_set ?? null,
      airfryer_qt: qt,
      airfryer_qt2: specForm.airfryer_qt2 ?? null,
      capacity_unit:
        qt == null && specForm.airfryer_qt2 == null ? null : specForm.capacity_unit,
      capacity_raw: specForm.capacity_raw.trim() || null,
      capacity_source: source,
      remark: specForm.remark.trim() || null,
    }
    await saveCompetitorSpec(specDialog.market, specDialog.asin, payload)
    ElMessage.success('规格已保存')
    specDialog.visible = false
    await loadAsins()
    emit('data-changed')
  } catch {
    ElMessage.error('规格保存失败')
  } finally {
    specDialog.saving = false
  }
}

async function clearSpec() {
  try {
    await ElMessageBox.confirm(
      `确定清除 ${specDialog.asin} 的规格？长宽高、重量、套装件数会一起删除。`,
      '清除规格',
      { type: 'warning', confirmButtonText: '清除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  specDialog.saving = true
  try {
    await deleteCompetitorSpec(specDialog.market, specDialog.asin)
    ElMessage.success('规格已清除')
    specDialog.visible = false
    await loadAsins()
    emit('data-changed')
  } catch {
    ElMessage.error('规格清除失败')
  } finally {
    specDialog.saving = false
  }
}
</script>

<style scoped>
.cap-panel {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

.cap-head {
  margin-bottom: 12px;
}

.cap-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.cap-sub {
  margin-top: 2px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.cap-content {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.cap-content__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.cap-head__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.cap-content__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

/* 列设置浮层 */
.cap-colset__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.cap-colset__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.cap-colset__note {
  margin-top: 8px;
  padding-top: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
  border-top: 1px solid var(--el-border-color-lighter);
}

.cap-stats {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 10px;
}

.cap-stat {
  padding: 8px 12px;
  background: var(--el-fill-color-light);
  border-radius: 4px;
}

.cap-stat__label {
  display: block;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.cap-stat__value {
  display: block;
  margin-top: 2px;
  font-size: 20px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.cap-stat__value.is-ok {
  color: var(--el-color-success);
}

.cap-stat__value.is-warn {
  color: var(--el-color-warning);
}

/* 表格占满面板宽度 */
.cap-table {
  flex: 1;
  min-height: 0;
  max-width: none;
}

.is-unlabeled {
  color: var(--el-text-color-secondary);
}

.cap-link {
  font-size: 12px;
  vertical-align: top;
}

/* 弹窗内部：表格 + 分页 */
.cap-dialog {
  display: flex;
  flex-direction: column;
  height: 70vh;
}

.cap-dialog :deep(.el-table) {
  flex: 1;
}

.cap-dialog__img {
  width: 48px;
  height: 48px;
  border-radius: 4px;
}

.cap-dialog__pager {
  margin-top: 10px;
  justify-content: center;
}

.is-na {
  color: var(--el-text-color-secondary);
}

.cap-sample {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

/* 胆数标签 */
.cap-basket {
  display: inline-block;
  padding: 0 7px;
  font-size: 11px;
  line-height: 18px;
  border-radius: 3px;
}

.cap-basket.is-single {
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}

.cap-basket.is-dual {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

/* 表格下方口径说明 */
.cap-note {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

/* 分类/规格弹窗公共提示 */
.cap-tip {
  margin-bottom: 10px;
  font-size: 13px;
  color: var(--el-text-color-primary);
  word-break: break-all;
}

.cap-hint {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
}

.cap-spec__row {
  display: flex;
  gap: 6px;
  align-items: center;
  flex-wrap: wrap;
}

.cap-spec__unit {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.cap-spec__convert {
  font-size: 12px;
  color: var(--el-color-primary);
}

.cap-spec-preview {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  padding: 8px 12px;
  margin-top: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
  border-radius: 4px;
}

/* --- 手机端：统计卡两列、表格占满 --- */
@media (max-width: 768px) {
  .cap-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .cap-stat__value {
    font-size: 16px;
  }

  .cap-table {
    max-width: 100%;
  }
}
</style>
