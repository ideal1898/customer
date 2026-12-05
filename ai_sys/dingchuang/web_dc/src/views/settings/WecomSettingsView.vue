<template>
  <div class="wecom-page">
    <el-card shadow="never" v-loading="loading">
      <template #header>
        <div class="card-header">
          <div>
            <span class="card-header__title">企业微信对接</span>
            <span class="card-header__hint">通讯录同步、成员/部门映射与通知自检</span>
          </div>
          <div class="card-header__actions">
            <el-button @click="loadAll">刷新</el-button>
            <el-button type="primary" :loading="syncing" @click="handleSync">同步通讯录</el-button>
          </div>
        </div>
      </template>

      <el-alert
        v-if="config && !config.configured"
        type="warning"
        show-icon
        title="企微未配置"
        description="请先在服务器 .env 配置 WECOM_CORP_ID / WECOM_SECRET / WECOM_AGENT_ID。"
        style="margin-bottom: 16px"
      />

      <div v-if="config" class="config-strip">
        <el-tag :type="config.configured ? 'success' : 'danger'" size="small">
          {{ config.configured ? '已配置' : '未配置' }}
        </el-tag>
        <span>企业ID：{{ config.corp_id }}</span>
        <span>AgentID：{{ config.agent_id }}</span>
        <span>同步范围部门：{{ config.scope_dept_id }}</span>
        <el-tag :type="config.notify_enabled ? 'success' : 'info'" size="small">
          通知{{ config.notify_enabled ? '开启' : '关闭' }}
        </el-tag>
        <el-button link type="primary" @click="openLoginLink">复制免登入口链接</el-button>
      </div>

      <el-tabs v-model="activeTab" class="wecom-tabs">
        <!-- 成员映射 -->
        <el-tab-pane label="成员映射" name="users">
          <div class="tab-toolbar">
            <span class="tab-hint">企微成员 → ERP 用户。已绑定的会显示 ERP 账号；未绑定的可点「绑定」。</span>
          </div>
          <el-table :data="wecomUsers" stripe border size="small">
            <el-table-column prop="name" label="企微姓名" width="120" />
            <el-table-column prop="wecom_userid" label="企微 UserID" width="140" show-overflow-tooltip />
            <el-table-column label="状态" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="row.status === 1 ? 'success' : 'info'">
                  {{ row.status === 1 ? '启用' : row.status === 2 ? '禁用' : '离职' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="ERP 绑定" min-width="180">
              <template #default="{ row }">
                <span v-if="row.erp_username" class="bound">
                  {{ row.erp_username }} <small>({{ row.bind_type }})</small>
                </span>
                <el-tag v-else type="warning" size="small" effect="plain">未绑定</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openBindUser(row)">
                  {{ row.erp_username ? '改绑' : '绑定' }}
                </el-button>
                <el-button v-if="row.erp_username" link type="danger" @click="doUnbindUser(row)">解绑</el-button>
                <el-button link type="success" @click="doTestMessage(row.wecom_userid)">测试消息</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="!wecomUsers.length" class="empty-tip">暂无企微成员，请先点「同步通讯录」。</div>
        </el-tab-pane>

        <!-- 部门映射 -->
        <el-tab-pane label="部门映射" name="depts">
          <div class="tab-toolbar">
            <span class="tab-hint">企微部门 → ERP 部门。仅同步范围内部门；审批按部门派单时用到。</span>
            <el-button size="small" type="primary" @click="openBindDept">新增绑定</el-button>
          </div>
          <el-table :data="deptBindings" stripe border size="small">
            <el-table-column prop="wecom_dept_name" label="企微部门" min-width="160" />
            <el-table-column prop="wecom_dept_id" label="企微ID" width="90" />
            <el-table-column prop="erp_dept_name" label="ERP 部门" min-width="160" />
            <el-table-column prop="erp_dept_id" label="ERP ID" width="90" />
            <el-table-column label="类型" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.bind_type === 'auto' ? 'info' : 'success'">
                  {{ row.bind_type === 'auto' ? '自动' : '手工' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="90" fixed="right">
              <template #default="{ row }">
                <el-button link type="danger" @click="doUnbindDept(row)">解绑</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="!deptBindings.length" class="empty-tip">暂无部门绑定。</div>
        </el-tab-pane>

        <!-- 同步日志 -->
        <el-tab-pane label="同步日志" name="syncLogs">
          <el-table :data="syncLogs" stripe border size="small">
            <el-table-column prop="id" label="#" width="60" />
            <el-table-column prop="started_at" label="开始时间" width="170" />
            <el-table-column prop="total" label="成员数" width="80" align="center" />
            <el-table-column prop="created" label="新增" width="70" align="center" />
            <el-table-column prop="updated" label="更新" width="70" align="center" />
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.status === 'success' ? 'success' : 'danger'">{{ row.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="message" label="摘要" min-width="220" show-overflow-tooltip />
          </el-table>
        </el-tab-pane>

        <!-- 通知日志 -->
        <el-tab-pane label="通知日志" name="notifyLogs">
          <el-table :data="notifyLogs" stripe border size="small">
            <el-table-column prop="id" label="#" width="60" />
            <el-table-column prop="created_at" label="时间" width="170" />
            <el-table-column prop="event" label="事件" width="100" />
            <el-table-column prop="touser" label="收件人" width="120" show-overflow-tooltip />
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.status === 'success' ? 'success' : row.status === 'skipped' ? 'warning' : 'danger'">
                  {{ row.status }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="errmsg" label="结果" min-width="200" show-overflow-tooltip />
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 用户绑定弹窗 -->
    <el-dialog v-model="userBindVisible" title="绑定 ERP 用户" width="480px" destroy-on-close>
      <el-form label-width="100px">
        <el-form-item label="企微成员">
          <el-input :value="bindUserTarget ? `${bindUserTarget.name} (${bindUserTarget.wecom_userid})` : ''" disabled />
        </el-form-item>
        <el-form-item label="ERP 用户">
          <el-select v-model="bindUserForm.erp_user_id" filterable placeholder="搜索选择 ERP 用户" style="width: 100%">
            <el-option
              v-for="u in erpUsers"
              :key="u.id"
              :label="u.full_name ? `${u.username}（${u.full_name}）` : u.username"
              :value="u.id"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="userBindVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitBindUser">保存</el-button>
      </template>
    </el-dialog>

    <!-- 部门绑定弹窗 -->
    <el-dialog v-model="deptBindVisible" title="绑定 ERP 部门" width="480px" destroy-on-close>
      <el-form label-width="100px">
        <el-form-item label="企微部门">
          <el-select v-model="bindDeptForm.wecom_dept_id" filterable placeholder="选择企微部门" style="width: 100%">
            <el-option v-for="d in wecomDepts" :key="d.wecom_dept_id" :label="d.name" :value="d.wecom_dept_id" />
          </el-select>
        </el-form-item>
        <el-form-item label="ERP 部门">
          <el-select v-model="bindDeptForm.erp_dept_id" filterable placeholder="选择 ERP 部门" style="width: 100%">
            <el-option v-for="d in erpDepts" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="deptBindVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitBindDept">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  bindDept,
  bindUser,
  createLoginLink,
  getWecomConfig,
  listDeptBindings,
  listNotifyLogs,
  listSyncLogs,
  listUserBindings,
  listWecomDepts,
  listWecomUsers,
  sendTestMessage,
  syncWecom,
  unbindDept,
  unbindUser,
  type DeptBinding,
  type SyncLog,
  type NotifyLog,
  type UserBinding,
  type WecomConfig,
  type WecomDeptItem,
  type WecomUserItem,
} from '@/api/wecom'
import { listUsers, listDepartments, type DepartmentItem } from '@/api/user'
import type { UserInfo } from '@/api/auth'

const loading = ref(false)
const syncing = ref(false)
const saving = ref(false)
const activeTab = ref('users')

const config = ref<WecomConfig | null>(null)
const wecomUsers = ref<WecomUserItem[]>([])
const wecomDepts = ref<WecomDeptItem[]>([])
const userBindings = ref<UserBinding[]>([])
const deptBindings = ref<DeptBinding[]>([])
const syncLogs = ref<SyncLog[]>([])
const notifyLogs = ref<NotifyLog[]>([])
const erpUsers = ref<UserInfo[]>([])
const erpDepts = ref<DepartmentItem[]>([])

const userBindVisible = ref(false)
const bindUserTarget = ref<WecomUserItem | null>(null)
const bindUserForm = reactive({ erp_user_id: 0 })

const deptBindVisible = ref(false)
const bindDeptForm = reactive({ wecom_dept_id: 0, erp_dept_id: 0 })

async function loadAll() {
  loading.value = true
  try {
    const [cfg, users, depts, ub, db, sl, nl, eu, ed] = await Promise.all([
      getWecomConfig(),
      listWecomUsers(),
      listWecomDepts(),
      listUserBindings(),
      listDeptBindings(),
      listSyncLogs(),
      listNotifyLogs(),
      listUsers({ limit: 200 }),
      listDepartments(),
    ])
    config.value = cfg
    wecomUsers.value = users
    wecomDepts.value = depts
    userBindings.value = ub
    deptBindings.value = db
    syncLogs.value = sl
    notifyLogs.value = nl
    erpUsers.value = eu
    erpDepts.value = ed
  } finally {
    loading.value = false
  }
}

async function handleSync() {
  syncing.value = true
  try {
    const r = await syncWecom()
    ElMessage.success(`同步完成：新增 ${r.created ?? 0}，更新 ${r.updated ?? 0}，共 ${r.total ?? 0} 人`)
    await loadAll()
  } finally {
    syncing.value = false
  }
}

function openBindUser(row: WecomUserItem) {
  bindUserTarget.value = row
  const existing = userBindings.value.find((b) => b.wecom_userid === row.wecom_userid)
  bindUserForm.erp_user_id = existing?.erp_user_id ?? 0
  userBindVisible.value = true
}

async function submitBindUser() {
  if (!bindUserTarget.value || !bindUserForm.erp_user_id) {
    ElMessage.warning('请选择 ERP 用户')
    return
  }
  saving.value = true
  try {
    // 改绑：先解绑旧的
    const existing = userBindings.value.find((b) => b.wecom_userid === bindUserTarget.value!.wecom_userid)
    if (existing) await unbindUser(existing.id)
    await bindUser({ erp_user_id: bindUserForm.erp_user_id, wecom_userid: bindUserTarget.value.wecom_userid })
    ElMessage.success('绑定成功')
    userBindVisible.value = false
    await loadAll()
  } finally {
    saving.value = false
  }
}

async function doUnbindUser(row: WecomUserItem) {
  const binding = userBindings.value.find((b) => b.wecom_userid === row.wecom_userid)
  if (!binding) return
  await ElMessageBox.confirm(`确定解绑 ${row.name} 与 ${binding.erp_username}？`, '提示', { type: 'warning' })
  await unbindUser(binding.id)
  ElMessage.success('已解绑')
  await loadAll()
}

function openBindDept() {
  bindDeptForm.wecom_dept_id = 0
  bindDeptForm.erp_dept_id = 0
  deptBindVisible.value = true
}

async function submitBindDept() {
  if (!bindDeptForm.wecom_dept_id || !bindDeptForm.erp_dept_id) {
    ElMessage.warning('请选择企微部门和 ERP 部门')
    return
  }
  saving.value = true
  try {
    await bindDept({ erp_dept_id: bindDeptForm.erp_dept_id, wecom_dept_id: bindDeptForm.wecom_dept_id })
    ElMessage.success('绑定成功')
    deptBindVisible.value = false
    await loadAll()
  } finally {
    saving.value = false
  }
}

async function doUnbindDept(row: DeptBinding) {
  await ElMessageBox.confirm(`确定解绑「${row.wecom_dept_name}」与「${row.erp_dept_name}」？`, '提示', { type: 'warning' })
  await unbindDept(row.id)
  ElMessage.success('已解绑')
  await loadAll()
}

async function doTestMessage(wecomUserid?: string) {
  try {
    const r = await sendTestMessage(wecomUserid ? { wecom_userid: wecomUserid } : {})
    if (r.errcode === 0) ElMessage.success(`已发送给 ${r.touser}`)
    else ElMessage.error(`发送失败：${r.errmsg}`)
  } catch {
    // 拦截器已提示
  }
}

async function openLoginLink() {
  try {
    const r = await createLoginLink('/dashboard')
    await navigator.clipboard.writeText(r.url)
    ElMessage.success('免登入口链接已复制到剪贴板')
  } catch {
    ElMessage.warning('复制失败，请检查浏览器剪贴板权限')
  }
}

onMounted(loadAll)
</script>

<style scoped>
.wecom-page { padding: 4px; }
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-size: 16px; font-weight: 600; margin-right: 12px; }
.card-header__hint { color: #909399; font-size: 12px; }
.config-strip { display: flex; flex-wrap: wrap; align-items: center; gap: 14px; margin-bottom: 16px; font-size: 13px; color: #606266; }
.tab-toolbar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.tab-hint { color: #909399; font-size: 12px; }
.bound { color: #409eff; font-weight: 500; }
.bound small { color: #909399; font-weight: normal; }
.empty-tip { padding: 24px; text-align: center; color: #909399; font-size: 13px; }
</style>
