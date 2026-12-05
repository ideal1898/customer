<template>
  <div class="page">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <div>
            <div class="title">产品文件导入解析规则</div>
            <div class="subtitle">PDF / Excel 规则合并管理，按文件类型分流；规则组与供应商 1:1，导入写入供应商独立后台表</div>
          </div>
          <el-button type="primary" @click="openGroupDlg()">＋ 规则组</el-button>
          <el-button @click="openGroupList()">规则组管理</el-button>
          <el-button type="primary" @click="openNewRule()">＋ 新增规则 · 生成提示词</el-button>
        </div>
      </template>

      <el-alert type="info" :closable="false" show-icon class="tip">
        <template #title>
          规则本体（指纹/字段定位/清洗）由 AI 按样本生成、维护在代码里；本页管理规则名/规则组/文件类型/占用，新增规则走「生成提示词」交给 AI 开发解析程序。
        </template>
        <template #description>
          指纹不是文件哈希，而是「表头/文本锚点 + 排除字段 + 列数区间」的结构识别，容忍同义字段名与列顺序变化。文件类型由解析程序自动判断（扩展名 → 内容魔数），PDF 规则不参与 Excel 文件匹配，反之亦然。导入类型是人工备注，不参与解析。
        </template>
      </el-alert>

      <div class="toolbar">
        <el-input v-model="search" placeholder="搜索规则名 / 标识 / 规则组 / 供应商" clearable style="width: 280px" />
        <el-select v-model="ftFilter" clearable placeholder="全部文件类型" style="width: 150px">
          <el-option label="PDF" value="pdf" />
          <el-option label="Excel" value="excel" />
        </el-select>
        <div class="toolbar__spacer" />
        <el-tag type="info" size="small">共 {{ filtered.length }} 条</el-tag>
        <el-button size="small" @click="load">刷新</el-button>
      </div>

      <el-table :data="filtered" v-loading="loading" border stripe>
        <el-table-column label="规则名称" min-width="200">
          <template #default="{ row }">
            <div>{{ row.rule_name }}</div>
            <div class="mono desc">{{ row.rule_key }}</div>
          </template>
        </el-table-column>
        <el-table-column label="文件类型" width="100">
          <template #default="{ row }">
            <el-tag :type="row.file_type === 'pdf' ? 'danger' : 'success'" size="small">
              {{ row.file_type === 'pdf' ? 'PDF' : 'Excel' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="导入类型" width="140">
          <template #default="{ row }"><span class="muted">{{ row.import_type || '—' }}</span></template>
        </el-table-column>
        <el-table-column label="所属规则组" min-width="180">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openGroupDlg(row.group_id)">{{ row.group_name || '未入组' }}</el-button>
          </template>
        </el-table-column>
        <el-table-column label="绑定供应商" width="150">
          <template #default="{ row }">{{ row.supplier_name || '—' }}</template>
        </el-table-column>
        <el-table-column label="优先级" width="80" prop="priority" />
        <el-table-column label="格式指纹" min-width="240" prop="fingerprint_desc" show-overflow-tooltip />
        <el-table-column label="后台表" min-width="200">
          <template #default="{ row }">
            <span v-if="row.table_suffix" class="mono tag-blue">basic_product_hp_import_sup_{{ row.table_suffix }}</span>
            <el-tag v-else type="warning" size="small">未配置 · 导入会停下问后缀</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.active ? 'success' : 'info'" size="small">{{ row.active ? '启用' : '停用' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openRuleDetail(row)">规则定义</el-button>
            <el-button link size="small" @click="toggleActive(row)">{{ row.active ? '停用' : '启用' }}</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 规则定义弹窗 -->
    <el-dialog v-model="detailVisible" title="规则定义" width="820px">
      <template v-if="detail">
        <div class="kv"><span class="k">规则名称</span><span>{{ detail.rule_name }}</span>
          <span class="k">标识</span><span class="mono">{{ detail.rule_key }}</span>
          <span class="k">文件类型</span><span>{{ detail.file_type === 'pdf' ? 'PDF' : 'Excel' }}</span>
          <span class="k">所属组</span><span>{{ detail.group_name || '未入组' }}</span></div>
        <div class="sec-t">格式指纹</div>
        <div class="box">{{ detail.fingerprint_desc || '—' }}</div>
        <div class="sec-t">规则卡全文</div>
        <div class="box mono">{{ detail.rule_card || '—' }}</div>
        <div class="sec-t">字段别名库（JSON）</div>
        <div class="box mono">{{ detail.aliases_json || '—' }}</div>
      </template>
    </el-dialog>

    <!-- 规则组编辑弹窗 -->
    <el-dialog v-model="groupDlgVisible" :title="groupForm.id ? '编辑规则组' : '新增规则组'" width="720px">
      <el-form label-width="110px">
        <el-form-item label="规则组名称">
          <el-input v-model="groupForm.name" placeholder="默认：供应商名称_规则组" />
        </el-form-item>
        <el-form-item label="绑定供应商">
          <el-select v-model="groupForm.supplier_id" filterable style="width: 100%" @change="onGroupSupplierChange">
            <el-option v-for="s in suppliers" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="后台表后缀">
          <el-input v-model="groupForm.table_suffix" placeholder="如 zhi，仅 a-z0-9_；留空则导入时停下让 AI 问用户" />
          <div class="tip">写入 basic_product_hp_import_sup_{后缀}。留空不自动建表、不猜后缀、不写主表。</div>
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="groupForm.remark" /></el-form-item>
      </el-form>
      <template v-if="groupForm.id">
        <div class="sec-t">组成员（按 priority 逐条试指纹）</div>
        <el-table :data="groupForm.rules" border size="small">
          <el-table-column label="规则" min-width="180" prop="rule_name" />
          <el-table-column label="类型" width="80">
            <template #default="{ row }">{{ row.file_type === 'pdf' ? 'PDF' : 'Excel' }}</template>
          </el-table-column>
          <el-table-column label="优先级" width="100">
            <template #default="{ row }"><el-input-number v-model="row.priority" :min="1" size="small" /></template>
          </el-table-column>
          <el-table-column label="启用" width="70">
            <template #default="{ row }"><el-checkbox v-model="row.is_active" /></template>
          </el-table-column>
          <el-table-column label="操作" width="70">
            <template #default="{ row }"><el-button link type="danger" size="small" @click="groupForm.rules = groupForm.rules.filter(x => x.rule_key !== row.rule_key)">移除</el-button></template>
          </el-table-column>
        </el-table>
        <el-select v-model="addRuleKey" filterable clearable placeholder="选择规则加入组" style="width: 320px; margin-top: 10px">
          <el-option v-for="r in rules.filter(x => !groupForm.rules.some(g => g.rule_key === x.rule_key))" :key="r.rule_key" :label="`${r.rule_name}（${r.file_type === 'pdf' ? 'PDF' : 'Excel'}）`" :value="r.rule_key" />
        </el-select>
        <el-button size="small" style="margin-left: 8px" @click="addMember">加入</el-button>
      </template>
      <template #footer>
        <el-button @click="groupDlgVisible = false">取消</el-button>
        <el-button type="danger" v-if="groupForm.id" @click="delGroup">删除</el-button>
        <el-button type="primary" :loading="saving" @click="saveGroup">保存</el-button>
      </template>
    </el-dialog>

    <!-- 规则组列表 -->
    <el-dialog v-model="groupListVisible" title="规则组管理" width="900px">
      <el-table :data="groups" border size="small">
        <el-table-column label="组名" min-width="180" prop="name" />
        <el-table-column label="供应商" width="150" prop="supplier_name" />
        <el-table-column label="成员数" width="80"><template #default="{ row }">{{ row.rules.length }}</template></el-table-column>
        <el-table-column label="后台表" min-width="200">
          <template #default="{ row }"><span class="mono">{{ row.target_table || '未配置' }}</span></template>
        </el-table-column>
        <el-table-column label="操作" width="90">
          <template #default="{ row }"><el-button link type="primary" size="small" @click="openGroupDlg(row.id)">编辑</el-button></template>
        </el-table-column>
      </el-table>
    </el-dialog>

    <!-- 新增规则 · 生成提示词 -->
    <el-dialog v-model="newRuleVisible" title="新增规则 · 生成提示词" width="1100px">
      <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px">
        <template #title>选供应商 + 样本文件（Excel/PDF），生成提示词交给 AI 开发解析程序；本机绝对路径选后自动带出，只读。</template>
      </el-alert>
      <div class="inline">
        <span class="lbl">供应商</span>
        <el-select v-model="newSupplierId" filterable placeholder="请选择" style="width: 260px">
          <el-option v-for="s in suppliers" :key="s.id" :label="s.name" :value="s.id" />
        </el-select>
        <span class="lbl">文件类型</span>
        <el-select v-model="newFileType" style="width: 140px">
          <el-option label="自动判断" value="auto" />
          <el-option label="PDF" value="pdf" />
          <el-option label="Excel" value="excel" />
        </el-select>
      </div>
      <div class="sec-t">选择样本文件（可多选）</div>
      <el-upload :auto-upload="false" multiple :file-list="pickedFiles" :on-change="onPick" :on-remove="onRemove" accept=".xlsx,.xls,.xlsm,.pdf">
        <el-button type="primary">选择样本文件</el-button>
      </el-upload>
      <div v-if="pickedFiles.length" class="picked">
        <div class="picked-title">绝对路径已自动带出（只读）</div>
        <div v-for="(f, i) in pickedFiles" :key="i" class="picked-path mono">
          {{ f.name }} → <span class="abs">{{ absOf(f) }}</span>
        </div>
      </div>
      <div class="parse-actions">
        <el-button type="primary" :loading="genLoading" :disabled="!pickedFiles.length || !newSupplierId" @click="genPrompt">生成提示词</el-button>
      </div>
      <div v-if="prompt" class="sec-t">提示词（复制给 AI）</div>
      <div v-if="prompt" class="prompt-box">{{ prompt }}</div>
      <template #footer>
        <el-button @click="newRuleVisible = false">关闭</el-button>
        <el-button v-if="prompt" type="primary" @click="copyPrompt">复制提示词</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  listFileRules, updateFileRule,
  listFileGroups, createFileGroup, updateFileGroup, saveFileGroupMembers, deleteFileGroup,
  buildFileRulePrompt,
  type FileRuleItem, type FileGroupItem, type FileType,
} from '@/api/productHpFileImport'
import { listSuppliers } from '@/api/purchase'
import type { Supplier } from '@/api/purchase'

const LOCAL_SAMPLE_ROOT = 'E:/tool_Chat/WeiXin/样本/'
const rules = ref<FileRuleItem[]>([])
const groups = ref<FileGroupItem[]>([])
const suppliers = ref<Supplier[]>([])
const loading = ref(false)
const search = ref('')
const ftFilter = ref<string>('')

const filtered = computed(() => rules.value.filter(r => {
  const q = search.value.trim().toLowerCase()
  const matchQ = !q || `${r.rule_name} ${r.rule_key} ${r.group_name || ''} ${r.supplier_name || ''}`.toLowerCase().includes(q)
  return matchQ && (!ftFilter.value || r.file_type === ftFilter.value)
}))

async function load() {
  loading.value = true
  try {
    const [r, g, s] = await Promise.all([listFileRules(), listFileGroups(), listSuppliers()])
    rules.value = r as unknown as FileRuleItem[]
    groups.value = g as unknown as FileGroupItem[]
    suppliers.value = s as unknown as Supplier[]
  } finally { loading.value = false }
}
onMounted(load)

const supplierName = (id: number) => suppliers.value.find(s => s.id === id)?.name || ''

async function toggleActive(row: FileRuleItem) {
  await updateFileRule(row.rule_key, { active: !row.active })
  ElMessage.success('已更新状态'); await load()
}

// 规则定义
const detailVisible = ref(false)
const detail = ref<FileRuleItem | null>(null)
function openRuleDetail(row: FileRuleItem) { detail.value = row; detailVisible.value = true }

// 规则组
const groupDlgVisible = ref(false)
const groupListVisible = ref(false)
const saving = ref(false)
const addRuleKey = ref('')
const groupForm = ref<{ id: number | null; name: string; supplier_id: number | null; table_suffix: string; remark: string; rules: any[] }>({
  id: null, name: '', supplier_id: null, table_suffix: '', remark: '', rules: [],
})
let groupManualName = false

function openGroupList() { groupListVisible.value = true }
function openGroupDlg(id?: number) {
  groupListVisible.value = false
  groupManualName = false
  if (id) {
    const g = groups.value.find(x => x.id === id)!
    groupForm.value = { id: g.id, name: g.name, supplier_id: g.supplier_id, table_suffix: g.table_suffix || '', remark: g.remark || '', rules: g.rules.map(r => ({ ...r })) }
  } else {
    const first = suppliers.value[0]
    groupForm.value = {
      id: null, name: first ? `${first.name}_规则组` : '', supplier_id: first?.id ?? null,
      table_suffix: '', remark: '', rules: [],
    }
  }
  addRuleKey.value = ''
  groupDlgVisible.value = true
}
function onGroupSupplierChange(v: number) {
  if (!groupManualName) groupForm.value.name = `${supplierName(v)}_规则组`
}
function addMember() {
  if (!addRuleKey.value) return
  if (groupForm.value.rules.some(r => r.rule_key === addRuleKey.value)) return
  const r = rules.value.find(x => x.rule_key === addRuleKey.value)!
  groupForm.value.rules.push({ rule_key: r.rule_key, rule_name: r.rule_name, file_type: r.file_type, priority: 10, is_active: true })
  addRuleKey.value = ''
}
async function saveGroup() {
  saving.value = true
  try {
    let id = groupForm.value.id
    const payload = {
      name: groupForm.value.name, supplier_id: groupForm.value.supplier_id!,
      table_suffix: groupForm.value.table_suffix || undefined, remark: groupForm.value.remark,
    }
    if (id) await updateFileGroup(id, payload)
    else { const g = await createFileGroup(payload) as unknown as FileGroupItem; id = g.id }
    await saveFileGroupMembers(id!, groupForm.value.rules.map(r => ({ rule_key: r.rule_key, priority: r.priority, is_active: r.is_active })))
    ElMessage.success('规则组已保存'); groupDlgVisible.value = false; await load()
  } finally { saving.value = false }
}
async function delGroup() {
  await ElMessageBox.confirm('确认删除该规则组？组内成员关系会一并删除。', '警告', { type: 'warning' })
  await deleteFileGroup(groupForm.value.id!)
  ElMessage.success('已删除'); groupDlgVisible.value = false; await load()
}

// 新增规则 · 提示词
const newRuleVisible = ref(false)
const newSupplierId = ref<number | null>(null)
const newFileType = ref<'auto' | FileType>('auto')
const pickedFiles = ref<any[]>([])
const prompt = ref('')
const genLoading = ref(false)
function openNewRule() { newRuleVisible.value = true; prompt.value = ''; pickedFiles.value = [] }
function onPick(file: any) {
  const rel = file.raw?.webkitRelativePath || file.name
  pickedFiles.value.push({ name: file.name, rel, uid: file.uid, raw: file.raw })
}
function onRemove(file: any, list: any[]) { pickedFiles.value = list.map(f => ({ name: f.name, rel: f.rel || f.name, uid: f.uid, raw: f.raw })) }
function absOf(f: any) {
  const p = f.raw?.path
  return p ? p : (LOCAL_SAMPLE_ROOT + (f.rel || f.name))
}
async function genPrompt() {
  genLoading.value = true
  try {
    const files = pickedFiles.value.map(f => f.raw).filter(Boolean)
    const rels = pickedFiles.value.map(f => f.rel || f.name)
    const abss = pickedFiles.value.map(f => absOf(f))
    const res = await buildFileRulePrompt(files, newSupplierId.value!, newFileType.value, rels, abss)
    prompt.value = (res as any).prompt || ''
  } finally { genLoading.value = false }
}
async function copyPrompt() {
  try { await navigator.clipboard.writeText(prompt.value); ElMessage.success('已复制') }
  catch { ElMessage.warning('复制失败，请手动选择文本') }
}
</script>

<style scoped>
.card-header { display: flex; align-items: center; gap: 8px; }
.title { font-size: 16px; font-weight: 600; }
.subtitle, .tip { color: var(--el-text-color-secondary); font-size: 12px; }
.toolbar { display: flex; gap: 8px; align-items: center; margin-bottom: 12px; }
.toolbar__spacer { flex: 1; }
.mono { font-family: Consolas, Monaco, monospace; font-size: 12px; }
.desc { color: var(--el-text-color-secondary); font-size: 11px; }
.tag-blue { color: var(--el-color-primary); }
.kv { display: grid; grid-template-columns: 100px 1fr; gap: 8px 12px; font-size: 13px; }
.kv .k { color: var(--el-text-color-secondary); }
.sec-t { font-weight: 600; margin: 14px 0 6px; padding-left: 8px; border-left: 3px solid var(--el-color-primary); }
.box { background: var(--el-fill-color-light); border-radius: 4px; padding: 10px 12px; font-size: 12px; line-height: 1.6; max-height: 200px; overflow: auto; white-space: pre-wrap; }
.inline { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.lbl { color: var(--el-text-color-regular); }
.picked { margin-top: 10px; background: var(--el-fill-color-light); border-radius: 6px; padding: 9px 11px; }
.picked-title { font-size: 12px; color: var(--el-text-color-secondary); margin-bottom: 6px; }
.picked-path { font-size: 11.5px; margin: 2px 0; word-break: break-all; }
.picked-path .abs { color: var(--el-color-success); }
.prompt-box { background: #263238; color: #a5d6a7; border-radius: 6px; padding: 12px 14px; font-family: Consolas, Monaco, monospace; font-size: 11.5px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; max-height: 46vh; overflow: auto; margin-top: 8px; }
.parse-actions { margin-top: 12px; }
</style>
