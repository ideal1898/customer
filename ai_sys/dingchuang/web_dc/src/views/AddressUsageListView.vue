<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ADDRESS_COUNTRY_LABELS,
  createAddressUsage,
  deleteAddressUsage,
  listAddressUsages,
  listAddresses,
  updateAddressUsage,
  type AddressCountry,
  type AddressUsage,
  type AddressUsageStatus,
  type BasicAddress,
} from '@/api/address'
import { listCompanies, createCompany, type Company, type CompanyPayload } from '@/api/company'
import { listServiceProviders, type ServiceProvider } from '@/api/serviceProvider'
import AddressMatchDialog from '@/components/AddressMatchDialog.vue'

const loading = ref(false)
const records = ref<AddressUsage[]>([])
const allAddresses = ref<BasicAddress[]>([])
const companies = ref<Company[]>([])
const serviceProviders = ref<ServiceProvider[]>([])
const keyword = ref('')
const statusFilter = ref<AddressUsageStatus | ''>('')
const matchVisible = ref(false)

// 侧边栏：国家 → 地址简称
const UNFILLED = '未填写'
const expanded = reactive<Record<string, boolean>>({})
const selectedCountry = ref('')
const selectedShort = ref('')

// 新增/编辑弹窗
const dialogVisible = ref(false)
const dialogMode = ref<'create' | 'edit'>('create')
const editingId = ref<number | null>(null)
const formCompanyId = ref<number | null>(null)
const formCompanyName = ref('')
const formAddressId = ref<number | null>(null)
const formAddressShort = ref('')
const formSeq = ref('')
const formIsDefault = ref(false)
const formStatus = ref<AddressUsageStatus>('active')
const detailCn = computed(() => {
  const a = allAddresses.value.find((x) => x.id === formAddressId.value)
  if (!a) return ''
  return `${a.address1 || ''} ${formSeq.value || ''}${a.address2 || ''}`.trim()
})
const detailEn = computed(() => {
  const a = allAddresses.value.find((x) => x.id === formAddressId.value)
  if (!a) return ''
  return `${a.address1_en || ''} ${formSeq.value || ''}${a.address2_en || ''}`.trim()
})

// 选择弹窗
const companyPickerVisible = ref(false)
const addressPickerVisible = ref(false)
const companyKeyword = ref('')
const addressKeyword = ref('')
const pickedCompanyId = ref<number | null>(null)
const pickedAddressId = ref<number | null>(null)

// 弹窗内新增
const newCompanyVisible = ref(false)
const newAddressVisible = ref(false)
const ncForm = reactive({ company_name: '', region: 'mainland' as AddressCountry, credit_code: '' })
const naForm = reactive({
  address_short: '', agent: '', service_provider_id: null as number | null, country: 'mainland' as AddressCountry,
  city: '', district: '', address1: '', address2: '', address1_en: '', address2_en: '',
})
// 服务商展示名：优先后端 JOIN 带出的名称，回退到旧的 agent 文本
const spName = (a: BasicAddress) => a.service_provider_name || a.agent || ''

const usedAddressIds = computed(() => new Set(records.value.map((r) => r.address_id)))

const countryTree = computed(() => {
  const map = new Map<string, { key: string; count: number; shorts: { key: string; label: string; count: number }[] }>()
  for (const r of records.value) {
    const a = allAddresses.value.find((x) => x.id === r.address_id)
    if (!a) continue
    const c = a.country
    let n = map.get(c)
    if (!n) { n = { key: c, count: 0, shorts: [] }; map.set(c, n) }
    n.count++
    const short = a.address_short || UNFILLED
    let s = n.shorts.find((x) => x.label === short)
    if (!s) { s = { key: short, label: short, count: 0 }; n.shorts.push(s) }
    s.count++
  }
  return [...map.values()]
})

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return records.value.filter((r) => {
    const a = allAddresses.value.find((x) => x.id === r.address_id)
    if (!a) return false
    if (selectedCountry.value && a.country !== selectedCountry.value) return false
    if (selectedShort.value && (a.address_short || UNFILLED) !== selectedShort.value) return false
    if (statusFilter.value && r.status !== statusFilter.value) return false
    if (!kw) return true
    return [r.company_name || '', r.address_short || '', r.seq || ''].join(' ').toLowerCase().includes(kw)
  })
})

