<template>
  <div class="page">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <div>
            <div class="title">产品PDF解析规则</div>
            <div class="subtitle">管理货盘 PDF 解析规则：规则名可改、占用可绑、新增规则按样本生成提示词</div>
          </div>
          <el-button type="primary" @click="openNewRule">＋ 新增规则</el-button>
        </div>
      </template>

      <el-alert type="info" :closable="false" show-icon class="tip">
        <template #title>
          规则本体（正则/换算）由 AI 维护在代码里；本页改「规则名称/规则卡/备注」存库即生效，改解析逻辑需 AI 发版。规则独占：一条规则仅一家供应商使用。
        </template>
      </el-alert>

      <div class="toolbar">
        <el-tag type="info" size="small">共 {{ rows.length }} 条</el-tag>
        <div class="toolbar__spacer" />
        <el-button size="small" @click="load">刷新</el-button>
      </div>

      <el-table v-loading="loading" :data="rows" border stripe>
        <el-table-column label="规则名称" min-width="240">
          <template #default="{ row }">
            <div class="name-edit">
              <template v-if="editingKey === row.rule_key">
                <el-input
                  v-model="editValue"
                  size="small"
                  class="name-input"
                  @keyup.enter="saveRename(row)"
                  @keyup.esc="cancelRename"
                />
                <el-button link type="primary" size="small" @click="saveRename(row)">保存</el-button>
                <el-button link size="small" @click="cancelRename">取消</el-button>
              </template>
              <template v-else>
                <span class="name-text">{{ row.rule_name }}</span>
                <el-tooltip content="编辑名称" placement="top">
                  <el-button link type="primary" size="small" class="name-edit-btn" @click="startRename(row)">
                    <el-icon><Edit /></el-icon>
                  </el-button>
                </el-tooltip>
              </template>
            </div>
            <div class="mono desc">{{ row.rule_key }}</div>
          </template>
        </el-table-column>
        <el-table-column label="格式特征" min-width="300">
          <template #default="{ row }">
            <div class="fingerprint">{{ row.fingerprint_desc }}</div>
          </template>
        </el-table-column>
        <el-table-column label="占用供应商" width="170">
          <template #default="{ row }">
            <el-tag v-if="row.bound_supplier_name" type="warning" size="small">
              {{ row.bound_supplier_name }}
            </el-tag>
            <el-tag v-else type="info" size="small">未占用</el-tag>
            <div v-if="row.bound_supplier_name" class="desc">独占占用中</div>
          </template>
        </el-table-column>
        <el-table-column label="创建 / 更新时间" width="170">
          <template #default="{ row }">
            <div class="time">创建 {{ row.created_at || '—' }}</div>
            <div class="time">更新 {{ row.updated_at || '—' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">详情</el-button>
            <el-button link type="warning" @click="openBind(row)">绑定供应商</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" title="规则详情" size="560px">
      <template v-if="detailRow">
        <div class="detail-hd">
          <span class="mono badge">{{ detailRow.rule_key }}</span>
        </div>
        <div class="sec">
          <div class="sec-t">基本信息</div>
          <div class="kv">
            <span class="k">规则名称</span><span>{{ detailRow.rule_name }}</span>
            <span class="k">规则标识</span><span class="mono">{{ detailRow.rule_key }}</span>
            <span class="k">创建时间</span><span>{{ detailRow.created_at || '—' }}</span>
            <span class="k">更新时间</span><span>{{ detailRow.updated_at || '—' }}</span>
            <span class="k">格式特征</span><span>{{ detailRow.fingerprint_desc }}</span>
          </div>
        </div>
        <div class="sec">
          <div class="sec-t">占用状态（规则独占）</div>
          <el-alert
            v-if="detailRow.bound_supplier_name"
            type="warning"
            :closable="false"
            show-icon
            :title="`已被「${detailRow.bound_supplier_name}」占用。其他供应商不可重复绑定。`"
          />
          <el-alert v-else type="success" :closable="false" show-icon title="当前未被占用，可绑定任意供应商。" />
        </div>
        <div class="sec">
          <div class="sec-t">覆盖的 PDF 格式</div>
          <el-table :data="detailRow.formats" border size="small">
            <el-table-column prop="label" label="写法" width="130" />
            <el-table-column prop="sample" label="原文示例" min-width="200" class-name="mono" />
            <el-table-column prop="models" label="型号" width="130" />
          </el-table>
          <div v-if="!detailRow.formats.length" class="desc">（未登记格式清单）</div>
        </div>
        <div class="sec">
          <div class="sec-t">规则卡（AI 提取，人话版）</div>
          <pre class="cardbox">{{ detailRow.rule_card || '（暂无规则卡）' }}</pre>
        </div>
        <div class="sec">
          <div class="sec-t">代表样本节选</div>
          <pre class="sample">{{ detailRow.sample_excerpt || '（暂无样本）' }}</pre>
        </div>
        <div class="toolbar">
          <el-button @click="copyText(detailRow.rule_card, '规则卡已复制，可粘贴给 AI 说明要改什么')">复制规则卡</el-button>
        </div>
      </template>
    </el-drawer>

    <!-- 绑定供应商抽屉 -->
    <el-drawer v-model="bindVisible" title="绑定供应商" size="520px">
      <template v-if="bindRow">
        <el-alert type="info" :closable="false" show-icon class="tip"
          title="规则独占：一条规则只能一家供应商用。改绑会释放原占用；供应商档案页的下拉同步显示（两处同一张表）。" />
        <div class="sec">
          <div class="sec-t">当前占用</div>
          <el-alert v-if="bindRow.bound_supplier_name" type="warning" :closable="false"
            :title="`当前由「${bindRow.bound_supplier_name}」占用`" />
          <el-alert v-else type="success" :closable="false" title="当前未被占用" />
        </div>
        <div class="sec">
          <div class="sec-t">选择供应商</div>
          <el-select v-model="bindSupplierId" filterable placeholder="请选择供应商" style="width: 100%">
            <el-option
              v-for="s in supplierOptions"
              :key="s.id"
              :label="s.name"
              :value="s.id"
            />
          </el-select>
          <div class="desc">提示：若目标供应商已在档案页绑定了别的规则，不冲突；一条规则仅占一家。</div>
        </div>
        <div class="toolbar">
          <el-button type="primary" :loading="bindSaving" @click="doBind">保存绑定</el-button>
          <el-button v-if="bindRow.bound_supplier_name" type="danger" plain @click="doUnbind">解除占用</el-button>
        </div>
      </template>
    </el-drawer>

    <!-- 新增规则弹窗（2200px） -->
    <el-dialog
      v-model="newRuleVisible"
      title="新增规则 · 生成样本提示词"
      width="2200px"
      top="3vh"
      class="rule-dialog"
      :close-on-click-modal="false"
    >
      <div class="sec">
        <div class="sec-t">① 选择供应商（规则独占，新增后即归这家）</div>
        <div class="inline">
          <el-select v-model="newSupplierId" filterable placeholder="— 请选择供应商 —" style="width: 320px" @change="onNewSupplier">
            <el-option v-for="s in supplierOptions" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
          <span class="desc">{{ supplierHint }}</span>
        </div>
      </div>

      <div class="sec">
        <div class="sec-t">② 选择样本方式</div>
        <div class="inline">
          <el-button :type="pickMode === 'folder' ? 'primary' : 'default'" @click="chooseFiles('folder')">
            选择文件夹 · 整批找规律
          </el-button>
          <el-button :type="pickMode === 'file' ? 'primary' : 'default'" @click="chooseFiles('file')">
            选择文件 · 单份精准解析
          </el-button>
          <span class="desc">{{ pickModeHint }}</span>
        </div>
        <div v-if="pickedFiles.length" class="picked">
          <div class="picked-title">
            {{ pickMode === 'folder' ? '整批文件（相对路径）' : '目标文件（相对路径）' }}：
          </div>
          <div v-for="(p, i) in pickedPaths" :key="i" class="mono picked-path">{{ p }}</div>
          <el-button link type="danger" size="small" @click="clearPicked">清空</el-button>
        </div>
        <!-- 隐藏的文件输入：文件夹模式用 directory 属性 -->
        <input
          ref="folderInput"
          type="file"
          multiple
          webkitdirectory
          directory
          accept=".pdf,application/pdf"
          style="display: none"
          @change="onPickedChange"
        />
        <input
          ref="fileInput"
          type="file"
          accept=".pdf,application/pdf"
          style="display: none"
          @change="onPickedChange"
        />
      </div>

      <div class="sec">
        <div class="sec-t">③ 生成并复制提示词</div>
        <div class="inline">
          <el-button type="primary" :loading="promptLoading" @click="genPrompt">生成提示词</el-button>
          <el-button v-if="promptText" @click="copyText(promptText, '提示词已复制，发给 AI 即可')">复制提示词</el-button>
        </div>
        <pre v-if="promptText" class="prompt-box">{{ promptText }}</pre>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Edit } from '@element-plus/icons-vue'
import {
  bindPdfRuleManage,
  buildPdfRulePrompt,
  listPdfRuleManage,
  unbindPdfRuleManage,
  updatePdfRuleManage,
  type PdfRuleManageItem,
} from '@/api/productHp'
import { listSuppliers } from '@/api/purchase'
import type { Supplier } from '@/api/purchase'

const loading = ref(false)
const rows = ref<PdfRuleManageItem[]>([])
const suppliers = ref<Supplier[]>([])
const supplierOptions = computed(() => suppliers.value.filter(s => s.is_active !== false))

async function load() {
  loading.value = true
  try {
    rows.value = await listPdfRuleManage()
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await load()
  try {
    suppliers.value = await listSuppliers({ limit: 1000 })
  } catch { /* 供应商列表失败不阻断规则页 */ }
})

// ---- 行内改名（名称旁的铅笔按钮） ----
const editingKey = ref<string | null>(null)
const editValue = ref('')
function startRename(row: PdfRuleManageItem) {
  editingKey.value = row.rule_key
  editValue.value = row.rule_name
}
function cancelRename() {
  editingKey.value = null
  editValue.value = ''
}
async function saveRename(row: PdfRuleManageItem) {
  const name = String(editValue.value || '').trim()
  if (!name) {
    ElMessage.warning('规则名不能为空')
    return
  }
  if (name === row.rule_name) {
    cancelRename()
    return
  }
  try {
    await updatePdfRuleManage(row.rule_key, { rule_name: name })
    ElMessage.success('规则名称已保存（存库即生效）')
    cancelRename()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
  await load()
}

// ---- 详情抽屉 ----
const detailVisible = ref(false)
const detailRow = ref<PdfRuleManageItem | null>(null)
function openDetail(row: PdfRuleManageItem) {
  detailRow.value = row
  detailVisible.value = true
}

// ---- 绑定抽屉 ----
const bindVisible = ref(false)
const bindRow = ref<PdfRuleManageItem | null>(null)
const bindSupplierId = ref<number | null>(null)
const bindSaving = ref(false)
function openBind(row: PdfRuleManageItem) {
  bindRow.value = row
  bindSupplierId.value = row.bound_supplier_id ?? null
  bindVisible.value = true
}
async function doBind() {
  if (!bindSupplierId.value) {
    ElMessage.warning('请选择供应商')
    return
  }
  bindSaving.value = true
  try {
    await bindPdfRuleManage(bindRow.value!.rule_key, bindSupplierId.value)
    ElMessage.success('已绑定供应商，供应商档案页同步显示')
    bindVisible.value = false
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '绑定失败')
  } finally {
    bindSaving.value = false
  }
}
async function doUnbind() {
  try {
    await unbindPdfRuleManage(bindRow.value!.rule_key)
    ElMessage.success('已解除占用，规则可被其他供应商绑定')
    bindVisible.value = false
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '解绑失败')
  }
}

