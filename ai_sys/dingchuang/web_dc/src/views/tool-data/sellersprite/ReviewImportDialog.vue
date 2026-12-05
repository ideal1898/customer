<template>
  <el-dialog
    :model-value="modelValue"
    title="导入亚马逊评论"
    width="560px"
    :close-on-click-modal="false"
    @update:model-value="close"
  >
    <el-form label-width="88px">
      <el-form-item label="评论文件" required>
        <el-upload
          v-model:file-list="fileList"
          drag
          multiple
          :auto-upload="false"
          accept=".xlsx,.xlsm,.csv"
          style="width: 100%"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">
            把卖家精灵导出的评论 Excel 拖到这里，或<em>点击选择</em>（可多选）
          </div>
          <template #tip>
            <div class="tip">
              支持 .xlsx / .xlsm / .csv，可一次选多个文件，逐个上传。
              评论文件通常包含同一变体家族的多个站点数据，<b>允许一个文件里混多个站点</b>，
              系统逐行按评论链接域名判定站点；评论去重靠「站点 + 评论ID」，
              同一条评论重复导入只更新赞同数、星级等内容，不会产生重复行。
            </div>
          </template>
        </el-upload>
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
                批次 {{ item.result!.batch_no }} · {{ item.result!.asin_count }} 个 ASIN ·
                {{ item.result!.market_count }} 个站点
              </div>
              解析 {{ item.result!.total }} 行：新增 {{ item.result!.created }} 条，更新
              {{ item.result!.updated }} 条，跳过 {{ item.result!.skipped }} 条
              <div v-if="item.result!.errors.length" class="file-result__errors">
                {{ item.result!.errors.slice(0, 3).join('；') }}
              </div>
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
import { ref, watch } from 'vue'
import { ElMessage, type UploadUserFile } from 'element-plus'
import { importReviews, type ReviewImportResult } from '@/api/sellerReview'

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
  result?: ReviewImportResult
}

const fileList = ref<UploadUserFile[]>([])
const results = ref<FileResult[]>([])
const importing = ref(false)

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      fileList.value = []
      results.value = []
    }
  }
)

const close = (value = false) => emit('update:modelValue', value)

const submit = async () => {
  if (!fileList.value.length) {
    ElMessage.warning('请先选择要导入的评论文件')
    return
  }
  importing.value = true
  results.value = []
  let failed = 0

  for (const file of fileList.value) {
    const raw = file.raw
    if (!raw) continue
    try {
      const result = await importReviews(raw)
      results.value.push({ name: file.name, result })
    } catch (err) {
      failed += 1
      const message =
        (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data
          ?.detail ||
        (err as Error)?.message ||
        '导入失败'
      results.value.push({ name: file.name, error: message })
    }
  }

  importing.value = false
  if (failed === 0) {
    ElMessage.success('导入完成')
  } else {
    ElMessage.warning(`${failed} 个文件导入失败，详见结果`)
  }
  if (results.value.some((item) => !item.error)) {
    emit('imported')
  }
}
</script>

<style scoped>
.tip {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.6;
  margin-top: 6px;
}

.results {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 240px;
  overflow: auto;
}

.file-result {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 8px 10px;
  font-size: 12px;
  line-height: 1.7;
}

.file-result--fail {
  border-color: var(--el-color-danger-light-5);
  background: var(--el-color-danger-light-9);
}

.file-result__name {
  font-weight: 500;
  color: var(--el-text-color-primary);
  margin-bottom: 2px;
}

.file-result__ok {
  color: var(--el-text-color-regular);
}

.file-result__batch {
  color: var(--el-color-primary);
  margin-bottom: 2px;
}

.file-result__error {
  color: var(--el-color-danger);
}

.file-result__errors {
  color: var(--el-color-warning);
  margin-top: 4px;
}
</style>
