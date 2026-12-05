<template>
  <el-dialog
    :model-value="modelValue"
    title="货盘产品 · 从 PDF 批量导入"
    width="1120px"
    top="3vh"
    :close-on-click-modal="false"
    @update:model-value="close"
  >
    <el-alert type="info" :closable="false" show-icon>
      <template #title>
        选供应商 → <b>指定销售国家</b> → 选产品文件夹（自动进最末 <code>file</code> 目录读 PDF）→ 解析 → 勾选入库。
      </template>
      <template #description>
        系列从路径自动识别、可在分组标题上改（点确认生效）；编码 = 颜色文件夹名（幂等键，按它 upsert，
        重复导入只更新不新增）。销售国家由你在第 1 步指定（PDF 里没有，不参与解析），整批带入、逐行可改。读取不到的字段留空写 NULL、不阻断；整体结构不符才报错，可一键复制提示词。
      </template>
    </el-alert>

    <!-- 1. 选供应商 -->
    <div class="sec">
      <div class="sec-title"><span class="step">1</span>选择货盘供应商 + 指定销售国家（整批共用）</div>
      <div class="import-base">
        <el-select v-model="supplierId" placeholder="请选择供应商" style="width: 320px" filterable>
          <el-option v-for="s in hpSuppliers" :key="s.id" :label="s.name" :value="s.id" />
        </el-select>
        <span v-if="supplierId" class="supplier-badge">当前供应商：{{ supplierName }}</span>
        <el-select v-model="salesCountry" placeholder="请选择销售国家" style="width: 170px" @change="applySalesCountryToRows">
          <el-option v-for="c in SALES_COUNTRIES" :key="c" :label="c" :value="c" />
        </el-select>
        <span class="country-badge">本次入库：{{ salesCountry || '未指定' }}<template v-if="parseOut"> · {{ parseOut.ok }} 条</template></span>
      </div>
      <div class="tip">销售国家必填，不从 PDF 解析；选定后整批带入，下面每行仍可单独改。</div>
    </div>

    <!-- 2. 选文件夹 -->
    <div class="sec">
      <div class="sec-title"><span class="step">2</span>选择产品文件夹（自动读取每个文件夹最末 file 目录里的 PDF）</div>
      <el-upload
        :auto-upload="false"
        multiple
        :directory="directoryMode"
        accept=".pdf,application/pdf"
        :file-list="fileList"
        :show-file-list="false"
        :on-change="onFileChange"
        :on-remove="onFileRemove"
      >
        <el-button type="primary" :loading="parsing">选择 PDF / 文件夹</el-button>
        <template #tip>
          <div class="tip">
            路径规则：<code>型号（产品价+运费）\同款\颜色款式\file\唯一PDF.pdf</code>。
            可直接多选 PDF，或点「选择文件夹」按目录选（自动解析层级）。单文件 ≤10MB，单批 ≤50 个。
          </div>
        </template>
      </el-upload>
      <div class="dir-switch">
        <el-checkbox v-model="directoryMode" @change="fileList = []; manifest = []">
          按文件夹选择（推荐，自动解析路径里的型号 / 采购价 / 运费 / 颜色）
        </el-checkbox>
      </div>

      <div v-if="manifest.length" class="manifest">
        <div class="manifest-bar">
          共 <b>{{ manifest.length }}</b> 个文件，识别到 <b>{{ groupNames.length }}</b> 个系列。
          <el-button link type="primary" @click="toggleAllFolders(true)">全选</el-button>
          <el-button link @click="toggleAllFolders(false)">全不选</el-button>
        </div>
        <div v-for="g in groupedManifest" :key="g.name" class="grp">
          <div class="grp-hd">
            <el-input
              v-model="g.draft"
              size="small"
              class="grp-input"
              :title="'直接改系列名，点确认后生效'"
              @input="onDraftGroup(g)"
            />
            <span class="grp-count">{{ g.items.length }} 个颜色</span>
            <el-button
              v-if="g.draft.trim() && g.draft.trim() !== g.name"
              type="primary"
              size="small"
              @click="confirmGroup(g)"
            >确认</el-button>
            <el-button
              v-if="g.draft.trim() && g.draft.trim() !== g.name"
              size="small"
              @click="g.draft = g.name"
            >撤销</el-button>
            <el-button size="small" @click="toggleGroup(g)">
              {{ g.items.every(i => i.checked) ? '取消本组' : '全选本组' }}
            </el-button>
          </div>
          <div v-for="it in g.items" :key="it.key" class="folder-row">
            <el-checkbox v-model="it.checked" />
            <span class="folder-path">{{ it.folderPath }}/file/{{ it.file.name }}</span>
            <el-tag size="small" type="info">编码 {{ it.code }}</el-tag>
            <el-tag size="small">价 {{ it.purchasePrice ?? '—' }}</el-tag>
            <el-tag size="small">运 {{ it.freight ?? '—' }}</el-tag>
            <el-tag size="small" type="warning">USD</el-tag>
            <el-button link type="danger" size="small" @click="removeManifest(it)">移除</el-button>
          </div>
        </div>
      </div>

      <div class="parse-actions">
        <el-button
          type="primary"
          :loading="parsing"
          :disabled="!supplierId || !manifest.some(i => i.checked)"
          @click="doParse"
        >开始批量解析</el-button>
        <el-button v-if="parseOut" @click="clearResults">清除结果</el-button>
      </div>
    </div>

    <!-- 3. 结果 -->
    <div v-if="parseOut" class="sec">
      <div class="sec-title">
        <span class="step">3</span>{{ supplierName }} · 解析结果（统一列表，勾选你要入库的行）
      </div>
      <div class="stats">
        <el-tag>读取 {{ parseOut.total }}</el-tag>
        <el-tag type="success">可入库 {{ parseOut.ok }}</el-tag>
        <el-tag type="danger">失败 {{ parseOut.failed }}</el-tag>
        <el-tag type="warning">含空值 {{ blankRows }}</el-tag>
      </div>
      <div class="filterbar">
        <el-radio-group v-model="filter" size="small">
          <el-radio-button value="all">全部</el-radio-button>
          <el-radio-button value="ok">可入库</el-radio-button>
          <el-radio-button value="error">解析失败</el-radio-button>
          <el-radio-button value="issue">有问题字段</el-radio-button>
        </el-radio-group>
        <el-button size="small" @click="selectAllOk(true)">全选可入库</el-button>
        <el-button size="small" @click="selectAllOk(false)">全不选</el-button>
        <el-button size="small" @click="copyAllFailed">复制全部失败项提示词</el-button>
      </div>

      <el-table :data="filteredItems" border size="small" max-height="420" row-key="filename">
        <el-table-column width="46">
          <template #default="{ row }">
            <el-checkbox
              v-if="row.status === 'ok'"
              :model-value="row.ingest !== false"
              @change="(v: boolean) => { row.ingest = v }"
            />
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="#" width="42">
          <template #default="{ row }">{{ row.idx }}</template>
        </el-table-column>
        <el-table-column label="系列" width="90">
          <template #default="{ row }"><el-tag size="small">{{ row.series }}</el-tag></template>
        </el-table-column>
        <el-table-column label="颜色 / PDF" width="190">
          <template #default="{ row }">
            <b>{{ row.code }}</b>
            <div class="sub">{{ row.filename }}</div>
            <div class="sub price">采购价 {{ row.purchase_price ?? '—' }} · 运费 {{ row.freight ?? '—' }} USD</div>
          </template>
        </el-table-column>
        <el-table-column label="状态 / 动作" width="110">
          <template #default="{ row }">
            <el-tag v-if="row.status === 'ok'" type="success" size="small">
              {{ row.exists_in_db ? '更新' : '新增' }}
            </el-tag>
            <el-tag v-else type="danger" size="small">解析失败</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="销售国家" width="130">
          <template #default="{ row }">
            <el-select v-model="row.sales_country" size="small" style="width: 110px">
              <el-option v-for="c in SALES_COUNTRIES" :key="c" :label="c" :value="c" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="命中规则" width="150">
          <template #default="{ row }">
            <el-tag v-if="row.rule_name" size="small" type="warning">{{ row.rule_name }}</el-tag>
            <span v-else class="sub">—</span>
          </template>
        </el-table-column>
        <el-table-column label="摘要 / 错误" min-width="300">
          <template #default="{ row }">
            <template v-if="row.status === 'ok'">
              长 {{ row.fields.product_size_length_cm ?? '—' }}cm ·
              净重 {{ row.fields.net_weight_kg ?? '—' }}KG ·
              承重 {{ row.fields.load_capacity_lbs ?? '—' }}LBS
              <div v-if="row.blanks.length" class="sub blank">⚠ 留空：{{ row.blanks.join('、') }}</div>
            </template>
            <template v-else>
              <span class="err-code">{{ row.error_code }}</span> {{ row.human_text }}
            </template>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'ok'" link type="primary" size="small" @click="toggleExpand(row)">
              {{ expanded[row.filename] ? '收起' : '展开' }}
            </el-button>
            <el-button link size="small" @click="copyRowPrompt(row)">复制本行提示词</el-button>
            <div class="row-ops">
              <el-select
                v-if="row.status === 'ok'"
                v-model="switchRule[row.filename]"
                placeholder="切换规则重解析"
                size="small"
                style="width: 118px"
              >
                <el-option v-for="o in ruleOptions" :key="o.rule_key" :label="o.rule_name" :value="o.rule_key" />
              </el-select>
              <el-button
                v-if="row.status === 'ok' && switchRule[row.filename]"
                link type="warning" size="small"
                :loading="parsing"
                @click="reparseRow(row)"
              >重解析</el-button>
              <el-button link size="small" :loading="sampling" @click="copySample(row)">复制格式样本</el-button>
            </div>
          </template>
        </el-table-column>
        <template #expand="scope">
          <div v-if="expanded[scope.row.filename] && scope.row.status === 'ok'" class="edit-panel">
            <div class="edit-group-title">系列（自动识别，可改，改后按新系列分组）/ 编码（幂等键）/ 名称 / 采购价 / 运费 / 币种 / 销售国家</div>
            <div class="edit-grid">
              <div class="fld"><label>系列 series</label>
                <el-input v-model="scope.row.series" size="small" @change="applyRowSeries(scope.row)" />
              </div>
              <div class="fld"><label>编码 code <b class="warn" v-if="!scope.row.code">缺失</b></label>
                <el-input v-model="scope.row.code" size="small" :class="{ blank: !scope.row.code }" />
              </div>
              <div class="fld"><label>名称</label>
                <el-input v-model="scope.row.name" size="small" />
              </div>
              <div class="fld"><label>采购价</label>
                <el-input v-model="scope.row.purchase_price" size="small" />
              </div>
              <div class="fld"><label>运费</label>
                <el-input v-model="scope.row.freight" size="small" />
              </div>
              <div class="fld"><label>结算币种</label>
                <el-select v-model="scope.row.currency" size="small" style="width:100%">
                  <el-option label="USD 美金" value="USD" />
                  <el-option label="CNY 人民币" value="CNY" />
                  <el-option label="EUR 欧元" value="EUR" />
                </el-select>
              </div>
              <div class="fld"><label>销售国家</label>
                <el-select v-model="scope.row.sales_country" size="small" style="width:100%">
                  <el-option v-for="c in SALES_COUNTRIES" :key="c" :label="c" :value="c" />
                </el-select>
              </div>
            </div>

            <div v-for="grp in FIELD_GROUPS" :key="grp.title" class="edit-group">
              <div class="edit-group-title">{{ grp.title }} <span class="hint">每格旁可单独复制此字段提示词</span></div>
              <div class="edit-grid">
                <div v-for="f in grp.fields" :key="f.key" class="fld" :class="{ hasblank: isBlank(scope.row.fields[f.key]) }">
                  <label>{{ f.label }}
                    <el-button link size="small" class="fixbtn" @click="copyFieldPrompt(scope.row, f)">复制此字段</el-button>
                  </label>
                  <el-input
                    v-model="scope.row.fields[f.key]"
                    size="small"
                    :class="{ blank: isBlank(scope.row.fields[f.key]) }"
                    :placeholder="isBlank(scope.row.fields[f.key]) ? '未识别，可留空' : ''"
                  />
                </div>
              </div>
            </div>
          </div>
        </template>
      </el-table>
    </div>

    <template #footer>
      <span v-if="parseOut" class="footer-note">
        已选 {{ selectedCount }} 条（新增 {{ selectedCreated }} / 更新 {{ selectedUpdated }}）
      </span>
      <el-button @click="close(false)">取消</el-button>
      <el-button
        type="primary"
        :loading="ingesting"
        :disabled="!selectedCount"
        @click="doIngest"
      >确认入库已选 {{ selectedCount }} 条</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, type UploadFile } from 'element-plus'
