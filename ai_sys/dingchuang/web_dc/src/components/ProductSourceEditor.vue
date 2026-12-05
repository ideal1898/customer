<template>
  <div class="source-editor">
    <el-input
      v-model="text"
      type="textarea"
      :rows="2"
      resize="none"
      placeholder="粘贴 1688 / 京东商品链接，整段分享文案也可以直接贴"
    />
    <div class="source-editor__bar">
      <span class="source-editor__hint">
        1688 取 offerId、京东取 skuId 并自动查重；淘宝 / 天猫 / 拼多多暂只保留原始链接
      </span>
      <el-button size="small" type="primary" :loading="adding" @click="add">添加</el-button>
    </div>

    <div v-if="rows.length" class="source-editor__list">
      <div v-for="row in rows" :key="row.key" class="source-editor__row">
        <el-tag size="small" :type="tagType(row.platform)">{{ row.label }}</el-tag>
        <span class="source-editor__id">{{ row.item_id || '待补 ID' }}</span>
        <el-link type="primary" :underline="false" :href="row.url" target="_blank">打开</el-link>
        <span v-if="row.pending" class="source-editor__pending">保存产品后生效</span>
        <el-button link type="danger" @click="remove(row)">移除</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  PLATFORM_LABELS,
  addProductSource,
  deleteProductSource,
  parseProductSource,
  type ProductSource,
} from '@/api/product'

interface PendingSource {
  text: string
  platform: string
  item_id: string | null
  url: string
}

interface Row {
  key: string
  id?: number
  pIndex?: number
  platform: string
  label: string
  item_id: string | null
  url: string
  pending: boolean
}

const props = defineProps<{
  /** 0 表示产品还没保存，来源先暂存，保存成功后由父组件调用 flushPending */
  productId: number
  initial?: ProductSource[]
}>()

const saved = ref<ProductSource[]>([...(props.initial ?? [])])
const pending = ref<PendingSource[]>([])
const text = ref('')
const adding = ref(false)

const rows = computed<Row[]>(() => [
  ...saved.value.map((item) => ({
    key: `saved-${item.id}`,
    id: item.id,
    platform: item.platform,
    label: item.platform_label || PLATFORM_LABELS[item.platform] || item.platform,
    item_id: item.item_id ?? null,
    url: item.url,
    pending: false,
  })),
  ...pending.value.map((item, index) => ({
    key: `pending-${index}`,
    pIndex: index,
    platform: item.platform,
    label: PLATFORM_LABELS[item.platform] || item.platform,
    item_id: item.item_id,
    url: item.url,
    pending: true,
  })),
])

function tagType(platform: string) {
  if (platform === '1688') return 'warning'
  if (platform === 'jd') return 'danger'
  return 'info'
}

async function add() {
  const value = text.value.trim()
  if (!value || adding.value) return
  adding.value = true
  try {
    const parsed = await parseProductSource(value, props.productId || undefined)
    if (parsed.occupied_by_id) {
      const owner = `${parsed.occupied_by_code ?? ''} ${parsed.occupied_by_name ?? ''}`.trim()
      ElMessage.error(`该链接已属于产品「${owner}」`)
      return
    }
    if (parsed.already_attached) {
      ElMessage.info('该链接已挂在当前产品下')
      return
    }

    if (props.productId) {
      const created = await addProductSource(props.productId, { text: value })
      saved.value.push(created)
    } else {
      pending.value.push({
        text: value,
        platform: parsed.platform,
        item_id: parsed.item_id,
        url: parsed.url,
      })
    }

    if (parsed.supported) {
      ElMessage.success(`已识别 ${parsed.platform_label} · ${parsed.item_id}`)
    } else {
      ElMessage.warning(parsed.message || '未解析出唯一值，已保留原始链接')
    }
    text.value = ''
  } catch {
    /* 错误提示由请求拦截器统一弹出 */
  } finally {
    adding.value = false
  }
}

async function remove(row: Row) {
  if (row.pending) {
    if (row.pIndex !== undefined) pending.value.splice(row.pIndex, 1)
    return
  }
  if (!props.productId || row.id === undefined) return
  try {
    await deleteProductSource(props.productId, row.id)
    saved.value = saved.value.filter((item) => item.id !== row.id)
    ElMessage.success('已移除')
  } catch {
    /* 错误提示由请求拦截器统一弹出 */
  }
}

/** 产品新建保存成功后，把暂存的来源逐条挂到真实产品上 */
async function flushPending(realProductId: number) {
  if (!pending.value.length) return
  const items = [...pending.value]
  pending.value = []
  let failed = 0
  for (const item of items) {
    try {
      await addProductSource(realProductId, { text: item.text })
    } catch {
      failed += 1
    }
  }
  if (failed) {
    ElMessage.warning(`${failed} 条来源链接未能挂载，请到产品编辑里重新添加`)
  }
}

defineExpose({ flushPending })
</script>

<style scoped>
.source-editor {
  width: 100%;
}

.source-editor__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 6px;
}

.source-editor__hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.4;
}

.source-editor__list {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--el-border-color-lighter);
}

.source-editor__row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 0;
  font-size: 13px;
}

.source-editor__id {
  font-family: var(--el-font-family-mono, monospace);
  color: var(--el-text-color-regular);
}

.source-editor__pending {
  font-size: 12px;
  color: var(--el-color-warning);
}
</style>
