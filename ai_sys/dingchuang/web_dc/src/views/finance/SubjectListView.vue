<template>
  <el-card shadow="never" class="subject-card">
    <div v-loading="loading" class="subject-layout">
      <aside class="subject-side">
        <div class="side-head">
          <div class="side-title">
            <span>科目树</span>
            <div class="side-title-right">
              <span class="side-count">{{ subjects.length }} 个科目</span>
              <button class="new-subject-btn" :title="selectedSubject ? `在「${selectedSubject.name}」下新建下级科目` : '新建一级科目'"
                @click="openCreate(selectedSubject ?? null)">＋ 新建科目</button>
            </div>
          </div>
          <div class="side-tools">
            <el-select v-model="filterCategory" placeholder="全部类别" clearable style="width: 116px">
              <el-option
                v-for="(label, value) in SUBJECT_CATEGORY_LABELS"
                :key="value"
                :label="label"
                :value="value"
              />
            </el-select>
            <el-input
              v-model="keyword"
              placeholder="编码 / 名称"
              clearable
              style="flex: 1; min-width: 0"
            />
          </div>
        </div>
        <el-tree
          ref="treeRef"
          class="subject-tree"
          :data="tree"
          node-key="id"
          :props="{ children: 'children', label: 'name' }"
          :filter-node-method="filterTreeNode"
          :current-node-key="selectedId ?? undefined"
          default-expand-all
          highlight-current
          @node-click="handleNodeClick"
        >
          <template #default="{ data }">
            <div class="tree-node">
              <span class="tree-code">{{ data.code }}</span>
              <span class="tree-name">{{ data.name }}</span>
              <span v-if="data.children?.length" class="tree-count">{{ data.children.length }}</span>
            </div>
          </template>
        </el-tree>
        <div class="side-foot">点击节点查看科目详情与直接下级</div>
      </aside>

      <section class="subject-main">
        <div class="main-head">
          <div class="crumb">
            <template v-if="selectedPath.length">
              <span v-for="(node, index) in selectedPath" :key="node.id">
                <span :class="{ cur: index === selectedPath.length - 1 }">{{ node.name }}</span>
                <span v-if="index < selectedPath.length - 1" class="sep">/</span>
              </span>
              <span class="sep">/</span>
              <b>{{ selectedSubject?.code }}</b>
            </template>
            <span v-else>请选择科目</span>
          </div>
          <div class="main-actions">
            <button class="child-btn" :class="`lv-${Math.min(selectedSubject?.level || 0, 3)}`"
              :style="{ marginLeft: (selectedSubject?.level || 0) * 10 + 'px' }"
              :disabled="!selectedSubject"
              :title="`在该科目下新增第 ${(selectedSubject?.level || 0) + 1} 级下级科目`"
              @click="addChild">
              ＋ 添加下级<span class="child-btn__tgt">→建{{ levelLabel((selectedSubject?.level || 0) + 1) }}</span>
            </button>
            <el-button link type="primary" :disabled="!selectedSubject" @click="copySelected">复制</el-button>
            <el-button link type="primary" :disabled="!selectedSubject" @click="editSelected">编辑</el-button>
            <el-button link type="primary" :disabled="!selectedSubject" @click="toggleSelected">
              {{ selectedSubject?.is_active ? '停用' : '启用' }}
            </el-button>
            <el-button link type="danger" :disabled="!selectedSubject" @click="deleteSelected">删除</el-button>
          </div>
        </div>

        <div v-if="selectedSubject" class="detail-panel">
          <div class="detail-title"><span class="bar"></span>当前科目</div>
          <div class="detail-grid">
            <div class="detail-item"><span class="label">科目编码</span><span class="value mono">{{ selectedSubject.code }}</span></div>
            <div class="detail-item"><span class="label">科目名称</span><span class="value">{{ selectedSubject.name }}</span></div>
            <div class="detail-item">
              <span class="label">类别</span>
              <span class="value">
                <el-tag size="small" :type="categoryTagType(selectedSubject.category)">
                  {{ SUBJECT_CATEGORY_LABELS[selectedSubject.category as SubjectCategory] || selectedSubject.category }}
                </el-tag>
              </span>
            </div>
            <div class="detail-item"><span class="label">余额方向</span><span class="value">{{ selectedSubject.direction === 'debit' ? '借' : '贷' }}</span></div>
            <div class="detail-item">
              <span class="label">辅助核算</span>
              <span class="value">
                <template v-if="selectedSubject.auxiliary_codes?.length">
                  <el-tag v-for="code in selectedSubject.auxiliary_codes" :key="code" size="small" type="info" style="margin-right: 4px">
                    {{ dimNameMap[code] || code }}
                  </el-tag>
                </template>
                <span v-else>—</span>
              </span>
            </div>
            <div class="detail-item">
              <span class="label">状态</span>
              <span class="value">
                <el-tag :type="selectedSubject.is_active ? 'success' : 'info'" size="small">
                  {{ selectedSubject.is_active ? '启用' : '停用' }}
                </el-tag>
              </span>
            </div>
            <div class="detail-item"><span class="label">层级</span><span class="value">{{ levelLabel((selectedSubject.level || 0) + 1) }}科目</span></div>
            <div class="detail-item"><span class="label">上级科目</span><span class="value">{{ selectedSubject.parent_id ? parentLabel(selectedSubject.parent_id) : '—' }}</span></div>
            <div class="detail-item"><span class="label">备注</span><span class="value">{{ selectedSubject.remark || '—' }}</span></div>
          </div>
        </div>

        <div class="sub-head">
          <span class="sub-title">直接下级</span>
          <span class="sub-count">{{ selectedChildren.length ? `共 ${selectedChildren.length} 条` : '当前科目无下级' }}</span>
        </div>
        <div class="sub-table">
          <el-table
            v-if="selectedChildren.length"
            :data="selectedChildren"
            row-key="id"
            size="small"
            stripe
            border
            @row-click="handleRowClick"
          >
            <el-table-column prop="code" label="科目编码" width="230" />
            <el-table-column prop="name" label="科目名称" min-width="180" />
            <el-table-column label="辅助核算" min-width="200">
              <template #default="{ row }">
                <template v-if="row.auxiliary_codes?.length">
                  <el-tag v-for="code in row.auxiliary_codes" :key="code" size="small" type="info" style="margin-right: 4px">
                    {{ dimNameMap[code] || code }}
                  </el-tag>
                </template>
                <span v-else>—</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
                  {{ row.is_active ? '启用' : '停用' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="400" fixed="right">
              <template #default="{ row }">
                <button
                  class="child-btn"
                  :class="`lv-${Math.min(row.level || 0, 3)}`"
                  :style="{ marginLeft: (row.level || 0) * 10 + 'px' }"
                  :title="`在该科目下新增第 ${(row.level || 0) + 1} 级下级科目`"
                  @click.stop="openCreate(row)"
                >
                  ＋ 添加下级<span class="child-btn__tgt">→建{{ levelLabel((row.level || 0) + 1) }}</span>
                </button>
                <el-button link type="primary" @click.stop="openCopy(row)">复制</el-button>
                <el-button link type="primary" @click.stop="openEdit(row)">编辑</el-button>
                <el-button link type="primary" @click.stop="handleToggle(row)">
                  {{ row.is_active ? '停用' : '启用' }}
                </el-button>
                <el-button link type="danger" @click.stop="handleDelete(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div v-else class="empty">该科目为末级科目，可在上方直接「添加下级」</div>
        </div>
      </section>
    </div>

    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="520px">
      <el-alert
        v-if="copying"
        type="success"
        :closable="false"
        show-icon
        style="margin-bottom: 16px"
        :title="`已复制科目属性并自动生成编码 ${form.code}，只需修改名称即可保存`"
      />
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="上级科目">
          <el-select
            v-model="form.parent_id"
            placeholder="不选则为一级科目"
            clearable
            filterable
            style="width: 100%"
          >
            <el-option
              v-for="s in parentOptions"
              :key="s.id"
              :label="`${s.code} ${s.name}`"
              :value="s.id"
              :disabled="editing ? s.id === editing.id : false"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="科目编码" prop="code">
          <el-input v-model="form.code" placeholder="如 1002 或 1002.01" />
        </el-form-item>
        <el-form-item label="科目名称" prop="name">
          <el-input v-model="form.name" placeholder="如 银行存款" />
        </el-form-item>
        <el-form-item label="类别" prop="category">
          <el-select v-model="form.category" style="width: 100%">
            <el-option
              v-for="(label, value) in SUBJECT_CATEGORY_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="余额方向" prop="direction">
          <el-select v-model="form.direction" style="width: 100%">
            <el-option label="借" value="debit" />
            <el-option label="贷" value="credit" />
          </el-select>
        </el-form-item>
        <el-form-item label="辅助核算">
          <el-select v-model="form.auxiliary_codes" multiple style="width: 100%">
            <el-option
              v-for="d in dimensions"
              :key="d.id"
              :label="d.name"
              :value="d.code"
              :disabled="!d.is_active && !form.auxiliary_codes.includes(d.code)"
            />
          </el-select>
          <div class="form-tip">勾选后，该科目记账时必须填写对应辅助项</div>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="可留空" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  SUBJECT_CATEGORY_LABELS,
  createSubject,
  deleteSubject,
  listDimensions,
  listSubjects,
  updateSubject,
  type AccountingSubject,
  type AuxiliaryDimension,
  type SubjectCategory,
} from '@/api/accounting'

interface TreeNode extends AccountingSubject {
  children?: TreeNode[]
  level?: number
}

const CN_LEVELS = ['一', '二', '三', '四', '五', '六', '七', '八', '九', '十']
function levelLabel(level: number): string {
  return CN_LEVELS[level - 1] || String(level)
}

const loading = ref(false)
const saving = ref(false)
const subjects = ref<AccountingSubject[]>([])
const dimensions = ref<AuxiliaryDimension[]>([])
const keyword = ref('')
const filterCategory = ref<SubjectCategory | ''>('')
const dialogVisible = ref(false)
const editing = ref<AccountingSubject | null>(null)
const copying = ref(false)
const presetParent = ref<number | null>(null)
const formRef = ref<FormInstance>()
const treeRef = ref()
const selectedId = ref<number | null>(null)

const form = ref({
  parent_id: null as number | null,
  code: '',
  name: '',
  category: 'asset' as SubjectCategory,
  direction: 'debit' as 'debit' | 'credit',
  auxiliary_codes: [] as string[],
  remark: '',
})

const rules: FormRules = {
  code: [{ required: true, message: '请填写科目编码', trigger: 'blur' }],
  name: [{ required: true, message: '请填写科目名称', trigger: 'blur' }],
}

const dialogTitle = computed(() =>
  editing.value ? '编辑科目' : copying.value ? '复制科目' : form.value.parent_id ? '添加下级科目' : '新建科目',
)

const dimNameMap = computed(() => {
  const map: Record<string, string> = {}
  dimensions.value.forEach((d) => (map[d.code] = d.name))
  return map
})

function buildTree(rows: AccountingSubject[]): TreeNode[] {
  const map = new Map<number, TreeNode>()
  rows.forEach((r) => map.set(r.id, { ...r, children: [] }))
  const roots: TreeNode[] = []
  rows.forEach((r) => {
    const node = map.get(r.id)!
    const parent = r.parent_id != null ? map.get(r.parent_id) : undefined
    if (parent) parent.children!.push(node)
    else roots.push(node)
  })
  map.forEach((node) => {
    if (!node.children!.length) delete node.children
  })
  const fillLevel = (nodes: TreeNode[], level: number) => {
    nodes.forEach((n) => {
      n.level = level
      if (n.children) fillLevel(n.children, level + 1)
    })
  }
  fillLevel(roots, 0)
  return roots
}

function findNode(nodes: TreeNode[], id: number): TreeNode | undefined {
  for (const node of nodes) {
    if (node.id === id) return node
    if (node.children) {
      const hit = findNode(node.children, id)
      if (hit) return hit
    }
  }
  return undefined
}

const allTree = computed(() => buildTree(subjects.value))

// 关键字/类别过滤后仍保留祖先节点，保证树形结构完整
const tree = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  const cat = filterCategory.value || null
  const match = (row: AccountingSubject) =>
    (!kw ||
      row.code.toLowerCase().includes(kw) ||
      row.name.toLowerCase().includes(kw)) &&
    (!cat || row.category === cat)
  if (!kw && !cat) return allTree.value

  const keep = new Set<number>()
  const byId = new Map(subjects.value.map((s) => [s.id, s]))
  const markWithAncestors = (row: AccountingSubject) => {
    let cur: AccountingSubject | undefined = row
    while (cur && !keep.has(cur.id)) {
      keep.add(cur.id)
      cur = cur.parent_id != null ? byId.get(cur.parent_id) : undefined
    }
  }
  subjects.value.forEach((s) => {
    if (match(s)) markWithAncestors(s)
  })
  return buildTree(subjects.value.filter((s) => keep.has(s.id)))
})

