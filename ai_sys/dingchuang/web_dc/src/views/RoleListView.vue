<template>
  <div class="role-page">
    <!-- 左侧：角色列表 -->
    <aside class="role-aside">
      <div class="role-aside__head">
        <div class="role-aside__title">
          角色
          <el-icon class="role-aside__action" @click="loadRoles"><Refresh /></el-icon>
          <el-tooltip content="新建角色后，可在右侧为其分配用户与权限" placement="right">
            <el-icon class="role-aside__action"><QuestionFilled /></el-icon>
          </el-tooltip>
        </div>
        <el-icon class="role-aside__add" @click="openCreate"><Plus /></el-icon>
      </div>

      <div class="role-aside__search">
        <el-input v-model="keyword" placeholder="搜索角色" clearable>
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
      </div>

      <div v-loading="loading" class="role-aside__list">
        <div
          v-for="role in filteredRoles"
          :key="role.id"
          class="role-item"
          :class="{ 'role-item--active': role.id === currentRoleId }"
          @click="selectRole(role.id)"
        >
          <span class="role-item__name" :title="role.name">
            {{ role.name }}
            <el-tag v-if="role.is_builtin" size="small" type="warning" effect="plain">预设</el-tag>
          </span>
          <el-dropdown trigger="click" @command="(cmd: string) => onRoleCommand(cmd, role)">
            <el-icon class="role-item__more" @click.stop><MoreFilled /></el-icon>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="edit">编辑角色</el-dropdown-item>
                <el-dropdown-item command="copy">复制角色</el-dropdown-item>
                <el-dropdown-item command="delete" divided>删除角色</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
        <el-empty v-if="!loading && !filteredRoles.length" description="无匹配角色" :image-size="60" />
      </div>
    </aside>

    <!-- 右侧：权限页签 -->
    <section class="role-main">
      <el-tabs v-model="activeTab" class="role-tabs">
        <!-- 角色用户 -->
        <el-tab-pane label="角色用户" name="users">
          <RoleUserPanel v-if="currentRole" :role="currentRole" />
        </el-tab-pane>

        <!-- 功能权限 -->
        <el-tab-pane label="功能权限" name="permissions">
          <RolePermissionPanel v-if="currentRole" :role="currentRole" />
        </el-tab-pane>

        <!-- 字段权限 -->
        <el-tab-pane label="字段权限" name="fields">
          <RoleFieldPanel v-if="currentRole" :role="currentRole" />
        </el-tab-pane>

        <!-- 数据权限 -->
        <el-tab-pane label="数据权限" name="data">
          <RoleDataPanel v-if="currentRole" :role="currentRole" />
        </el-tab-pane>
      </el-tabs>
    </section>

    <!-- 新建 / 编辑角色 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="460px"
      :close-on-click-modal="false"
    >
      <el-alert
        v-if="copyingFrom"
        type="info"
        :closable="false"
        show-icon
        style="margin-bottom: 16px"
        title="将复制原角色的功能权限、字段权限和数据权限；用户绑定不会复制。"
      />
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="角色名称" prop="name">
          <el-input v-model="form.name" placeholder="如 客服数据共享_事业一部" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" placeholder="角色用途说明" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  createRole,
  deleteRole,
  duplicateRole,
  listRoles,
  updateRole,
  type RoleItem,
} from '@/api/role'
import RoleUserPanel from '@/components/role/RoleUserPanel.vue'
import RolePermissionPanel from '@/components/role/RolePermissionPanel.vue'
import RoleFieldPanel from '@/components/role/RoleFieldPanel.vue'
import RoleDataPanel from '@/components/role/RoleDataPanel.vue'

const loading = ref(false)
const saving = ref(false)
const roles = ref<RoleItem[]>([])
const keyword = ref('')
const currentRoleId = ref<number | null>(null)
const activeTab = ref('users')
const dialogVisible = ref(false)
const editingRole = ref<RoleItem | null>(null)
const copyingFrom = ref<RoleItem | null>(null)
const formRef = ref<FormInstance>()

const form = reactive({ name: '', description: '' })

const rules: FormRules = {
  name: [
    { required: true, message: '请输入角色名称', trigger: 'blur' },
    { min: 2, max: 64, message: '长度 2-64 位', trigger: 'blur' },
  ],
}

const dialogTitle = computed(() =>
  copyingFrom.value ? '复制角色' : editingRole.value ? '编辑角色' : '新建角色',
)

