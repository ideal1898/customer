<script setup lang="ts">
/**
 * 地址自动匹配结果确认弹窗（多触发时机共用）。
 *
 * 关键约束：打开时只调只读 preview 接口，绝不写库；
 * 只有用户点「确认写入」才调 commit 批量写入 basic_address_usages。
 * 取消 / 关闭弹窗不产生任何写操作。
 */
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  commitAddressMatch,
  listAddresses,
  previewAddressMatch,
  type AddressMatchCommitResult,
  type AddressMatchSuggestion,
  type AddressMatchTrigger,
  type BasicAddress,
} from '@/api/address'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    trigger?: AddressMatchTrigger
    companyIds?: number[] | null
    includeExisting?: boolean
  }>(),
  { trigger: 'manual', companyIds: null, includeExisting: false },
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'committed', result: AddressMatchCommitResult): void
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit('update:modelValue', v),
})

interface EditableRow {
  s: AddressMatchSuggestion
  checked: boolean
  addressId: number // 0 = 不生成记录
  seq: string
}

const loading = ref(false)
const submitting = ref(false)
const rows = ref<EditableRow[]>([])
const allAddresses = ref<BasicAddress[]>([])
const triggerLabel = ref('')
const threshold = ref(0.72)

const selectedCount = computed(
  () => rows.value.filter((r) => r.checked && r.addressId > 0).length,
)
const pct = (n: number) => `${Math.round(n * 100)}%`

function addressOf(id: number): BasicAddress | undefined {
  return allAddresses.value.find((a) => a.id === id)
}
/** 与后端一致：地址1 + 空格 + 序号 + 地址2 */
function detailOf(row: EditableRow): string {
  const a = addressOf(row.addressId)
  if (!a) return ''
  return `${a.address1 || ''} ${row.seq || ''}${a.address2 || ''}`.trim()
}
function warningOf(row: EditableRow): string {
  const a = addressOf(row.addressId)
  if (a && /\d+\s*$/.test(a.address1 || '') && a.address2 && row.seq) {
    return '该基础地址 address1 已带尾号，再拼 seq 会出现重复门牌号，建议清洗地址或把 seq 留空'
  }
  return ''
}
function tagType(decision: string): 'success' | 'warning' | 'info' {
  return decision === 'high' ? 'success' : decision === 'review' ? 'warning' : 'info'
}
function onAddressChange(row: EditableRow) {
  if (row.addressId === 0) row.checked = false
}

async function loadPreview() {
  loading.value = true
  rows.value = []
  try {
    const [res, addrs] = await Promise.all([
      previewAddressMatch({
        company_ids: props.companyIds?.length ? props.companyIds : undefined,
        threshold: threshold.value,
        trigger: props.trigger,
        include_existing: props.includeExisting,
      }),
      listAddresses({ limit: 1000 }),
    ])
    allAddresses.value = addrs
    triggerLabel.value = res.trigger_label
    rows.value = res.suggestions.map((s) => ({
      s,
      // 低分不给默认地址，默认不勾选；其余默认勾选但仍需人工确认
      checked: s.decision !== 'none' && s.address_id !== null,
      addressId: s.address_id ?? 0,
      seq: s.seq || '',
    }))
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '匹配预览失败')
    visible.value = false
  } finally {
    loading.value = false
  }
}

watch(visible, (v) => {
  if (v) void loadPreview()
})

