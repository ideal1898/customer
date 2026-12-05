<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">物流渠道</span>
        <div class="card-header__actions">
          <el-input
            v-model="keyword"
            placeholder="渠道名称 / 编码"
            clearable
            style="width: 200px"
            @change="loadChannels"
          />
          <el-select
            v-model="providerFilter"
            placeholder="全部物流商"
            clearable
            filterable
            style="width: 170px"
            @change="loadChannels"
          >
            <el-option
              v-for="item in providers"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </el-select>
          <el-select
            v-model="activeFilter"
            placeholder="全部状态"
            clearable
            style="width: 120px"
            @change="loadChannels"
          >
            <el-option label="启用" :value="true" />
            <el-option label="停用" :value="false" />
          </el-select>
          <el-button type="primary" @click="openCreate">新建物流渠道</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="channels" stripe border>
      <el-table-column prop="name" label="渠道名称" min-width="180" show-overflow-tooltip />
      <el-table-column label="编码" width="110">
        <template #default="{ row }">{{ row.code || '—' }}</template>
      </el-table-column>
      <el-table-column label="所属物流商" min-width="150" show-overflow-tooltip>
        <template #default="{ row }">{{ row.provider_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="运输方式" width="100">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ row.transport_mode }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="计费方式" width="110">
        <template #default="{ row }">{{ chargeModeLabel(row.charge_mode) }}</template>
      </el-table-column>
      <el-table-column label="体积重系数" width="110">
        <template #default="{ row }">{{ row.volume_divisor || '—' }}</template>
      </el-table-column>
      <el-table-column label="参考时效" width="100">
        <template #default="{ row }">
          {{ row.aging_days ? `${row.aging_days} 天` : '—' }}
        </template>
      </el-table-column>
      <el-table-column label="可达目的地" min-width="130" show-overflow-tooltip>
        <template #default="{ row }">{{ row.destination || '—' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="170" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="handleToggle(row)">
            {{ row.is_active ? '停用' : '启用' }}
          </el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog
      v-model="dialogVisible"
      :title="editing ? '编辑物流渠道' : '新建物流渠道'"
      width="580px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="104px">
        <el-form-item label="所属物流商" prop="provider_id">
          <el-select v-model="form.provider_id" filterable style="width: 100%">
            <el-option
              v-for="item in providers"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="渠道名称" prop="name">
          <el-input v-model="form.name" placeholder="如 美国专线-普货" />
        </el-form-item>
        <el-form-item label="渠道编码">
          <el-input v-model="form.code" placeholder="选填，如 US-PG" />
        </el-form-item>
        <el-form-item label="运输方式" prop="transport_mode">
          <el-select v-model="form.transport_mode" allow-create filterable style="width: 100%">
            <el-option v-for="item in transportModes" :key="item" :label="item" :value="item" />
          </el-select>
        </el-form-item>
        <el-form-item label="计费方式" prop="charge_mode">
          <el-radio-group v-model="form.charge_mode">
            <el-radio-button value="weight">按重量</el-radio-button>
            <el-radio-button value="volume">按体积重</el-radio-button>
            <el-radio-button value="piece">按件</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.charge_mode !== 'piece'" label="体积重系数">
          <el-input-number
            v-model="form.volume_divisor"
            :min="0"
            :step="1000"
            controls-position="right"
            style="width: 160px"
          />
          <span class="form-hint">如 6000 / 8000，留空表示不计体积重</span>
        </el-form-item>
        <el-form-item label="参考时效(天)">
          <el-input-number
            v-model="form.aging_days"
            :min="0"
            controls-position="right"
            style="width: 160px"
          />
        </el-form-item>
        <el-form-item label="可达目的地">
          <el-input v-model="form.destination" placeholder="如 美国 / 欧洲 / 全球" />
        </el-form-item>
        <el-form-item label="轨迹查询网址">
          <el-input v-model="form.track_url" placeholder="选填，https://..." />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.is_active" active-text="启用" inactive-text="停用" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="可留空" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  createChannel,
  deleteChannel,
  listChannels,
  listProviders,
  updateChannel,
  type LogisticsChannel,
  type LogisticsProvider,
} from '@/api/logistics'

const route = useRoute()
const loading = ref(false)
const saving = ref(false)
const channels = ref<LogisticsChannel[]>([])
const providers = ref<LogisticsProvider[]>([])
const keyword = ref('')
const providerFilter = ref<number | undefined>(undefined)
const activeFilter = ref<boolean | undefined>(undefined)
const dialogVisible = ref(false)
const editing = ref<LogisticsChannel | null>(null)
const formRef = ref<FormInstance>()

const transportModes = ['空运', '海运', '快递', '铁运', '卡航', '陆运']

const chargeModeLabel = (mode: string) =>
  ({ weight: '按重量', volume: '按体积重', piece: '按件' })[mode] || mode

const emptyForm = () => ({
  provider_id: providers.value[0]?.id ?? (undefined as number | undefined),
  name: '',
  code: '',
  transport_mode: '空运',
  charge_mode: 'weight',
  volume_divisor: 6000 as number | null,
  aging_days: 7 as number | null,
  destination: '',
  track_url: '',
  is_active: true,
  remark: '',
})

const form = ref(emptyForm())

const rules: FormRules = {
  provider_id: [{ required: true, message: '请选择物流商', trigger: 'change' }],
  name: [{ required: true, message: '请填写渠道名称', trigger: 'blur' }],
}

async function loadProviders() {
  providers.value = await listProviders({ is_active: true })
}

async function loadChannels() {
  loading.value = true
  try {
    channels.value = await listChannels({
      keyword: keyword.value.trim() || undefined,
      provider_id: providerFilter.value,
      is_active: activeFilter.value,
    })
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = emptyForm()
  dialogVisible.value = true
}

function openEdit(row: LogisticsChannel) {
  editing.value = row
  form.value = {
    provider_id: row.provider_id,
    name: row.name,
    code: row.code || '',
    transport_mode: row.transport_mode,
    charge_mode: row.charge_mode,
    volume_divisor: row.volume_divisor,
    aging_days: row.aging_days,
    destination: row.destination || '',
    track_url: row.track_url || '',
    is_active: row.is_active,
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const data = {
    provider_id: form.value.provider_id as number,
    name: form.value.name.trim(),
    code: form.value.code.trim() || null,
    transport_mode: form.value.transport_mode,
    charge_mode: form.value.charge_mode,
    volume_divisor: form.value.volume_divisor ?? null,
    aging_days: form.value.aging_days ?? null,
    destination: form.value.destination.trim() || null,
    track_url: form.value.track_url.trim() || null,
    is_active: form.value.is_active,
    remark: form.value.remark.trim() || null,
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateChannel(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createChannel(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadChannels()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: LogisticsChannel) {
  await updateChannel(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadChannels()
}

async function handleDelete(row: LogisticsChannel) {
  try {
    await ElMessageBox.confirm(`确定删除渠道「${row.name}」吗？删除后不可恢复。`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteChannel(row.id)
  ElMessage.success('删除成功')
  await loadChannels()
}

onMounted(async () => {
  await loadProviders()
  const queryProvider = Number(route.query.provider_id)
  if (queryProvider) providerFilter.value = queryProvider
  await loadChannels()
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

.form-hint {
  margin-left: 8px;
  color: #909399;
  font-size: 12px;
}
</style>