const load = async () => {
  loading.value = true
  try {
    const [usages, addrs, comps, providers] = await Promise.all([
      listAddressUsages({ limit: 1000 }),
      listAddresses({ limit: 1000 }),
      listCompanies({ limit: 500 }),
      listServiceProviders({ is_active: true }),
    ])
    records.value = usages
    allAddresses.value = addrs
    companies.value = comps
    serviceProviders.value = (providers || []).filter((p) =>
      (p.types || '').split(',').includes('地址服务商'),
    )
  } finally {
    loading.value = false
  }
}

const selectCountry = (code: string) => {
  selectedCountry.value = selectedCountry.value === code ? '' : code
  selectedShort.value = ''
}
const selectShort = (code: string, short: string) => {
  selectedShort.value = selectedShort.value === short ? '' : short
}
const resetFilter = () => { selectedCountry.value = ''; selectedShort.value = ''; keyword.value = ''; statusFilter.value = '' }

const openCreate = () => {
  dialogMode.value = 'create'
  editingId.value = null
  formCompanyId.value = null; formCompanyName.value = ''
  formAddressId.value = null; formAddressShort.value = ''; formSeq.value = ''
  formIsDefault.value = false; formStatus.value = 'active'
  dialogVisible.value = true
}
const openEdit = (row: AddressUsage) => {
  dialogMode.value = 'edit'
  editingId.value = row.id
  formCompanyId.value = row.company_id; formCompanyName.value = row.company_name || ''
  formAddressId.value = row.address_id; formAddressShort.value = row.address_short || ''
  formSeq.value = row.seq || ''
  formIsDefault.value = row.is_default
  formStatus.value = row.status
  dialogVisible.value = true
}
const save = async () => {
  if (!formCompanyId.value) { ElMessage.warning('请选择公司主体'); return }
  if (!formAddressId.value) { ElMessage.warning('请选择地址'); return }
  try {
    if (dialogMode.value === 'create') {
      await createAddressUsage({
        company_id: formCompanyId.value,
        address_id: formAddressId.value,
        seq: formSeq.value.trim() || null,
        is_default: formIsDefault.value,
        status: formStatus.value,
      })
      ElMessage.success('已新增地址使用记录')
    } else if (editingId.value) {
      await updateAddressUsage(editingId.value, {
        company_id: formCompanyId.value,
        address_id: formAddressId.value,
        seq: formSeq.value.trim() || null,
        is_default: formIsDefault.value,
        status: formStatus.value,
      })
      ElMessage.success('已保存')
    }
    dialogVisible.value = false
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}
const remove = async (row: AddressUsage) => {
  try {
    await ElMessageBox.confirm('确认删除这条使用记录？', '提示', { type: 'warning' })
    await deleteAddressUsage(row.id)
    ElMessage.success('已删除')
    await load()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

// ---- 快捷操作：设为默认 / 生效失效切换 ----
const setDefault = async (row: AddressUsage) => {
  try {
    await updateAddressUsage(row.id, { is_default: true, status: 'active' })
    ElMessage.success('已设为默认地址')
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}
const toggleStatus = async (row: AddressUsage) => {
  const next: AddressUsageStatus = row.status === 'active' ? 'invalid' : 'active'
  try {
    await updateAddressUsage(row.id, { status: next })
    ElMessage.success(next === 'active' ? '已生效' : '已失效')
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

// ---- 公司主体选择弹窗 ----
const openCompanyPicker = () => {
  pickedCompanyId.value = formCompanyId.value
  companyKeyword.value = ''
  companyPickerVisible.value = true
}
const filteredCompanies = computed(() => {
  const kw = companyKeyword.value.trim().toLowerCase()
  if (!kw) return companies.value
  return companies.value.filter((c) =>
    [c.company_name, c.company_name_en, c.credit_code].join(' ').toLowerCase().includes(kw),
  )
})
const confirmCompany = () => {
  if (!pickedCompanyId.value) { ElMessage.warning('请先选择一条公司主体'); return }
  const c = companies.value.find((x) => x.id === pickedCompanyId.value)
  formCompanyId.value = pickedCompanyId.value
  formCompanyName.value = c?.company_name || ''
  companyPickerVisible.value = false
}
const saveNewCompany = async () => {
  if (!ncForm.company_name.trim()) { ElMessage.warning('请填写公司名称'); return }
  try {
    const payload: CompanyPayload = {
      company_name: ncForm.company_name.trim(),
      region: ncForm.region,
      credit_code: ncForm.credit_code.trim() || null,
    }
    const c = await createCompany(payload)
    companies.value.push(c)
    pickedCompanyId.value = c.id
    newCompanyVisible.value = false
    ElMessage.success('已新增公司主体')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '新增失败')
  }
}

// ---- 基础地址选择弹窗 ----
const openAddressPicker = () => {
  pickedAddressId.value = formAddressId.value
  addressKeyword.value = ''
  addressPickerVisible.value = true
}
const filteredAddresses = computed(() => {
  const kw = addressKeyword.value.trim().toLowerCase()
  return allAddresses.value.filter((a) => {
    if (!kw) return true
    return [a.address_short, spName(a), a.city, a.district, a.address1, a.address2, a.address1_en, a.address2_en]
      .join(' ').toLowerCase().includes(kw)
  })
})
const confirmAddress = () => {
  if (!pickedAddressId.value) { ElMessage.warning('请先选择一条地址'); return }
  const a = allAddresses.value.find((x) => x.id === pickedAddressId.value)
  formAddressId.value = pickedAddressId.value
  formAddressShort.value = a?.address_short || ''
  addressPickerVisible.value = false
}
const saveNewAddress = async () => {
  if (!naForm.address_short.trim()) { ElMessage.warning('请填写地址简称'); return }
  try {
    const { createAddress } = await import('@/api/address')
    const a = await createAddress({
      address_short: naForm.address_short.trim(),
      agent: naForm.agent.trim() || null,
      service_provider_id: naForm.service_provider_id ?? null,
      country: naForm.country,
      city: naForm.city.trim() || null,
      district: naForm.district.trim() || null,
      address1: naForm.address1.trim() || null,
      address2: naForm.address2.trim() || null,
      address1_en: naForm.address1_en.trim() || null,
      address2_en: naForm.address2_en.trim() || null,
    })
    allAddresses.value.push(a)
    pickedAddressId.value = a.id
    newAddressVisible.value = false
    ElMessage.success('已新增基础地址')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '新增失败')
  }
}

onMounted(load)
</script>

<template>
  <div class="page">
    <div class="usage-layout">
      <!-- 侧边栏：国家 → 地址简称 -->
      <el-card shadow="never" class="side-card">
        <template #header><div class="side-title">地址分类</div></template>
        <div class="tree-body">
          <div class="tree-node level-0" :class="{ active: !selectedCountry && !selectedShort }" @click="resetFilter">
            <span class="tree-label">全部记录</span>
            <span class="tree-count">{{ records.length }}</span>
          </div>
          <template v-for="c in countryTree" :key="c.key">
            <div class="tree-node level-0" :class="{ active: selectedCountry === c.key }" @click="selectCountry(c.key)">
              <span class="tree-toggle" @click.stop="expanded[c.key] = !expanded[c.key]">
                {{ expanded[c.key] ? '▾' : '▸' }}
              </span>
              <span class="tree-label">{{ ADDRESS_COUNTRY_LABELS[c.key as AddressCountry] || c.key }}</span>
              <span class="tree-count">{{ c.count }}</span>
            </div>
            <div v-show="expanded[c.key]">
              <div v-for="s in c.shorts" :key="s.key" class="tree-node level-1"
                :class="{ active: selectedShort === s.label }" @click="selectShort(c.key, s.label)">
                <span class="tree-label">{{ s.label }}</span>
                <span class="tree-count">{{ s.count }}</span>
              </div>
            </div>
          </template>
        </div>
        <div class="side-tip">按 国家 → 地址简称 浏览</div>
      </el-card>

      <el-card shadow="never" class="list-card">
        <template #header>
          <div class="card-header">
            <span class="card-header__title">地址使用记录</span>
            <div class="card-header__actions">
              <el-input v-model="keyword" placeholder="公司主体 / 地址简称 / 序号" clearable style="width: 240px" />
              <el-select v-model="statusFilter" clearable placeholder="全部状态" style="width: 120px">
                <el-option label="生效" value="active" />
                <el-option label="失效" value="invalid" />
              </el-select>
              <el-button @click="matchVisible = true">自动匹配</el-button>
              <el-button type="primary" @click="openCreate">新增地址</el-button>
            </div>
          </div>
        </template>

        <el-table v-loading="loading" :data="filtered" row-key="id" stripe border>
          <el-table-column prop="id" label="ID" width="65" />
          <el-table-column label="地址简称" min-width="160">
            <template #default="{ row }">{{ row.address_short || '—' }}</template>
          </el-table-column>
          <el-table-column label="公司主体" min-width="200">
            <template #default="{ row }">{{ row.company_name || '—' }}</template>
          </el-table-column>
          <el-table-column label="序号" width="90">
            <template #default="{ row }">{{ row.seq || '—' }}</template>
          </el-table-column>
          <el-table-column label="默认地址" width="110">
            <template #default="{ row }">
              <el-tag v-if="row.is_default" type="warning" size="small" effect="dark">★ 默认</el-tag>
              <el-button v-else link type="primary" @click="setDefault(row)">设为默认</el-button>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
                {{ row.status === 'active' ? '生效' : '失效' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="210" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="toggleStatus(row)">{{ row.status === 'active' ? '停用' : '启用' }}</el-button>
              <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
              <el-button link type="danger" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="footer-note">共 {{ filtered.length }} 条</div>
      </el-card>
    </div>

    <!-- 新增/编辑表单 -->
    <el-dialog v-model="dialogVisible" :title="dialogMode === 'create' ? '新增地址（地址使用记录）' : '编辑地址使用记录'" width="640px">
      <el-form label-width="130px">
        <el-form-item label="选择公司主体" required>
          <el-input :model-value="formCompanyName" readonly placeholder="点击选择公司主体（单选）"
            class="pick-trigger" @click="openCompanyPicker" />
        </el-form-item>
        <el-form-item label="选择地址" required>
          <el-input :model-value="formAddressShort" readonly placeholder="点击选择基础地址（单选）"
            class="pick-trigger" @click="openAddressPicker" />
        </el-form-item>
        <el-form-item label="序号"><el-input v-model="formSeq" placeholder="如：01 / A / 3" /></el-form-item>
        <el-form-item label="设为默认">
          <el-switch v-model="formIsDefault" />
          <span class="form-hint">同一公司仅一条默认地址；设为默认会自动生效</span>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="formStatus" style="width: 100%">
            <el-option label="生效" value="active" />
            <el-option label="失效" value="invalid" />
          </el-select>
        </el-form-item>
        <div class="form-sep">以下两项由拼接规则自动生成，无需填写</div>
        <el-form-item label="地址详细信息(中文)">
          <el-input :model-value="detailCn" readonly />
          <div class="formula">地址1 + 空格 + 序号 + 地址2</div>
        </el-form-item>
        <el-form-item label="地址详细信息(英文)">
          <el-input :model-value="detailEn" readonly />
          <div class="formula">地址1(英文) + 空格 + 序号 + 地址2(英文)</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <!-- 公司主体选择弹窗（单选） -->
    <el-dialog v-model="companyPickerVisible" title="选择公司主体（单选）" width="1000px" top="8vh">
      <div class="pick-toolbar">
        <el-input v-model="companyKeyword" placeholder="公司名称 / 信用代码" clearable style="width: 300px" />
        <el-button @click="companyKeyword = ''">重置</el-button>
        <el-button type="primary" @click="newCompanyVisible = true">＋ 新增公司主体</el-button>
        <span class="pick-count">共 {{ companies.length }} 条</span>
      </div>
      <el-table :data="filteredCompanies" row-key="id" height="440" border
        @row-click="(row: Company) => pickedCompanyId = row.id">
        <el-table-column width="50">
          <template #default="{ row }">
            <span class="radio" :class="{ on: pickedCompanyId === row.id }" />
          </template>
        </el-table-column>
        <el-table-column label="公司名称" prop="company_name" min-width="220" />
        <el-table-column label="注册地区" width="110">
          <template #default="{ row }">
            <el-tag :type="row.region === 'mainland' ? 'primary' : 'warning'" size="small">
              {{ row.region === 'mainland' ? '中国大陆' : '中国香港' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="统一社会信用代码" prop="credit_code" min-width="200">
          <template #default="{ row }">{{ row.credit_code || '—' }}</template>
        </el-table-column>
      </el-table>
      <template #footer>
        <span class="footer-left">{{ pickedCompanyId ? '已选：' + (companies.find(c => c.id === pickedCompanyId)?.company_name || '') : '未选择' }}</span>
        <el-button @click="companyPickerVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmCompany">确定</el-button>
      </template>
    </el-dialog>

    <!-- 基础地址选择弹窗（单选） -->
    <el-dialog v-model="addressPickerVisible" title="选择基础地址（单选）" width="1180px" top="8vh">
      <div class="pick-toolbar">
        <el-input v-model="addressKeyword" placeholder="简称 / 服务商 / 城市 / 地区 / 地址1 / 英文地址" clearable style="width: 320px" />
        <el-button @click="addressKeyword = ''">重置</el-button>
        <el-button type="primary" @click="newAddressVisible = true">＋ 新增基础地址</el-button>
        <span class="pick-count">共 {{ allAddresses.length - usedAddressIds.size }} 条可选</span>
      </div>
      <el-table :data="filteredAddresses" row-key="id" height="440" border
        @row-click="(row: BasicAddress) => { if (!usedAddressIds.has(row.id)) pickedAddressId = row.id }"
        :row-class-name="({ row }: any) => usedAddressIds.has(row.id) ? 'used-row' : ''">
        <el-table-column width="50">
          <template #default="{ row }">
            <span class="radio" :class="{ on: pickedAddressId === row.id }" />
          </template>
        </el-table-column>
        <el-table-column label="服务商" min-width="150">
          <template #default="{ row }">{{ spName(row) || '—' }}</template>
        </el-table-column>
        <el-table-column label="地址简称" min-width="150">
          <template #default="{ row }">
            <b>{{ row.address_short }}</b>
            <el-tag v-if="usedAddressIds.has(row.id)" size="small" type="info">已引用</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="国家" width="100">
          <template #default="{ row }">{{ ADDRESS_COUNTRY_LABELS[row.country as AddressCountry] }}</template>
        </el-table-column>
        <el-table-column label="城市" min-width="100"><template #default="{ row }">{{ row.city || '—' }}</template></el-table-column>
        <el-table-column label="地区" min-width="100"><template #default="{ row }">{{ row.district || '—' }}</template></el-table-column>
        <el-table-column label="地址1" min-width="180"><template #default="{ row }">{{ row.address1 || '—' }}</template></el-table-column>
        <el-table-column label="地址2" min-width="130"><template #default="{ row }">{{ row.address2 || '—' }}</template></el-table-column>
        <el-table-column label="地址1(英文)" min-width="180"><template #default="{ row }">{{ row.address1_en || '—' }}</template></el-table-column>
        <el-table-column label="地址2(英文)" min-width="130"><template #default="{ row }">{{ row.address2_en || '—' }}</template></el-table-column>
      </el-table>
      <template #footer>
        <span class="footer-left">{{ pickedAddressId ? '已选：' + (allAddresses.find(a => a.id === pickedAddressId)?.address_short || '') : '未选择' }}</span>
        <el-button @click="addressPickerVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmAddress">确定</el-button>
      </template>
    </el-dialog>

    <!-- 弹窗内新增公司主体 -->
    <el-dialog v-model="newCompanyVisible" title="新增公司主体" width="500px" append-to-body>
      <el-form label-width="120px">
        <el-form-item label="公司名称" required><el-input v-model="ncForm.company_name" /></el-form-item>
        <el-form-item label="注册地区">
          <el-select v-model="ncForm.region" style="width: 100%">
            <el-option label="中国大陆" value="mainland" />
            <el-option label="中国香港" value="hongkong" />
          </el-select>
        </el-form-item>
        <el-form-item label="信用代码"><el-input v-model="ncForm.credit_code" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="newCompanyVisible = false">取消</el-button>
        <el-button type="primary" @click="saveNewCompany">保存并选中</el-button>
      </template>
    </el-dialog>

    <!-- 弹窗内新增基础地址 -->
    <el-dialog v-model="newAddressVisible" title="新增基础地址" width="600px" append-to-body>
      <el-form label-width="120px">
        <el-form-item label="地址简称" required><el-input v-model="naForm.address_short" /></el-form-item>
        <el-form-item label="服务商">
          <el-select v-model="naForm.service_provider_id" clearable filterable placeholder="从服务商中选择（地址服务商）" style="width: 100%">
            <el-option v-for="p in serviceProviders" :key="p.id" :label="p.name" :value="p.id">
              <span>{{ p.name }}</span>
              <span style="float: right; color: #8492a6; font-size: 13px">{{ p.code }}</span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="国家">
          <el-select v-model="naForm.country" style="width: 100%">
            <el-option label="中国大陆" value="mainland" />
            <el-option label="中国香港" value="hongkong" />
          </el-select>
        </el-form-item>
        <el-form-item label="城市"><el-input v-model="naForm.city" /></el-form-item>
        <el-form-item label="地区"><el-input v-model="naForm.district" /></el-form-item>
        <el-form-item label="地址1"><el-input v-model="naForm.address1" /></el-form-item>
        <el-form-item label="地址2"><el-input v-model="naForm.address2" /></el-form-item>
        <el-form-item label="地址1(英文)"><el-input v-model="naForm.address1_en" /></el-form-item>
        <el-form-item label="地址2(英文)"><el-input v-model="naForm.address2_en" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="newAddressVisible = false">取消</el-button>
        <el-button type="primary" @click="saveNewAddress">保存并选中</el-button>
      </template>
    </el-dialog>

    <!-- 手动批量补跑：预览只读，弹窗确认后才写入 -->
    <AddressMatchDialog v-model="matchVisible" trigger="manual" @committed="load" />
  </div>
</template>

<style scoped>
.page { padding: 20px; }
.usage-layout { display: flex; gap: 16px; align-items: flex-start; min-width: 1020px; }
.side-card { width: 262px; flex: 0 0 262px; }
.list-card { flex: 1; min-width: 0; }
.side-title { font-weight: 600; }
.tree-body { max-height: calc(100vh - 220px); overflow-y: auto; }
.tree-node { display: flex; align-items: center; gap: 4px; padding: 7px 10px; cursor: pointer; min-height: 32px; border-left: 3px solid transparent; }
.tree-node:hover { background: #f5f7fa; }
.tree-node.active { background: #ecf5ff; color: #409eff; border-left-color: #409eff; }
.tree-node.level-0 { padding-left: 10px; font-weight: 600; }
.tree-node.level-1 { padding-left: 26px; }
.tree-toggle { width: 14px; flex: 0 0 14px; text-align: center; color: #c0c4cc; font-size: 10px; }
.tree-label { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tree-count { font-size: 11px; color: #909399; background: #f0f2f5; border-radius: 10px; padding: 1px 6px; }
.tree-node.active .tree-count { color: #409eff; background: #d9ecff; }
.side-tip { padding-top: 10px; font-size: 11px; color: #c0c4cc; }
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-weight: 600; font-size: 15px; }
.card-header__actions { display: flex; gap: 8px; }
.footer-note { padding-top: 10px; color: #909399; font-size: 12px; text-align: right; }
.pick-trigger :deep(.el-input__inner) { cursor: pointer; background: #f4f9ff; color: #409eff; }
.form-sep { border-top: 1px dashed #ebeef5; margin: 14px 0; padding-top: 12px; font-size: 11px; color: #909399; }
.formula { font-size: 11px; color: #909399; margin-top: 4px; }
.form-hint { font-size: 11px; color: #909399; margin-left: 10px; }
.pick-toolbar { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
.pick-count { color: #909399; font-size: 12px; }
.radio { display: inline-block; width: 16px; height: 16px; border: 1px solid #dcdfe6; border-radius: 50%; vertical-align: -3px; position: relative; }
.radio.on { border-color: #409eff; }
.radio.on::after { content: ''; position: absolute; width: 8px; height: 8px; border-radius: 50%; background: #409eff; top: 3px; left: 3px; }
.footer-left { float: left; color: #606266; line-height: 32px; }
:deep(.used-row) { opacity: .55; cursor: not-allowed !important; }
</style>
