<template>
  <el-dialog
    v-model="visible"
    title="香港公司PDF导入"
    width="900px"
    :close-on-click-modal="false"
    @closed="onClosed"
  >
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="文件只在当前浏览器内解析，不会上传到服务器；解析完成后立即销毁。"
      description="仅把字段值提交给 ERP。PI-NNC1 受保护资料页整页跳过，不采集证件号码。"
    />

    <div class="upload-row">
      <el-upload
        ref="uploadRef"
        :auto-upload="false"
        :limit="1"
        accept=".pdf,application/pdf"
        :file-list="fileList"
        :on-change="handleChange"
        :on-remove="handleRemove"
        :on-exceed="handleExceed"
      >
        <template #trigger>
          <el-button type="primary" :loading="parsing">选择 PDF</el-button>
        </template>
        <template #tip>
          <div class="el-upload__tip">
            支持「公司注册证明书 + 商业登记证 + NNC1」合并 PDF（文字型，.pdf）
          </div>
        </template>
      </el-upload>
      <el-button v-if="draft" link type="danger" @click="clearDraft">清除解析结果</el-button>
    </div>

    <el-alert v-if="error" type="error" :closable="false" show-icon :title="error" class="mt8" />

    <template v-if="draft">
      <el-divider content-position="left">字段确认（可编辑）</el-divider>
      <el-table :data="fieldRows" size="small" border max-height="330">
        <el-table-column prop="label" label="字段" width="175" />
        <el-table-column label="提取值" min-width="280">
          <template #default="{ row }">
            <el-input v-model="row.value" size="small" />
          </template>
        </el-table-column>
        <el-table-column label="来源" width="68">
          <template #default="{ row }">{{ row.page ? `P${row.page}` : '—' }}</template>
        </el-table-column>
        <el-table-column label="置信度" width="92">
          <template #default="{ row }">
            <el-tag :type="row.confidence === 'high' ? 'success' : 'warning'" size="small">
              {{ row.confidence === 'high' ? '高' : '需复核' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>

      <el-divider content-position="left">补充信息（随表单存入公司主体）</el-divider>
      <el-descriptions :column="3" size="small" border>
        <el-descriptions-item v-for="item in extraRows" :key="item.key" :label="item.label">
          {{ item.value }}
        </el-descriptions-item>
      </el-descriptions>

      <el-divider content-position="left">交叉校验</el-divider>
      <div class="check-list">
        <el-tag v-for="c in draft.checks" :key="c.label" :type="c.ok ? 'success' : 'danger'" effect="light">
          {{ c.ok ? '✓' : '✗' }} {{ c.label }}：{{ c.detail }}
        </el-tag>
      </div>
      <el-alert
        v-if="draft.needsReview"
        type="error"
        :closable="false"
        show-icon
        class="mt8"
        title="存在校验不通过项，禁止直接提交；请核对原件或改用手动录入。"
      />

      <el-divider content-position="left">提示</el-divider>
      <ul class="warn-list">
        <li v-for="w in draft.warnings" :key="w">{{ w }}</li>
      </ul>
    </template>

    <template #footer>
      <span v-if="draft" class="footer-note">
        指纹 {{ draft.sha256.slice(0, 12) }}… · {{ draft.pageCount }} 页 · 原件已销毁
      </span>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :disabled="!draft || draft.needsReview" @click="apply">
        填入新建表单
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage, type UploadFile, type UploadInstance } from 'element-plus'
import { FIELD_LABELS, EXTRA_LABELS, parseHkCompanyPdf } from '@/utils/hkCompanyPdf'
import type { CompanyDraft, DraftField } from '@/utils/hkCompanyPdf/types'
import type { CompanyPayload } from '@/api/company'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  apply: [payload: Partial<CompanyPayload>]
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit('update:modelValue', v),
})

interface EditableRow {
  key: string
  label: string
  value: string
  page: number
  confidence: string
}

const FIELD_ORDER = [
  'company_name', 'company_name_en', 'region', 'entity_type', 'credit_code',
  'established_date', 'legal_rep', 'registered_address', 'registered_capital',
  'currency', 'business_scope', 'tax_type', 'bank_name', 'status', 'remark',
]

