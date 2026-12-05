<template>
  <div class="panel">
    <div class="panel__toolbar">
      <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      <el-button @click="handleReset">重置</el-button>
      <span class="panel__hint">
        已选 {{ checkedIds.size }} 项功能权限
      </span>
      <span class="panel__toolbar-spacer"></span>
      <el-button size="small" @click="selectAllView(true)">全选所有查看</el-button>
      <el-button size="small" @click="selectAllView(false)">取消所有查看</el-button>
    </div>

    <div class="panel__body">
      <!-- 左侧模块树 -->
      <aside class="perm-tree">
        <div
          class="perm-tree__all"
          :class="{ 'perm-tree__all--active': !activeModule }"
          @click="showAllModules"
        >
          <span>全部模块</span>
          <el-tag size="small" type="info" effect="plain">{{ rawTree.length }}</el-tag>
        </div>
        <el-tree
          ref="treeRef"
          :data="treeData"
          node-key="key"
          :props="{ label: 'label', children: 'children' }"
          :expand-on-click-node="false"
          default-expand-all
          highlight-current
          @node-click="onNodeClick"
        >
          <template #default="{ data }">
            <span class="perm-tree__node">
              <span>{{ data.label }}</span>
              <el-tag v-if="data.count" size="small" type="info" effect="plain">
                {{ data.count }}
              </el-tag>
            </span>
          </template>
        </el-tree>
      </aside>

      <!-- 右侧功能清单 -->
      <section ref="listRef" class="perm-list">
        <el-empty v-if="!visibleModules.length" description="请选择左侧模块" :image-size="80" />

        <div v-for="mod in visibleModules" :key="mod.code" class="perm-group">
          <div class="perm-group__head">
            <span class="perm-group__title">{{ mod.name }}</span>
            <div class="perm-group__head-actions">
              <el-button link type="primary" size="small" @click="selectModuleView(mod, true)">
                全选查看
              </el-button>
              <el-button link size="small" @click="selectModuleView(mod, false)">
                取消查看
              </el-button>
              <el-checkbox
                :model-value="allChecked(mod)"
                :indeterminate="someChecked(mod)"
                @change="(v: any) => toggleModule(mod, v)"
              >
                全选
              </el-checkbox>
            </div>
          </div>

          <div class="perm-group__items">
            <div
              v-for="fn in mod.children"
              :key="fn.code"
              class="perm-item"
              :class="{ 'perm-item--focus': focusKey === `${mod.code}:${fn.code}` }"
              :data-fn="`${mod.code}:${fn.code}`"
            >
              <el-checkbox
                :model-value="fnChecked(fn)"
                :indeterminate="fnIndeterminate(fn)"
                @change="(v: any) => toggleFunction(fn, v)"
              >
                <span class="perm-item__name">{{ fn.name }}</span>
              </el-checkbox>

              <div class="perm-item__actions">
                <el-checkbox
                  v-for="action in fn.actions"
                  :key="action.id"
                  :model-value="checkedIds.has(action.id)"
                  @change="(v: any) => toggleAction(action, v)"
                >
                  {{ action.action_name }}
                </el-checkbox>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listPermissionTree,
  listRolePermissions,
  saveRolePermissions,
  type PermissionItem,
  type PermissionTreeNode,
  type RoleItem,
} from '@/api/role'

const props = defineProps<{ role: RoleItem }>()

interface TreeNode {
  key: string
  label: string
  count: number
  children: TreeNode[]
}

const saving = ref(false)
const treeData = ref<TreeNode[]>([])
const checkedIds = ref<Set<number>>(new Set())
const activeModule = ref<string>('')
const focusKey = ref<string>('')
const treeRef = ref()
const listRef = ref<HTMLElement | null>(null)

/** 原始权限树（模块 → 功能 → 操作） */
const rawTree = ref<PermissionTreeNode[]>([])

const visibleModules = computed(() => {
  if (!activeModule.value) return rawTree.value
  return rawTree.value.filter((m) => m.code === activeModule.value)
})

/** 左侧树结构，附带该模块下可勾选项数量 */
const treeSource = computed<TreeNode[]>(() =>
  rawTree.value.map((mod) => {
    const count = mod.children.reduce((sum, fn) => sum + fn.actions.length, 0)
    return {
      key: mod.code,
      label: mod.name,
      count,
      children: mod.children.map((fn) => ({
        key: `${mod.code}:${fn.code}`,
        label: fn.name,
        count: fn.actions.length,
        children: [],
      })),
    }
  }),
)

watch(treeSource, (val) => {
  treeData.value = val
}, { immediate: true })

function moduleByCode(code: string) {
  return rawTree.value.find((m) => m.code === code)
}

function functionByKey(key: string) {
  const [moduleCode, functionCode] = key.split(':')
  const mod = moduleByCode(moduleCode)
  return mod?.children.find((f) => f.code === functionCode)
}

function allChecked(mod: PermissionTreeNode) {
  const ids = mod.children.flatMap((f) => f.actions.map((a) => a.id))
  return ids.length > 0 && ids.every((id) => checkedIds.value.has(id))
}

