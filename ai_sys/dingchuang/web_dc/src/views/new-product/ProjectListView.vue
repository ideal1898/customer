<template>
  <el-card shadow="never" class="project-card">
    <div v-loading="loading" class="project-layout">
      <aside class="project-side">
        <div class="side-head">
          <div class="side-title">
            <span>新品项目</span>
            <span class="side-count">{{ allRows.length }} 个项目</span>
          </div>
          <el-select v-model="activeTab" class="status-filter" placeholder="状态筛选">
            <el-option
              v-for="tab in statusFilterOptions"
              :key="tab.value"
              :label="tab.label"
              :value="tab.value"
            />
          </el-select>
          <el-input
            v-model="keyword"
            placeholder="ID / 名称"
            clearable
            class="side-keyword"
          />
        </div>
        <el-tree
          class="project-tree"
          :data="treeRows"
          node-key="id"
          :props="{ children: 'children', label: 'name' }"
          :current-node-key="selectedId ?? undefined"
          default-expand-all
          highlight-current
          @node-click="handleNodeClick"
        >
          <template #default="{ data }">
            <div class="tree-node">
              <span class="tree-name" :class="{ 'is-parent': data.has_children }">{{ data.name }}</span>
              <el-tag v-if="data.has_children" size="small" type="success" effect="plain" class="tree-count">
                {{ data.child_count }}
              </el-tag>
              <span class="tree-status">{{ statusLabel(data.status) }}</span>
            </div>
          </template>
        </el-tree>
        <div class="side-foot">两级结构：父级汇总，关键词 / 货源 / 评论 / 销量挂在子级</div>
      </aside>

      <section class="project-main">
        <div class="main-head">
          <div class="crumb">
            <template v-if="selectedPath.length">
              <span v-for="(node, index) in selectedPath" :key="node.id">
                <span :class="{ cur: index === selectedPath.length - 1 }">{{ node.name }}</span>
                <span v-if="index < selectedPath.length - 1" class="sep">/</span>
              </span>
              <span class="sep">/</span>
              <b>#{{ selectedProject?.id }}</b>
            </template>
            <span v-else>请从左侧选择项目</span>
          </div>
          <div class="main-actions">
            <el-button
              type="primary"
              :disabled="!selectedProject || !!selectedProject.parent_id"
              title="仅父级项目可以添加子级"
              @click="addChild"
            >
              ＋ 添加子级
            </el-button>
            <el-button link type="primary" :disabled="!selectedProject" @click="editSelected">编辑</el-button>
            <el-button link type="danger" :disabled="!selectedProject" @click="deleteSelected">删除</el-button>
            <span class="action-gap"></span>
            <el-button @click="load">刷新</el-button>
            <el-button type="primary" @click="openCreate()">新建项目</el-button>
          </div>
        </div>

        <template v-if="selectedProject">
          <div class="detail-panel">
            <div class="detail-title"><span class="bar"></span>当前项目</div>
            <div class="detail-grid">
              <div class="detail-item"><span class="label">ID</span><span class="value mono">{{ selectedProject.id }}</span></div>
              <div class="detail-item"><span class="label">项目名称</span><span class="value">{{ selectedProject.name }}</span></div>
              <div class="detail-item">
                <span class="label">层级</span>
                <span class="value">
                  <el-tag size="small" :type="selectedProject.parent_id ? 'info' : 'success'" effect="plain">
                    {{ selectedProject.parent_id ? '子级' : '父级' }}
                  </el-tag>
                </span>
              </div>
              <div class="detail-item"><span class="label">子级类型</span><span class="value">{{ selectedProject.sub_type ? subTypeLabel(selectedProject.sub_type) : '—' }}</span></div>
              <div class="detail-item">
                <span class="label">状态</span>
                <span class="value">
                  <el-tag :type="statusTag(selectedProject.status)" size="small">{{ statusLabel(selectedProject.status) }}</el-tag>
                </span>
              </div>
              <div class="detail-item"><span class="label">排序</span><span class="value">{{ selectedProject.sort ?? 0 }}</span></div>
              <div class="detail-item"><span class="label">上级项目</span><span class="value">{{ selectedProject.parent_id ? parentLabel(selectedProject.parent_id) : '—' }}</span></div>
              <div class="detail-item"><span class="label">子级数</span><span class="value">{{ selectedProject.child_count || 0 }}</span></div>
              <div class="detail-item"><span class="label">创建时间</span><span class="value">{{ formatTime(selectedProject.created_at) }}</span></div>
              <div class="detail-item"><span class="label">更新时间</span><span class="value">{{ formatTime(selectedProject.updated_at) }}</span></div>
              <div class="detail-item detail-item--wide"><span class="label">备注</span><span class="value">{{ selectedProject.remark || '—' }}</span></div>
            </div>
          </div>

          <div v-if="selectedProject.parent_id" v-loading="imageUploading" class="image-panel">
            <div class="image-head">
              <span class="image-title">项目图片</span>
              <span class="image-count">{{ images.length }}/{{ PROJECT_IMAGE_MAX_COUNT }}</span>
              <el-upload
                action="#"
                :http-request="uploadImageRequest"
                :before-upload="beforeImageUpload"
                :show-file-list="false"
                multiple
                accept="image/jpeg,image/png,image/webp,image/gif"
              >
                <el-button size="small" type="primary">上传图片</el-button>
              </el-upload>
            </div>
            <div v-if="images.length" class="image-grid">
              <div v-for="image in images" :key="image.id" class="image-card">
                <div class="image-thumb">
                  <img v-if="imageUrls[image.id]" :src="imageUrls[image.id]" :alt="image.file_name" />
                  <span v-if="image.is_cover" class="cover-badge">封面</span>
                </div>
                <div class="image-name" :title="image.file_name">{{ image.file_name }}</div>
                <div class="image-ops">
                  <el-button link type="primary" :disabled="image.is_cover" @click="handleSetCover(image)">
                    设为封面
                  </el-button>
                  <el-button link type="primary" @click="saveProjectImage(image.id, image.file_name)">
                    下载
                  </el-button>
                  <el-button link type="danger" @click="handleDeleteImage(image)">删除</el-button>
                </div>
              </div>
            </div>
            <div v-else class="image-empty">暂无图片，可上传多张（单张 ≤ 10MB，最多 20 张）</div>
          </div>
          <div v-else class="image-panel image-panel--tip">仅子级项目可上传图片</div>

          <div class="sub-head">
            <span class="sub-title">直接下级</span>
            <span class="sub-count">{{ selectedChildren.length ? `共 ${selectedChildren.length} 条` : '当前项目无下级' }}</span>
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
              <el-table-column prop="id" label="ID" width="70" />
              <el-table-column label="项目名称" min-width="200">
                <template #default="{ row }">
                  <span class="child-name">{{ row.name }}</span>
                </template>
              </el-table-column>
              <el-table-column label="子级类型" width="120">
                <template #default="{ row }">{{ row.sub_type ? subTypeLabel(row.sub_type) : '—' }}</template>
              </el-table-column>
              <el-table-column label="状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="statusTag(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="备注" min-width="180">
                <template #default="{ row }">{{ row.remark || '—' }}</template>
              </el-table-column>
              <el-table-column label="创建时间" width="165">
                <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
              </el-table-column>
              <el-table-column label="操作" width="140" fixed="right">
                <template #default="{ row }">
                  <el-button link type="primary" @click.stop="openEdit(row)">编辑</el-button>
                  <el-button link type="danger" @click.stop="handleDelete(row)">删除</el-button>
                </template>
              </el-table-column>
            </el-table>
            <div v-else class="empty">该项目为末级项目，可切换到父级查看下级</div>
          </div>
        </template>
        <div v-else class="empty-main">暂无项目，点击右上角「新建项目」开始维护</div>
      </section>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="520px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="父级项目">
          <el-select
            v-model="form.parent_id"
            clearable
            placeholder="留空表示新建顶级项目"
            style="width: 100%"
            @change="onParentChange"
          >
            <el-option
              v-for="item in parentOptions"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="新品名称" prop="name">
          <el-input
            v-model="form.name"
            :placeholder="form.parent_id ? '如：硅胶盘-双耳结构' : '如：硅胶盘'"
          />
        </el-form-item>
        <el-form-item v-if="form.parent_id" label="子级类型">
          <el-select v-model="form.sub_type" style="width: 100%">
            <el-option
              v-for="(label, value) in SUB_TYPE_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </el-select>
          <div class="form-hint">同一父级下的子级请统一用同一个维度，避免父级汇总重复计算</div>
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort" :min="0" :max="9999" controls-position="right" />
          <span class="form-hint form-hint--inline">同级内小的排前面</span>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="form.status" style="width: 100%">
            <el-option
              v-for="item in statusOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">确定</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import {
  ElMessage,
  ElMessageBox,
  type FormInstance,
  type FormRules,
  type UploadRawFile,
  type UploadRequestOptions,
} from 'element-plus'
import {
  createProject,
  deleteProject,
  deleteProjectImage,
  downloadProjectImage,
  listProjectImages,
  listProjects,
  saveProjectImage,
  updateProject,
  updateProjectImage,
  uploadProjectImages,
  PROJECT_STATUS_LABELS,
  PROJECT_STATUS_TAG,
  SUB_TYPE_LABELS,
  type Project,
  type ProjectImage,
  type ProjectStatus,
  type ProjectSubType,
} from '@/api/newProduct'

interface ProjectNode extends Project {
  children?: ProjectNode[]
}

const loading = ref(false)
const saving = ref(false)
const allRows = ref<Project[]>([])
const keyword = ref('')
const selectedId = ref<number | null>(null)

const images = ref<ProjectImage[]>([])
const imageUrls = ref<Record<number, string>>({})
const imageUploading = ref(false)
const PROJECT_IMAGE_MAX_COUNT = 20
const PROJECT_IMAGE_MAX_BYTES = 10 * 1024 * 1024
const IMAGE_MIME_TYPES = ['image/jpeg', 'image/png', 'image/webp', 'image/gif']

// 状态筛选：进行中（未结项）在最前，全部在最后
type TabKey = 'active' | ProjectStatus | 'all'
const ACTIVE_STATUSES: ProjectStatus[] = ['draft', 'researching', 'approved']
const tabs: { key: TabKey; label: string }[] = [
  { key: 'active', label: '进行中' },
  { key: 'draft', label: '草稿' },
  { key: 'researching', label: '调研中' },
  { key: 'approved', label: '已通过' },
  { key: 'launched', label: '已上线' },
  { key: 'dropped', label: '已放弃' },
  { key: 'all', label: '全部' },
]
const activeTab = ref<TabKey>('active')

const statusFilterOptions = computed(() =>
  tabs.map((tab) => ({ value: tab.key, label: `${tab.label} ${countOf(tab.key)}` })),
)

function inTabStatus(status: string, key: TabKey) {
  if (key === 'all') return true
  if (key === 'active') return ACTIVE_STATUSES.includes(status as ProjectStatus)
  return status === key
}

function inTab(row: Project, key: TabKey) {
  return inTabStatus(row.status, key)
}

function countOf(key: TabKey) {
  return allRows.value.filter((row) => inTab(row, key)).length
}

function buildTree(rows: Project[]): ProjectNode[] {
  const nodes = new Map<number, ProjectNode>()
  rows.forEach((row) => nodes.set(row.id, { ...row, children: [] }))
  const roots: ProjectNode[] = []
  rows.forEach((row) => {
    const node = nodes.get(row.id)!
    const parent = row.parent_id ? nodes.get(row.parent_id) : undefined
    if (parent) parent.children!.push(node)
    else roots.push(node)
  })
  roots.forEach((node) => clearEmptyChildren(node))
  return roots
}

function clearEmptyChildren(node: ProjectNode) {
  if (!node.children?.length) {
    delete node.children
    return
  }
  node.children.forEach((child) => clearEmptyChildren(child))
}

// 过滤后保留命中节点的祖先，避免子级项目因父级状态不同而从树里“消失”
const treeRows = computed<ProjectNode[]>(() => {
  const kw = keyword.value.trim().toLowerCase()
  const match = (row: Project) =>
    inTab(row, activeTab.value) &&
    (!kw || String(row.id).includes(kw) || row.name.toLowerCase().includes(kw))
  if (activeTab.value === 'all' && !kw) return buildTree(allRows.value)

  const keep = new Set<number>()
  const byId = new Map(allRows.value.map((row) => [row.id, row]))
  const markWithAncestors = (row: Project) => {
    let cur: Project | undefined = row
    while (cur && !keep.has(cur.id)) {
      keep.add(cur.id)
      cur = cur.parent_id ? byId.get(cur.parent_id) : undefined
    }
  }
  allRows.value.forEach((row) => {
    if (match(row)) markWithAncestors(row)
  })
  return buildTree(allRows.value.filter((row) => keep.has(row.id)))
})

const allTree = computed(() => buildTree(allRows.value))

function findNode(nodes: ProjectNode[], id: number): ProjectNode | undefined {
  for (const node of nodes) {
    if (node.id === id) return node
    if (node.children) {
      const hit = findNode(node.children, id)
      if (hit) return hit
    }
  }
  return undefined
}

const byId = computed(() => new Map(allRows.value.map((row) => [row.id, row])))
const selectedProject = computed(() =>
  selectedId.value != null ? findNode(allTree.value, selectedId.value) : undefined,
)
const selectedChildren = computed<ProjectNode[]>(() => selectedProject.value?.children || [])
const selectedPath = computed<Project[]>(() => {
  const path: Project[] = []
  let cur = selectedProject.value
  while (cur) {
    path.unshift(cur)
    const parentId = cur.parent_id
    cur = parentId ? (byId.value.get(parentId) as ProjectNode | undefined) : undefined
  }
  return path
})

function handleNodeClick(data: ProjectNode) {
  selectedId.value = data.id
}

function handleRowClick(row: ProjectNode) {
  selectedId.value = row.id
}

function clearImageUrls() {
  Object.values(imageUrls.value).forEach((url) => window.URL.revokeObjectURL(url))
  imageUrls.value = {}
}

async function loadImages(projectId: number) {
  try {
    const rows = await listProjectImages(projectId)
    if (selectedId.value !== projectId) return
    images.value = rows
    clearImageUrls()
    const urls: Record<number, string> = {}
    await Promise.all(
      rows.map(async (row) => {
        const blob = await downloadProjectImage(row.id)
        urls[row.id] = window.URL.createObjectURL(blob)
      }),
    )
    if (selectedId.value === projectId) imageUrls.value = urls
  } catch {
    if (selectedId.value === projectId) {
      images.value = []
      clearImageUrls()
    }
  }
}

function beforeImageUpload(file: UploadRawFile) {
  if (!IMAGE_MIME_TYPES.includes(file.type)) {
    ElMessage.error('仅支持 jpg / jpeg / png / webp / gif 图片')
    return false
  }
  if (file.size > PROJECT_IMAGE_MAX_BYTES) {
    ElMessage.error('单张图片不能超过 10MB')
    return false
  }
  if (images.value.length >= PROJECT_IMAGE_MAX_COUNT) {
    ElMessage.warning(`单个项目最多 ${PROJECT_IMAGE_MAX_COUNT} 张图片`)
    return false
  }
  return true
}

async function uploadImageRequest(options: UploadRequestOptions) {
  const projectId = selectedId.value
  if (!projectId) {
    options.onError(new Error('未选择项目') as Parameters<UploadRequestOptions['onError']>[0])
    return
  }
  imageUploading.value = true
  try {
    await uploadProjectImages(projectId, [options.file as File])
    options.onSuccess({} as never)
    ElMessage.success('图片上传成功')
    await loadImages(projectId)
  } catch (error) {
    options.onError(error as Parameters<UploadRequestOptions['onError']>[0])
  } finally {
    imageUploading.value = false
  }
}

async function handleSetCover(image: ProjectImage) {
  await updateProjectImage(image.id, { is_cover: true })
  ElMessage.success('已设为封面')
  if (selectedId.value != null) await loadImages(selectedId.value)
}

async function handleDeleteImage(image: ProjectImage) {
  try {
    await ElMessageBox.confirm(`确定删除图片「${image.file_name}」吗？`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteProjectImage(image.id)
  ElMessage.success('删除成功')
  if (selectedId.value != null) await loadImages(selectedId.value)
}

watch(
  () => selectedId.value,
  (id) => {
    clearImageUrls()
    images.value = []
    if (id == null) return
    const row = allRows.value.find((item) => item.id === id)
    if (row?.parent_id) void loadImages(id)
  },
)

onUnmounted(clearImageUrls)

function parentLabel(parentId: number): string {
  return byId.value.get(parentId)?.name || '—'
}

function addChild() {
  if (selectedProject.value && !selectedProject.value.parent_id) openCreate(selectedProject.value)
}

function editSelected() {
  if (selectedProject.value) openEdit(selectedProject.value)
}

function deleteSelected() {
  if (selectedProject.value) handleDelete(selectedProject.value)
}

const statusOptions = (Object.keys(PROJECT_STATUS_LABELS) as ProjectStatus[]).map((value) => ({
  value,
  label: PROJECT_STATUS_LABELS[value],
}))

// 父级只能选顶级项目，且不能选自己
const parentOptions = computed(() =>
  allRows.value.filter((row) => !row.parent_id && row.id !== editing.value?.id),
)

const dialogVisible = ref(false)
const editing = ref<Project | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({
  name: '',
  parent_id: null as number | null,
  sub_type: 'form' as ProjectSubType,
  sort: 0,
  status: 'draft' as ProjectStatus,
  remark: '',
})
const rules: FormRules = {
  name: [{ required: true, message: '请输入新品名称', trigger: 'blur' }],
}
const dialogTitle = computed(() => {
  if (editing.value) return '编辑新品项目'
  return form.parent_id ? '添加子级项目' : '新建新品项目'
})

function formatTime(value: string) {
  return value ? value.slice(0, 19).replace('T', ' ') : '—'
}

function statusLabel(value: string) {
  return PROJECT_STATUS_LABELS[value as ProjectStatus] || value
}

function statusTag(value: string) {
  return PROJECT_STATUS_TAG[value as ProjectStatus] || 'info'
}

function subTypeLabel(value: string) {
  return SUB_TYPE_LABELS[value as ProjectSubType] || value
}

function onParentChange(value: number | null | undefined) {
  if (!value) form.sub_type = 'form'
}

async function load() {
  loading.value = true
  try {
    const rows = await listProjects()
    allRows.value = rows
    if (selectedId.value == null || !rows.some((row) => row.id === selectedId.value)) {
      selectedId.value = allTree.value[0]?.id ?? rows[0]?.id ?? null
    }
  } finally {
    loading.value = false
  }
}

function openCreate(parent?: Project) {
  editing.value = null
  Object.assign(form, {
    name: parent ? `${parent.name}-` : '',
    parent_id: parent?.id ?? null,
    sub_type: 'form' as ProjectSubType,
    sort: 0,
    status: 'draft' as ProjectStatus,
    remark: '',
  })
  dialogVisible.value = true
}

function openEdit(row: Project) {
  editing.value = row
  Object.assign(form, {
    name: row.name,
    parent_id: row.parent_id ?? null,
    sub_type: (row.sub_type as ProjectSubType) || 'form',
    sort: row.sort ?? 0,
    status: row.status,
    remark: row.remark || '',
  })
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const data = {
      name: form.name,
      parent_id: form.parent_id ?? null,
      sub_type: form.parent_id ? form.sub_type : null,
      sort: form.sort ?? 0,
      status: form.status,
      remark: form.remark || null,
    }
    let createdId: number | null = null
    if (editing.value) {
      await updateProject(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      const created = await createProject(data)
      createdId = created?.id ?? null
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await load()
    // 新建顶级项目后定位到新项目；添加子级/编辑时保持当前选中项，不跳转
    if (!editing.value && !form.parent_id && createdId != null) selectedId.value = createdId
    // 新建/改状态后如果当前筛选看不到它，自动切到对应状态，避免“保存完找不着”
    if (!inTabStatus(form.status, activeTab.value)) activeTab.value = form.status
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: Project) {
  const extra = row.has_children
    ? `该项目下还有 ${row.child_count} 个子级，删除父级会失败，请先处理子级。`
    : '该项目下的关键词、国内产品、评论会一并删除。'
  try {
    await ElMessageBox.confirm(`确定删除新品项目「${row.name}」吗？${extra}`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await deleteProject(row.id)
    ElMessage.success('删除成功')
    if (selectedId.value === row.id) selectedId.value = null
    await load()
  } catch {
    // 有子级时后端返回 409，这里提示更直观，具体文案由请求层统一弹出
  }
}

onMounted(load)
</script>

<style scoped>
.project-card :deep(.el-card__body) {
  padding: 0;
}

.project-layout {
  display: flex;
  min-height: 660px;
}

.project-side {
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

.status-filter {
  width: 100%;
  margin-top: 10px;
}

.side-keyword {
  margin-top: 8px;
}

.project-tree {
  flex: 1;
  overflow: auto;
  padding: 8px 6px;
  background: #fbfcfe;
}

.project-tree :deep(.el-tree-node__content) {
  height: 32px;
}

.project-tree :deep(.el-tree-node.is-current > .el-tree-node__content) {
  background: #ecf5ff;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  min-width: 0;
  padding-right: 8px;
}

.tree-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tree-name.is-parent {
  font-weight: 600;
}

.tree-count {
  flex: none;
}

.tree-status {
  font-size: 10px;
  color: #909399;
  flex: none;
}

.side-foot {
  padding: 9px 14px;
  border-top: 1px solid #ebeef5;
  color: #909399;
  font-size: 11px;
  line-height: 1.5;
  background: #fff;
}

.project-main {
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

.detail-item--wide {
  grid-column: 1 / -1;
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
  padding: 12px 18px;
}

.child-name {
  font-weight: 500;
}

.empty {
  padding: 36px;
  text-align: center;
  color: #909399;
}

.empty-main {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #909399;
  font-size: 13px;
}

.form-hint {
  margin-top: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.4;
}

.form-hint--inline {
  margin-top: 0;
  margin-left: 8px;
}

.image-panel {
  padding: 14px 18px;
  background: #fff;
  border-bottom: 1px solid #ebeef5;
}

.image-panel--tip {
  color: #909399;
  font-size: 12px;
}

.image-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.image-title {
  font-size: 13px;
  font-weight: 600;
}

.image-count {
  color: #909399;
  font-size: 11px;
}

.image-head :deep(.el-upload) {
  margin-left: auto;
}

.image-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 12px;
}

.image-card {
  border: 1px solid #ebeef5;
  border-radius: 4px;
  overflow: hidden;
  background: #fff;
}

.image-thumb {
  position: relative;
  height: 96px;
  background: #f5f7fa;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.image-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.cover-badge {
  position: absolute;
  left: 6px;
  top: 6px;
  padding: 0 6px;
  border-radius: 3px;
  background: #409eff;
  color: #fff;
  font-size: 10px;
  line-height: 18px;
}

.image-name {
  padding: 6px 8px;
  color: #606266;
  font-size: 11px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.image-ops {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  padding: 0 6px 6px;
}

.image-ops :deep(.el-button) {
  padding: 0 2px;
  font-size: 11px;
}

.image-empty {
  padding: 18px;
  border: 1px dashed #ebeef5;
  border-radius: 4px;
  color: #909399;
  font-size: 12px;
  text-align: center;
}
</style>
