<template>
  <div class="wh-page">
    <!-- 左侧：仓库类型导航（对齐领星：自建仓 / 第三方仓 / 平台仓） -->
    <el-card class="wh-side" shadow="never">
      <div class="wh-side__title">仓库类型</div>
      <div
        v-for="item in typeNav"
        :key="item.key"
        class="wh-side__item"
        :class="{ 'is-active': filterType === item.key }"
        @click="selectType(item.key)"
      >
        <span class="wh-side__dot" :class="`is-${item.key || 'all'}`"></span>
        <span class="wh-side__label">{{ item.label }}</span>
        <span class="wh-side__count">{{ item.count }}</span>
      </div>
      <div class="wh-side__tip">
        供应商仓＝供应商代管库存；第三方仓＝第三方仓储服务商；平台仓＝FBA、WFS 等；自建仓＝自有仓库
      </div>
    </el-card>

    <!-- 右侧：列表 -->
    <el-card class="wh-main" shadow="never">
      <template #header>
        <div class="card-header">
          <span class="card-header__title">
            {{ currentTypeLabel }}
            <span class="card-header__count">共 {{ filteredWarehouses.length }} 个</span>
          </span>
          <div class="card-header__actions">
            <el-input
              v-model="keyword"
              placeholder="仓库编码 / 名称 / 地址 / 负责人"
              clearable
              style="width: 240px"
            />
            <el-button type="primary" @click="openCreate">新建仓库</el-button>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" :data="filteredWarehouses" stripe border>
        <el-table-column prop="code" label="仓库编码" width="140" />
        <el-table-column prop="name" label="仓库名称" min-width="170" show-overflow-tooltip />
        <el-table-column label="类型" width="110">
          <template #default="{ row }">
            <el-tag :type="typeTagType(row.type)" size="small">
              {{ WAREHOUSE_TYPE_LABELS[row.type as WarehouseType] || row.type }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="88">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="供应商 / 服务商 / 平台" min-width="180">
          <template #default="{ row }">
            <template v-if="row.type === 'supplier' || row.type === 'third_party'">
              {{ row.supplier_name || '—' }}
            </template>
            <template v-else-if="row.type === 'platform'">
              <el-tag size="small" effect="plain" type="warning">
                {{ platformLabel(row.platform) }}
              </el-tag>
            </template>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column prop="country" label="国家/地区" width="120">
          <template #default="{ row }">{{ row.country || '—' }}</template>
        </el-table-column>
        <el-table-column prop="manager" label="负责人" width="110">
          <template #default="{ row }">{{ row.manager || '—' }}</template>
        </el-table-column>
        <el-table-column prop="phone" label="联系电话" width="130">
          <template #default="{ row }">{{ row.phone || '—' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="168" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button link type="primary" @click="handleToggle(row)">
              {{ row.is_active ? '停用' : '启用' }}
            </el-button>
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新建/编辑 弹窗 -->
    <el-dialog v-model="dialogVisible" :title="editing ? '编辑仓库' : '新建仓库'" width="520px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="仓库编码" prop="code">
          <el-input v-model="form.code" placeholder="如：WH-SZ-01" :disabled="!!editing" />
        </el-form-item>
        <el-form-item label="仓库名称" prop="name">
          <el-input v-model="form.name" placeholder="如：深圳自营总仓 / US 海外仓 / Amazon FBA-US" />
        </el-form-item>
        <el-form-item label="仓库类型" prop="type">
          <el-radio-group v-model="form.type" @change="onTypeChange">
            <el-radio-button
              v-for="(label, value) in WAREHOUSE_TYPE_LABELS"
              :key="value"
              :value="value"
            >
              {{ label }}
            </el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.type === 'supplier'" label="供应商" prop="supplier_id">
          <el-select
            v-model="form.supplier_id"
            filterable
            placeholder="请选择供应商"
            style="width: 100%"
          >
            <el-option
              v-for="s in suppliers"
              :key="s.id"
              :label="`${s.code} - ${s.name}`"
              :value="s.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item
          v-if="form.type === 'third_party'"
          label="服务商"
          prop="supplier_id"
        >
          <el-select
            v-model="form.supplier_id"
            filterable
            placeholder="请选择服务商（供应商档案）"
            style="width: 100%"
          >
            <el-option
              v-for="s in suppliers"
              :key="s.id"
              :label="`${s.code} - ${s.name}`"
              :value="s.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item v-if="form.type === 'platform'" label="所属平台" prop="platform">
          <el-select v-model="form.platform" placeholder="请选择平台" style="width: 100%">
            <el-option
              v-for="(label, value) in WAREHOUSE_PLATFORM_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="国家/地区">
          <el-input v-model="form.country" placeholder="如：中国 / 美国" />
        </el-form-item>
        <el-form-item label="仓库地址">
          <el-input v-model="form.address" placeholder="仓库详细地址" />
        </el-form-item>
        <el-form-item label="负责人">
          <el-input v-model="form.manager" placeholder="负责人姓名" />
        </el-form-item>
        <el-form-item label="联系电话">
          <el-input v-model="form.phone" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  WAREHOUSE_PLATFORM_LABELS,
  WAREHOUSE_TYPE_LABELS,
  createWarehouse,
  deleteWarehouse,
  listWarehouses,
  updateWarehouse,
  type Warehouse,
  type WarehousePlatform,
  type WarehouseType,
} from '@/api/warehouse'
import { listSuppliers, type Supplier } from '@/api/purchase'

