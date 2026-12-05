<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">运费模板</span>
        <div class="card-header__actions">
          <el-button type="primary" @click="openCreate">新建运费模板</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="templates" stripe border>
      <el-table-column prop="name" label="模板名称" min-width="180" show-overflow-tooltip />
      <el-table-column label="物流商 / 渠道" min-width="200" show-overflow-tooltip>
        <template #default="{ row }">
          {{ row.provider_name || '—' }}
          <span v-if="row.channel_name" class="muted"> / {{ row.channel_name }}</span>
        </template>
      </el-table-column>
      <el-table-column label="计费方式" width="120">
        <template #default="{ row }">{{ chargeModeLabel(row.charge_mode) }}</template>
      </el-table-column>
      <el-table-column prop="charge_unit" label="计费单位" width="100" />
      <el-table-column prop="currency" label="币种" width="80" />
      <el-table-column label="区间数" width="90">
        <template #default="{ row }">{{ row.rules?.length || 0 }}</template>
      </el-table-column>
      <el-table-column label="区间概览" min-width="240" show-overflow-tooltip>
        <template #default="{ row }">{{ rulesSummary(row) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="openQuote(row)">试算</el-button>
          <el-button link type="primary" @click="handleToggle(row)">
            {{ row.is_active ? '停用' : '启用' }}
          </el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog
      v-model="dialogVisible"
      :title="editing ? '编辑运费模板' : '新建运费模板'"
      width="900px"
      top="6vh"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="模板名称" prop="name">
              <el-input v-model="form.name" placeholder="如 美国空运-普货" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="计费方式" prop="charge_mode">
              <el-radio-group v-model="form.charge_mode" @change="handleChargeModeChange">
                <el-radio-button value="weight">按重量</el-radio-button>
                <el-radio-button value="volume">按体积重</el-radio-button>
                <el-radio-button value="piece">按件</el-radio-button>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="适用物流商">
              <el-select
                v-model="form.provider_id"
                filterable
                clearable
                style="width: 100%"
                @change="handleProviderChange"
              >
                <el-option
                  v-for="item in providers"
                  :key="item.id"
                  :label="item.name"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="适用渠道">
              <el-select v-model="form.channel_id" filterable clearable style="width: 100%">
                <el-option
                  v-for="item in filteredChannels"
                  :key="item.id"
                  :label="item.name"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="计费单位">
              <el-select v-model="form.charge_unit" style="width: 100%">
                <el-option v-for="item in unitOptions" :key="item" :label="item" :value="item" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="币种">
              <el-select v-model="form.currency" filterable allow-create style="width: 100%">
                <el-option v-for="item in currencies" :key="item" :label="item" :value="item" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="状态">
              <el-switch v-model="form.is_active" active-text="启用" inactive-text="停用" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.remark" placeholder="可留空" />
            </el-form-item>
          </el-col>
        </el-row>

        <div class="rules-header">
          <span class="rules-header__title">计费区间规则</span>
          <span class="rules-header__tip">
            区间按{{ unitLabel }}划分，命中区间后运费 = 首{{ unitLabel }}价 + 续{{ unitLabel }}数×单价 + 挂号费，
            且不低于最低收费
          </span>
          <el-button size="small" @click="addRule">添加区间</el-button>
        </div>

        <el-table :data="form.rules" border size="small" class="rules-table">
          <el-table-column label="下限" width="110">
            <template #default="{ row }">
              <el-input-number v-model="row.min_value" :min="0" :precision="3" :controls="false" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="上限(空=∞)" width="110">
            <template #default="{ row }">
              <el-input-number v-model="row.max_value" :min="0" :precision="3" :controls="false" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column :label="`首${unitLabel}值`" width="105">
            <template #default="{ row }">
              <el-input-number v-model="row.first_value" :min="0" :precision="3" :controls="false" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="首价" width="105">
            <template #default="{ row }">
              <el-input-number v-model="row.first_price" :min="0" :precision="2" :controls="false" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column :label="`续${unitLabel}单位`" width="105">
            <template #default="{ row }">
              <el-input-number v-model="row.step_value" :min="0" :precision="3" :controls="false" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="续价" width="105">
            <template #default="{ row }">
              <el-input-number v-model="row.step_price" :min="0" :precision="2" :controls="false" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="挂号费" width="105">
            <template #default="{ row }">
              <el-input-number v-model="row.registration_fee" :min="0" :precision="2" :controls="false" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="最低收费" width="105">
            <template #default="{ row }">
              <el-input-number v-model="row.min_charge" :min="0" :precision="2" :controls="false" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="操作" width="70" align="center">
            <template #default="{ $index }">
              <el-button link type="danger" @click="removeRule($index)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="quoteVisible" title="运费试算" width="480px">
      <div class="quote-panel">
        <div class="quote-panel__row">
          <span class="quote-panel__label">模板</span>
          <span>{{ quoteTarget?.name }}（{{ chargeModeLabel(quoteTarget?.charge_mode || '') }}）</span>
        </div>
        <div class="quote-panel__row">
          <span class="quote-panel__label">计费值</span>
          <el-input-number
            v-model="quoteValue"
            :min="0"
            :precision="3"
            style="width: 160px"
          />
          <span class="muted">{{ quoteTarget?.charge_unit }}</span>
          <el-button type="primary" size="small" :loading="quoting" @click="handleQuote">试算</el-button>
        </div>
        <el-alert
          v-if="quoteResult"
          type="success"
          :closable="false"
          show-icon
          :title="`运费 ${quoteResult.currency} ${quoteResult.freight}`"
          :description="quoteResult.detail"
        />
      </div>
      <template #footer>
        <el-button @click="quoteVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  createFreightTemplate,
  deleteFreightTemplate,
  listChannels,
  listFreightTemplates,
  listProviders,
  quoteFreight,
  updateFreightTemplate,
  type FreightQuote,
  type FreightTemplate,
  type LogisticsChannel,
  type LogisticsProvider,
} from '@/api/logistics'

