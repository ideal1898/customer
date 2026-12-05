<template>
  <div class="page">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <div>
            <div class="title">货盘数据导入</div>
            <div class="subtitle">一个按钮导入 Excel / PDF：自动判断文件类型并按对应口径解析，结果列表展示</div>
          </div>
          <el-button type="warning" style="padding: 10px 24px; font-size: 15px" @click="openWizard">货盘数据导入</el-button>
        </div>
      </template>
      <div class="tip">
        点「货盘数据导入」打开弹窗 → 选供应商与销售国家 → 上传 Excel 或 PDF，系统按扩展名 / 内容魔数自动判断 → 按对应规则与字段口径解析 → 预览、入库。
        Excel 按草稿口径「有什么字段抓什么字段」；PDF 按「货盘产品信息」只抓编码/型号/MPN/图片/产品尺寸/包装尺寸/毛重，价格/尾程/赔付/库存忽略。
      </div>
    </el-card>

    <el-card shadow="never">
      <template #header><div class="title">导入结果 <el-tag size="small">{{ imported.length }} 条</el-tag></div></template>
      <div class="toolbar">
        <el-input v-model="search" placeholder="搜索编码 / 型号 / 供应商 / 批次" clearable style="width: 280px" />
        <div class="toolbar__spacer" />
        <el-tag type="info" size="small">本会话导入记录</el-tag>
      </div>
      <el-table :data="filteredImported" border stripe size="small">
        <el-table-column label="编码" width="140"><template #default="{ row }"><span class="mono">{{ row.code }}</span></template></el-table-column>
        <el-table-column label="型号" width="150" prop="model" />
        <el-table-column label="文件类型" width="90">
          <template #default="{ row }"><el-tag :type="row.file_type === 'pdf' ? 'danger' : 'success'" size="small">{{ row.file_type === 'pdf' ? 'PDF' : 'Excel' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="供货价" width="90"><template #default="{ row }">{{ row.file_type === 'pdf' ? '—' : (row.data.purchase_price ?? '—') }}</template></el-table-column>
        <el-table-column label="库存" width="80"><template #default="{ row }">{{ row.file_type === 'pdf' ? '—' : (row.data.stock_qty ?? '—') }}</template></el-table-column>
        <el-table-column label="销售国家" width="100" prop="sales_country" />
        <el-table-column label="供应商" width="150" prop="supplier_name" />
        <el-table-column label="命中规则" width="160" prop="rule_name" />
        <el-table-column label="目标表" min-width="220"><template #default="{ row }"><span class="mono tag-blue">{{ row.target_table }}</span></template></el-table-column>
        <el-table-column label="批次" width="160"><template #default="{ row }"><span class="mono small">{{ row.batch }}</span></template></el-table-column>
      </el-table>
      <div v-if="!imported.length" class="empty">尚未导入数据，点上方「货盘数据导入」按钮开始</div>
    </el-card>

    <!-- 货盘数据导入向导 -->
    <el-dialog
      :model-value="wizardVisible"
      :title="preview?.file_type === 'pdf' ? '货盘产品 · 从 PDF 导入（货盘数据导入）' : '货盘产品 · 从 Excel 导入（货盘数据导入）'"
      width="1120px" top="3vh" :close-on-click-modal="false" @update:model-value="closeWizard"
    >
      <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px">
        <template #title>选供应商 → 指定销售国家 → 上传 Excel / PDF（自动判断）→ 确认规则 / 指纹 → 解析预览 → 入库。</template>
        <template #description>
          销售国家由你在第 1 步指定（文件里没有、不参与解析），整批带入；编码为幂等键，重复导入按编码更新不新增。规则组有后台表就写入供应商分表，没有就停下让 AI 问你后缀，不自动建表、不写主表。
        </template>
      </el-alert>

      <!-- 1 供应商 + 国家 -->
      <div class="sec">
        <div class="sec-title"><span class="step">1</span>选择货盘供应商 + 指定销售国家（整批共用）</div>
        <div class="import-base">
          <el-select v-model="supplierId" filterable placeholder="请选择供应商" style="width: 320px" @change="onSupplierChange">
            <el-option v-for="s in usableSuppliers" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
          <span v-if="supplierId" class="supplier-badge">当前供应商：{{ supplierName }}</span>
          <el-select v-model="salesCountry" placeholder="请选择销售国家" style="width: 170px">
            <el-option v-for="c in SALES_COUNTRIES" :key="c" :label="c" :value="c" />
          </el-select>
          <span class="country-badge">本次入库：{{ salesCountry || '未指定' }}<template v-if="preview"> · {{ preview.total }} 条</template></span>
        </div>
        <div class="tip">
          供应商与规则组 1:1，导入写入该供应商独立后台表
          <span class="mono">{{ group?.target_table || 'basic_product_hp_import_sup_{后缀}（未配置，点入库会停下让 AI 问你）' }}</span>。
          <b>不写 basic_product_hp 主表</b>。
        </div>
      </div>

      <!-- 2 上传 -->
      <div class="sec">
        <div class="sec-title"><span class="step">2</span>选择文件（Excel / PDF 自动判断）→ 指纹识别</div>
        <el-upload :auto-upload="false" :file-list="[]" :on-change="onFileChange" accept=".xlsx,.xls,.xlsm,.pdf" :limit="1">
          <el-button type="primary" :loading="parsing">选择文件（Excel / PDF）</el-button>
          <template #tip><div class="tip">支持 .xlsx / .xls / .pdf，单个文件不超过 <b>10MB</b>；系统按扩展名 + 内容魔数自动判断类型，无需手动选。超限或解析失败会在弹窗中给出可复制的排错提示。</div></template>
        </el-upload>

        <template v-if="preview">
          <div class="inline" style="margin-top: 10px">
            <span class="lbl">自动识别</span>
            <el-tag :type="preview.file_type === 'pdf' ? 'danger' : 'success'">{{ preview.file_type === 'pdf' ? 'PDF' : 'Excel' }}</el-tag>
            <span class="muted">判定依据：{{ preview.detected_by }}</span>
            <el-tag :type="preview.fp_code === 'HIT' || preview.fp_code === 'PDF_RULE' || preview.fp_code === 'MANUAL' ? 'success' : 'danger'" size="small">
              {{ preview.fp_code }}
            </el-tag>
            <span class="muted">{{ preview.rule_name || '未命中规则' }}</span>
          </div>

          <el-alert v-if="preview.file_type === 'pdf'" type="info" :closable="false" show-icon style="margin-top: 10px">
            <template #title>已识别为 PDF → 并入「货盘产品 · 从 PDF 导入」</template>
            <template #description>
              导入类型固定「货盘产品信息」，按 PDF 版式抓编码 / 型号 / MPN / 图片 / 产品尺寸 / 包装尺寸 / 毛重；
              价格 / 旺季尾程 / 淡季尾程 / 赔付 / 库存一律忽略（不抓、不写库）。扫描件走 OCR 后仍按此口径。
            </template>
          </el-alert>

          <!-- 规则逐条试探 -->
          <div class="fp-banner" v-if="preview.fp_checked.length">
            <div v-for="c in preview.fp_checked" :key="c.rule_key" class="fp-line">
              <span :class="c.hit ? 'fp-ok' : 'fp-miss'">{{ c.hit ? '✓ 命中' : '✗ 未命中' }}</span>
              <b>{{ c.rule_name }}</b><template v-if="c.miss.length">：{{ c.miss.join('；') }}</template>
            </div>
          </div>

          <!-- 指纹未命中：人工指定规则 -->
          <div class="inline" v-if="preview.fp_code !== 'HIT' && preview.fp_code !== 'PDF_RULE' && preview.fp_code !== 'MANUAL'">
            <span class="lbl">本次规则（人工指定）</span>
            <el-select v-model="manualRule" placeholder="选一条规则临时继续" style="width: 300px" @change="reparseWithRule">
              <el-option v-for="r in supRules" :key="r.rule_key" :label="r.rule_name" :value="r.rule_key" />
            </el-select>
            <span class="muted">仅本次生效，不改规则本身</span>
          </div>

          <!-- Excel 表头与字段兼容 -->
          <template v-if="preview.file_type === 'excel'">
            <div class="sec-t">Excel 表头识别（按表头名定位，列顺序无关）</div>
            <div class="muted">识别列：{{ preview.headers.join(' / ') }}</div>
            <div class="muted">命中字段：{{ preview.mapped_fields.join(' / ') || '—' }}</div>
            <div class="tip">Excel 是草稿口径：有什么字段抓什么字段，缺字段留空、不阻断。</div>
          </template>
        </template>
      </div>

      <!-- 3 预览 -->
      <div class="sec" v-if="preview && preview.total">
        <div class="sec-title"><span class="step">3</span>{{ supplierName }} · 解析结果预览（只读）</div>
        <div class="stats">
          <div class="stat"><b>{{ preview.total }}</b>读取</div>
          <div class="stat"><b>{{ preview.rows.filter(r => r.exists).length }}</b>更新</div>
          <div class="stat"><b>{{ preview.rows.filter(r => !r.exists).length }}</b>新增</div>
        </div>
        <el-table :data="preview.rows.slice(0, 200)" border size="small" max-height="340">
          <el-table-column label="#" width="50" type="index" />
          <el-table-column label="编码" width="140"><template #default="{ row }"><span class="mono">{{ row.code }}</span></template></el-table-column>
          <el-table-column label="型号" width="140" prop="model" />
          <el-table-column :label="preview.file_type === 'pdf' ? 'MPN / 尺寸 / 毛重（价格·尾程·赔付·库存忽略）' : '字段值'" min-width="320">
            <template #default="{ row }">
              <span v-if="preview.file_type === 'pdf'" class="muted">
                MPN {{ row.data.mpn || '—' }} · 产品尺寸 {{ row.data.product_size || '—' }} · 包装 {{ row.data.package_size || '—' }} · 毛重 {{ row.data.gross_weight || '—' }}
              </span>
              <span v-else class="muted">
                价 {{ row.data.purchase_price ?? '—' }} · 库 {{ row.data.stock_qty ?? '—' }} · 备注 {{ row.data.remark || '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="80"><template #default="{ row }"><el-tag :type="row.exists ? 'warning' : 'success'" size="small">{{ row.exists ? '更新' : '新增' }}</el-tag></template></el-table-column>
        </el-table>
      </div>

      <template #footer>
        <span class="footer-note" v-if="preview">已解析 {{ preview.total }} 条</span>
        <el-button @click="closeWizard">取消</el-button>
        <el-button type="primary" :disabled="!preview?.total" :loading="ingesting" @click="doIngest">确认入库 {{ preview?.total || 0 }} 条</el-button>
      </template>
    </el-dialog>

    <!-- 无后台表：让 AI 问用户后缀 -->
    <el-dialog v-model="askTableVisible" title="需要你确认后台表（AI 提问）" width="680px">
      <el-alert type="warning" :closable="false" show-icon>
        <template #title>入库已暂停：规则组「{{ group?.name }}」尚未配置后台表。</template>
        <template #description>按规则，货盘数据不写 basic_product_hp 主表，本步骤不会自动建表、不会猜后缀、不会写入任何表。</template>
      </el-alert>
      <div class="kv">
        <span class="k">供应商</span><span>{{ supplierName }}</span>
        <span class="k">规则组</span><span>{{ group?.name }}</span>
        <span class="k">待写入</span><span>{{ preview?.total || 0 }} 行（已解析，未落库）</span>
      </div>
      <div class="sec-t">下面这段是让 AI 主动问你的话（demo 展示）：</div>
      <div class="prompt-box">AI：这家供应商「{{ supplierName }}」的规则组还没有后台表。请回答——
1) 货盘导入后台表的后缀叫什么？（如 zhi，仅 a-z0-9_、全库唯一）
2) 这张表现在就要建吗，还是你已经建好了？
你回答后，我会把后缀回填到规则组的 table_suffix，再继续把这 {{ preview?.total || 0 }} 行写入 basic_product_hp_import_sup_{后缀}；在你回答前不会写主表、不会自动建表。</div>
      <div class="tip">真实实现：前端收到后端返回 NO_IMPORT_TABLE 后展示此交互；后端只返回状态码，不做建表/写库动作。</div>
      <template #footer>
        <el-button @click="askTableVisible = false">稍后再说</el-button>
        <el-button type="primary" @click="simulateAnswer">模拟：我来回答（后缀 {{ demoSuffix }}）</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listFileGroups, previewImport, ingestImport,
  type FileGroupItem, type ImportPreviewOut, type ImportPreviewRow, type ImportIngestOut,
} from '@/api/productHpFileImport'
import { listSuppliers } from '@/api/purchase'
import type { Supplier } from '@/api/purchase'
import { recordError, openErrorDetail } from '@/utils/error-bus'

