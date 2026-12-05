<template>
  <span v-if="isEmpty" class="cell-empty">—</span>

  <el-image
    v-else-if="type === 'image'"
    :src="String(value)"
    :preview-src-list="[String(value)]"
    preview-teleported
    fit="contain"
    class="cell-image"
  />

  <el-link
    v-else-if="type === 'url'"
    :href="String(value)"
    target="_blank"
    type="primary"
    :underline="false"
  >
    打开
  </el-link>

  <el-tag v-else-if="type === 'bool'" size="small" :type="value ? 'success' : 'info'">
    {{ value ? '是' : '否' }}
  </el-tag>

  <span v-else-if="column === 'market'">{{ marketLabel(String(value)) }}</span>

  <span v-else-if="type === 'money'" class="cell-number">
    {{ formatMoney(value) }}
  </span>

  <span v-else-if="type === 'number'" class="cell-number">{{ formatNumber(value) }}</span>

  <span v-else class="cell-text" :title="String(value)">{{ value }}</span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { marketLabel, type FieldType } from '@/api/toolData'

const props = defineProps<{
  value: unknown
  type: FieldType
  column: string
}>()

const isEmpty = computed(
  () => props.type !== 'bool' && (props.value === null || props.value === undefined || props.value === ''),
)

function formatNumber(value: unknown): string {
  const num = Number(value)
  if (Number.isNaN(num)) return String(value)
  return num.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

function formatMoney(value: unknown): string {
  const num = Number(value)
  if (Number.isNaN(num)) return String(value)
  return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
</script>

<style scoped>
.cell-empty {
  color: var(--el-text-color-placeholder);
}

.cell-image {
  width: 40px;
  height: 40px;
  border-radius: 4px;
}

.cell-number {
  font-variant-numeric: tabular-nums;
}

.cell-text {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-word;
}
</style>
