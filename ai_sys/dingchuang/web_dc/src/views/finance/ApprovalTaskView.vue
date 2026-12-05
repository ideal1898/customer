<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <div>
          <span class="card-header__title">待我审批</span>
          <span class="card-header__hint">请款申请单、收款单提交后按流程派到这里</span>
        </div>
        <div class="card-header__actions">
          <el-button @click="load">刷新</el-button>
        </div>
      </div>
    </template>

    <el-tabs v-model="taskStatus" @tab-change="load">
      <el-tab-pane label="待我审批" name="pending" />
      <el-tab-pane label="我已处理" name="done" />
    </el-tabs>

    <el-table v-loading="loading" :data="rows" stripe border>
      <el-table-column label="单据类型" width="100">
        <template #default="{ row }">
          <el-tag size="small" :type="row.biz_type === 'payment_request' ? 'warning' : 'success'">
            {{ row.biz_type_label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="biz_no" label="单据号" width="150" />
      <el-table-column prop="summary" label="摘要" min-width="180" show-overflow-tooltip />
      <el-table-column label="金额" width="130" align="right">
        <template #default="{ row }">
          <span v-if="row.amount !== null">¥{{ money(row.amount) }}</span>
          <span v-else class="muted">—</span>
        </template>
      </el-table-column>
      <el-table-column prop="applicant_name" label="申请人" width="110" />
      <el-table-column prop="node_name" label="当前节点" width="140" show-overflow-tooltip />
      <el-table-column label="提交时间" width="150">
        <template #default="{ row }">{{ formatTime(row.started_at) }}</template>
      </el-table-column>
      <el-table-column v-if="taskStatus === 'done'" label="处理结果" width="110">
        <template #default="{ row }">
          <el-tag size="small" :type="row.status === 'approved' ? 'success' : row.status === 'rejected' ? 'danger' : 'info'">
            {{ row.status_label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="230" fixed="right">
        <template #default="{ row }">
          <template v-if="taskStatus === 'pending'">
            <el-button link type="success" @click="handleApprove(row)">通过</el-button>
            <el-button link type="danger" @click="handleReject(row)">驳回</el-button>
            <el-button link @click="openTransfer(row)">转交</el-button>
          </template>
          <el-button link type="primary" @click="openTrace(row)">审批轨迹</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div v-if="!loading && !rows.length" class="empty-tip">
      {{ taskStatus === 'pending' ? '没有待办，审批任务会在这里出现。' : '还没有处理过的审批。' }}
    </div>

    <el-dialog v-model="transferVisible" title="转交审批" width="420px" destroy-on-close>
      <el-form label-width="80px">
        <el-form-item label="转交给">
          <el-select v-model="transferTarget" filterable placeholder="选择用户" style="width: 100%">
            <el-option v-for="u in options.users" :key="u.id" :label="u.name" :value="u.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="transferComment" type="textarea" :rows="2" maxlength="200" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="transferVisible = false">取消</el-button>
        <el-button type="primary" :loading="acting" @click="handleTransfer">确认转交</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="traceVisible" title="审批轨迹" size="480px">
      <ApprovalTrace v-if="traceVisible" :biz-type="traceBizType" :biz-id="traceBizId" />
    </el-drawer>
  </el-card>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import ApprovalTrace from '@/components/ApprovalTrace.vue'
import {
  approveTask,
  getWorkflowOptions,
  listMyTasks,
  rejectTask,
  transferTask,
  type WfOptions,
  type WfTask,
} from '@/api/workflow'

const taskStatus = ref<'pending' | 'done'>('pending')
const rows = ref<WfTask[]>([])
const loading = ref(false)
const acting = ref(false)
const options = ref<WfOptions>({ users: [], roles: [], departments: [] })

const transferVisible = ref(false)
const transferTarget = ref<number | null>(null)
const transferComment = ref('')
const transferRow = ref<WfTask | null>(null)

const traceVisible = ref(false)
const traceBizType = ref('payment_request')
const traceBizId = ref<number | null>(null)

function money(value: string | number | null) {
  return Number(value || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

function formatTime(value: string | null) {
  if (!value) return '—'
  return value.replace('T', ' ').slice(0, 16)
}

async function load() {
  loading.value = true
  try {
    rows.value = await listMyTasks(taskStatus.value)
  } finally {
    loading.value = false
  }
}

async function handleApprove(row: WfTask) {
  let comment = ''
  try {
    const result = await ElMessageBox.prompt(`审批「${row.biz_no}」`, '通过', {
      confirmButtonText: '确认通过',
      cancelButtonText: '取消',
      inputType: 'textarea',
      inputPlaceholder: '审批意见（选填）',
    })
    comment = result.value || ''
  } catch {
    return
  }
  acting.value = true
  try {
    await approveTask(row.id, comment)
    ElMessage.success('已通过')
    await load()
  } finally {
    acting.value = false
  }
}

async function handleReject(row: WfTask) {
  let reason = ''
  try {
    const result = await ElMessageBox.prompt(`驳回「${row.biz_no}」`, '驳回', {
      confirmButtonText: '确认驳回',
      cancelButtonText: '取消',
      inputType: 'textarea',
      inputPlaceholder: '请填写驳回原因',
      inputValidator: (value: string) => (value && value.trim() ? true : '驳回原因必填'),
    })
    reason = (result.value || '').trim()
  } catch {
    return
  }
  acting.value = true
  try {
    await rejectTask(row.id, reason)
    ElMessage.success('已驳回')
    await load()
  } finally {
    acting.value = false
  }
}

function openTransfer(row: WfTask) {
  transferRow.value = row
  transferTarget.value = null
  transferComment.value = ''
  transferVisible.value = true
}

async function handleTransfer() {
  if (!transferTarget.value) {
    ElMessage.warning('请选择转交对象')
    return
  }
  if (!transferRow.value) return
  acting.value = true
  try {
    await transferTask(transferRow.value.id, transferTarget.value, transferComment.value)
    ElMessage.success('已转交')
    transferVisible.value = false
    await load()
  } finally {
    acting.value = false
  }
}

function openTrace(row: WfTask) {
  traceBizType.value = row.biz_type
  traceBizId.value = row.biz_id
  traceVisible.value = true
}

onMounted(async () => {
  await load()
  options.value = await getWorkflowOptions()
})
</script>

<style scoped>
.empty-tip {
  padding: 32px 0;
  text-align: center;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.muted {
  color: var(--el-text-color-placeholder);
}
</style>