async function handleConfirm() {
  const items = rows.value
    .filter((r) => r.checked && r.addressId > 0)
    .map((r) => ({
      company_id: r.s.company_id,
      address_id: r.addressId,
      seq: r.seq.trim() || null,
    }))
  if (!items.length) {
    ElMessage.warning('未勾选任何记录')
    return
  }
  submitting.value = true
  try {
    const res = await commitAddressMatch({ items, trigger: props.trigger })
    ElMessage.success(
      `已写入 ${res.created} 条地址使用记录` +
        (res.skipped ? `，跳过 ${res.skipped} 条重复` : ''),
    )
    emit('committed', res)
    visible.value = false
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '写入失败')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="`匹配结果确认 · ${triggerLabel || '自动匹配'}`"
    width="1080px"
    top="6vh"
    :close-on-click-modal="false"
  >
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="系统只给出建议，不会自动写入"
      description="预览接口只读。请逐条核对，可改选基础地址或修改序号；只有点击「确认写入」才会生成地址使用记录，取消或关闭不产生任何记录。"
      class="match-alert"
    />

    <div v-loading="loading" class="match-body">
      <div v-if="!loading && !rows.length" class="match-empty">
        没有需要匹配的公司主体（可能都已生成使用记录，或未填写注册地址）
      </div>
      <div
        v-for="row in rows"
        :key="row.s.company_id"
        class="match-cand"
        :class="{ off: !row.checked || row.addressId === 0 }"
      >
        <div class="match-hd">
          <el-checkbox v-model="row.checked" :disabled="row.addressId === 0" />
          <span class="match-company">#{{ row.s.company_id }} {{ row.s.company_name }}</span>
          <el-tag :type="tagType(row.s.decision)" size="small">{{ row.s.decision_label }}</el-tag>
          <el-tag v-if="row.s.has_usage" type="info" size="small">已有使用记录</el-tag>
        </div>
        <div class="match-reg">注册地址：{{ row.s.registered_address || '—' }}</div>
        <div class="match-grid">
          <div>
            <label>使用哪个基础地址（可改）</label>
            <el-select v-model="row.addressId" style="width: 100%" @change="onAddressChange(row)">
              <el-option :value="0" label="不生成记录（跳过）" />
              <el-option
                v-for="o in row.s.options"
                :key="o.address_id"
                :value="o.address_id"
                :label="`#${o.address_id} ${o.address_short}（${pct(o.score)}）`"
              />
            </el-select>
          </div>
          <div>
            <label>序号 seq</label>
            <el-input v-model="row.seq" placeholder="如 53 / 01" />
          </div>
          <div>
            <label>建议置信度</label>
            <el-input :model-value="pct(row.s.score)" readonly />
          </div>
        </div>
        <div class="match-preview">
          写入后的详情（中文）：<b>{{ detailOf(row) || '— 不写入 —' }}</b>
          <div v-if="warningOf(row)" class="match-warn">{{ warningOf(row) }}</div>
        </div>
      </div>
    </div>

    <template #footer>
      <div class="match-footer">
        <span>已勾选 <b>{{ selectedCount }}</b> 条待写入 · 相似度阈值 {{ threshold }}</span>
        <div>
          <el-button @click="visible = false">取消，不写入</el-button>
          <el-button
            type="primary"
            :loading="submitting"
            :disabled="!selectedCount"
            @click="handleConfirm"
          >
            ✓ 确认写入
          </el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.match-alert { margin-bottom: 12px; }
.match-body { max-height: 58vh; overflow-y: auto; padding-right: 4px; }
.match-empty { padding: 32px; text-align: center; color: #909399; }
.match-cand {
  border: 1px solid #ebeef5; border-radius: 9px; padding: 12px; margin-bottom: 10px;
  background: #fcfcfd;
}
.match-cand.off { opacity: 0.55; }
.match-hd { display: flex; align-items: center; gap: 9px; }
.match-company { font-weight: 600; }
.match-reg {
  font-family: monospace; font-size: 12px; color: #909399;
  margin: 5px 0 9px 25px; word-break: break-all;
}
.match-grid {
  display: grid; grid-template-columns: 1fr 150px 130px; gap: 10px; margin-left: 25px;
}
.match-grid label { display: block; font-size: 11px; color: #909399; margin-bottom: 4px; }
.match-preview {
  margin: 9px 0 0 25px; font-family: monospace; font-size: 12px;
  background: #ecf5ff; border-radius: 6px; padding: 7px 10px; word-break: break-all;
}
.match-preview b { color: #409eff; }
.match-warn { color: #e6a23c; font-size: 11px; margin-top: 4px; }
.match-footer { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.match-footer span { font-size: 12px; color: #909399; }
.match-footer b { color: #409eff; font-size: 15px; }
</style>