const loading = ref(false)
const saving = ref(false)
const warehouses = ref<Warehouse[]>([])
const filterType = ref<WarehouseType | ''>('')
const keyword = ref('')

const dialogVisible = ref(false)
const editing = ref<Warehouse | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({
  code: '',
  name: '',
  type: 'self' as WarehouseType,
  supplier_id: null as number | null,
  platform: null as WarehousePlatform | null,
  country: '',
  address: '',
  manager: '',
  phone: '',
  remark: '',
})
const suppliers = ref<Supplier[]>([])

const rules: FormRules = {
  code: [{ required: true, message: '请输入仓库编码', trigger: 'blur' }],
  name: [{ required: true, message: '请输入仓库名称', trigger: 'blur' }],
  type: [{ required: true, message: '请选择仓库类型', trigger: 'change' }],
  supplier_id: [
    {
      validator: (_rule, value: number | null, callback) => {
        if (form.type === 'supplier' && !value) callback(new Error('供应商仓必须选择供应商'))
        else if (form.type === 'third_party' && !value) callback(new Error('第三方仓必须选择服务商'))
        else callback()
      },
      trigger: 'change',
    },
  ],
  platform: [
    {
      validator: (_rule, value: string | null, callback) => {
        if (form.type === 'platform' && !value) callback(new Error('平台仓必须选择所属平台'))
        else callback()
      },
      trigger: 'change',
    },
  ],
}

const typeTagType = (type: string) =>
  type === 'supplier'
    ? 'danger'
    : type === 'third_party'
      ? 'success'
      : type === 'platform'
        ? 'warning'
        : 'primary'

const filteredWarehouses = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return warehouses.value.filter((row) => {
    if (filterType.value && row.type !== filterType.value) return false
    if (!kw) return true
    return [row.code, row.name, row.address, row.manager, row.supplier_name, row.country]
      .filter(Boolean)
      .some((field) => String(field).toLowerCase().includes(kw))
  })
})

const typeNav = computed(() => {
  const countOf = (type: WarehouseType) =>
    warehouses.value.filter((row) => row.type === type).length
  return [
    { key: '' as const, label: '全部仓库', count: warehouses.value.length },
    { key: 'supplier' as const, label: '供应商仓', count: countOf('supplier') },
    { key: 'third_party' as const, label: '第三方仓', count: countOf('third_party') },
    { key: 'platform' as const, label: '平台仓', count: countOf('platform') },
    { key: 'self' as const, label: '自建仓', count: countOf('self') },
  ]
})