function someChecked(mod: PermissionTreeNode) {
  const ids = mod.children.flatMap((f) => f.actions.map((a) => a.id))
  return ids.some((id) => checkedIds.value.has(id)) && !allChecked(mod)
}

function fnChecked(fn: PermissionTreeNode) {
  return fn.actions.length > 0 && fn.actions.every((a) => checkedIds.value.has(a.id))
}

function fnIndeterminate(fn: PermissionTreeNode) {
  return (
    fn.actions.some((a) => checkedIds.value.has(a.id)) &&
    !fn.actions.every((a) => checkedIds.value.has(a.id))
  )
}

function toggleModule(mod: PermissionTreeNode, checked: boolean) {
  const next = new Set(checkedIds.value)
  mod.children.forEach((fn) =>
    fn.actions.forEach((a) => (checked ? next.add(a.id) : next.delete(a.id))),
  )
  checkedIds.value = next
}

/** 批量勾选/取消「查看」权限，不影响添加/编辑/删除等其他操作 */
function selectView(modules: PermissionTreeNode[], checked: boolean) {
  const next = new Set(checkedIds.value)
  modules.forEach((mod) =>
    mod.children.forEach((fn) =>
      fn.actions.forEach((a) => {
        if (a.action === 'view') {
          checked ? next.add(a.id) : next.delete(a.id)
        }
      }),
    ),
  )
  checkedIds.value = next
}

function selectModuleView(mod: PermissionTreeNode, checked: boolean) {
  selectView([mod], checked)
}

function selectAllView(checked: boolean) {
  selectView(rawTree.value, checked)
}

function toggleFunction(fn: PermissionTreeNode, checked: boolean) {
  const next = new Set(checkedIds.value)
  fn.actions.forEach((a) => (checked ? next.add(a.id) : next.delete(a.id)))
  checkedIds.value = next
}

function toggleAction(action: PermissionItem, checked: boolean) {
  const next = new Set(checkedIds.value)
  if (checked) next.add(action.id)
  else next.delete(action.id)
  checkedIds.value = next
}

/** 点击「全部模块」：右侧恢复显示所有模块 */
function showAllModules() {
  activeModule.value = ''
  focusKey.value = ''
  treeRef.value?.setCurrentKey(null)
}

/**
 * 点击左侧树节点：
 * - 模块节点 → 右侧只显示该模块
 * - 功能节点 → 右侧显示所属模块，并滚动定位到该功能
 */
async function onNodeClick(data: TreeNode) {
  const [moduleCode, functionCode = ''] = data.key.split(':')
  activeModule.value = moduleCode
  focusKey.value = functionCode ? data.key : ''
  await nextTick()
  if (!functionCode || !listRef.value) return
  const target = listRef.value.querySelector<HTMLElement>(`[data-fn="${data.key}"]`)
  target?.scrollIntoView({ block: 'nearest' })
}

async function load() {
  const [tree, ids] = await Promise.all([
    listPermissionTree(),
    listRolePermissions(props.role.id),
  ])
  rawTree.value = tree
  checkedIds.value = new Set(ids)
  focusKey.value = ''
}

function handleReset() {
  checkedIds.value = new Set()
}

async function handleSave() {
  saving.value = true
  try {
    await saveRolePermissions(props.role.id, Array.from(checkedIds.value))
    ElMessage.success('功能权限已保存')
    await load()
  } finally {
    saving.value = false
  }
}

watch(() => props.role.id, load)
onMounted(load)
</script>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.panel__toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  flex-shrink: 0;
}

.panel__hint {
  color: #909399;
  font-size: 12px;
  margin-left: 4px;
}

.panel__toolbar-spacer {
  flex: 1;
}

.panel__body {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 16px;
}

/* 左侧模块树 */
.perm-tree {
  width: 220px;
  flex-shrink: 0;
  border-right: 1px solid #ebeef5;
  padding-right: 12px;
  overflow-y: auto;
}

.perm-tree__all {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px;
  margin-bottom: 4px;
  border-radius: 4px;
  font-size: 13px;
  color: #606266;
  cursor: pointer;
  transition: background-color 0.15s, color 0.15s;
}

.perm-tree__all:hover {
  background-color: #f5f7fa;
}

.perm-tree__all--active {
  background-color: #ecf5ff;
  color: #409eff;
  font-weight: 600;
}

.perm-tree__node {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  padding-right: 6px;
}

/* 右侧功能清单 */
.perm-list {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
}

.perm-group {
  margin-bottom: 18px;
}

.perm-group__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 0 8px;
  border-bottom: 1px solid #ebeef5;
  margin-bottom: 8px;
}

.perm-group__title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.perm-group__head-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.perm-group__items {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.perm-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 6px 8px;
  border-radius: 4px;
}

.perm-item:hover {
  background-color: #f7f9fc;
}

.perm-item--focus {
  background-color: #fdf6ec;
  box-shadow: inset 2px 0 0 #e6a23c;
}

.perm-item__name {
  color: #303133;
}

.perm-item__actions {
  display: flex;
  gap: 18px;
  flex-shrink: 0;
}
</style>
