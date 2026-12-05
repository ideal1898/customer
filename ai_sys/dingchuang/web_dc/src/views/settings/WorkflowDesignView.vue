<template>
  <el-card shadow="never" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div>
          <span class="card-header__title">工作流设计</span>
          <span class="card-header__hint">配置请款申请单、收款单的审批流程，发布后新提交的单据立即按此流程走</span>
        </div>
        <div class="card-header__actions">
          <el-button @click="load">刷新</el-button>
          <el-button :loading="saving" @click="handleSave">保存草稿</el-button>
          <el-button type="primary" :loading="publishing" @click="handlePublish">发布</el-button>
        </div>
      </div>
    </template>

    <el-tabs v-model="bizType" @tab-change="load">
      <el-tab-pane v-for="item in bizTypes" :key="item.value" :label="item.label" :name="item.value" />
    </el-tabs>


    <el-card shadow="never" class="wf-bind-card">
      <template #header>
        <div class="card-header">
          <div>
            <span class="card-header__title">表单绑定</span>
            <span class="card-header__hint">多个表单可共用同一条流程；未绑定的表单使用各自默认流程</span>
          </div>
        </div>
      </template>
      <el-table :data="bizTypes" size="small" border>
        <el-table-column prop="label" label="表单" width="140" />
        <el-table-column label="当前绑定流程">
          <template #default="{ row }">
            <span v-if="bindings.find((b) => b.biz_type === row.value && b.enabled)" class="wf-bind-name">
              {{ bindings.find((b) => b.biz_type === row.value)?.definition_name }}
            </span>
            <el-tag v-else size="small" type="info" effect="plain">默认流程（未共用）</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="绑定到" width="220">
          <template #default="{ row }">
            <el-select v-model="bindingTarget[row.value]" placeholder="选择流程定义" style="width: 100%">
              <el-option
                v-for="d in allDefinitions"
                :key="d.id"
                :label="`#${d.id} ${d.name}`"
                :value="d.id"
              />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="handleBind(row)">绑定</el-button>
            <el-button size="small" @click="handleUnbind(row)">解除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <div class="wf-summary">
      <el-tag v-if="definition?.published_version" type="success" size="small" effect="plain">
        已发布 v{{ definition.published_version.version_no }}
      </el-tag>
      <el-tag v-else type="info" size="small" effect="plain">尚未发布</el-tag>
      <span v-if="definition?.published_version" class="wf-summary__text">
        {{ definition.published_version.node_count }} 个审批节点 ·
        {{ definition.published_version.published_by_name || '—' }} 发布于
        {{ formatTime(definition.published_version.published_at) }}
      </span>
      <el-tag v-if="definition?.draft_version" type="warning" size="small" effect="plain">
        草稿 v{{ definition.draft_version.version_no }} 待发布
      </el-tag>
      <el-tag v-if="definition?.has_pending_instance" type="warning" size="small">
        有单据正在审批中，修改只影响新提交的单据
      </el-tag>
    </div>

    <el-alert
      v-if="!form.is_active"
      class="wf-alert"
      type="warning"
      :closable="false"
      show-icon
      title="流程未启用：单据提交后不经过审批，直接进入下一环节（请款申请单直接批准、收款单直接确认）。"
    />

    <el-form label-width="96px" class="wf-form">
      <el-form-item label="流程名称">
        <el-input v-model="form.name" maxlength="64" style="max-width: 320px" />
        <el-switch v-model="form.is_active" class="wf-switch" active-text="启用审批" />
      </el-form-item>
    </el-form>

    <div class="node-list">
      <div v-for="(node, index) in form.nodes" :key="index" class="node-card">
        <div class="node-card__head">
          <span class="node-card__seq">{{ index + 1 }}</span>
          <el-input v-model="node.name" maxlength="64" placeholder="节点名称，如 部门主管审批" class="node-card__name" />
          <div class="node-card__ops">
            <el-button link :disabled="index === 0" @click="moveNode(index, -1)">上移</el-button>
            <el-button link :disabled="index === form.nodes.length - 1" @click="moveNode(index, 1)">下移</el-button>
            <el-button link type="danger" @click="removeNode(index)">删除</el-button>
          </div>
        </div>

        <el-row :gutter="12" class="node-card__body">
          <el-col :span="8">
            <el-form-item label="审批人来源" label-width="88px">
              <el-select v-model="node.approver_type" style="width: 100%" @change="node.approver_ids = []">
                <el-option v-for="opt in approverTypes" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="16">
            <el-form-item label="审批人" label-width="72px">
              <el-select
                v-if="node.approver_type === 'user'"
                v-model="node.approver_ids"
                multiple
                filterable
                collapse-tags
                collapse-tags-tooltip
                placeholder="选择审批人"
                style="width: 100%"
              >
                <el-option v-for="u in options.users" :key="u.id" :label="u.name" :value="u.id" />
              </el-select>
              <el-select
                v-else-if="node.approver_type === 'role'"
                v-model="node.approver_ids"
                multiple
                collapse-tags
                placeholder="选择角色，该角色下所有启用用户都可审批"
                style="width: 100%"
              >
                <el-option v-for="r in options.roles" :key="r.id" :label="r.name" :value="r.id" />
              </el-select>
              <span v-else-if="node.approver_type === 'dept_leader'" class="node-card__hint">
                按申请人所属部门的负责人派单，部门主管在「部门管理」里配置
              </span>
              <span v-else class="node-card__hint">提交时由申请人当场指定审批人</span>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="审批方式" label-width="88px">
              <el-select v-model="node.approve_mode" style="width: 100%">
                <el-option v-for="opt in approveModes" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="驳回后" label-width="72px">
              <el-select v-model="node.reject_action" style="width: 100%">
                <el-option v-for="opt in rejectActions" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="允许转交" label-width="88px">
              <el-switch v-model="node.allow_transfer" />
            </el-form-item>
          </el-col>
        </el-row>
      </div>

      <el-button class="node-add" @click="addNode">+ 添加审批节点</el-button>
    </div>

    <div class="wf-preview">
      <div class="wf-preview__title">流程预览</div>
      <div class="wf-preview__path">
        <template v-for="(node, index) in form.nodes" :key="index">
          <span class="wf-preview__node">
            <span class="wf-preview__seq">{{ index + 1 }}</span>
            {{ node.name || '未命名节点' }}
            <span class="wf-preview__meta">{{ approverLabel(node) }}</span>
          </span>
          <span v-if="index < form.nodes.length - 1" class="wf-preview__arrow">→</span>
        </template>
        <span v-if="!form.nodes.length" class="wf-preview__meta">还没有审批节点</span>
      </div>
    </div>

    <el-drawer v-model="historyVisible" title="版本历史" size="520px">
      <el-empty v-if="!versions.length" description="暂无版本记录" />
      <div v-for="v in versions" :key="v.id" class="version-item">
        <div class="version-item__head">
          <span>v{{ v.version_no }}</span>
          <el-tag size="small" :type="v.status === 'published' ? 'success' : v.status === 'draft' ? 'warning' : 'info'">
            {{ v.status_label }}
          </el-tag>
        </div>
        <div class="version-item__meta">
          {{ v.node_count }} 个节点
          <template v-if="v.published_at"> · {{ v.published_by_name }} {{ formatTime(v.published_at) }} 发布</template>
        </div>
        <ol class="version-item__nodes">
          <li v-for="n in v.nodes" :key="n.id">
            {{ n.name }}（{{ n.approver_type_label }} · {{ n.approve_mode_label }}）
          </li>
        </ol>
      </div>
    </el-drawer>
  </el-card>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getDefinition,
  getWorkflowMeta,
  getWorkflowOptions,
  listVersions,
  publishDefinition,
  saveDefinition,
  listBindings,
  listAllDefinitions,
  saveBinding,
  deleteBinding,
  type WfDefinition,
  type WfNodePayload,
  type WfOption,
  type WfOptions,
  type WfVersion,
  type WfBinding,
} from '@/api/workflow'