import { copyText } from '@/utils/diagnostic'
import { listSuppliers, type Supplier } from '@/api/purchase'
import {
  parseProductHpPdfBatch,
  ingestProductHpPdfBatch,
  listPdfRuleOptions,
  buildPdfSample,
  SALES_COUNTRIES,
  type PdfParseItem,
  type PdfIngestRow,
  type PdfRuleOption,
} from '@/api/productHp'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [v: boolean]; imported: [] }>()

interface ManifestItem {
  key: string
  file: File
  folderPath: string
  series: string
  code: string
  purchasePrice: number | string | null
  freight: number | string | null
  checked: boolean
}
interface Group { name: string; draft: string; items: ManifestItem[] }
type ViewItem = PdfParseItem & { idx: number; ingest?: boolean; name?: string; raw?: string; sales_country?: string | null }

const FIELD_GROUPS = [
  { title: '产品尺寸（长宽高 × cm/inch）', fields: [
    { key: 'product_size_length_cm', label: '长·cm' }, { key: 'product_size_length_inch', label: '长·inch' },
    { key: 'product_size_width_cm', label: '宽·cm' }, { key: 'product_size_width_inch', label: '宽·inch' },
    { key: 'product_size_height_cm', label: '高·cm' }, { key: 'product_size_height_inch', label: '高·inch' },
  ]},
  { title: '包装尺寸（长宽高 × cm/inch）', fields: [
    { key: 'package_size_length_cm', label: '长·cm' }, { key: 'package_size_length_inch', label: '长·inch' },
    { key: 'package_size_width_cm', label: '宽·cm' }, { key: 'package_size_width_inch', label: '宽·inch' },
    { key: 'package_size_height_cm', label: '高·cm' }, { key: 'package_size_height_inch', label: '高·inch' },
  ]},
  { title: '净重 / 毛重 / 承重（KG + LBS）', fields: [
    { key: 'net_weight_kg', label: '净重·KG' }, { key: 'net_weight_lbs', label: '净重·LBS' },
    { key: 'gross_weight_kg', label: '毛重·KG' }, { key: 'gross_weight_lbs', label: '毛重·LBS' },
    { key: 'load_capacity_kg', label: '承重·KG' }, { key: 'load_capacity_lbs', label: '承重·LBS' },
  ]},
]