// ---- 新增规则弹窗 ----
const newRuleVisible = ref(false)
const newSupplierId = ref<number | null>(null)
const pickMode = ref<'folder' | 'file' | null>(null)
const pickedFiles = ref<File[]>([])
const promptText = ref('')
const promptLoading = ref(false)
const folderInput = ref<HTMLInputElement | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)

const supplierHint = computed(() => {
  if (!newSupplierId.value) return '规则独占：一条规则只归一家供应商；提示词会带上这家，AI 写入后直接绑定。'
  const name = suppliers.value.find(s => s.id === newSupplierId.value)?.name || ''
  const occupied = rows.value.find(r => r.bound_supplier_id === newSupplierId.value)
  return occupied
    ? `已选「${name}」。该供应商已有规则「${occupied.rule_name}」，新增规则会与它并列（同一家可有多条规则）。`
    : `已选「${name}」，提示词将带上 supplier_id=${newSupplierId.value}，AI 写入后直接绑定到这家。`
})
const pickModeHint = computed(() => {
  if (pickMode.value === 'folder') return `已选文件夹 · 整批 ${pickedFiles.value.length} 份 PDF，将归纳通用规律`
  if (pickMode.value === 'file') return '已选文件 · 针对这 1 份 PDF 精准解析'
  return '未选择'
})
const pickedPaths = computed(() =>
  pickedFiles.value.map(f => (f as any).webkitRelativePath || f.name),
)