const filteredRoles = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return roles.value
  return roles.value.filter(
    (r) =>
      r.name.toLowerCase().includes(kw) ||
      (r.description || '').toLowerCase().includes(kw),
  )
})

const currentRole = computed(() => roles.value.find((r) => r.id === currentRoleId.value) || null)

async function loadRoles() {
  loading.value = true
  try {
    roles.value = await listRoles()
    if (!roles.value.some((r) => r.id === currentRoleId.value)) {
      currentRoleId.value = roles.value.length ? roles.value[0].id : null
    }
  } finally {
    loading.value = false
  }
}

function selectRole(id: number) {
  currentRoleId.value = id
}

function openCreate() {
  editingRole.value = null
  copyingFrom.value = null
  Object.assign(form, { name: '', description: '' })
  formRef.value?.clearValidate()
  dialogVisible.value = true
}

function onRoleCommand(cmd: string, role: RoleItem) {
  if (cmd === 'edit') {
    editingRole.value = role
    copyingFrom.value = null
    Object.assign(form, { name: role.name, description: role.description || '' })
    formRef.value?.clearValidate()
    dialogVisible.value = true
    return
  }
  if (cmd === 'copy') {
    editingRole.value = null
    copyingFrom.value = role
    const base = role.name.length > 57 ? role.name.slice(0, 57) : role.name
    Object.assign(form, { name: `${base}_副本`, description: role.description || '' })
    formRef.value?.clearValidate()
    dialogVisible.value = true
    return
  }
  if (cmd === 'delete') {
    handleDelete(role)
  }
}

async function handleDelete(role: RoleItem) {
  try {
    await ElMessageBox.confirm(`确定删除角色「${role.name}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteRole(role.id)
  ElMessage.success('删除成功')
  await loadRoles()
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    if (editingRole.value) {
      await updateRole(editingRole.value.id, {
        name: form.name,
        description: form.description,
      })
      ElMessage.success('保存成功')
    } else if (copyingFrom.value) {
      const created = await duplicateRole(copyingFrom.value.id, {
        name: form.name,
        description: form.description,
      })
      ElMessage.success('复制成功，权限配置已继承')
      currentRoleId.value = created.id
    } else {
      const created = await createRole({ name: form.name, description: form.description })
      ElMessage.success('创建成功')
      currentRoleId.value = created.id
    }
    dialogVisible.value = false
    await loadRoles()
  } finally {
    saving.value = false
  }
}

// 角色变化时回到第一个页签
watch(currentRoleId, () => {
  activeTab.value = 'users'
})

onMounted(loadRoles)
</script>

<style scoped>
.role-page {
  display: flex;
  gap: 12px;
  height: calc(100vh - 56px - 40px);
  min-height: 520px;
}

/* 左侧角色列 */
.role-aside {
  width: 240px;
  flex-shrink: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.role-aside__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px 10px;
}

.role-aside__title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.role-aside__action {
  font-size: 15px;
  color: #909399;
  cursor: pointer;
  transition: color 0.2s;
}

.role-aside__action:hover {
  color: #409eff;
}

.role-aside__add {
  font-size: 18px;
  color: #409eff;
  cursor: pointer;
}

.role-aside__add:hover {
  color: #66b1ff;
}

.role-aside__search {
  padding: 0 16px 10px;
}

.role-aside__list {
  flex: 1;
  overflow-y: auto;
  padding: 0 8px 8px;
}

.role-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 10px;
  border-radius: 4px;
  cursor: pointer;
  color: #606266;
  font-size: 14px;
  transition: background-color 0.15s;
}

.role-item:hover {
  background-color: #f5f7fa;
}

.role-item--active {
  background-color: #ecf5ff;
  color: #409eff;
}

.role-item__name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  display: flex;
  align-items: center;
  gap: 6px;
}

.role-item__more {
  color: #909399;
  font-size: 15px;
  flex-shrink: 0;
}

.role-item__more:hover {
  color: #409eff;
}

/* 右侧页签 */
.role-main {
  flex: 1;
  min-width: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  padding: 0 16px 16px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.role-tabs {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.role-tabs :deep(.el-tabs__header) {
  margin-bottom: 12px;
  flex-shrink: 0;
}

/* 内容区不整体滚动，由各页签面板内部滚动，保证「保存」工具栏始终可见 */
.role-tabs :deep(.el-tabs__content) {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.role-tabs :deep(.el-tab-pane) {
  height: 100%;
}
</style>