const platformLabel = (value?: string | null) =>
  value ? WAREHOUSE_PLATFORM_LABELS[value as WarehousePlatform] ?? value : '—'

const currentTypeLabel = computed(
  () => (filterType.value ? WAREHOUSE_TYPE_LABELS[filterType.value] : '全部仓库'),
)

function selectType(type: WarehouseType | '') {
  filterType.value = type
}

function onTypeChange() {
  // 切换类型后清掉不相关字段，避免提交残留
  if (form.type !== 'supplier' && form.type !== 'third_party') form.supplier_id = null
  if (form.type !== 'platform') form.platform = null
}

async function loadSuppliers() {
  suppliers.value = await listSuppliers({ is_active: true, limit: 200 })
}

async function loadWarehouses() {
  loading.value = true
  try {
    warehouses.value = await listWarehouses()
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  Object.assign(form, {
    code: '',
    name: '',
    type: filterType.value || 'self',
    supplier_id: null,
    platform: null,
    country: '',
    address: '',
    manager: '',
    phone: '',
    remark: '',
  })
  dialogVisible.value = true
}

function openEdit(row: Warehouse) {
  editing.value = row
  Object.assign(form, {
    code: row.code,
    name: row.name,
    type: row.type,
    supplier_id: row.supplier_id ?? null,
    platform: (row.platform as WarehousePlatform | null) ?? null,
    country: row.country || '',
    address: row.address || '',
    manager: row.manager || '',
    phone: row.phone || '',
    remark: row.remark || '',
  })
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const data = {
      code: form.code.trim(),
      name: form.name.trim(),
      type: form.type,
      supplier_id:
        form.type === 'supplier' || form.type === 'third_party' ? form.supplier_id : null,
      platform: form.type === 'platform' ? form.platform : null,
      country: form.country || null,
      address: form.address || null,
      manager: form.manager || null,
      phone: form.phone || null,
      remark: form.remark || null,
    }
    if (editing.value) {
      await updateWarehouse(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createWarehouse(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadWarehouses()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: Warehouse) {
  await updateWarehouse(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadWarehouses()
}

async function handleDelete(row: Warehouse) {
  try {
    await ElMessageBox.confirm(`确定删除仓库「${row.name}」吗？删除后不可恢复。`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteWarehouse(row.id)
  ElMessage.success('删除成功')
  await loadWarehouses()
}

onMounted(() => {
  loadWarehouses()
  loadSuppliers()
})
</script>

<style scoped>
.wh-page {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.wh-side {
  width: 200px;
  flex: none;
}

.wh-side__title {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}

.wh-side__item {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 10px;
  border-radius: 6px;
  cursor: pointer;
  color: #303133;
  font-size: 13px;
  transition: background 0.15s;
}

.wh-side__item:hover {
  background: #f5f7fa;
}

.wh-side__item.is-active {
  background: #ecf5ff;
  color: #409eff;
  font-weight: 600;
}

.wh-side__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #c0c4cc;
}

.wh-side__dot.is-supplier {
  background: #f56c6c;
}

.wh-side__dot.is-self {
  background: #409eff;
}

.wh-side__dot.is-third_party {
  background: #67c23a;
}

.wh-side__dot.is-platform {
  background: #e6a23c;
}

.wh-side__label {
  flex: 1;
}

.wh-side__count {
  font-size: 12px;
  color: #909399;
}

.wh-side__tip {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid #ebeef5;
  font-size: 11px;
  line-height: 1.7;
  color: #a8abb2;
}

.wh-main {
  flex: 1;
  min-width: 0;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.card-header__title {
  font-weight: 600;
}

.card-header__count {
  margin-left: 8px;
  font-size: 12px;
  font-weight: 400;
  color: #909399;
}

.card-header__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.text-muted {
  color: #c0c4cc;
}

:deep(.el-table .cell .el-button + .el-button) {
  margin-left: 8px;
}
</style>
