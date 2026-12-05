<template>
  <div class="panel">
    <div class="panel__toolbar">
      <el-button type="primary" :icon="Plus" @click="openAddDialog">添加用户</el-button>
      <el-button :disabled="!selected.length" @click="handleBatchRemove">批量移除</el-button>
    </div>

    <div class="panel__body">
      <el-table
      v-loading="loading"
      :data="users"
      border
      stripe
      height="100%"
      @selection-change="(rows: RoleUserItem[]) => (selected = rows)"
    >
      <el-table-column type="selection" width="48" />
      <el-table-column prop="username" label="用户名" min-width="140" />
      <el-table-column label="真实姓名" min-width="140">
        <template #default="{ row }">{{ row.full_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="手机号" min-width="130">
        <template #default="{ row }">{{ row.phone || '—' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
            {{ row.is_active ? '启用' : '禁用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="90" fixed="right">
        <template #default="{ row }">
          <el-button link type="danger" @click="handleRemove(row)">移除</el-button>
        </template>
      </el-table-column>
      </el-table>
    </div>

    <!-- 添加用户 -->
    <el-dialog v-model="addVisible" title="添加用户" width="560px" :close-on-click-modal="false">
      <el-input
        v-model="candidateKeyword"
        placeholder="搜索用户名或姓名"
        clearable
        :prefix-icon="Search"
        style="margin-bottom: 12px"
      />
      <el-checkbox-group v-model="candidateIds" class="candidate-list">
        <el-checkbox v-for="u in candidateList" :key="u.id" :value="u.id" border>
          {{ u.username }}
          <span v-if="u.full_name" class="candidate-list__name">{{ u.full_name }}</span>
        </el-checkbox>
      </el-checkbox-group>
      <el-empty v-if="!candidateList.length" description="没有可添加的用户" :image-size="70" />
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleAdd">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import {
  addRoleUsers,
  listRoleUsers,
  removeRoleUsers,
  type RoleItem,
  type RoleUserItem,
} from '@/api/role'
import { listUsers } from '@/api/user'
import type { UserInfo } from '@/api/auth'

const props = defineProps<{ role: RoleItem }>()

const loading = ref(false)
const saving = ref(false)
const users = ref<RoleUserItem[]>([])
const selected = ref<RoleUserItem[]>([])

const addVisible = ref(false)
const candidateKeyword = ref('')
const candidateIds = ref<number[]>([])
const allUsers = ref<UserInfo[]>([])

/** 尚未加入当前角色的用户 */
const candidateList = computed(() => {
  const kw = candidateKeyword.value.trim().toLowerCase()
  const joined = new Set(users.value.map((u) => u.id))
  return allUsers.value.filter((u) => {
    if (joined.has(u.id)) return false
    if (!kw) return true
    return (
      u.username.toLowerCase().includes(kw) || (u.full_name || '').toLowerCase().includes(kw)
    )
  })
})

async function load() {
  loading.value = true
  try {
    users.value = await listRoleUsers(props.role.id)
    selected.value = []
  } finally {
    loading.value = false
  }
}

async function loadCandidates() {
  if (!allUsers.value.length) {
    allUsers.value = await listUsers({ limit: 200 })
  }
}

function openAddDialog() {
  candidateIds.value = []
  candidateKeyword.value = ''
  loadCandidates()
  addVisible.value = true
}

async function handleAdd() {
  if (!candidateIds.value.length) {
    ElMessage.warning('请选择要添加的用户')
    return
  }
  saving.value = true
  try {
    await addRoleUsers(props.role.id, candidateIds.value)
    ElMessage.success('添加成功')
    addVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function handleRemove(row: RoleUserItem) {
  try {
    await ElMessageBox.confirm(`确定将「${row.username}」移出该角色吗？`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await removeRoleUsers(props.role.id, [row.id])
  ElMessage.success('移除成功')
  await load()
}

async function handleBatchRemove() {
  if (!selected.value.length) return
  try {
    await ElMessageBox.confirm(
      `确定将选中的 ${selected.value.length} 个用户移出该角色吗？`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await removeRoleUsers(props.role.id, selected.value.map((u) => u.id))
  ElMessage.success('移除成功')
  await load()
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
  gap: 8px;
  margin-bottom: 12px;
  flex-shrink: 0;
}

.panel__body {
  flex: 1;
  min-height: 0;
}

.candidate-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 380px;
  overflow-y: auto;
}

.candidate-list__name {
  color: #909399;
  font-size: 12px;
  margin-left: 6px;
}
</style>
