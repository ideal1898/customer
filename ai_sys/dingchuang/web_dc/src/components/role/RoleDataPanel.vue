<template>
  <div class="panel">
    <div class="panel__toolbar">
      <el-button type="primary" :loading="saving" :disabled="!scopes.length" @click="handleSave">
        保存
      </el-button>
      <el-button :disabled="!scopes.length" @click="handleReset">重置</el-button>
    </div>

    <div class="panel__body">
    <!-- 数据维度子标签 -->
    <el-tabs v-model="activeScope" class="scope-tabs" @tab-change="onScopeChange">
      <el-tab-pane
        v-for="scope in scopes"
        :key="scope.id"
        :label="scope.name"
        :name="String(scope.id)"
      />
    </el-tabs>

    <el-empty
      v-if="!scopes.length"
      description="暂未启用数据权限控制"
      :image-size="90"
    />

    <template v-else>
      <!-- 权限设置 -->
      <section class="setting">
      <div class="setting__head">
        <span class="setting__title">权限设置</span>
        <span class="setting__desc">
          {{ currentScope?.name || '' }}：
          {{ currentScopeMode === 'assigned' ? '仅授权范围内可见' : '全部可见' }}
        </span>
      </div>

      <el-radio-group v-model="currentScopeMode" class="setting__modes">
        <el-radio label="all">全部可见：可查看所有{{ currentScope?.name || '数据' }}</el-radio>
        <el-radio label="assigned">
          权限人可见：若{{ currentScope?.name || '数据' }}归属人属于以下范围，则可见
        </el-radio>
      </el-radio-group>

      <template v-if="currentScopeMode === 'assigned'">
        <!-- 部门选择 -->
        <div class="setting__block">
          <div class="setting__label">部门</div>
          <div class="setting__ops">
            <el-button size="small" @click="deptPickerVisible = true">添加部门</el-button>
            <el-button size="small" @click="currentDeptIds = []">清空</el-button>
          </div>
          <el-select
            v-model="currentDeptIds"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="搜索部门"
            class="setting__select"
            @change="onDeptChange"
          >
            <el-option v-for="d in departments" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
          <div v-if="currentDeptIds.length" class="setting__tags">
            <el-tag
              v-for="d in selectedDepts"
              :key="d.id"
              closable
              size="small"
              @close="currentDeptIds = currentDeptIds.filter((x: number) => x !== d.id)"
            >
              {{ d.name }}
            </el-tag>
          </div>
        </div>

        <!-- 用户选择 -->
        <div class="setting__block">
          <div class="setting__label">用户</div>
          <div class="setting__ops">
            <el-button size="small" @click="userPickerVisible = true">添加用户</el-button>
            <el-button size="small" @click="currentUserIds = []">清空</el-button>
          </div>
          <el-select
            v-model="currentUserIds"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="搜索用户"
            class="setting__select"
            @change="onUserChange"
          >
            <el-option
              v-for="u in users"
              :key="u.id"
              :label="u.username"
              :value="u.id"
            />
          </el-select>
          <div v-if="currentUserIds.length" class="setting__tags">
            <el-tag
              v-for="u in selectedUsers"
              :key="u.id"
              closable
              size="small"
              @close="currentUserIds = currentUserIds.filter((x: number) => x !== u.id)"
            >
              {{ u.username }}
            </el-tag>
          </div>
        </div>
      </template>
      </section>

      <!-- 模块 × 功能 可见性 -->
      <el-table :data="moduleRows" border stripe class="module-table">
        <el-table-column prop="moduleName" label="模块" width="180" />
        <el-table-column prop="functionName" label="功能" min-width="180" />
        <el-table-column label="全部可见" width="130" align="center">
          <template #default="{ row }">
            <el-radio
              :model-value="row.mode"
              label="all"
              @change="(v: any) => setMode(row, v)"
            >
              全部可见
            </el-radio>
          </template>
        </el-table-column>
        <el-table-column label="权限人可见" width="150" align="center">
          <template #default="{ row }">
            <el-radio
              :model-value="row.mode"
              label="assigned"
              @change="(v: any) => setMode(row, v)"
            >
              权限人可见
            </el-radio>
          </template>
        </el-table-column>
      </el-table>
    </template>
    </div>

    <!-- 部门选择弹窗 -->
    <el-dialog v-model="deptPickerVisible" title="添加部门" width="420px">
      <el-transfer
        v-model="deptTransfer"
        :data="deptTransferData"
        :props="{ key: 'id', label: 'name' }"
        filterable
        :titles="['可选部门', '已选部门']"
      />
      <template #footer>
        <el-button @click="deptPickerVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmDeptPick">确定</el-button>
      </template>
    </el-dialog>

    <!-- 用户选择弹窗 -->
    <el-dialog v-model="userPickerVisible" title="添加用户" width="420px">
      <el-transfer
        v-model="userTransfer"
        :data="userTransferData"
        :props="{ key: 'id', label: 'username' }"
        filterable
        :titles="['可选用户', '已选用户']"
      />
      <template #footer>
        <el-button @click="userPickerVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmUserPick">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listDataScopes,
  listPermissionTree,
  listRoleDataPolicies,
  saveRoleDataPolicies,
  type DataScopeDefinitionItem,
  type PermissionTreeNode,
  type RoleDataPolicyItem,
  type RoleItem,
} from '@/api/role'
import { listDepartments, listUsers, type DepartmentItem } from '@/api/user'
import type { UserInfo } from '@/api/auth'

