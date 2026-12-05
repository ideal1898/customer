<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import {
  listTasks,
  createTask,
  updateTask,
  toggleTask,
  deleteTask,
  getTaskMeta,
  getDailyCheckBoard,
  type Task,
  type DailyCheckBoard,
  type TaskStatus,
  type TaskType,
  type TaskPriority,
  type TaskMeta,
} from '@/api/task'
import { listUsers } from '@/api/user'
import { listProjects, type Project } from '@/api/newProduct'
import type { UserInfo } from '@/api/auth'

const tasks = ref<Task[]>([])
const loading = ref(false)
const activeTab = ref<TaskStatus | 'all'>('todo')
const mainTab = ref<'daily' | 'normal'>('daily')
const keyword = ref('')
const users = ref<UserInfo[]>([])
const dailyProjects = ref<Project[]>([])

const board = reactive<DailyCheckBoard>({ dates: [], tasks: [] })
const activeDate = ref('')

const meta = reactive<TaskMeta>({
  types: ['新品开发', '财务', '每日统计'],
  statuses: [
    { value: 'todo', label: '待办' },
    { value: 'done', label: '已完成' },
    { value: 'cancelled', label: '已取消' },
  ],
  priorities: [
    { value: 'high', label: '高' },
    { value: 'medium', label: '中' },
    { value: 'low', label: '低' },
  ],
  sources: [],
})

const priorityLabel = (p: TaskPriority) => meta.priorities.find((x) => x.value === p)?.label ?? p
const userName = (id: number) => {
  const u = users.value.find((x) => x.id === id)
  return u ? u.full_name || u.username : '—'
}
const sourceLabel = (s: string) => ({ manual: '手动', wechat: '微信', android: '安卓', pwa: 'PWA' })[s] || s

// 各状态计数基于当前已加载的全部任务（列表一次取回全量，前端按标签展示）
const counts = computed(() => {
  const all = tasks.value.filter((t) => !t.is_daily_check)
  return {
    todo: all.filter((t) => t.status === 'todo').length,
    done: all.filter((t) => t.status === 'done').length,
    cancelled: all.filter((t) => t.status === 'cancelled').length,
    all: all.length,
  }
})

const sidebarItems = computed(() => [
  { name: 'todo' as TaskStatus | 'all', label: '待办', count: counts.value.todo },
  { name: 'done' as TaskStatus | 'all', label: '已完成', count: counts.value.done },
  { name: 'cancelled' as TaskStatus | 'all', label: '已取消', count: counts.value.cancelled },
  { name: 'all' as TaskStatus | 'all', label: '全部', count: counts.value.all },
])

// 每日统计任务单独在页签区展示，不混入普通任务表格
const visibleTasks = computed(() => {
  let list = tasks.value.filter((t) => !t.is_daily_check)
  if (activeTab.value !== 'all') list = list.filter((t) => t.status === activeTab.value)
  if (keyword.value.trim()) {
    const kw = keyword.value.trim().toLowerCase()
    list = list.filter(
      (t) =>
        t.title.toLowerCase().includes(kw) ||
        (t.content || '').toLowerCase().includes(kw) ||
        (t.requester_name || '').toLowerCase().includes(kw),
    )
  }
  return list
})

function loadTasks() {
  loading.value = true
  listTasks({ limit: 1000 })
    .then((data) => {
      tasks.value = data
    })
    .finally(() => {
      loading.value = false
    })
}

function loadUsers() {
  listUsers({ skip: 0, limit: 200 }).then((data) => {
    users.value = data
  })
}

function loadProjects() {
  listProjects({ level: 2 }).then((data) => {
    dailyProjects.value = data
  }).catch(() => {})
}

function loadDailyBoard() {
  getDailyCheckBoard()
    .then((data) => {
      board.dates = data.dates
      board.tasks = data.tasks
      if (!data.dates.includes(activeDate.value)) activeDate.value = data.dates[0] || ''
    })
    .catch(() => {})
}

function cellFor(t: (typeof board.tasks)[number]) {
  return t.days.find((d) => d.date === activeDate.value)
}

// ---------- 新建 / 编辑 ----------
const dialogVisible = ref(false)
const editing = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<FormInstance>()
const form = reactive<{
  title: string
  task_type: TaskType
  requester_name: string
  assignee_id: number | null
  priority: TaskPriority
  due_date: string
  content: string
  is_daily_check: boolean
  check_key: string
  check_project_id: number | null
}>({
  title: '',
  task_type: '新品开发',
  requester_name: '',
  assignee_id: null,
  priority: 'medium',
  due_date: '',
  content: '',
  is_daily_check: false,
  check_key: '',
  check_project_id: null,
})