const bizTypes = ref<WfOption[]>([])
const approverTypes = ref<WfOption[]>([])
const approveModes = ref<WfOption[]>([])
const rejectActions = ref<WfOption[]>([])

const options = ref<WfOptions>({ users: [], roles: [], departments: [] })
const bizType = ref('payment_request')
const bindings = ref<WfBinding[]>([])
const allDefinitions = ref<{ id: number; name: string }[]>([])
const bindingTarget = ref<Record<string, number>>({})
const definition = ref<WfDefinition | null>(null)
const loading = ref(false)
const saving = ref(false)
const publishing = ref(false)
const historyVisible = ref(false)
const versions = ref<WfVersion[]>([])

const form = reactive({
  name: '',
  is_active: false,
  nodes: [] as WfNodePayload[],
})

function blankNode(index: number): WfNodePayload {
  return {
    name: `审批节点 ${index + 1}`,
    approver_type: 'dept_leader',
    approver_ids: [],
    approve_mode: 'any',
    reject_action: 'applicant',
    allow_transfer: true,
    allow_add_sign: false,
    deadline_hours: null,
  }
}

function addNode() {
  form.nodes.push(blankNode(form.nodes.length))
}

function removeNode(index: number) {
  form.nodes.splice(index, 1)
}

function moveNode(index: number, delta: number) {
  const target = index + delta
  if (target < 0 || target >= form.nodes.length) return
  const [row] = form.nodes.splice(index, 1)
  form.nodes.splice(target, 0, row)
}