function openNewRule() {
  newSupplierId.value = null
  pickMode.value = null
  pickedFiles.value = []
  promptText.value = ''
  newRuleVisible.value = true
}
function onNewSupplier() { /* 提示由 computed 派生 */ }
function chooseFiles(mode: 'folder' | 'file') {
  pickMode.value = mode
  pickedFiles.value = []
  promptText.value = ''
  if (mode === 'folder') folderInput.value?.click()
  else fileInput.value?.click()
}
function onPickedChange(e: Event) {
  const input = e.target as HTMLInputElement
  const files = Array.from(input.files || []).filter(f => f.name.toLowerCase().endsWith('.pdf'))
  pickedFiles.value = files
  input.value = ''
}
function clearPicked() {
  pickedFiles.value = []
  promptText.value = ''
}
async function genPrompt() {
  if (!newSupplierId.value) {
    ElMessage.warning('请先选择供应商')
    return
  }
  if (!pickMode.value || !pickedFiles.value.length) {
    ElMessage.warning('请先选择文件夹或文件')
    return
  }
  promptLoading.value = true
  try {
    const paths = pickedFiles.value.map(f => (f as any).webkitRelativePath || f.name)
    const res = await buildPdfRulePrompt(pickedFiles.value, newSupplierId.value, pickMode.value, paths)
    promptText.value = res.prompt
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '生成提示词失败')
  } finally {
    promptLoading.value = false
  }
}