const SALES_COUNTRIES = ['美国', '德国', '英国', '法国', '日本', '加拿大', '澳大利亚', '意大利', '西班牙', '墨西哥']
const MAX_FILE_BYTES = 10 * 1024 * 1024 // 与后端 app/api/v1/product_hp_fileimport.py 保持一致

/** 错误写入全局总线并打开持久详情弹窗（提示词格式、可一键复制），不再只弹一闪而过的 toast */
function showImportError(title: string, message: string, extra?: Record<string, unknown>) {
  const rec = recordError({ kind: 'api', title, message, extra, dedupKey: `hp-import|${title}|${message.slice(0, 80)}` })
  openErrorDetail(rec.id)
}
const supplierId = ref<number | null>(null)
const salesCountry = ref('美国')
const groups = ref<FileGroupItem[]>([])
const suppliers = ref<Supplier[]>([])
const wizardVisible = ref(false)
const parsing = ref(false)
const ingesting = ref(false)
const preview = ref<ImportPreviewOut | null>(null)
const currentFile = ref<File | null>(null)
const manualRule = ref('')
const askTableVisible = ref(false)
const demoSuffix = ref('zhi')
const search = ref('')

interface ImportedRow {
  code: string; model: string | null; data: Record<string, unknown>
  file_type: string; sales_country: string; supplier_name: string
  rule_name: string; target_table: string; batch: string
}
const imported = ref<ImportedRow[]>([])