const rules: FormRules = {
  title: [{ required: true, message: '请输入任务标题', trigger: 'blur' }],
  task_type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  assignee_id: [{ required: true, message: '请选择执行人', trigger: 'change' }],
}

function resetForm() {
  form.title = ''
  form.task_type = '新品开发'
  form.requester_name = ''
  form.assignee_id = null
  form.priority = 'medium'
  form.due_date = ''
  form.content = ''
  form.is_daily_check = false
  form.check_key = ''
  form.check_project_id = null
}

function openCreate() {
  editing.value = false
  editingId.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(row: Task) {
  editing.value = true
  editingId.value = row.id
  form.title = row.title
  form.task_type = row.task_type
  form.requester_name = row.requester_name || ''
  form.assignee_id = row.assignee_id
  form.priority = row.priority
  form.due_date = row.due_date || ''
  form.content = row.content || ''
  form.is_daily_check = row.is_daily_check
  form.check_key = row.check_key || ''
  form.check_project_id = row.check_project_id ?? null
  dialogVisible.value = true
}

function submitForm() {
  formRef.value?.validate((valid) => {
    if (!valid) return
    const payload = {
      title: form.title.trim(),
      task_type: form.task_type,
      requester_name: form.requester_name.trim() || null,
      assignee_id: form.assignee_id as number,
      priority: form.priority,
      due_date: form.due_date || null,
      content: form.content.trim() || null,
      is_daily_check: form.is_daily_check,
      check_key: form.is_daily_check ? form.check_key.trim() || null : null,
      check_project_id: form.is_daily_check ? form.check_project_id : null,
    }
    const done = editing.value && editingId.value
      ? updateTask(editingId.value!, payload).then(() => ElMessage.success('已保存'))
      : createTask(payload).then(() => ElMessage.success('已创建'))
    done
      .then(() => {
        dialogVisible.value = false
        loadTasks()
        loadDailyBoard()
      })
      .catch(() => ElMessage.error('保存失败'))
  })
}

// ---------- 行操作 ----------
function handleToggle(row: Task) {
  toggleTask(row.id)
    .then(() => { loadTasks(); loadDailyBoard() })
    .catch(() => ElMessage.error('操作失败'))
}

function handleCancel(row: Task) {
  ElMessageBox.confirm(`确认将任务「${row.title}」标记为已取消？`, '提示', { type: 'warning' })
    .then(() => updateTask(row.id, { status: 'cancelled' }))
    .then(() => {
      ElMessage.success('已取消')
      loadTasks()
      loadDailyBoard()
    })
    .catch(() => {})
}

function handleRestore(row: Task) {
  updateTask(row.id, { status: 'todo' })
    .then(() => {
      ElMessage.success('已恢复为待办')
      loadTasks()
      loadDailyBoard()
    })
    .catch(() => ElMessage.error('操作失败'))
}

function handleDelete(row: Task) {
  ElMessageBox.confirm(`确认删除任务「${row.title}」？此操作不可恢复。`, '警告', {
    type: 'warning',
    confirmButtonText: '删除',
    cancelButtonText: '保留',
  })
    .then(() => deleteTask(row.id))
    .then(() => {
      ElMessage.success('已删除')
      loadTasks()
      loadDailyBoard()
    })
    .catch(() => {})
}

onMounted(() => {
  loadTasks()
  loadUsers()
  loadProjects()
  loadDailyBoard()
  getTaskMeta()
    .then((data) => {
      Object.assign(meta, data)
    })
    .catch(() => {})
})
</script>

<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">任务清单</span>
      </div>
    </template>

    <div class="task-layout">
      <aside class="task-sidebar">
        <el-button type="primary" class="sidebar-create" @click="openCreate">新建任务</el-button>
        <nav v-if="mainTab === 'normal'" class="sidebar-menu">
          <button
            v-for="item in sidebarItems"
            :key="item.name"
            type="button"
            class="sidebar-menu__item"
            :class="{ 'is-active': activeTab === item.name }"
            @click="activeTab = item.name"
          >
            <span>{{ item.label }}</span>
            <span class="sidebar-menu__count">{{ item.count }}</span>
          </button>
        </nav>
      </aside>

      <div class="task-main">
        <div class="main-tabs">
          <button
            type="button"
            class="main-tab"
            :class="{ 'is-active': mainTab === 'daily' }"
            @click="mainTab = 'daily'"
          >周期性任务</button>
          <button
            type="button"
            class="main-tab"
            :class="{ 'is-active': mainTab === 'normal' }"
            @click="mainTab = 'normal'"
          >普通任务</button>
        </div>

        <div v-if="mainTab === 'normal'" class="task-toolbar">
          <el-input
            v-model="keyword"
            placeholder="搜索标题 / 正文 / 需求人"
            clearable
            style="width: 260px"
          />
        </div>

        <div v-if="mainTab === 'daily'" class="daily-board">
          <div class="daily-board__head">
            <span class="daily-board__title">每日导入统计</span>
            <span class="daily-board__hint">只看项目 + 站点是否有导入，需求人/执行人用于分派展示</span>
          </div>
          <div class="daily-tabs">
            <button
              v-for="d in board.dates"
              :key="d"
              type="button"
              class="daily-tab"
              :class="{ 'is-active': activeDate === d }"
              @click="activeDate = d"
            >{{ d.slice(5) }}<span v-if="d === board.dates[0]"> 今天</span></button>
          </div>
          <div v-if="!board.tasks.length" class="daily-board__empty">
            暂无每日统计任务。点左上角「新建任务」，类型选「每日统计」，填项目 + 站点即可在此按天核对导入。
          </div>
          <el-table v-if="board.tasks.length" :data="board.tasks" stripe border size="small">
            <el-table-column label="任务" min-width="180">
              <template #default="{ row }">
                <div class="daily-task-title">{{ row.title }}</div>
                <div class="daily-task-sub">{{ row.project_name || '—' }} · {{ row.market || '—' }}</div>
              </template>
            </el-table-column>
            <el-table-column label="需求人" width="100">
              <template #default="{ row }">{{ row.requester_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="执行人" width="110">
              <template #default="{ row }">{{ row.assignee_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="菜单" width="110">
              <template #default="{ row }">{{ cellFor(row)?.menu_name || '—' }}</template>
            </el-table-column>
            <el-table-column label="状态" width="96" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="cellFor(row)?.status === 'done' ? 'success' : 'danger'">
                  {{ cellFor(row)?.status === 'done' ? '已导入' : '漏导' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="导入条数" width="100" align="center">
              <template #default="{ row }">{{ cellFor(row)?.status === 'done' ? cellFor(row)?.row_count : '—' }}</template>
            </el-table-column>
          </el-table>
        </div>

        <template v-if="mainTab === 'normal'">
        <div class="normal-list-title">普通任务</div>

    <el-table v-loading="loading" :data="visibleTasks" row-key="id" stripe border>
      <el-table-column width="46" align="center">
        <template #default="{ row }">
          <el-checkbox
            :model-value="row.status === 'done'"
            :disabled="row.status === 'cancelled'"
            @change="handleToggle(row)"
          />
        </template>
      </el-table-column>
      <el-table-column prop="title" label="任务标题" min-width="200">
        <template #default="{ row }">
          <span :class="{ 'task-done': row.status === 'done', 'task-cancelled': row.status === 'cancelled' }">
            {{ row.title }}
          </span>
        </template>
      </el-table-column>
      <el-table-column prop="task_type" label="类型" width="100">
        <template #default="{ row }">
          <el-tag size="small" :type="row.task_type === '财务' ? 'warning' : 'success'">
            {{ row.task_type }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="requester_name" label="需求人" width="100">
        <template #default="{ row }">{{ row.requester_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="执行人" width="100">
        <template #default="{ row }">{{ row.assignee_name || userName(row.assignee_id) }}</template>
      </el-table-column>
      <el-table-column label="优先级" width="80" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.priority === 'high' ? 'danger' : row.priority === 'low' ? 'info' : 'primary'">
            {{ priorityLabel(row.priority) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="截止日" width="110">
        <template #default="{ row }">{{ row.due_date || '—' }}</template>
      </el-table-column>
      <el-table-column label="来源" width="90">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">
            {{ sourceLabel(row.source) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button v-if="row.status === 'cancelled'" link type="primary" @click="handleRestore(row)">恢复</el-button>
          <el-button v-else-if="row.status === 'todo'" link type="warning" @click="handleCancel(row)">取消</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
        </template>
      </div>
    </div>

    <!-- 新建 / 编辑 弹窗 -->
    <el-dialog v-model="dialogVisible" :title="editing ? '编辑任务' : '新建任务'" width="520px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="86px">
        <el-form-item label="标题" prop="title">
          <el-input v-model="form.title" placeholder="必填，任务标题" maxlength="255" />
        </el-form-item>
        <el-form-item label="类型" prop="task_type">
          <el-select
            v-model="form.task_type"
            placeholder="请选择类型"
            style="width: 100%"
            @change="form.is_daily_check = form.task_type === '每日统计'"
          >
            <el-option v-for="t in meta.types" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
        <template v-if="form.is_daily_check || form.task_type === '每日统计'">
          <el-form-item label="核对项目" prop="check_project_id">
            <el-select
              v-model="form.check_project_id"
              placeholder="选择新品项目"
              filterable
              clearable
              style="width: 100%"
            >
              <el-option
                v-for="pr in dailyProjects"
                :key="pr.id"
                :label="pr.name"
                :value="pr.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="核对键" prop="check_key">
            <el-input v-model="form.check_key" placeholder="视图 dim_key，如站点 US" maxlength="64" />
          </el-form-item>
        </template>
        <el-form-item label="需求人">
          <el-select
            v-model="form.requester_name"
            placeholder="可选择用户，也可直接输入"
            filterable
            allow-create
            clearable
            default-first-option
            style="width: 100%"
          >
            <el-option
              v-for="u in users"
              :key="u.id"
              :label="u.full_name || u.username"
              :value="u.full_name || u.username"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="执行人" prop="assignee_id">
          <el-select
            v-model="form.assignee_id"
            placeholder="请选择用户（必选）"
            filterable
            style="width: 100%"
          >
            <el-option
              v-for="u in users"
              :key="u.id"
              :label="u.full_name || u.username"
              :value="u.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="优先级">
          <el-select v-model="form.priority" style="width: 100%">
            <el-option v-for="p in meta.priorities" :key="p.value" :label="p.label" :value="p.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="截止日">
          <el-date-picker
            v-model="form.due_date"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="正文">
          <el-input v-model="form.content" type="textarea" :rows="3" placeholder="选填，补充说明" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.card-header__title {
  font-size: 15px;
  font-weight: 500;
}
.main-tabs {
  display: flex;
  gap: 4px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  margin-bottom: 14px;
}
.main-tab {
  padding: 8px 18px;
  border: none;
  background: transparent;
  color: var(--el-text-color-regular);
  font-size: 14px;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
}
.main-tab:hover {
  color: var(--el-color-primary);
}
.main-tab.is-active {
  color: var(--el-color-primary);
  border-bottom-color: var(--el-color-primary);
  font-weight: 500;
}
.task-layout {
  display: flex;
  gap: 16px;
  align-items: flex-start;
}
.task-sidebar {
  width: 180px;
  flex: 0 0 180px;
  border-right: 1px solid var(--el-border-color-lighter);
  padding-right: 12px;
}
.sidebar-create {
  width: 100%;
  margin: 0 0 16px;
}
.sidebar-menu {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.sidebar-menu__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 10px 12px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--el-text-color-regular);
  font-size: 14px;
  cursor: pointer;
  text-align: left;
  transition: background-color 0.15s, color 0.15s;
}
.sidebar-menu__item:hover {
  background: var(--el-fill-color-light);
}
.sidebar-menu__item.is-active {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-weight: 500;
}
.sidebar-menu__count {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.sidebar-menu__item.is-active .sidebar-menu__count {
  color: var(--el-color-primary);
}
.task-main {
  flex: 1;
  min-width: 0;
}
.task-toolbar {
  margin-bottom: 12px;
}
.task-done {
  color: var(--el-text-color-secondary);
  text-decoration: line-through;
}
.task-cancelled {
  color: var(--el-text-color-placeholder);
  text-decoration: line-through;
}
.daily-board {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 12px;
  margin-bottom: 18px;
}
.daily-board__head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 10px;
}
.daily-board__title {
  font-size: 14px;
  font-weight: 500;
}
.daily-board__hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.daily-board__empty {
  padding: 22px 12px;
  text-align: center;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-lighter);
  border-radius: 4px;
}
.daily-tabs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.daily-tab {
  padding: 5px 11px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 4px;
  background: transparent;
  color: var(--el-text-color-regular);
  font-size: 12px;
  cursor: pointer;
}
.daily-tab:hover {
  background: var(--el-fill-color-light);
}
.daily-tab.is-active {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}
.daily-task-title {
  font-size: 13px;
}
.daily-task-sub {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}
.normal-list-title {
  font-size: 14px;
  font-weight: 500;
  margin: 0 0 10px;
}
</style>
