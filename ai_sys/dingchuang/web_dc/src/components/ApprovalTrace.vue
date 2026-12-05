<template>
  <div v-loading="loading" class="trace">
    <el-empty v-if="!loading && !trace" description="该单据没有走审批流程" :image-size="60" />

    <template v-else-if="trace">
      <div class="trace__head">
        <el-tag size="small" :type="INSTANCE_STATUS_TAG[trace.status] || 'info'">
          {{ trace.status_label }}
        </el-tag>
        <span class="trace__node">
          {{ trace.status === 'running' ? `当前节点：${trace.current_node_name || '—'}` : '流程已结束' }}
        </span>
        <span class="trace__muted">
          申请人 {{ trace.applicant_name || '—' }} · {{ formatTime(trace.started_at) }}
        </span>
      </div>

      <el-timeline class="trace__timeline">
        <el-timeline-item
          v-for="log in trace.logs"
          :key="log.id"
          :timestamp="formatTime(log.created_at)"
          :type="dotType(log.action)"
          size="normal"
        >
          <div class="trace__action">
            {{ log.action_label }}
            <span v-if="log.operator_name" class="trace__operator">· {{ log.operator_name }}</span>
          </div>
          <div v-if="log.node_name" class="trace__node-name">{{ log.node_name }}</div>
          <div v-if="log.comment" class="trace__comment">{{ log.comment }}</div>
        </el-timeline-item>
      </el-timeline>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { getInstanceTrace, INSTANCE_STATUS_TAG, type WfTrace } from '@/api/workflow'

const props = defineProps<{
  bizType: string
  bizId: number | null
}>()

const trace = ref<WfTrace | null>(null)
const loading = ref(false)

function formatTime(value: string | null) {
  if (!value) return '—'
  return value.replace('T', ' ').slice(0, 16)
}

function dotType(action: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' {
  if (action === 'approve') return 'success'
  if (action === 'reject') return 'danger'
  if (action === 'start') return 'primary'
  if (action === 'transfer') return 'warning'
  return 'info'
}

async function load() {
  if (!props.bizId) {
    trace.value = null
    return
  }
  loading.value = true
  try {
    trace.value = await getInstanceTrace(props.bizType, props.bizId)
  } finally {
    loading.value = false
  }
}

watch(() => [props.bizType, props.bizId], load, { immediate: true })
</script>

<style scoped>
.trace__head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.trace__node {
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.trace__muted {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.trace__timeline {
  padding-left: 2px;
}

.trace__action {
  font-size: 13px;
  font-weight: 500;
}

.trace__operator {
  font-weight: 400;
  color: var(--el-text-color-secondary);
}

.trace__node-name {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 2px;
}

.trace__comment {
  margin-top: 4px;
  padding: 6px 10px;
  background: var(--el-fill-color-light);
  border-radius: 6px;
  font-size: 12px;
  color: var(--el-text-color-regular);
  white-space: pre-wrap;
}
</style>
