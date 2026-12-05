<script setup lang="ts">
/**
 * 分析表格共用的「列设置」浮层：
 * - 拖动行首手柄调整列显示顺序（原生 HTML5 drag & drop，不加依赖）
 * - 勾选控制列显隐
 * - 选择排序依据字段 + 升序/降序（服务端排序）
 */
import { ref } from 'vue'
import { Setting } from '@element-plus/icons-vue'
import type { ColumnSettingItem } from '@/composables/useColumnSettings'

const props = defineProps<{
  columns: ColumnSettingItem[]
  sortBy: string | null
  sortOrder: 'asc' | 'desc'
  /** 可作为排序依据的列 key（与后端白名单一致）；默认全部列 */
  sortableKeys?: string[]
  note?: string
}>()

const emit = defineEmits<{
  toggle: [key: string, checked: boolean]
  move: [from: number, to: number]
  reset: []
  'sort-change': [by: string | null, order: 'asc' | 'desc']
}>()

const dragIndex = ref<number | null>(null)

const sortableColumns = () =>
  props.sortableKeys
    ? props.columns.filter((column) => props.sortableKeys!.includes(column.key))
    : props.columns

function onDragStart(event: DragEvent, index: number) {
  dragIndex.value = index
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', String(index))
  }
}

function onDragOver(event: DragEvent, index: number) {
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
}

function onDrop(event: DragEvent, index: number) {
  event.preventDefault()
  const from = dragIndex.value
  if (from !== null && from !== index) emit('move', from, index)
  dragIndex.value = null
}

function onDragEnd() {
  dragIndex.value = null
}

function onFieldChange(value: string) {
  emit('sort-change', value || null, props.sortOrder)
}

function onOrderChange(order: 'asc' | 'desc') {
  emit('sort-change', props.sortBy, order)
}
</script>

<template>
  <el-popover placement="bottom-end" :width="280" trigger="click">
    <template #reference>
      <el-button size="small">
        <el-icon><Setting /></el-icon>列设置
      </el-button>
    </template>
    <div class="cap-colset">
      <div class="cap-colset__head">
        <span>勾选显示 / 拖动排序</span>
        <el-button link type="primary" size="small" @click="emit('reset')">恢复默认</el-button>
      </div>
      <div class="cap-colset__body">
        <div
          v-for="(col, index) in columns"
          :key="col.key"
          class="cap-colset__row"
          :class="{ 'is-dragging': dragIndex === index }"
          draggable="true"
          @dragstart="onDragStart($event, index)"
          @dragover="onDragOver($event, index)"
          @drop="onDrop($event, index)"
          @dragend="onDragEnd"
        >
          <span class="cap-colset__grip" title="拖动调整顺序">⠿</span>
          <el-checkbox
            :model-value="col.visible"
            :label="col.label"
            @change="(checked: boolean) => emit('toggle', col.key, checked)"
          />
        </div>
      </div>
      <div class="cap-colset__sort">
        <div class="cap-colset__sort-title">排序依据</div>
        <div class="cap-colset__sort-line">
          <el-select
            :model-value="sortBy ?? ''"
            placeholder="默认顺序"
            size="small"
            clearable
            @change="onFieldChange"
          >
            <el-option
              v-for="col in sortableColumns()"
              :key="col.key"
              :label="col.label"
              :value="col.key"
            />
          </el-select>
        </div>
        <div class="cap-colset__sort-line">
          <el-radio-group
            :model-value="sortOrder"
            size="small"
            :disabled="!sortBy"
            @change="onOrderChange"
          >
            <el-radio-button value="asc">升序 ↑</el-radio-button>
            <el-radio-button value="desc">降序 ↓</el-radio-button>
          </el-radio-group>
        </div>
      </div>
      <div v-if="note" class="cap-colset__note">{{ note }}</div>
    </div>
  </el-popover>
</template>

<style scoped>
.cap-colset__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 13px;
}
.cap-colset__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 260px;
  overflow-y: auto;
}
.cap-colset__row {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 2px 4px;
  border-radius: 4px;
}
.cap-colset__row:hover {
  background: var(--el-fill-color-light);
}
.cap-colset__row.is-dragging {
  opacity: 0.4;
}
.cap-colset__grip {
  cursor: grab;
  color: var(--el-text-color-placeholder);
  font-size: 14px;
  user-select: none;
  flex: 0 0 auto;
}
.cap-colset__grip:active {
  cursor: grabbing;
}
.cap-colset__sort {
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid var(--el-border-color-lighter);
}
.cap-colset__sort-title {
  font-size: 13px;
  margin-bottom: 6px;
}
.cap-colset__sort-line {
  margin-bottom: 6px;
}
.cap-colset__sort-line :deep(.el-select) {
  width: 100%;
}
.cap-colset__note {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  line-height: 1.5;
  margin-top: 6px;
}
</style>