const props = defineProps<{ role: RoleItem }>()

interface ModuleRow {
  moduleCode: string
  moduleName: string
  functionCode: string
  functionName: string
  mode: 'all' | 'assigned'
}

const saving = ref(false)
const scopes = ref<DataScopeDefinitionItem[]>([])
const activeScope = ref('')
const departments = ref<DepartmentItem[]>([])
const users = ref<UserInfo[]>([])
const tree = ref<PermissionTreeNode[]>([])

/** scopeId → policy */
const policies = ref<Record<number, RoleDataPolicyItem>>({})
/** scopeId → 模块功能行可见性 */
const moduleModes = ref<Record<number, Record<string, 'all' | 'assigned'>>>({})

const currentScope = computed(() => scopes.value.find((s) => String(s.id) === activeScope.value))

const currentScopeMode = computed({
  get: () => policies.value[Number(activeScope.value)]?.scope ?? 'all',
  set: (v: string) => {
    const id = Number(activeScope.value)
    policies.value[id] = {
      scope_id: id,
      scope: v as 'all' | 'assigned',
      user_ids: policies.value[id]?.user_ids ?? [],
      department_ids: policies.value[id]?.department_ids ?? [],
    }
  },
})

const currentUserIds = computed({
  get: () => policies.value[Number(activeScope.value)]?.user_ids ?? [],
  set: (v: number[]) => {
    const id = Number(activeScope.value)
    policies.value[id] = {
      scope_id: id,
      scope: policies.value[id]?.scope ?? 'all',
      user_ids: v,
      department_ids: policies.value[id]?.department_ids ?? [],
    }
  },
})

const currentDeptIds = computed({
  get: () => policies.value[Number(activeScope.value)]?.department_ids ?? [],
  set: (v: number[]) => {
    const id = Number(activeScope.value)
    policies.value[id] = {
      scope_id: id,
      scope: policies.value[id]?.scope ?? 'all',
      user_ids: policies.value[id]?.user_ids ?? [],
      department_ids: v,
    }
  },
})

const selectedUsers = computed(() => users.value.filter((u) => currentUserIds.value.includes(u.id)))
const selectedDepts = computed(() =>
  departments.value.filter((d) => currentDeptIds.value.includes(d.id)),
)

/** 当前维度下的模块 × 功能行 */
const moduleRows = computed<ModuleRow[]>(() => {
  const scopeId = Number(activeScope.value)
  const modes = moduleModes.value[scopeId] || {}
  const rows: ModuleRow[] = []
  tree.value.forEach((mod) => {
    mod.children.forEach((fn) => {
      const key = `${mod.code}:${fn.code}`
      rows.push({
        moduleCode: mod.code,
        moduleName: mod.name,
        functionCode: fn.code,
        functionName: fn.name,
        mode: modes[key] ?? 'all',
      })
    })
  })
  return rows
})

function setMode(row: ModuleRow, mode: 'all' | 'assigned') {
  const scopeId = Number(activeScope.value)
  if (!moduleModes.value[scopeId]) moduleModes.value[scopeId] = {}
  moduleModes.value[scopeId] = {
    ...moduleModes.value[scopeId],
    [`${row.moduleCode}:${row.functionCode}`]: mode,
  }
}