const supplierId = ref<number | null>(null)
const salesCountry = ref<string>('美国')
const suppliers = ref<Supplier[]>([])
const hpSuppliers = computed(() => suppliers.value.filter(s => (s as any).is_active !== false && String((s as any).types ?? '').split(',').includes('hp')))
const supplierName = computed(() => suppliers.value.find(s => s.id === supplierId.value)?.name ?? '未选择')

const directoryMode = ref(true)
const fileList = ref<UploadFile[]>([])
const manifest = ref<ManifestItem[]>([])
const parsing = ref(false)
const ingesting = ref(false)
const parseOut = ref<{ total: number; ok: number; failed: number; items: ViewItem[] } | null>(null)
const viewItems = ref<ViewItem[]>([])
const expanded = ref<Record<string, boolean>>({})
const filter = ref('all')
const ruleOptions = ref<PdfRuleOption[]>([])
const switchRule = ref<Record<string, string>>({})   // filename -> 选定重解析的 rule_key
const sampling = ref(false)

function parseFolderFromPath(relPath: string) {
  const parts = relPath.split(/[/\\]/).filter(Boolean)
  const first = parts[0] ?? ''
  const m = first.match(/^\s*([A-Za-z0-9]+)/)
  const series = m ? m[1] : first
  const pm = first.match(/产品\s*(\d+(?:\.\d+)?)/)
  const fm = first.match(/运费\s*(\d+(?:\.\d+)?)/)
  let code = ''
  const idx = parts.findIndex(p => p.toLowerCase() === 'file')
  if (idx > 0) code = parts[idx - 1]
  else if (parts.length >= 2) code = parts[parts.length - 2]
  return { series, code, purchasePrice: pm ? Number(pm[1]) : null, freight: fm ? Number(fm[1]) : null }
}

