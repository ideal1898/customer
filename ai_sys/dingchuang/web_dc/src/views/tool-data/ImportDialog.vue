<template>
  <el-dialog
    :model-value="modelValue"
    title="导入卖家精灵数据"
    width="560px"
    :close-on-click-modal="false"
    @update:model-value="close"
  >
    <el-form label-width="88px">
      <el-form-item label="数据文件" required>
        <el-upload
          v-model:file-list="fileList"
          drag
          multiple
          :auto-upload="false"
          accept=".xlsx,.xlsm,.csv"
          style="width: 100%"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">把卖家精灵导出的 Excel 拖到这里，或<em>点击选择</em>（可多选）</div>
          <template #tip>
            <div class="tip">
              支持 .xlsx / .xlsm / .csv，可一次选多个国家的文件批量导入，逐个上传。
              站点由文件里的亚马逊链接判定（商品详情页链接 → 品牌链接 → 卖家首页），一个文件只能属于一个站点；
              出现多个站点会拒收并列出各站点的 ASIN。每次导入生成一个批次号，
              唯一键是「创建日期 + 站点 + ASIN」，同一天同站点同 ASIN 重复导入会覆盖并归到最新批次。
            </div>
          </template>
        </el-upload>
      </el-form-item>

      <el-form-item label="归入分类">
        <el-tree-select
          v-model="categoryId"
          :data="categoryTree"
          clearable
          check-strictly
          :render-after-expand="false"
          placeholder="不归类（导入后到列表里手动归）"
          style="width: 100%"
        />
        <div class="tip">
          选了分类，本批导入的 ASIN 全部直接归到该分类；父级只做汇总、不可选。
          分类来自「新品开发 → 新品项目」，新增请到那边维护。
        </div>
      </el-form-item>

      <el-form-item v-if="results.length" label="导入结果">
        <div class="results">
          <div
            v-for="item in results"
            :key="item.name"
            class="file-result"
            :class="{ 'file-result--fail': !!item.error }"
          >
            <div class="file-result__name">{{ item.name }}</div>
            <div v-if="item.error" class="file-result__error">{{ item.error }}</div>
            <div v-else class="file-result__ok">
              <div v-if="item.result!.batch_no" class="file-result__batch">
                批次 {{ item.result!.batch_no }} · {{ marketLabel(item.result!.market) }}
                <template v-if="item.result!.category_name">
                  · 归入「{{ item.result!.category_name }}」
                </template>
              </div>
              解析 {{ item.result!.total }} 行：新增 {{ item.result!.created }} 条，更新
              {{ item.result!.updated }} 条，跳过 {{ item.result!.skipped }} 条
            </div>
          </div>
        </div>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="close(false)">关闭</el-button>
      <el-button type="primary" :loading="importing" @click="submit">
        {{ importing ? `导入中 (${results.length}/${fileList.length})` : '开始导入' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, type UploadUserFile } from 'element-plus'
import {
  getFilterOptions,
  importSellerspriteProducts,
  marketLabel,
  type CategoryOption,
  type ImportResult,
} from '@/api/toolData'

const props = defineProps<{
  modelValue: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'imported'): void
}>()

interface FileResult {
  name: string
  error?: string
  result?: ImportResult
}

const fileList = ref<UploadUserFile[]>([])
const importing = ref(false)
const results = ref<FileResult[]>([])

/** 可选的分类：与「新品项目」同一套体系，父级只分组不可选 */
const categories = ref<CategoryOption[]>([])
const categoryId = ref<number | null>(null)

const categoryTree = computed(() => {
  const all = categories.value
  const ids = new Set(all.map((item) => item.id))
  // 父级已作废的子级提到顶层，避免这些分类选不到
  const roots = all.filter((item) => !item.parent_id || !ids.has(item.parent_id))
  return roots.map((root) => {
    const children = all.filter((item) => item.parent_id === root.id)
    return {
      value: root.id,
      label: children.length ? `${root.name}（父级，仅汇总）` : root.name,
      disabled: children.length > 0,
      children: children.length
        ? children.map((child) => ({ value: child.id, label: child.name }))
        : undefined,
    }
  })
})

async function loadCategories() {
  try {
    const res = await getFilterOptions()
    categories.value = res.categories || []
  } catch {
    // 分类加载失败不挡导入，导入后再到列表里归类
    categories.value = []
  }
}

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) {
      fileList.value = []
      results.value = []
      categoryId.value = null
      loadCategories()
    }
  },
)

function close(value = false) {
  emit('update:modelValue', value)
}

/** 后端错误响应统一是 { detail: string }，取不出就退回原始文案 */
function extractError(err: unknown): string {
  const response = (err as { response?: { data?: unknown } } | null)?.response
  const data = response?.data as { detail?: unknown; message?: unknown } | string | undefined
  if (typeof data === 'string' && data.trim()) return data.trim()
  if (data && typeof data === 'object') {
    if (typeof data.detail === 'string' && data.detail.trim()) return data.detail.trim()
    if (typeof data.message === 'string' && data.message.trim()) return data.message.trim()
  }
  const text = (err as { message?: string } | null)?.message
  return text || '导入失败'
}

async function submit() {
  const files = fileList.value.map((item) => item.raw as File).filter(Boolean)
  if (!files.length) {
    ElMessage.warning('请选择要导入的文件')
    return
  }
  importing.value = true
  results.value = []
  let touched = false
  try {
    for (const file of files) {
      try {
        const result = await importSellerspriteProducts(file, categoryId.value)
        results.value.push({ name: file.name, result })
        if (result.created + result.updated > 0) {
          touched = true
        } else {
          ElMessage.warning(`「${file.name}」没有写入任何数据，请检查文件内容`)
        }
      } catch (err) {
        results.value.push({ name: file.name, error: extractError(err) })
      }
    }
    if (touched) {
      ElMessage.success('导入完成')
      emit('imported')
    }
  } finally {
    importing.value = false
  }
}
</script>

<style scoped>
.tip {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.6;
  margin-top: 4px;
}

.results {
  width: 100%;
  max-height: 220px;
  overflow-y: auto;
}

.file-result {
  padding: 6px 10px;
  border-radius: 4px;
  background: var(--el-fill-color-light);
  margin-bottom: 6px;
}

.file-result--fail {
  background: var(--el-color-danger-light-9);
}

.file-result__name {
  font-size: 12px;
  font-weight: 500;
  line-height: 1.6;
}

.file-result__ok {
  font-size: 12px;
  line-height: 1.7;
  color: var(--el-text-color-secondary);
}

.file-result__batch {
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.file-result__error {
  font-size: 12px;
  line-height: 1.7;
  color: var(--el-color-danger);
}
</style>
