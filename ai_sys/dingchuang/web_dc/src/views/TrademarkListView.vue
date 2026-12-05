<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">商标列表</span>
        <div class="card-header__actions">
          <el-select v-model="filters.jurisdiction" placeholder="全部法域" clearable style="width: 120px" @change="reload">
            <el-option v-for="(label, code) in JURISDICTION_LABELS" :key="code" :label="code + ' ' + label" :value="code" />
          </el-select>
          <el-select v-model="filters.status_text" placeholder="全部状态" clearable style="width: 120px" @change="reload">
            <el-option label="Registered" value="Registered" />
            <el-option label="Pending" value="Pending" />
          </el-select>
          <el-input v-model="filters.owner_name" placeholder="持有人" clearable style="width: 140px" @keyup.enter="reload" @clear="reload" />
          <el-input v-model="filters.keyword" placeholder="商标名 / 申请号 / 注册号" clearable style="width: 200px" @keyup.enter="reload" @clear="reload" />
          <el-select v-model="filters.nice_classes" placeholder="大类" clearable filterable style="width: 100px" @change="reload">
            <el-option v-for="n in 45" :key="n" :label="String(n)" :value="String(n)" />
          </el-select>
          <el-checkbox v-model="soonOnly" border @change="reload">临期 &lt;180天</el-checkbox>
          <el-button type="primary" @click="openCreate">新建商标</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="tableRows" row-key="id" stripe border @row-click="openDetail">
      <el-table-column label="法域" width="72">
        <template #default="{ row }">
          <el-tag :type="jurTag(row.jurisdiction)" size="small" effect="dark">{{ row.jurisdiction }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="商标名称" min-width="150" show-overflow-tooltip>
        <template #default="{ row }">{{ row.name || row.wordmark || '—' }}</template>
      </el-table-column>
      <el-table-column label="申请号" min-width="140">
        <template #default="{ row }">
          <span>{{ row.application_no || '—' }}</span>
          <el-button v-if="row.application_no" link type="primary" size="small" @click.stop="copy(row.application_no)">复制</el-button>
        </template>
      </el-table-column>
      <el-table-column label="注册号" min-width="110">
        <template #default="{ row }">{{ row.registration_no || '—' }}</template>
      </el-table-column>
      <el-table-column label="大类" width="70">
        <template #default="{ row }">{{ row.nice_classes || '—' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="105">
        <template #default="{ row }">
          <el-tag :type="row.status_text === 'Registered' ? 'success' : 'info'" size="small">{{ row.status_text || '—' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="持有人" min-width="150" show-overflow-tooltip>
        <template #default="{ row }">{{ row.owner_name || '—' }}{{ row.owner_country ? '（' + row.owner_country + '）' : '' }}</template>
      </el-table-column>
      <el-table-column label="持有人地址" min-width="180" show-overflow-tooltip>
        <template #default="{ row }">{{ row.owner_address || '—' }}</template>
      </el-table-column>
      <el-table-column label="申请日" width="108">
        <template #default="{ row }">{{ row.filing_date || '—' }}</template>
      </el-table-column>
      <el-table-column label="注册日" width="108">
        <template #default="{ row }">{{ row.registration_date || '—' }}</template>
      </el-table-column>
      <el-table-column label="到期日" width="120">
        <template #default="{ row }">
          <span :class="expiryClass(row)">{{ row.expiry_date || '—' }}</span>
          <span v-if="row.days_left !== null && row.days_left !== undefined" :class="expiryClass(row)" style="margin-left:4px;font-size:11px">
            {{ row.days_left < 0 ? '已过期' : row.days_left + '天' }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="130" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click.stop="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click.stop="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="pager-bar">
      <span class="total">共 {{ total }} 条</span>
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :page-sizes="[10, 20, 50, 100]"
        layout="sizes, prev, pager, next"
        :total="total"
        @size-change="page = 1"
      />
    </div>

    <el-drawer v-model="detailVisible" :title="'商标详情 · ' + (detail?.jurisdiction || '') + ' ' + (detail?.application_no || '')" size="560px">
      <template v-if="detail">
        <el-descriptions v-for="sec in detailSections" :key="sec.title" :column="2" border size="small" :title="sec.title" style="margin-bottom:16px">
          <el-descriptions-item v-for="f in sec.fields" :key="f.k" :label="f.k" :span="f.full ? 2 : 1">{{ f.v || '—' }}</el-descriptions-item>
        </el-descriptions>
      </template>
    </el-drawer>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑商标' : '新建商标'" width="720px">
      <el-form :model="form" label-width="100px" size="small">
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="法域"><el-select v-model="form.jurisdiction"><el-option v-for="(label, code) in JURISDICTION_LABELS" :key="code" :label="code + ' ' + label" :value="code" /></el-select></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="商标名称" required><el-input v-model="form.name" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="申请号"><el-input v-model="form.application_no" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="注册号"><el-input v-model="form.registration_no" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="尼斯大类"><el-input v-model="form.nice_classes" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="状态"><el-input v-model="form.status_text" placeholder="Registered / Pending" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="持有人"><el-input v-model="form.owner_name" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="持有人国家"><el-input v-model="form.owner_country" placeholder="US/CN/HK/..." /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="持有人地址"><el-input v-model="form.owner_address" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="申请日"><el-input v-model="form.filing_date" placeholder="YYYY-MM-DD" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="注册日"><el-input v-model="form.registration_date" placeholder="YYYY-MM-DD" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="公告日"><el-input v-model="form.publication_date" placeholder="YYYY-MM-DD" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="到期日"><el-input v-model="form.expiry_date" placeholder="YYYY-MM-DD" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="商品/服务"><el-input v-model="form.goods_services" type="textarea" :rows="2" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="备注"><el-input v-model="form.remark" /></el-form-item></el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  JURISDICTION_LABELS, createTrademark, deleteTrademark,
  listTrademarks, updateTrademark, type Trademark, type TrademarkPayload,
} from '@/api/trademark'

const loading = ref(false)
const rows = ref<Trademark[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const soonOnly = ref(false)
const filters = reactive({ jurisdiction: '', status_text: '', owner_name: '', keyword: '', nice_classes: '' })
const detailVisible = ref(false)
const detail = ref<Trademark | null>(null)
const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const form = reactive<Partial<TrademarkPayload>>({ jurisdiction: 'US', name: '' })

function jurTag(j: string): string {
  return ({ US: 'primary', EU: 'info', UK: 'warning', CA: 'success', CN: 'danger' } as Record<string, string>)[j] || 'info'
}
function expiryClass(r: Trademark): string {
  if (r.days_left === null || r.days_left === undefined) return ''
  if (r.days_left < 0) return 'exp-red'
  if (r.days_left <= 90) return 'exp-red'
  if (r.days_left <= 180) return 'exp-yellow'
  return ''
}
function copy(t: string) {
  navigator.clipboard?.writeText(t)
  ElMessage.success('已复制：' + t)
}

async function reload() {
  loading.value = true
  try {
    const params: Record<string, unknown> = { limit: 5000 }
    if (filters.jurisdiction) params.jurisdiction = filters.jurisdiction
    if (filters.status_text) params.status_text = filters.status_text
    if (filters.owner_name) params.owner_name = filters.owner_name
    if (filters.keyword) params.keyword = filters.keyword
    if (filters.nice_classes) params.nice_classes = filters.nice_classes
    if (soonOnly.value) params.soon_days = 180
    const res = await listTrademarks(params)
    rows.value = res.rows || []
    total.value = res.total || 0
    page.value = 1
  } catch { /* request 层已提示 */ }
  finally { loading.value = false }
}
onMounted(reload)

const tableRows = computed(() => rows.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))

function openDetail(r: Trademark) { detail.value = r; detailVisible.value = true }
const detailSections = computed(() => {
  const r = detail.value
  if (!r) return []
  const f = (k: string, v: unknown, full = false) => ({ k, v: v === null || v === undefined || v === '' ? '' : String(v), full })
  const exp = r.expiry_date || '—' + (r.days_left !== null && r.days_left !== undefined ? '（剩 ' + r.days_left + ' 天）' : '')
  return [
    { title: '法域与编号', fields: [f('法域 / 商标局', r.jurisdiction + ' · ' + (r.office || '—')), f('商标状态', r.status_text), f('申请号', r.application_no), f('注册号', r.registration_no)] },
    { title: '商标本体与大类', fields: [f('商标名称', r.name), f('Wordmark', r.wordmark), f('类型', r.mark_type), f('尼斯大类', r.nice_classes), f('商品/服务全文', r.goods_services, true)] },
    { title: '持有人', fields: [f('标准名', r.owner_name), f('原始名', r.owner_name_raw), f('持有人ID', r.owner_id), f('所属国家', r.owner_country), f('实体类型', r.owner_entity_type), f('地址', r.owner_address, true)] },
    { title: '代理人', fields: [f('名称', r.agent_name), f('ID', r.agent_id), f('邮箱', r.agent_email), f('地址', r.agent_address)] },
    { title: '日期（4 个）', fields: [f('申请日', r.filing_date), f('注册日', r.registration_date), f('公告日', r.publication_date), f('到期日', exp)] },
    { title: '采集溯源', fields: [f('来源', r.source), f('来源URL', r.source_url, true), f('采集时间', r.collected_at), f('写入时间', r.synced_at)] },
  ]
})

function openCreate() {
  editingId.value = null
  Object.assign(form, { jurisdiction: 'US', name: '', application_no: '', registration_no: '', nice_classes: '', status_text: 'Registered', owner_name: '', owner_country: '', owner_address: '', filing_date: '', registration_date: '', publication_date: '', expiry_date: '', goods_services: '', remark: '' })
  dialogVisible.value = true
}
function openEdit(r: Trademark) {
  editingId.value = r.id
  Object.assign(form, {
    jurisdiction: r.jurisdiction, name: r.name, application_no: r.application_no, registration_no: r.registration_no,
    nice_classes: r.nice_classes, status_text: r.status_text, owner_name: r.owner_name, owner_country: r.owner_country,
    owner_address: r.owner_address, filing_date: r.filing_date, registration_date: r.registration_date,
    publication_date: r.publication_date, expiry_date: r.expiry_date, goods_services: r.goods_services, remark: r.remark,
  })
  dialogVisible.value = true
}
async function save() {
  if (!form.name || !form.application_no) { ElMessage.warning('商标名称和申请号必填'); return }
  const data = { ...form }
  try {
    if (editingId.value) {
      await updateTrademark(editingId.value, data)
      ElMessage.success('已更新')
    } else {
      const res = await createTrademark(data as TrademarkPayload)
      ElMessage.success(res.created ? '新增成功' : '申请号已存在，已更新该记录')
    }
    dialogVisible.value = false
    reload()
  } catch { /* request 层已提示 */ }
}
async function handleDelete(r: Trademark) {
  try {
    await ElMessageBox.confirm('确认删除商标「' + r.name + '」？', '提示', { type: 'warning' })
    await deleteTrademark(r.id)
    ElMessage.success('已删除')
    reload()
  } catch { /* 取消或失败 */ }
}
</script>

<style scoped>
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-weight: 600; }
.card-header__actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.pager-bar { display: flex; align-items: center; justify-content: flex-end; gap: 16px; margin-top: 12px; }
.pager-bar .total { margin-right: auto; color: #606266; font-size: 13px; }
.exp-red { color: #f56c6c; font-weight: 600; }
.exp-yellow { color: #e6a23c; font-weight: 600; }
</style>