function onFileChange(uploadFile: UploadFile) {
  const file = uploadFile.raw as File
  if (!file) return
  // 文件夹模式下 accept 对目录内文件无效，这里只收 PDF，避免非 PDF 混入导致请求体超 100m(413)
  if (!String(file.name || '').toLowerCase().endsWith('.pdf')) return
  const rel = (file as any).webkitRelativePath || file.name
  const parts = rel.split(/[/\\]/).filter(Boolean)
  // 从 file 目录往上取路径
  const fi = parts.findIndex((p: string) => p.toLowerCase() === 'file')
  const folderParts = fi > 0 ? parts.slice(0, fi) : parts.slice(0, -1)
  const folderPath = folderParts.join('/')
  const meta = parseFolderFromPath(folderPath || rel)
  manifest.value.push({
    key: `${rel}_${manifest.value.length}`,
    file,
    folderPath,
    series: meta.series,
    code: meta.code,
    purchasePrice: meta.purchasePrice,
    freight: meta.freight,
    checked: true,
  })
}

function onFileRemove(_file: UploadFile, list: UploadFile[]) {
  // 按剩余 file-list 重建 manifest（保持已解析字段不丢，简单按文件名匹配）
  const names = new Set(list.map(f => (f.raw as File)?.webkitRelativePath || f.name))
  manifest.value = manifest.value.filter(m => names.has(`${m.folderPath}/file/${m.file.name}`) || names.has(m.file.name) || names.has((m.file as any).webkitRelativePath || m.file.name))
}