const usableSuppliers = computed(() => suppliers.value.filter(s => groups.value.some(g => g.supplier_id === s.id)))
const supplierName = computed(() => suppliers.value.find(s => s.id === supplierId.value)?.name || '')
const group = computed(() => groups.value.find(g => g.supplier_id === supplierId.value) || null)
const supRules = computed(() => group.value?.rules.filter(r => r.is_active) || [])
const filteredImported = computed(() => {
  const q = search.value.trim().toLowerCase()
  return q ? imported.value.filter(r => `${r.code} ${r.model || ''} ${r.supplier_name} ${r.batch}`.toLowerCase().includes(q)) : imported.value
})

onMounted(async () => {
  const [g, s] = await Promise.all([listFileGroups(), listSuppliers()])
  groups.value = g as unknown as FileGroupItem[]
  suppliers.value = s as unknown as Supplier[]
})

function openWizard() {
  wizardVisible.value = true
  preview.value = null; currentFile.value = null; manualRule.value = ''
}
function closeWizard() { wizardVisible.value = false }
function onSupplierChange() { preview.value = null; currentFile.value = null; manualRule.value = '' }

async function onFileChange(file: any) {
  if (!supplierId.value) { ElMessage.warning('请先选择供应商'); return }
  const raw = file.raw as File
  // 上传前本地拦截 10MB，避免白传一趟后端再报错
  if (raw.size > MAX_FILE_BYTES) {
    showImportError(
      '货盘数据导入 · 文件超过 10MB',
      `文件「${raw.name}」大小 ${(raw.size / 1024 / 1024).toFixed(2)} MB，超过单次导入上限 10MB。请拆分文件或压缩后重试。`,
      { url: '货盘数据导入 → 选择文件（本地校验）', status: 413, requestBody: `文件名=${raw.name}，大小=${raw.size} 字节` },
    )
    return
  }
  currentFile.value = raw
  preview.value = null
  parsing.value = true
  try {
    const res = await previewImport(raw, supplierId.value!, null)
    preview.value = res as unknown as ImportPreviewOut
    manualRule.value = preview.value.rule_key || ''
    if (preview.value.message) ElMessage.info(preview.value.message)
  } catch (e: any) {
    showImportError(
      '货盘数据导入 · 解析失败',
      e?.response?.data?.detail?.message || (typeof e?.response?.data?.detail === 'string' ? e.response.data.detail : null) || e?.message || '解析失败',
      { url: 'POST /product-hp/file-import/preview', status: e?.response?.status ?? '网络异常', requestBody: `文件名=${raw.name}，供应商=${supplierName.value}` },
    )
  } finally { parsing.value = false }
}