async function copyText(text: string, okMsg: string) {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success(okMsg)
  } catch {
    ElMessage.warning('浏览器不支持自动复制，请手动选中复制')
  }
}
</script>

<style scoped>
.card-header { display: flex; align-items: center; justify-content: space-between; }
.title { font-size: 17px; font-weight: 600; }
.subtitle { font-size: 12px; color: #909399; margin-top: 2px; }
.toolbar { display: flex; align-items: center; gap: 10px; margin: 12px 0; }
.toolbar__spacer { flex: 1; }
.tip { margin-bottom: 12px; }
.mono { font-family: Consolas, Monaco, monospace; font-size: 12px; }
.desc { color: #909399; font-size: 12px; margin-top: 3px; line-height: 1.5; }
.desc-line { color: #909399; font-size: 12px; }
.name-edit { display: flex; align-items: center; gap: 4px; min-height: 24px; }
.name-text { font-size: 13px; font-weight: 500; color: #303133; word-break: break-all; }
.name-edit-btn { padding: 2px; margin-left: 2px; }
.name-input { width: 160px; }
.fingerprint { font-size: 12.5px; line-height: 1.6; }
.time { font-size: 11.5px; color: #909399; line-height: 1.5; }
.detail-hd { margin-bottom: 12px; }
.badge { background: #f4e8ff; color: #8b3dc4; padding: 2px 8px; border-radius: 4px; }
.sec { margin-bottom: 16px; }
.sec-t {
  font-size: 13px; font-weight: 600; color: #606266;
  margin-bottom: 8px; padding-left: 8px; border-left: 3px solid #409eff;
}
.kv { display: grid; grid-template-columns: 90px 1fr; gap: 8px 12px; font-size: 13px; }
.kv .k { color: #909399; }
.cardbox {
  background: #fafbfc; border: 1px solid #e4e7ed; border-radius: 6px;
  padding: 11px 13px; font-size: 12.5px; white-space: pre-wrap; line-height: 1.7;
  max-height: 320px; overflow: auto;
}
.sample {
  background: #f8f8f8; border: 1px solid #e4e7ed; border-radius: 6px;
  padding: 9px 11px; font-family: Consolas, Monaco, monospace; font-size: 11.5px;
  white-space: pre-wrap; max-height: 180px; overflow: auto;
}
.inline { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.picked {
  border: 1px solid #e4e7ed; border-radius: 6px; padding: 9px 11px; margin-top: 10px;
  font-size: 12px; background: #fafbfc;
}
.picked-title { font-weight: 600; margin-bottom: 4px; }
.picked-path { color: #555; word-break: break-all; line-height: 1.5; }
.prompt-box {
  background: #263238; color: #a5d6a7; border-radius: 5px; padding: 12px 14px;
  font-family: Consolas, Monaco, monospace; font-size: 11.5px;
  white-space: pre-wrap; line-height: 1.65; max-height: 320px; overflow: auto; margin-top: 10px;
}
.rule-dialog :deep(.el-dialog__body) { padding-top: 4px; }
</style>