function removeManifest(it: ManifestItem) {
  manifest.value = manifest.value.filter(m => m.key !== it.key)
}

const groupedManifest = computed<Group[]>(() => {
  const map = new Map<string, ManifestItem[]>()
  manifest.value.forEach(it => {
    const key = it.series || '未识别系列'
    if (!map.has(key)) map.set(key, [])
    map.get(key)!.push(it)
  })
  return Array.from(map.entries()).map(([name, items]) => ({
    name, draft: groupDrafts.value[name] ?? name, items,
  }))
})
const groupNames = computed(() => groupedManifest.value.map(g => g.name))
const groupDrafts = ref<Record<string, string>>({})
function onDraftGroup(g: Group) { groupDrafts.value[g.name] = g.draft }
function confirmGroup(g: Group) {
  const v = g.draft.trim() || g.name
  g.items.forEach(it => { it.series = v })
  groupDrafts.value[g.name] = v
  // 用新名字重建分组键
  const next = { ...groupDrafts.value }
  delete next[g.name]
  next[v] = v
  groupDrafts.value = next
  ElMessage.success(`系列「${g.name}」已改为「${v}」`)
}
function toggleGroup(g: Group) {
  const on = !g.items.every(i => i.checked)
  g.items.forEach(i => { i.checked = on })
}
function toggleAllFolders(on: boolean) { manifest.value.forEach(i => { i.checked = on }) }