const selectedSubject = computed(() =>
  selectedId.value != null ? findNode(allTree.value, selectedId.value) : undefined,
)
const selectedChildren = computed<TreeNode[]>(() => selectedSubject.value?.children || [])
const subjectById = computed(() => new Map(subjects.value.map((s) => [s.id, s])))
const selectedPath = computed<TreeNode[]>(() => {
  const path: TreeNode[] = []
  let cur = selectedSubject.value
  const byId = subjectById.value
  while (cur) {
    path.unshift(cur)
    const parentId = cur.parent_id
    cur = parentId != null ? (byId.get(parentId) as TreeNode | undefined) : undefined
  }
  return path
})

watch([keyword, filterCategory], () => {
  treeRef.value?.filter(keyword.value)
})

function filterTreeNode(value: string, data: TreeNode): boolean {
  const kw = (value || '').trim().toLowerCase()
  const kwOk = !kw || data.code.toLowerCase().includes(kw) || data.name.toLowerCase().includes(kw)
  const catOk = !filterCategory.value || data.category === filterCategory.value
  return kwOk && catOk
}

function handleNodeClick(data: TreeNode) {
  selectedId.value = data.id
}

function handleRowClick(row: TreeNode) {
  selectedId.value = row.id
}

function parentLabel(parentId: number): string {
  const parent = subjectById.value.get(parentId)
  return parent ? `${parent.code} ${parent.name}` : '—'
}