function onScopeChange() {
  // 切换维度时重置该维度的模块功能模式为默认
  const scopeId = Number(activeScope.value)
  if (!moduleModes.value[scopeId]) moduleModes.value[scopeId] = {}
}

/* --- 部门选择 --- */
const deptPickerVisible = ref(false)
const deptTransfer = ref<number[]>([])
const deptTransferData = computed(() => [
  ...departments.value.map((d) => ({ id: d.id, name: d.name })),
  ...selectedDepts.value
    .filter((d) => !departments.value.some((x) => x.id === d.id))
    .map((d) => ({ id: d.id, name: d.name })),
])

function confirmDeptPick() {
  currentDeptIds.value = deptTransfer.value
  deptPickerVisible.value = false
}

function onDeptChange() {
  /* computed setter 已同步 */
}

/* --- 用户选择 --- */
const userPickerVisible = ref(false)
const userTransfer = ref<number[]>([])
const userTransferData = computed(() => [
  ...users.value.map((u) => ({ id: u.id, username: u.username })),
  ...selectedUsers.value
    .filter((u) => !users.value.some((x) => x.id === u.id))
    .map((u) => ({ id: u.id, username: u.username })),
])

function confirmUserPick() {
  currentUserIds.value = userTransfer.value
  userPickerVisible.value = false
}

function onUserChange() {
  /* computed setter 已同步 */
}

async function load() {
  const [scopeList, treeList, policyList, deptList, userList] = await Promise.all([
    listDataScopes(),
    listPermissionTree(),
    listRoleDataPolicies(props.role.id),
    listDepartments(),
    listUsers({ limit: 200 }),
  ])

  scopes.value = scopeList
  tree.value = treeList
  departments.value = deptList
  users.value = userList

  const map: Record<number, RoleDataPolicyItem> = {}
  policyList.forEach((p) => (map[p.scope_id] = p))
  policies.value = map

  if (!activeScope.value && scopeList.length) {
    activeScope.value = String(scopeList[0].id)
  }
  // 为已有维度补齐默认 policy
  scopeList.forEach((s) => {
    if (!map[s.id]) {
      policies.value[s.id] = { scope_id: s.id, scope: 'all', user_ids: [], department_ids: [] }
    }
  })
}

function handleReset() {
  const id = Number(activeScope.value)
  policies.value[id] = { scope_id: id, scope: 'all', user_ids: [], department_ids: [] }
  moduleModes.value[id] = {}
}

async function handleSave() {
  saving.value = true
  try {
    const payload = scopes.value.map((s) => {
      const p = policies.value[s.id] || { scope_id: s.id, scope: 'all' as const, user_ids: [], department_ids: [] }
      const modes = moduleModes.value[s.id] || {}
      const allAssigned = Object.values(modes).every((m) => m === 'assigned')
      return {
        scope_id: s.id,
        scope: p.scope,
        user_ids: p.user_ids,
        department_ids: p.department_ids,
        // 模块级全部设为「权限人可见」时，整体降级为授权可见
        scope_override: allAssigned && Object.keys(modes).length > 0 ? 'assigned' : undefined,
      }
    })
    await saveRoleDataPolicies(
      props.role.id,
      payload.map((p) => ({
        scope_id: p.scope_id,
        scope: p.scope,
        user_ids: p.user_ids,
        department_ids: p.department_ids,
      })),
    )
    ElMessage.success('数据权限已保存')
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

.panel__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 4px;
}

.panel__toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
  flex-shrink: 0;
}

.scope-tabs {
  margin-bottom: 4px;
}

.scope-tabs :deep(.el-tabs__header) {
  margin-bottom: 8px;
}

.scope-tabs :deep(.el-tabs__nav-wrap)::after {
  height: 1px;
  background-color: #ebeef5;
}

/* 权限设置 */
.setting {
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 12px 14px;
  margin-bottom: 14px;
}

.setting__head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 10px;
}

.setting__title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.setting__desc {
  font-size: 12px;
  color: #909399;
}

.setting__modes {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 4px;
}

.setting__block {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 12px;
}

.setting__label {
  width: 40px;
  flex-shrink: 0;
  color: #606266;
  font-size: 13px;
}

.setting__ops {
  display: flex;
  gap: 6px;
}

.setting__select {
  width: 260px;
}

.setting__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  width: 100%;
  padding-left: 50px;
}

.module-table {
  margin-bottom: 12px;
}
</style>