function applySalesCountryToRows() {
  viewItems.value.forEach(i => { i.sales_country = salesCountry.value })
}

async function doParse() {
  if (!supplierId.value) { ElMessage.warning('请先选择供应商'); return }
  if (!salesCountry.value) { ElMessage.warning('请先指定销售国家'); return }
  const chosen = manifest.value.filter(i => i.checked)
  if (!chosen.length) { ElMessage.warning('请至少选择一个文件'); return }
  parsing.value = true
  try {
    const out = await parseProductHpPdfBatch(
      chosen.map(i => i.file),
      supplierId.value,
      chosen.map(i => i.folderPath),
    )
    viewItems.value = out.items.map((it, i) => ({
      ...it,
      idx: i + 1,
      ingest: it.status === 'ok',
      sales_country: salesCountry.value,
      name: `${it.series || ''} 沙发 ${it.code || ''}`.trim(),
      raw: it.raw_excerpt ?? '',
    }))
    parseOut.value = { total: out.total, ok: out.ok, failed: out.failed, items: viewItems.value }
    expanded.value = {}
  } catch (e: any) {
    ElMessage.error(`批量解析失败：${e?.message || e}`)
  } finally {
    parsing.value = false
  }
}

const filteredItems = computed(() => viewItems.value.filter(it => {
  if (filter.value === 'ok') return it.status === 'ok'
  if (filter.value === 'error') return it.status === 'error'
  if (filter.value === 'issue') return it.blanks?.length > 0 || !!it.error_code
  return true
}))
const blankRows = computed(() => viewItems.value.filter(i => i.blanks?.length).length)
const selected = computed(() => viewItems.value.filter(i => i.status === 'ok' && i.ingest !== false))
const selectedCount = computed(() => selected.value.length)
const selectedCreated = computed(() => selected.value.filter(i => !i.exists_in_db).length)
const selectedUpdated = computed(() => selected.value.filter(i => i.exists_in_db).length)

function selectAllOk(on: boolean) { viewItems.value.forEach(i => { if (i.status === 'ok') i.ingest = on }) }
function toggleExpand(row: ViewItem) { expanded.value[row.filename] = !expanded.value[row.filename] }
function isBlank(v: unknown) { return v === null || v === undefined || v === '' }
function applyRowSeries(row: ViewItem) { /* 单行系列：仅影响本行入库值，展示分组不重排 */ }

async function copy(text: string, okMsg: string) {
  try { await copyText(text); ElMessage.success(okMsg) }
  catch { ElMessage.error('复制失败，请检查浏览器权限') }
}
/** 用指定规则对单行重解析（覆盖表里绑定），成功后替换该行字段 */
async function reparseRow(row: ViewItem) {
  const key = switchRule.value[row.filename]
  if (!key) { ElMessage.warning('请先选择要切换的规则'); return }
  const m = manifest.value.find(i => `${i.folderPath}/file/${i.file.name}` === row.folder_path + `/file/${row.filename}`)
    || manifest.value.find(i => i.file.name === row.filename)
  if (!m) { ElMessage.warning('找不到该文件，无法重解析'); return }
  parsing.value = true
  try {
    const out = await parseProductHpPdfBatch([m.file], supplierId.value, [m.folderPath], [key])
    const it = out.items[0]
    if (it && it.status === 'ok') {
      Object.assign(row, {
        fields: it.fields, blanks: it.blanks, rule_name: it.rule_name,
        status: 'ok', error_code: null, human_text: null,
        raw: it.raw_excerpt ?? row.raw,
      })
      ElMessage.success(`已按「${it.rule_name || key}」重解析`)
    } else {
      ElMessage.warning(`该规则未命中：${it?.human_text || '格式不符'}`)
    }
  } catch (e: any) {
    ElMessage.error(`重解析失败：${e?.message || e}`)
  } finally {
    parsing.value = false
  }
}