async function reparseWithRule() {
  if (!currentFile.value || !supplierId.value || !manualRule.value) return
  // 用封装 API（自动带 access_token），通过 rule_key 参数实现本次人工指定
  parsing.value = true
  try {
    const res = await previewImport(currentFile.value, supplierId.value, null, manualRule.value)
    preview.value = res as unknown as ImportPreviewOut
  } catch (e: any) {
    showImportError(
      '货盘数据导入 · 人工指定规则失败',
      e?.response?.data?.detail?.message || (typeof e?.response?.data?.detail === 'string' ? e.response.data.detail : null) || e?.message || '人工指定规则失败',
      { url: 'POST /product-hp/file-import/preview', status: e?.response?.status ?? '网络异常', requestBody: `规则=${manualRule.value}` },
    )
  }
  finally { parsing.value = false }
}

async function doIngest() {
  if (!preview.value || !supplierId.value) return
  const payload = {
    supplier_id: supplierId.value,
    file_type: preview.value.file_type,
    sales_country: salesCountry.value,
    import_type: '货盘产品信息',
    rule_key: preview.value.rule_key,
    rows: preview.value.rows.map((r: ImportPreviewRow) => ({ code: r.code, model: r.model, data: r.data })),
  }
  ingesting.value = true
  try {
    const res = await ingestImport(payload as any) as unknown as ImportIngestOut
    if (res.need_table_confirm) { askTableVisible.value = true; return }
    ElMessage.success(res.message)
    const stamp = {
      file_type: payload.file_type, sales_country: salesCountry.value, supplier_name: supplierName.value,
      rule_name: preview.value.rule_name || '', target_table: res.target_table,
      batch: `FI-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}-${String(supplierId.value).padStart(2, '0')}`,
    }
    preview.value.rows.forEach((r: ImportPreviewRow) => imported.value.unshift({ ...r, ...stamp }))
    closeWizard()
  } catch (e: any) {
    if (e?.response?.status === 422 && e?.response?.data?.detail?.need_table_confirm) askTableVisible.value = true
    else {
      showImportError(
        '货盘数据导入 · 入库失败',
        e?.response?.data?.detail?.message || (typeof e?.response?.data?.detail === 'string' ? e.response.data.detail : null) || e?.message || '入库失败',
        { url: 'POST /product-hp/file-import/ingest', status: e?.response?.status ?? '网络异常', requestBody: `供应商=${supplierName.value}，行数=${preview.value?.rows.length ?? 0}` },
      )
    }
  } finally { ingesting.value = false }
}