const uploadRef = ref<UploadInstance>()
const fileList = ref<UploadFile[]>([])
const parsing = ref(false)
const error = ref('')
const draft = ref<CompanyDraft | null>(null)
const fieldRows = ref<EditableRow[]>([])

const extraRows = computed(() =>
  Object.values(draft.value?.extra ?? {}).map((f) => ({
    key: f.key,
    label: EXTRA_LABELS[f.key] ?? f.label,
    value: f.value,
  })),
)

function clearDraft() {
  draft.value = null
  fieldRows.value = []
  error.value = ''
}

function buildRows(d: CompanyDraft): EditableRow[] {
  const entries = Object.values(d.fields)
  entries.sort((a, b) => {
    const ia = FIELD_ORDER.indexOf(a.key)
    const ib = FIELD_ORDER.indexOf(b.key)
    return (ia < 0 ? 999 : ia) - (ib < 0 ? 999 : ib)
  })
  return entries.map((f: DraftField) => ({
    key: f.key,
    label: FIELD_LABELS[f.key] ?? f.label,
    value: f.value,
    page: f.page,
    confidence: f.confidence,
  }))
}

function describeError(e: unknown): string {
  const msg = String((e as { message?: string })?.message ?? e)
  // 只记录错误名，绝不把 PDF 正文 / 异常内容带进日志或界面
  console.warn('[hkCompanyPdf] parse failed:', (e as { name?: string })?.name ?? 'Error')
  if (msg.includes('SCANNED_PDF')) {
    return '该文件疑似扫描件（无文本层），本地解析不可用，请手动录入或先做 OCR。原件未被上传。'
  }
  if (/wasm|fetch|import|module/i.test(msg)) {
    return '解析引擎加载失败，请刷新页面后重试。原件未被上传。'
  }
  return '解析失败，请确认文件是文字型的香港公司注册资料 PDF。原件未被上传。'
}

async function handleChange(uploadFile: UploadFile) {
  const raw = uploadFile.raw
  if (!raw) return
  error.value = ''
  clearDraft()
  parsing.value = true
  try {
    const d = await parseHkCompanyPdf(raw)
    draft.value = d
    fieldRows.value = buildRows(d)
  } catch (e) {
    error.value = describeError(e)
  } finally {
    // 硬约束：解析一结束就断开 File / ArrayBuffer / blob 引用，无论成功失败。
    parsing.value = false
    fileList.value = []
    uploadRef.value?.clearFiles()
  }
}

function handleRemove() {
  fileList.value = []
  clearDraft()
}

function handleExceed() {
  ElMessage.warning('一次只能解析一个 PDF 文件')
}

function onClosed() {
  clearDraft()
  fileList.value = []
  uploadRef.value?.clearFiles()
}

function apply() {
  if (!draft.value || draft.value.needsReview) return
  const payload: Record<string, string | number> = {}
  for (const row of fieldRows.value) {
    const v = row.value.trim()
    if (!v) continue
    payload[row.key] = row.key === 'registered_capital'
      ? Number(v.replace(/,/g, ''))
      : v
  }
  // 补充信息 13 项一并提交（空值不传，upsert 时不会覆盖已存值 / 人工补录值）
  for (const f of Object.values(draft.value.extra)) {
    const v = f.value?.trim()
    if (!v) continue
    payload[f.key] = v
  }
  // 只提交单向指纹：原件不上传、不落盘，解析完已在 finally 中销毁
  payload.source_doc_sha256 = draft.value.sha256
  emit('apply', payload as Partial<CompanyPayload>)
  visible.value = false
  clearDraft()
}

// 刷新 / 关闭页面时兜底清理内存中的字段草稿
const onBeforeUnload = () => {
  clearDraft()
  fileList.value = []
}
onMounted(() => window.addEventListener('beforeunload', onBeforeUnload))
onBeforeUnmount(() => window.removeEventListener('beforeunload', onBeforeUnload))
</script>

<style scoped>
.upload-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 12px;
}
.mt8 {
  margin-top: 8px;
}
.check-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.warn-list {
  margin: 0;
  padding-left: 20px;
  color: var(--el-text-color-regular);
  font-size: 12px;
  line-height: 1.8;
}
.footer-note {
  float: left;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 32px;
}
</style>