/** 生成并复制格式样本包（给 AI 适配新规则） */
async function copySample(row: ViewItem) {
  const m = manifest.value.find(i => i.file.name === row.filename)
  if (!m) { ElMessage.error('找不到该文件'); return }
  sampling.value = true
  try {
    const res = await buildPdfSample(m.file, supplierId.value, row.folder_path || m.folderPath)
    await copy(res.sample_text, '已复制格式样本包，可粘贴给 AI')
  } catch (e: any) {
    ElMessage.error(`生成样本失败：${e?.message || e}`)
  } finally {
    sampling.value = false
  }
}

function copyRowPrompt(row: ViewItem) {
  if (row.status === 'error') {
    copy(row.ai_prompt || row.human_text || '', '已复制排错提示词')
    return
  }
  const lines = Object.entries(row.fields)
    .filter(([, v]) => v !== null && v !== undefined && v !== '')
    .map(([k, v]) => `  ${k}: ${v}`)
  const blanks = row.blanks?.length ? `\n【留空字段】\n${row.blanks.join('、')}` : ''
  copy(`我要修正货盘 PDF 导入字段，报错码 ROW_REVIEW。\n\n【问题现场】\n- 文件：${row.filename}（编码 ${row.code}，系列 ${row.series}）\n- 来源：${row.folder_path}\n- 当前字段：\n${lines.join('\n')}${blanks}\n\n【PDF 原文节选】\n${row.raw || '（无）'}\n\n【请检查】\n按 app/services/product_hp_pdf.py 的对应格式规则核对以上字段；读不到的保持 None 写 NULL。`, '已复制本行提示词')
}
function copyFieldPrompt(row: ViewItem, f: { key: string; label: string }) {
  const v = row.fields[f.key]
  copy(`我要修正货盘 PDF 的一个识别字段。\n\n- 文件：${row.filename}（编码 ${row.code}）\n- 字段：${f.key}（${f.label}）\n- 当前值：${isBlank(v) ? '（空，未识别）' : v}\n- 换算：1 inch=2.54cm，1KG=2.20462LBS\n\n【PDF 原文节选】\n${row.raw || '（无）'}\n\n请修改 app/services/product_hp_pdf.py 里对应格式的解析正则，读不到返回 None。`, `已复制「${f.label}」提示词`)
}
function copyAllFailed() {
  const fails = viewItems.value.filter(i => i.status === 'error')
  if (!fails.length) { ElMessage.info('没有失败项'); return }
  copy(fails.map((f, i) => `=== ${i + 1}. ${f.filename} ===\n${f.ai_prompt || f.human_text}`).join('\n\n'), `已复制 ${fails.length} 个失败项`)
}

async function doIngest() {
  if (!selectedCount.value) return
  ingesting.value = true
  try {
    const rows: PdfIngestRow[] = selected.value.map(i => ({
      code: i.code,
      series: i.series,
      name: i.name,
      purchase_price: i.purchase_price as any,
      freight: i.freight as any,
      currency: i.currency || 'USD',
      sales_country: i.sales_country || salesCountry.value,
      fields: i.fields,
    }))
    const res = await ingestProductHpPdfBatch(rows, supplierId.value)
    ElMessage.success(`入库完成：新增 ${res.created}，更新 ${res.updated}`)
    close(false)
    emit('imported')
  } catch (e: any) {
    ElMessage.error(`入库失败：${e?.message || e}`)
  } finally {
    ingesting.value = false
  }
}

