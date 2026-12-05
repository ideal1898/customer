<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">物流管理</span>
        <div class="card-header__actions">
          <el-button type="primary" @click="openCreate">新建物流单</el-button>
        </div>
      </div>
    </template>

    <div class="stat-row">
      <div
        v-for="item in statCards"
        :key="item.status"
        class="stat-item"
        :class="{ 'stat-item--active': statusFilter === item.status }"
        @click="toggleStatus(item.status)"
      >
        <span class="stat-item__label">{{ item.status_name }}</span>
        <span class="stat-item__value">{{ item.count }}</span>
      </div>
    </div>

    <div class="filter-row">
      <el-input
        v-model="keyword"
        placeholder="物流单号 / 运单号 / 关联单号 / 收件人"
        clearable
        style="width: 280px"
        @change="reload"
      />
      <el-select
        v-model="channelFilter"
        placeholder="全部渠道"
        clearable
        filterable
        style="width: 190px"
        @change="reload"
      >
        <el-option
          v-for="item in channels"
          :key="item.id"
          :label="item.name"
          :value="item.id"
        />
      </el-select>
      <el-button @click="reload">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <el-table v-loading="loading" :data="shipments" stripe border>
      <el-table-column prop="shipment_no" label="物流单号" width="160" />
      <el-table-column label="物流商 / 渠道" min-width="200" show-overflow-tooltip>
        <template #default="{ row }">
          {{ row.provider_name || '—' }}
          <span v-if="row.channel_name" class="muted"> / {{ row.channel_name }}</span>
        </template>
      </el-table-column>
      <el-table-column label="运单号" min-width="150" show-overflow-tooltip>
        <template #default="{ row }">{{ row.tracking_no || '—' }}</template>
      </el-table-column>
      <el-table-column label="关联单号" width="140">
        <template #default="{ row }">{{ row.ref_no || '—' }}</template>
      </el-table-column>
      <el-table-column label="目的国家" width="110">
        <template #default="{ row }">{{ row.destination_country || '—' }}</template>
      </el-table-column>
      <el-table-column label="收件人" width="120">
        <template #default="{ row }">{{ row.receiver_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="计费重量" width="110" align="right">
        <template #default="{ row }">{{ row.weight ? `${row.weight} kg` : '—' }}</template>
      </el-table-column>
      <el-table-column label="运费" width="120" align="right">
        <template #default="{ row }">
          {{ row.currency }} {{ formatAmount(row.freight_amount) }}
        </template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="shipmentStatusMeta(row.status).type as any" size="small">
            {{ shipmentStatusMeta(row.status).label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="发货时间" width="160">
        <template #default="{ row }">{{ formatTime(row.ship_time) }}</template>
      </el-table-column>
      <el-table-column label="预计到达" width="120">
        <template #default="{ row }">{{ row.eta_date || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="210" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-dropdown trigger="click" @command="(cmd: number) => handleStatus(row, cmd)">
            <el-button link type="primary">状态</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item
                  v-for="item in SHIPMENT_STATUS_OPTIONS"
                  :key="item.value"
                  :command="item.value"
                  :disabled="item.value === row.status"
                >
                  {{ item.label }}
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="pager">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        @current-change="loadShipments"
        @size-change="reload"
      />
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editing ? `编辑物流单 ${editing.shipment_no}` : '新建物流单'"
      width="680px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="物流商">
              <el-select v-model="form.provider_id" filterable clearable style="width: 100%">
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
            <el-form-item label="物流渠道" prop="channel_id">
              <el-select
                v-model="form.channel_id"
                filterable
                clearable
                style="width: 100%"
                @change="handleChannelChange"
              >
                <el-option
                  v-for="item in filteredChannels"
                  :key="item.id"
                  :label="item.name"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="运单号">
              <el-input v-model="form.tracking_no" placeholder="物流商运单号" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="关联单号">
              <el-input v-model="form.ref_no" placeholder="ERP 订单号 / 采购单号" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="目的国家">
              <el-input v-model="form.destination_country" placeholder="如 美国 / 德国" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-select v-model="form.status" style="width: 100%">
                <el-option
                  v-for="item in SHIPMENT_STATUS_OPTIONS"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收件人">
              <el-input v-model="form.receiver_name" placeholder="选填" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收件电话">
              <el-input v-model="form.receiver_phone" placeholder="选填" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="收件地址">
              <el-input v-model="form.receiver_address" type="textarea" :rows="2" placeholder="选填" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="计费重量(kg)">
              <el-input-number
                v-model="form.weight"
                :min="0"
                :precision="3"
                controls-position="right"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="体积(m³)">
              <el-input-number
                v-model="form.volume"
                :min="0"
                :precision="4"
                controls-position="right"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="运费">
              <el-input v-model.number="form.freight_amount" placeholder="0.00">
                <template #prepend>{{ form.currency }}</template>
              </el-input>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="发货时间">
              <el-date-picker
                v-model="form.ship_time"
                type="datetime"
                value-format="YYYY-MM-DDTHH:mm:ss"
                placeholder="选择时间"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="预计到达">
              <el-date-picker
                v-model="form.eta_date"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择日期"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="可留空" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button link type="primary" :loading="quoting" @click="handleQuote">
            按运费模板试算
          </el-button>
          <div>
            <el-button @click="dialogVisible = false">取消</el-button>
            <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
          </div>
        </div>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  SHIPMENT_STATUS_OPTIONS,
  createShipment,
  deleteShipment,
  listChannels,
  listFreightTemplates,
  listProviders,
  listShipments,
  quoteFreight,
  shipmentStats,
  shipmentStatusMeta,
  updateShipment,
  updateShipmentStatus,
  type LogisticsChannel,
  type LogisticsProvider,
  type LogisticsShipment,
} from '@/api/logistics'

const loading = ref(false)
const saving = ref(false)
const quoting = ref(false)
const shipments = ref<LogisticsShipment[]>([])
const providers = ref<LogisticsProvider[]>([])
const channels = ref<LogisticsChannel[]>([])
const stats = ref<{ status: number; status_name: string; count: number }[]>([])
const keyword = ref('')
const statusFilter = ref<number | undefined>(undefined)
const channelFilter = ref<number | undefined>(undefined)
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const dialogVisible = ref(false)
const editing = ref<LogisticsShipment | null>(null)
const formRef = ref<FormInstance>()

const statCards = computed(() => [
  { status: undefined as number | undefined, status_name: '全部', count: stats.value.reduce((sum, i) => sum + i.count, 0) },
  ...stats.value.filter((item) => item.status !== 0),
])

const filteredChannels = computed(() =>
  form.value.provider_id
    ? channels.value.filter((item) => item.provider_id === form.value.provider_id)
    : channels.value,
)

const formatAmount = (value: string | number) => {
  const num = Number(value || 0)
  return num.toFixed(2)
}

const formatTime = (value: string | null) => (value ? value.replace('T', ' ').slice(0, 16) : '—')

const emptyForm = () => ({
  tracking_no: '',
  ref_no: '',
  provider_id: undefined as number | undefined,
  channel_id: undefined as number | undefined,
  destination_country: '',
  receiver_name: '',
  receiver_phone: '',
  receiver_address: '',
  weight: undefined as number | undefined,
  volume: undefined as number | undefined,
  freight_amount: 0 as number,
  currency: 'CNY',
  status: 1,
  ship_time: null as string | null,
  eta_date: null as string | null,
  remark: '',
})

const form = ref(emptyForm())

const rules: FormRules = {
  channel_id: [{ required: true, message: '请选择物流渠道', trigger: 'change' }],
}

async function loadShipments() {
  loading.value = true
  try {
    const data = await listShipments({
      keyword: keyword.value.trim() || undefined,
      status: statusFilter.value,
      channel_id: channelFilter.value,
      page: page.value,
      page_size: pageSize.value,
    })
    shipments.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  stats.value = await shipmentStats()
}

async function reload() {
  page.value = 1
  await Promise.all([loadShipments(), loadStats()])
}

function toggleStatus(status?: number) {
  statusFilter.value = statusFilter.value === status ? undefined : status
  reload()
}

function resetFilters() {
  keyword.value = ''
  channelFilter.value = undefined
  statusFilter.value = undefined
  reload()
}

function handleChannelChange(channelId?: number) {
  const channel = channels.value.find((item) => item.id === channelId)
  if (channel) form.value.provider_id = channel.provider_id
}

function openCreate() {
  editing.value = null
  form.value = emptyForm()
  dialogVisible.value = true
}

function openEdit(row: LogisticsShipment) {
  editing.value = row
  form.value = {
    tracking_no: row.tracking_no || '',
    ref_no: row.ref_no || '',
    provider_id: row.provider_id ?? undefined,
    channel_id: row.channel_id ?? undefined,
    destination_country: row.destination_country || '',
    receiver_name: row.receiver_name || '',
    receiver_phone: row.receiver_phone || '',
    receiver_address: row.receiver_address || '',
    weight: row.weight === null ? undefined : Number(row.weight),
    volume: row.volume === null ? undefined : Number(row.volume),
    freight_amount: Number(row.freight_amount || 0),
    currency: row.currency,
    status: row.status,
    ship_time: row.ship_time,
    eta_date: row.eta_date,
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const data = {
    tracking_no: form.value.tracking_no.trim() || null,
    ref_no: form.value.ref_no.trim() || null,
    provider_id: form.value.provider_id ?? null,
    channel_id: form.value.channel_id ?? null,
    destination_country: form.value.destination_country.trim() || null,
    receiver_name: form.value.receiver_name.trim() || null,
    receiver_phone: form.value.receiver_phone.trim() || null,
    receiver_address: form.value.receiver_address.trim() || null,
    weight: form.value.weight ?? null,
    volume: form.value.volume ?? null,
    freight_amount: Number(form.value.freight_amount || 0),
    currency: form.value.currency,
    status: form.value.status,
    ship_time: form.value.ship_time || null,
    eta_date: form.value.eta_date || null,
    remark: form.value.remark.trim() || null,
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateShipment(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createShipment(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await reload()
  } finally {
    saving.value = false
  }
}

async function handleStatus(row: LogisticsShipment, status: number) {
  await updateShipmentStatus(row.id, status)
  ElMessage.success('状态已更新')
  await reload()
}

async function handleQuote() {
  if (!form.value.channel_id) {
    ElMessage.warning('请先选择物流渠道')
    return
  }
  if (!form.value.weight) {
    ElMessage.warning('请先填写计费重量')
    return
  }
  quoting.value = true
  try {
    const templates = await listFreightTemplates()
    const template =
      templates.find((item) => item.channel_id === form.value.channel_id && item.is_active) ||
      templates.find(
        (item) => item.provider_id === form.value.provider_id && item.is_active && !item.channel_id,
      )
    if (!template) {
      ElMessage.warning('该渠道未配置启用的运费模板')
      return
    }
    const result = await quoteFreight(template.id, Number(form.value.weight))
    form.value.freight_amount = Number(result.freight)
    ElMessage.success(`${template.name} 试算运费 ${result.currency} ${result.freight}`)
  } finally {
    quoting.value = false
  }
}

async function handleDelete(row: LogisticsShipment) {
  try {
    await ElMessageBox.confirm(`确定删除物流单「${row.shipment_no}」吗？`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteShipment(row.id)
  ElMessage.success('删除成功')
  await reload()
}

onMounted(async () => {
  const [providerList, channelList] = await Promise.all([
    listProviders({ is_active: true }),
    listChannels({ is_active: true }),
  ])
  providers.value = providerList
  channels.value = channelList
  await reload()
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

.stat-row {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.stat-item {
  flex: 1;
  min-width: 110px;
  padding: 10px 12px;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s ease;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.stat-item:hover {
  border-color: #c6e2ff;
}

.stat-item--active {
  border-color: #409eff;
  background: #ecf5ff;
}

.stat-item__label {
  font-size: 12px;
  color: #909399;
}

.stat-item__value {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}

.filter-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.muted {
  color: #909399;
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.dialog-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
</style>