async function simulateAnswer() {
  if (!group.value) return
  await updateGroupSuffix(group.value.id, demoSuffix.value)
  askTableVisible.value = false
  ElMessage.success(`已按你的回答回填后缀 ${demoSuffix.value} → basic_product_hp_import_sup_${demoSuffix.value}；请重新点确认入库`)
}

async function updateGroupSuffix(id: number, suffix: string) {
  const { updateFileGroup } = await import('@/api/productHpFileImport')
  await updateFileGroup(id, { table_suffix: suffix })
  const g = await listFileGroups() as unknown as FileGroupItem[]
  groups.value = g
}
</script>

<style scoped>
.page { display: flex; flex-direction: column; gap: 12px; }
.card-header { display: flex; align-items: center; justify-content: space-between; }
.title { font-size: 16px; font-weight: 600; }
.subtitle, .tip { color: var(--el-text-color-secondary); font-size: 12px; line-height: 1.6; }
.toolbar { display: flex; gap: 8px; align-items: center; margin-bottom: 12px; }
.toolbar__spacer { flex: 1; }
.mono { font-family: Consolas, Monaco, monospace; font-size: 12px; }
.mono.small { font-size: 11px; }
.tag-blue { color: var(--el-color-primary); }
.empty { color: var(--el-text-color-secondary); text-align: center; padding: 24px; font-size: 13px; }
.sec { margin-bottom: 16px; }
.sec-title { font-weight: 600; margin-bottom: 8px; }
.sec-t { font-weight: 600; margin: 12px 0 6px; padding-left: 8px; border-left: 3px solid var(--el-color-primary); }
.step { display: inline-flex; width: 20px; height: 20px; border-radius: 50%; background: var(--el-color-primary); color: #fff; font-size: 12px; align-items: center; justify-content: center; margin-right: 6px; }
.import-base { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.supplier-badge { background: #ecf5ff; color: #337ecc; border-radius: 4px; padding: 5px 9px; font-size: 12px; }
.country-badge { background: #fdf6ec; color: #a86018; border-radius: 4px; padding: 5px 9px; font-size: 12px; }
.inline { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.lbl { color: var(--el-text-color-regular); }
.muted { color: var(--el-text-color-secondary); font-size: 12px; }
.fp-banner { border: 1px solid var(--el-border-color); border-left: 4px solid var(--el-color-primary); border-radius: 4px; padding: 8px 12px; margin-top: 10px; background: var(--el-fill-color-lighter); }
.fp-line { font-size: 12.5px; padding: 3px 0; }
.fp-ok { color: var(--el-color-success); font-weight: 600; }
.fp-miss { color: var(--el-color-danger); font-weight: 600; }
.stats { display: flex; gap: 8px; margin: 8px 0; }
.stat { border: 1px solid var(--el-border-color); border-radius: 4px; padding: 6px 12px; font-size: 12px; }
.stat b { font-size: 15px; margin-right: 4px; color: var(--el-color-primary); }
.footer-note { margin-right: auto; color: var(--el-text-color-secondary); }
.kv { display: grid; grid-template-columns: 100px 1fr; gap: 8px 12px; font-size: 13px; }
.kv .k { color: var(--el-text-color-secondary); }
.prompt-box { background: #263238; color: #a5d6a7; border-radius: 6px; padding: 12px 14px; font-family: Consolas, Monaco, monospace; font-size: 11.5px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; margin-top: 8px; }
</style>