interface RuleForm {
  min_value: number
  max_value: number | null
  first_value: number
  first_price: number
  step_value: number
  step_price: number
  registration_fee: number
  min_charge: number
}

const loading = ref(false)
const saving = ref(false)
const quoting = ref(false)
const templates = ref<FreightTemplate[]>([])
const providers = ref<LogisticsProvider[]>([])
const channels = ref<LogisticsChannel[]>([])
const dialogVisible = ref(false)
const quoteVisible = ref(false)
const editing = ref<FreightTemplate | null>(null)
const quoteTarget = ref<FreightTemplate | null>(null)
const quoteValue = ref(1)
const quoteResult = ref<FreightQuote | null>(null)
const formRef = ref<FormInstance>()

const currencies = ['CNY', 'USD', 'EUR', 'GBP', 'JPY', 'HKD']

const chargeModeLabel = (mode: string) =>
  ({ weight: '按重量', volume: '按体积重', piece: '按件' })[mode] || mode

const defaultRule = (): RuleForm => ({
  min_value: 0,
  max_value: null,
  first_value: 1,
  first_price: 0,
  step_value: 1,
  step_price: 0,
  registration_fee: 0,
  min_charge: 0,
})

const emptyForm = () => ({
  name: '',
  provider_id: undefined as number | undefined,
  channel_id: undefined as number | undefined,
  charge_mode: 'weight',
  charge_unit: 'kg',
  currency: 'CNY',
  is_active: true,
  remark: '',
  rules: [defaultRule()] as RuleForm[],
})

const form = ref(emptyForm())

const rules: FormRules = {
  name: [{ required: true, message: '请填写模板名称', trigger: 'blur' }],
}

const unitLabel = computed(() => {
  if (form.value.charge_mode === 'weight') return '重'
  if (form.value.charge_mode === 'volume') return '体积'
  return '件'
})

const unitOptions = computed(() => {
  if (form.value.charge_mode === 'weight') return ['kg', 'g']
  if (form.value.charge_mode === 'volume') return ['cbm', 'm³']
  return ['件']
})

const filteredChannels = computed(() =>
  form.value.provider_id
    ? channels.value.filter((item) => item.provider_id === form.value.provider_id)
    : channels.value,
)