function formatTime(value: string | null) {
  if (!value) return '—'
  return value.replace('T', ' ').slice(0, 16)
}

function approverLabel(node: WfNodePayload) {
  const type = approverTypes.value.find((o) => o.value === node.approver_type)?.label || node.approver_type
  if (node.approver_type === 'user') {
    const names = node.approver_ids.map(
      (id) => options.value.users.find((u) => u.id === id)?.name || `#${id}`,
    )
    return names.length ? `${type}：${names.join('、')}` : type
  }
  if (node.approver_type === 'role') {
    const names = node.approver_ids.map(
      (id) => options.value.roles.find((r) => r.id === id)?.name || `#${id}`,
    )
    return names.length ? `${type}：${names.join('、')}` : type
  }
  return type
}


async function handleBind(item: WfOption) {
  const defId = bindingTarget.value[item.value]
  if (!defId) {
    ElMessage.warning('请先选择要绑定的流程定义')
    return
  }
  try {
    await saveBinding(item.value, { definition_id: defId, enabled: true })
    ElMessage.success(`已把「${item.label}」绑定到所选流程`)
    await load()
  } catch {
    ElMessage.error('绑定失败')
  }
}

async function handleUnbind(item: WfOption) {
  try {
    await ElMessageBox.confirm(`解除「${item.label}」的流程绑定？解除后将回退到默认流程。`, '解除绑定', { type: 'warning' })
    await deleteBinding(item.value)
    ElMessage.success('已解除绑定')
    await load()
  } catch {
    // 用户取消
  }
}

