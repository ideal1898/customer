<template>
  <el-dialog
    v-model="visible"
    title="错误详情"
    width="760px"
    top="6vh"
    class="diag-dialog"
    append-to-body
    data-diag-ignore
  >
    <div class="diag-head">
      <span class="diag-head__tip">
        共 {{ list.length }} 条记录，最新的在最上面。复制内容已按排错提示词整理，直接粘贴给 AI 即可。
      </span>
      <div class="diag-head__ops">
        <el-button size="small" @click="handleCopyAll">复制全部</el-button>
        <el-button size="small" :disabled="!list.length" @click="handleClear">清空</el-button>
      </div>
    </div>

    <el-empty v-if="!list.length" description="暂无错误记录" :image-size="72" />

    <el-collapse v-else v-model="activeId" accordion class="diag-collapse">
      <el-collapse-item v-for="item in list" :key="item.id" :name="item.id">
        <template #title>
          <div class="diag-row-title">
            <el-tag :type="tagType(item.kind)" size="small" effect="light">{{ kindLabel[item.kind] }}</el-tag>
            <span class="diag-row-title__time">{{ fmtTime(item.time) }}</span>
            <span class="diag-row-title__msg">{{ item.message }}</span>
          </div>
        </template>

        <div class="diag-body">
          <div class="diag-line"><span class="diag-key">错误编号</span><code>{{ item.id }}</code></div>
          <div class="diag-line"><span class="diag-key">错误类型</span><span>{{ item.title }}</span></div>
          <div class="diag-line"><span class="diag-key">发生时间</span><span>{{ new Date(item.time).toLocaleString() }}</span></div>
          <div class="diag-line diag-line--block">
            <span class="diag-key">错误信息</span>
            <pre class="diag-pre">{{ item.message }}</pre>
          </div>
          <div v-if="item.stack" class="diag-line diag-line--block">
            <span class="diag-key">调用堆栈</span>
            <pre class="diag-pre">{{ item.stack }}</pre>
          </div>
          <div v-if="item.extra" class="diag-line diag-line--block">
            <span class="diag-key">附加信息</span>
            <pre class="diag-pre">{{ prettyExtra(item.extra) }}</pre>
          </div>
          <el-button size="small" text type="primary" @click="handleCopyOne(item)">复制这条</el-button>
        </div>
      </el-collapse-item>
    </el-collapse>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import type { AppErrorRecord, ErrorKind } from '@/utils/error-bus'
import {
  clearErrors,
  errorDialogFocusId,
  errorDialogVisible,
  errorList,
  formatAllErrors,
  formatErrorRecord,
  fmtTime,
  kindLabel,
} from '@/utils/error-bus'
import { copyText } from '@/utils/diagnostic'

const list = computed(() => errorList.value)
const activeId = ref<string>('')

const visible = computed({
  get: () => errorDialogVisible.value,
  set: (val: boolean) => {
    errorDialogVisible.value = val
  },
})

watch(
  () => [errorDialogVisible.value, errorDialogFocusId.value] as const,
  ([open, focusId]) => {
    if (!open) return
    activeId.value = focusId || list.value[0]?.id || ''
  },
  { immediate: true },
)

function tagType(kind: ErrorKind): 'danger' | 'warning' | 'info' {
  if (kind === 'api' || kind === 'runtime' || kind === 'vue') return 'danger'
  if (kind === 'promise' || kind === 'router') return 'warning'
  return 'info'
}

function prettyExtra(extra: Record<string, unknown>): string {
  try {
    return JSON.stringify(extra, null, 2)
  } catch {
    return String(extra)
  }
}

async function handleCopyAll() {
  try {
    await copyText(formatAllErrors())
    ElMessage.success('全部错误记录已复制')
  } catch {
    ElMessage.error('复制失败，请检查浏览器权限')
  }
}

async function handleCopyOne(item: AppErrorRecord) {
  try {
    await copyText(formatErrorRecord(item))
    ElMessage.success(`错误 ${item.id} 已复制`)
  } catch {
    ElMessage.error('复制失败，请检查浏览器权限')
  }
}

function handleClear() {
  clearErrors()
  activeId.value = ''
}
</script>

<style scoped>
.diag-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.diag-head__tip {
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
}

.diag-head__tip code {
  background: #f4f4f5;
  padding: 1px 4px;
  border-radius: 3px;
  font-size: 12px;
}

.diag-head__ops {
  flex-shrink: 0;
  display: flex;
  gap: 8px;
}

.diag-collapse {
  max-height: 62vh;
  overflow-y: auto;
}

.diag-row-title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding-right: 8px;
}

.diag-row-title__time {
  flex-shrink: 0;
  font-size: 12px;
  color: #909399;
  font-variant-numeric: tabular-nums;
}

.diag-row-title__msg {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  color: #303133;
}

.diag-body {
  padding: 4px 0 8px;
}

.diag-line {
  display: flex;
  gap: 10px;
  font-size: 13px;
  line-height: 1.7;
}

.diag-line--block {
  flex-direction: column;
  gap: 4px;
  margin-top: 4px;
}

.diag-key {
  flex-shrink: 0;
  width: 68px;
  color: #909399;
}

.diag-pre {
  margin: 0;
  padding: 8px 10px;
  max-height: 260px;
  overflow: auto;
  background: #f7f8fa;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  font-family: Consolas, Menlo, monospace;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