function clearResults() { parseOut.value = null; viewItems.value = []; expanded.value = {} }
function clearDraft() { manifest.value = []; fileList.value = []; groupDrafts.value = {}; parseOut.value = null; viewItems.value = [] }
function close(v: boolean) { emit('update:modelValue', v) }

watch(() => props.modelValue, async (open) => {
  if (open) {
    try { suppliers.value = await listSuppliers({ is_active: true }) } catch { suppliers.value = [] }
    try { ruleOptions.value = await listPdfRuleOptions() } catch { ruleOptions.value = [] }
  }
})
</script>

<style scoped>
.sec { margin-bottom: 18px; }
.sec-title { font-size: 14px; font-weight: 600; margin-bottom: 10px; display: flex; align-items: center; gap: 8px; }
.step { display: inline-flex; width: 20px; height: 20px; border-radius: 50%; background: var(--el-color-primary); color: #fff; font-size: 12px; align-items: center; justify-content: center; }
.tip { font-size: 12px; color: var(--el-text-color-secondary); line-height: 1.7; margin-top: 4px; }
.supplier-badge { margin-left: 12px; font-size: 12px; color: var(--el-color-primary); background: var(--el-color-primary-light-9); padding: 4px 10px; border-radius: 4px; }
.import-base { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.country-badge { font-size: 12px; color: #ad4e00; background: #fdf6ec; border: 1px solid #f5d7a1; padding: 3px 9px; border-radius: 4px; }
.dir-switch { margin-top: 8px; font-size: 12px; }
.manifest { margin-top: 10px; max-height: 300px; overflow: auto; }
.manifest-bar { font-size: 12px; margin-bottom: 8px; color: var(--el-text-color-regular); }
.grp { border: 1px solid var(--el-border-color-lighter); border-radius: 6px; margin-bottom: 8px; }
.grp-hd { display: flex; align-items: center; gap: 8px; padding: 6px 8px; background: #f7f9fc; border-bottom: 1px solid var(--el-border-color-lighter); }
.grp-input { width: 130px; }
.grp-count { font-size: 12px; color: var(--el-text-color-secondary); margin-right: auto; }
.folder-row { display: flex; align-items: center; gap: 8px; padding: 5px 8px; font-size: 12px; flex-wrap: wrap; }
.folder-path { flex: 1; min-width: 200px; color: var(--el-text-color-regular); }
.parse-actions { margin-top: 12px; }
.stats { display: flex; gap: 8px; margin-bottom: 10px; }
.filterbar { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
.sub { font-size: 11px; color: var(--el-text-color-secondary); }
.sub.price { color: #a0691a; }
.sub.blank { color: var(--el-color-warning); }
.err-code { font-family: monospace; color: var(--el-color-danger); }
.footer-note { float: left; font-size: 12px; color: var(--el-text-color-secondary); line-height: 32px; }
.edit-panel { padding: 10px 14px; background: #fafcff; }
.edit-group-title { font-size: 12px; font-weight: 600; margin: 8px 0 6px; }
.edit-group-title .hint { font-weight: 400; color: var(--el-text-color-secondary); }
.edit-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px 12px; margin-bottom: 8px; }
.fld label { display: block; font-size: 11px; color: var(--el-text-color-regular); margin-bottom: 2px; }
.fld .warn { color: var(--el-color-danger); }
.fld.hasblank .el-input__wrapper { background: var(--el-color-warning-light-9); }
.fixbtn { font-size: 10px; padding: 0 4px; height: auto; }
.row-ops { display: flex; align-items: center; gap: 4px; margin-top: 2px; flex-wrap: wrap; }
</style>