async function load() {
  loading.value = true
  try {
    const [meta, opts, detail, list, bindingList, defs] = await Promise.all([
      getWorkflowMeta(),
      getWorkflowOptions(),
      getDefinition(bizType.value),
      listVersions(bizType.value),
      listBindings(),
      listAllDefinitions(),
    ])
    if (!bizTypes.value.length) {
      bizTypes.value = meta.biz_types
      approverTypes.value = meta.approver_types
      approveModes.value = meta.approve_modes
      rejectActions.value = meta.reject_actions
    }
    options.value = opts
    allDefinitions.value = defs
    bindings.value = bindingList
    const targets: Record<string, number> = {}
    bindingList.forEach((b) => { targets[b.biz_type] = b.definition_id })
    bindingTarget.value = targets
    versions.value = list
    definition.value = detail
    form.name = detail.name
    form.is_active = detail.is_active

    const source = detail.draft_version?.nodes?.length
      ? detail.draft_version.nodes
      : detail.published_version?.nodes || []
    form.nodes = source.map((node) => ({
      name: node.name,
      approver_type: node.approver_type,
      approver_ids: [...node.approver_ids],
      approve_mode: node.approve_mode,
      reject_action: node.reject_action,
      allow_transfer: node.allow_transfer,
      allow_add_sign: node.allow_add_sign,
      deadline_hours: node.deadline_hours,
      remark: node.remark,
    }))
    if (!form.nodes.length) addNode()
  } finally {
    loading.value = false
  }
}

function validate(): string | null {
  if (!form.nodes.length) return '至少需要一个审批节点'
  for (const [index, node] of form.nodes.entries()) {
    if (!node.name.trim()) return `第 ${index + 1} 个节点还没有填写名称`
    if (['user', 'role'].includes(node.approver_type) && !node.approver_ids.length) {
      return `节点「${node.name}」还没有选择审批人`
    }
  }
  return null
}

async function persist() {
  const error = validate()
  if (error) {
    ElMessage.warning(error)
    return false
  }
  saving.value = true
  try {
    await saveDefinition(bizType.value, {
      name: form.name,
      is_active: form.is_active,
      nodes: form.nodes.map((node) => ({ ...node, name: node.name.trim() })),
    })
    return true
  } catch {
    return false
  } finally {
    saving.value = false
  }
}

async function handleSave() {
  if (await persist()) {
    ElMessage.success('草稿已保存')
    await load()
  }
}

async function handlePublish() {
  if (!form.is_active) {
    try {
      await ElMessageBox.confirm(
        '流程当前是「未启用」状态，发布后单据仍然不会走审批。确定继续发布吗？',
        '流程未启用',
        { type: 'warning' },
      )
    } catch {
      return
    }
  }
  publishing.value = true
  try {
    if (!(await persist())) return
    await publishDefinition(bizType.value)
    ElMessage.success('已发布，新提交的单据将按此流程审批')
    await load()
  } finally {
    publishing.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.wf-summary {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 4px 0 12px;
}

.wf-summary__text {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.wf-alert {
  margin-bottom: 12px;
}

.wf-form :deep(.el-form-item) {
  margin-bottom: 8px;
}

.wf-switch {
  margin-left: 16px;
}

.node-list {
  margin-top: 8px;
}

.node-card {
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  padding: 12px 14px 4px;
  margin-bottom: 12px;
  background: var(--el-fill-color-blank);
}

.node-card__head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.node-card__seq {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--el-color-primary-light-8);
  color: var(--el-color-primary);
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
}

.node-card__name {
  max-width: 320px;
}

.node-card__ops {
  margin-left: auto;
}

.node-card__body :deep(.el-form-item) {
  margin-bottom: 6px;
}

.node-card__hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.node-add {
  width: 100%;
  border-style: dashed;
  margin-bottom: 16px;
}

.wf-preview {
  border-top: 1px dashed var(--el-border-color);
  padding-top: 12px;
}

.wf-preview__title {
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 8px;
}

.wf-preview__path {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.wf-preview__node {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 16px;
  background: var(--el-color-primary-light-9);
  font-size: 13px;
}

.wf-preview__seq {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: var(--el-color-primary);
  color: #fff;
  font-size: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.wf-preview__meta {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.wf-preview__arrow {
  color: var(--el-text-color-placeholder);
}

.version-item {
  padding: 10px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.version-item__head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 500;
}

.version-item__meta {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin: 4px 0;
}

.version-item__nodes {
  margin: 4px 0 0;
  padding-left: 18px;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.wf-bind-card { margin-bottom: 16px; }
.wf-bind-name { color: var(--el-color-primary); }
</style>