function addChild() {
  if (selectedSubject.value) openCreate(selectedSubject.value)
}
function copySelected() {
  if (selectedSubject.value) openCopy(selectedSubject.value)
}
function editSelected() {
  if (selectedSubject.value) openEdit(selectedSubject.value)
}
function toggleSelected() {
  if (selectedSubject.value) handleToggle(selectedSubject.value)
}
function deleteSelected() {
  if (selectedSubject.value) handleDelete(selectedSubject.value)
}

const parentOptions = computed(() =>
  subjects.value.filter((s) => !editing.value || s.id !== editing.value.id),
)

async function loadAll() {
  loading.value = true
  try {
    const [subs, dims] = await Promise.all([listSubjects(), listDimensions()])
    subjects.value = subs
    dimensions.value = dims
    if (selectedId.value == null || !subs.some((s) => s.id === selectedId.value)) {
      selectedId.value = subs[0]?.id ?? null
    }
  } finally {
    loading.value = false
  }
}

function openCreate(parent?: AccountingSubject | null) {
  editing.value = null
  copying.value = false
  presetParent.value = parent ? parent.id : null
  form.value = {
    parent_id: parent ? parent.id : null,
    code: '',
    name: '',
    category: parent ? parent.category : 'asset',
    direction: parent ? parent.direction : 'debit',
    auxiliary_codes: [],
    remark: '',
  }
  dialogVisible.value = true
}