const rulesSummary = (row: FreightTemplate) => {
  if (!row.rules?.length) return '—'
  return row.rules
    .map(
      (rule) =>
        `${rule.min_value}~${rule.max_value === null ? '∞' : rule.max_value}：首${rule.first_price} + 续${rule.step_price}`,
    )
    .join('；')
}

async function loadTemplates() {
  loading.value = true
  try {
    templates.value = await listFreightTemplates()
  } finally {
    loading.value = false
  }
}

function handleChargeModeChange() {
  form.value.charge_unit = unitOptions.value[0]
}

function handleProviderChange() {
  form.value.channel_id = undefined
}

function addRule() {
  form.value.rules.push(defaultRule())
}

function removeRule(index: number) {
  form.value.rules.splice(index, 1)
}

function openCreate() {
  editing.value = null
  form.value = emptyForm()
  dialogVisible.value = true
}

function openEdit(row: FreightTemplate) {
  editing.value = row
  form.value = {
    name: row.name,
    provider_id: row.provider_id ?? undefined,
    channel_id: row.channel_id ?? undefined,
    charge_mode: row.charge_mode,
    charge_unit: row.charge_unit,
    currency: row.currency,
    is_active: row.is_active,
    remark: row.remark || '',
    rules: (row.rules || []).map((rule) => ({
      min_value: Number(rule.min_value),
      max_value: rule.max_value === null ? null : Number(rule.max_value),
      first_value: Number(rule.first_value),
      first_price: Number(rule.first_price),
      step_value: Number(rule.step_value),
      step_price: Number(rule.step_price),
      registration_fee: Number(rule.registration_fee),
      min_charge: Number(rule.min_charge),
    })),
  }
  if (!form.value.rules.length) form.value.rules.push(defaultRule())
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  if (!form.value.rules.length) {
    ElMessage.warning('至少需要配置一条计费区间')
    return
  }

  const data = {
    name: form.value.name.trim(),
    provider_id: form.value.provider_id ?? null,
    channel_id: form.value.channel_id ?? null,
    charge_mode: form.value.charge_mode,
    charge_unit: form.value.charge_unit,
    currency: form.value.currency,
    is_active: form.value.is_active,
    remark: form.value.remark.trim() || null,
    rules: form.value.rules.map((rule, index) => ({
      sort: index + 1,
      min_value: rule.min_value ?? 0,
      max_value: rule.max_value ?? null,
      first_value: rule.first_value ?? 0,
      first_price: rule.first_price ?? 0,
      step_value: rule.step_value ?? 0,
      step_price: rule.step_price ?? 0,
      registration_fee: rule.registration_fee ?? 0,
      min_charge: rule.min_charge ?? 0,
    })),
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateFreightTemplate(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createFreightTemplate(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadTemplates()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: FreightTemplate) {
  await updateFreightTemplate(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadTemplates()
}

async function handleDelete(row: FreightTemplate) {
  try {
    await ElMessageBox.confirm(`确定删除运费模板「${row.name}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteFreightTemplate(row.id)
  ElMessage.success('删除成功')
  await loadTemplates()
}

function openQuote(row: FreightTemplate) {
  quoteTarget.value = row
  quoteResult.value = null
  quoteValue.value = 1
  quoteVisible.value = true
}

async function handleQuote() {
  if (!quoteTarget.value) return
  quoting.value = true
  try {
    quoteResult.value = await quoteFreight(quoteTarget.value.id, quoteValue.value)
  } finally {
    quoting.value = false
  }
}

onMounted(async () => {
  const [providerList, channelList] = await Promise.all([
    listProviders(),
    listChannels(),
  ])
  providers.value = providerList
  channels.value = channelList
  await loadTemplates()
})
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.muted {
  color: #909399;
}

.rules-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 4px 0 8px;
}

.rules-header__title {
  font-weight: 600;
  font-size: 13px;
}

.rules-header__tip {
  flex: 1;
  color: #909399;
  font-size: 12px;
}

.rules-table {
  width: 100%;
}

.quote-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.quote-panel__row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.quote-panel__label {
  width: 60px;
  color: #606266;
}
</style>
