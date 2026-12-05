<template>
  <div v-if="mode === 'fab'" class="diag-fab" data-diag-ignore>
    <el-tooltip content="复制页面诊断信息（含 HTML、报错、接口记录）" placement="left" :show-after="300">
      <el-badge :value="errorCount" :hidden="!errorCount" type="danger" class="diag-fab__badge">
        <el-button circle class="diag-fab__btn" @click="handleCopyFull">
          <el-icon :size="18"><DocumentCopy /></el-icon>
        </el-button>
      </el-badge>
    </el-tooltip>
  </div>

  <el-dropdown
    v-else
    split-button
    size="small"
    trigger="click"
    class="diag-actions"
    data-diag-ignore
    @click="handleCopyFull"
    @command="handleCommand"
  >
    <span class="diag-actions__label">
      <el-icon><DocumentCopy /></el-icon>
      复制诊断
      <span v-if="errorCount" class="diag-actions__count">{{ errorCount }}</span>
    </span>
    <template #dropdown>
      <el-dropdown-menu>
        <el-dropdown-item command="copy-full">复制完整诊断（含页面 HTML）</el-dropdown-item>
        <el-dropdown-item command="copy-errors" :disabled="!totalErrors">
          只复制报错（{{ totalErrors }} 条）
        </el-dropdown-item>
        <el-dropdown-item command="detail" divided>查看错误详情</el-dropdown-item>
        <el-dropdown-item command="clear" :disabled="!totalErrors">清空错误记录</el-dropdown-item>
      </el-dropdown-menu>
    </template>
  </el-dropdown>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { DocumentCopy } from '@element-plus/icons-vue'
import { clearErrors, errorCount, errorList, openErrorDetail } from '@/utils/error-bus'
import { collectSnapshot, copyText, snapshotSize } from '@/utils/diagnostic'

withDefaults(defineProps<{ mode?: 'header' | 'fab' }>(), { mode: 'header' })

const totalErrors = computed(() => errorList.value.length)

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

async function copy(kind: 'full' | 'errors') {
  const text =
    kind === 'full' ? collectSnapshot() : collectSnapshot({ onlyErrors: true })

  try {
    await copyText(text)
    ElMessage({
      type: 'success',
      message: `已复制提示词格式诊断（${snapshotSize(text)}），直接粘贴给 AI 即可`,
      duration: 2600,
    })
  } catch {
    ElMessageBox.alert(
      `<p style="margin:0 0 8px;font-size:13px;color:#606266">浏览器阻止了自动复制，下方内容已全选，请按 Ctrl+C 复制：</p>` +
        `<textarea readonly id="diag-fallback" style="width:100%;height:280px;font-family:Consolas,Menlo,monospace;font-size:12px;line-height:1.5;border:1px solid #dcdfe6;border-radius:4px;padding:8px">${escapeHtml(text)}</textarea>`,
      '复制失败，请手动复制',
      { dangerouslyUseHTMLString: true, confirmButtonText: '关闭' },
    ).catch(() => undefined)
    setTimeout(() => {
      const el = document.getElementById('diag-fallback') as HTMLTextAreaElement | null
      el?.focus()
      el?.select()
    }, 120)
  }
}

function handleCopyFull() {
  void copy('full')
}

function handleCommand(command: string | number | object) {
  const key = String(command)
  if (key === 'copy-full') void copy('full')
  else if (key === 'copy-errors') void copy('errors')
  else if (key === 'detail') openErrorDetail()
  else if (key === 'clear') {
    clearErrors()
    ElMessage.success('错误记录已清空')
  }
}
</script>

<style scoped>
.diag-actions__label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.diag-actions__count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  margin-left: 2px;
  border-radius: 8px;
  background: #f56c6c;
  color: #fff;
  font-size: 11px;
  line-height: 1;
}

.diag-fab {
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 2000;
}

.diag-fab__btn {
  width: 42px;
  height: 42px;
  background: #fff;
  border-color: rgba(0, 0, 0, 0.12);
  color: #606266;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.12);
}

.diag-fab__btn:hover {
  color: #409eff;
  border-color: #409eff;
}

.diag-fab__badge :deep(.el-badge__content) {
  z-index: 1;
}
</style>