// 复制科目：属性全带出，编码自动取同级最大序号 +1
function suggestCopyCode(row: AccountingSubject): string {
  const siblings = subjects.value.filter(
    (s) => s.parent_id === row.parent_id && s.id !== row.id,
  )
  const raw = row.code || ''
  const dot = raw.lastIndexOf('.')
  // 拆出"前缀 + 末段序号"，如 6601.09 -> 前缀 6601.、序号 09；660201 -> 若父编码是 6602 则序号 01
  let prefix = ''
  let seq = raw
  if (dot >= 0) {
    prefix = raw.slice(0, dot + 1)
    seq = raw.slice(dot + 1)
  } else {
    const parent = row.parent_id != null ? subjects.value.find((s) => s.id === row.parent_id) : null
    if (parent && raw.startsWith(parent.code) && raw.length > parent.code.length) {
      prefix = parent.code
      seq = raw.slice(parent.code.length)
    }
  }
  const width = seq.length || 2
  let max = parseInt(seq, 10) || 0
  for (const s of siblings) {
    let sc = s.code || ''
    if (prefix) {
      if (!sc.startsWith(prefix)) continue
      sc = sc.slice(prefix.length)
    }
    const n = parseInt(sc, 10)
    if (!Number.isNaN(n) && n > max) max = n
  }
  const next = String(max + 1).padStart(width, '0')
  return `${prefix}${next}`
}

function openCopy(row: AccountingSubject) {
  editing.value = null
  copying.value = true
  presetParent.value = row.parent_id
  form.value = {
    parent_id: row.parent_id,
    code: suggestCopyCode(row),
    name: `${row.name}（副本）`,
    category: row.category,
    direction: row.direction,
    auxiliary_codes: [...row.auxiliary_codes],
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

function openEdit(row: AccountingSubject) {
  editing.value = row
  copying.value = false
  presetParent.value = null
  form.value = {
    parent_id: row.parent_id,
    code: row.code,
    name: row.name,
    category: row.category,
    direction: row.direction,
    auxiliary_codes: [...row.auxiliary_codes],
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const data = {
    code: form.value.code.trim(),
    name: form.value.name.trim(),
    category: form.value.category,
    direction: form.value.direction,
    parent_id: form.value.parent_id,
    auxiliary_codes: form.value.auxiliary_codes,
    remark: form.value.remark.trim() || null,
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateSubject(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createSubject(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadAll()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: AccountingSubject) {
  await updateSubject(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadAll()
}

async function handleDelete(row: AccountingSubject) {
  try {
    await ElMessageBox.confirm(`确定删除科目「${row.code} ${row.name}」吗？`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteSubject(row.id)
  ElMessage.success('删除成功')
  await loadAll()
}

function categoryTagType(category: string) {
  return ['asset', 'cost'].includes(category)
    ? 'primary'
    : ['liability', 'equity'].includes(category)
      ? 'warning'
      : 'info'
}

onMounted(loadAll)
</script>

<style scoped>
.subject-card :deep(.el-card__body) {
  padding: 0;
}

.subject-layout {
  display: flex;
  min-height: 660px;
}

.subject-side {
  width: 300px;
  flex: none;
  border-right: 1px solid #ebeef5;
  background: #fbfcfe;
  display: flex;
  flex-direction: column;
}

.side-head {
  padding: 14px;
  border-bottom: 1px solid #ebeef5;
  background: #fff;
}

.side-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
  font-size: 14px;
}

.side-count {
  font-size: 11px;
  color: #909399;
  font-weight: 400;
}

.side-title-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.new-subject-btn {
  padding: 3px 9px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  line-height: 18px;
  border: 1px solid #409eff;
  background: #409eff;
  color: #fff;
  white-space: nowrap;
  transition: filter 0.12s;
}
.new-subject-btn:hover {
  filter: brightness(0.96);
}

.side-tools {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}

.subject-tree {
  flex: 1;
  overflow: auto;
  padding: 8px 6px;
  background: #fbfcfe;
}

.subject-tree :deep(.el-tree-node__content) {
  height: 32px;
}

.subject-tree :deep(.el-tree-node.is-current > .el-tree-node__content) {
  background: #ecf5ff;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-width: 0;
  padding-right: 8px;
}

.tree-code {
  font-family: Consolas, Monaco, monospace;
  font-size: 11.5px;
  color: #909399;
  flex: none;
}

.tree-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tree-count {
  font-size: 10px;
  color: #909399;
  background: #eef0f4;
  border-radius: 8px;
  padding: 0 6px;
  flex: none;
}

.side-foot {
  padding: 9px 14px;
  border-top: 1px solid #ebeef5;
  color: #909399;
  font-size: 11px;
  background: #fff;
}

.subject-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.main-head {
  padding: 14px 18px;
  border-bottom: 1px solid #ebeef5;
  background: #fff;
}

.crumb {
  font-size: 12px;
  color: #909399;
  margin-bottom: 10px;
}

.crumb .sep {
  margin: 0 6px;
  color: #c0c4cc;
}

.crumb .cur {
  color: #409eff;
  font-weight: 600;
}

.crumb b {
  color: #409eff;
}

.main-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.action-gap {
  flex: 1;
}

.detail-panel {
  padding: 16px 18px;
  background: #fcfdff;
  border-bottom: 1px solid #ebeef5;
}

.detail-title {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.detail-title .bar {
  width: 3px;
  height: 14px;
  background: #409eff;
  border-radius: 2px;
}

.detail-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px 22px;
}

.detail-item {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  min-width: 0;
}

.detail-item .label {
  color: #909399;
  width: 64px;
  flex: none;
}

.detail-item .value {
  font-weight: 500;
  word-break: break-all;
  min-width: 0;
}

.mono {
  font-family: Consolas, Monaco, monospace;
}

.sub-head {
  padding: 11px 18px;
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid #ebeef5;
  background: #fff;
}

.sub-title {
  font-weight: 600;
  font-size: 13px;
}

.sub-count {
  color: #909399;
  font-size: 11.5px;
}

.sub-table {
  flex: 1;
  overflow: auto;
}

.empty {
  padding: 36px;
  text-align: center;
  color: #909399;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  line-height: 1.4;
  margin-top: 4px;
}

/* 「添加下级」按钮：按科目层级缩进 + 颜色分级 + 目标层级徽标 */
.child-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  line-height: 18px;
  border: 1px solid transparent;
  white-space: nowrap;
  transition: filter 0.12s, transform 0.12s;
}
.child-btn:hover {
  filter: brightness(0.96);
  transform: translateY(-1px);
}
.child-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
.child-btn__tgt {
  font-size: 10px;
  opacity: 0.9;
  border-left: 1px solid currentColor;
  padding-left: 6px;
}
.child-btn.lv-0 { background: #409eff; color: #fff; border-color: #409eff; }
.child-btn.lv-1 { background: #66b1ff; color: #fff; border-color: #66b1ff; }
.child-btn.lv-2 { background: #ecf5ff; color: #409eff; border-color: #b3d8ff; }
.child-btn.lv-3 { background: #f4f4f5; color: #909399; border-color: #e9e9eb; }
</style>
