<template>
  <div class="page">
    <div class="company-layout">
      <!-- 左侧：按注册地区分组（与货盘产品页左右布局保持一致） -->
      <el-card shadow="never" class="region-card">
        <template #header>
          <div class="region-header"><span>注册地区</span></div>
        </template>
        <div
          class="region-item"
          :class="{ 'region-item--active': !filterRegion }"
          @click="selectRegion('')"
        >
          <span>全部公司</span>
          <span class="region-count">{{ regionCounts.total }}</span>
        </div>
        <div class="supplier-group">
          <div class="supplier-group__title supplier-group__title--muted">中国</div>
          <div
            v-for="(label, value) in REGION_LABELS"
            :key="value"
            class="region-item region-item--sub"
            :class="{ 'region-item--active': filterRegion === value }"
            @click="selectRegion(value)"
          >
            <span>{{ label }}</span>
            <span class="region-count">{{ regionCounts[value] || 0 }}</span>
          </div>
        </div>
        <div class="region-tip">数量按全量数据统计，不受当前筛选影响</div>
      </el-card>

      <!-- 右侧：公司主体列表 -->
      <el-card shadow="never" class="list-card">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">公司主体</span>
        <div class="card-header__actions">
          <!-- 注册地区筛选已移到左侧侧边栏 -->
          <el-input
            v-model="keyword"
            placeholder="公司名称 / 公司简称 / 英文名称 / 信用代码"
            clearable
            style="width: 220px"
            @keyup.enter="loadCompanies"
            @clear="loadCompanies"
          />
          <el-button @click="pdfImportVisible = true">香港公司PDF导入</el-button>
          <el-button type="primary" @click="openCreate">新建公司主体</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="companies" row-key="id" stripe border>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column label="注册地区" width="100">
        <template #default="{ row }">
          <el-tag :type="row.region === 'mainland' ? 'primary' : 'warning'" size="small">
            {{ REGION_LABELS[row.region as Region] || row.region }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="company_name" label="公司名称" min-width="180" />
      <el-table-column prop="short_name" label="公司简称" min-width="110">
        <template #default="{ row }">{{ row.short_name || '—' }}</template>
      </el-table-column>
      <el-table-column prop="company_name_en" label="英文名称" min-width="160">
        <template #default="{ row }">{{ row.company_name_en || '—' }}</template>
      </el-table-column>
      <el-table-column prop="entity_type" label="组织形式" min-width="110">
        <template #default="{ row }">{{ row.entity_type || '—' }}</template>
      </el-table-column>
      <el-table-column prop="credit_code" label="信用代码/注册编号" min-width="160">
        <template #default="{ row }">{{ row.credit_code || '—' }}</template>
      </el-table-column>
      <el-table-column prop="legal_rep" label="法定代表人/董事" min-width="120">
        <template #default="{ row }">{{ row.legal_rep || '—' }}</template>
      </el-table-column>
      <el-table-column label="成立日期" width="110">
        <template #default="{ row }">{{ row.established_date || '—' }}</template>
      </el-table-column>
      <el-table-column label="注册资本" min-width="120" align="right">
        <template #default="{ row }">
          {{
            row.registered_capital != null
              ? `${row.currency || ''} ${Number(row.registered_capital).toLocaleString()}`
              : '—'
          }}
        </template>
      </el-table-column>
      <el-table-column prop="tax_type" label="税务状态" min-width="120">
        <template #default="{ row }">{{ row.tax_type || '—' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
            {{ row.status === 'active' ? '正常' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="BR 届满" width="110">
        <template #default="{ row }">{{ row.br_valid_until || '—' }}</template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="130">
        <template #default="{ row }">{{ row.remark || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openView(row)">查看</el-button>
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="handleToggle(row)">
            {{ row.status === 'active' ? '停用' : '启用' }}
          </el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 新建/编辑 弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      :width="dialogWidth"
      :close-on-click-modal="false"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="110px"
        class="company-form"
        :disabled="dialogMode === 'view'"
      >
        <el-form-item label="注册地区" prop="region">
          <el-radio-group v-model="form.region">
            <el-radio value="mainland">中国大陆</el-radio>
            <el-radio value="hongkong">中国香港</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="公司名称" prop="company_name">
          <el-input v-model="form.company_name" placeholder="营业执照/注册证书上的中文名称" />
        </el-form-item>
        <el-form-item label="公司简称">
          <el-input v-model="form.short_name" placeholder="日常使用的简称，如：归染科技" />
        </el-form-item>
        <el-form-item label="英文名称">
          <el-input
            v-model="form.company_name_en"
            :placeholder="form.region === 'hongkong' ? '如：XYZ Trading Limited' : '如无可不填'"
          />
        </el-form-item>
        <el-form-item label="组织形式">
          <el-select
            v-model="form.entity_type"
            filterable
            allow-create
            default-first-option
            clearable
            placeholder="选择或输入"
            style="width: 100%"
          >
            <el-option
              v-for="opt in entityTypeOptions"
              :key="opt"
              :label="opt"
              :value="opt"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="信用代码/编号">
          <el-input
            v-model="form.credit_code"
            :placeholder="form.region === 'mainland' ? '18 位统一社会信用代码' : '公司注册证书编号'"
          />
        </el-form-item>
        <el-form-item label="法定代表人/董事">
          <el-input
            v-model="form.legal_rep"
            :placeholder="form.region === 'mainland' ? '法定代表人' : '董事（多人用顿号分隔）'"
          />
        </el-form-item>
        <el-form-item label="成立日期">
          <el-date-picker
            v-model="form.established_date"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="注册资本">
          <el-input-number
            v-model="form.registered_capital"
            :min="0"
            :controls="false"
            placeholder="注册资本/已发行股本"
            style="width: 160px"
          />
          <el-select v-model="form.currency" placeholder="币种" clearable style="width: 100px; margin-left: 8px">
            <el-option label="CNY" value="CNY" />
            <el-option label="HKD" value="HKD" />
            <el-option label="USD" value="USD" />
          </el-select>
        </el-form-item>
        <el-form-item label="注册地址">
          <el-input v-model="form.registered_address" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="经营范围/业务">
          <el-input
            v-model="form.business_scope"
            type="textarea"
            :rows="2"
            :placeholder="form.region === 'mainland' ? '营业执照经营范围' : '商业登记证业务性质'"
          />
        </el-form-item>
        <el-form-item label="税务状态">
          <el-select
            v-model="form.tax_type"
            filterable
            allow-create
            default-first-option
            clearable
            placeholder="选择或输入"
            style="width: 100%"
          >
            <el-option v-for="opt in taxTypeOptions" :key="opt" :label="opt" :value="opt" />
          </el-select>
        </el-form-item>
        <el-form-item label="主要开户行">
          <el-input v-model="form.bank_name" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>

        <el-collapse class="pdf-extra-collapse">
          <el-collapse-item name="pdf">
            <template #title>
              <span class="pdf-extra-title">
                香港公司补充信息（PDF 导入）
                <el-tag v-if="pdfExtraFilledCount" size="small" type="success" effect="plain">
                  已填 {{ pdfExtraFilledCount }} 项
                </el-tag>
              </span>
            </template>
            <el-form-item label="商业登记证号">
              <el-input v-model="form.br_certificate_no" placeholder="如 81201592-000-09-26-8" />
            </el-form-item>
            <el-form-item label="BR 生效日期">
              <el-input v-model="form.br_valid_from" placeholder="YYYY-MM-DD" />
            </el-form-item>
            <el-form-item label="BR 届满日期">
              <el-input v-model="form.br_valid_until" placeholder="YYYY-MM-DD" />
            </el-form-item>
            <el-form-item label="BR 登记费(港元)">
              <el-input v-model="form.br_fee_hkd" placeholder="如 2,350.00" />
            </el-form-item>
            <el-form-item label="已发行股份数">
              <el-input v-model="form.share_count" placeholder="如 10000" />
            </el-form-item>
            <el-form-item label="已缴股本">
              <el-input v-model="form.paid_up_capital" />
            </el-form-item>
            <el-form-item label="公司秘书">
              <el-input v-model="form.company_secretary" />
            </el-form-item>
            <el-form-item label="秘书 BR 编号">
              <el-input v-model="form.secretary_br_no" />
            </el-form-item>
            <el-form-item label="TCSP 牌照号">
              <el-input v-model="form.tcsp_licence_no" />
            </el-form-item>
            <el-form-item label="法律地位">
              <el-input v-model="form.legal_status" placeholder="如 法人团体" />
            </el-form-item>
            <el-form-item label="NNC1 签署日">
              <el-input v-model="form.nnc1_sign_date" placeholder="YYYY-MM-DD" />
            </el-form-item>
            <el-form-item label="联络邮箱">
              <el-input v-model="form.contact_email" placeholder="原件常为空，需业务补全" />
            </el-form-item>
            <el-form-item label="联络电话">
              <el-input v-model="form.contact_phone" placeholder="原件常为空，需业务补全" />
            </el-form-item>
            <el-form-item v-if="form.source_doc_sha256" label="原件指纹">
              <span class="pdf-hash">{{ form.source_doc_sha256.slice(0, 16) }}…（原件未上传）</span>
              <span v-if="form.source_doc_imported_at" class="pdf-hash">
                导入时间 {{ form.source_doc_imported_at }}
              </span>
            </el-form-item>
          </el-collapse-item>
        </el-collapse>
      </el-form>

      <!-- 地址子表：公司主体弹窗内嵌（记录该公司曾使用的全部地址） -->
      <div v-if="dialogMode !== 'create'" class="addr-subtable">
        <div class="addr-subtable__bar">
          <span class="addr-subtable__title">
            地址子表 <small>该公司曾使用的全部地址（★ 当前默认）</small>
          </span>
          <el-button type="primary" size="small" plain @click="openAddrAdd">＋ 新增地址</el-button>
        </div>
        <el-table :data="companyUsages" size="small" border v-loading="subLoading" style="width: 100%">
          <el-table-column label="序号" width="80">
            <template #default="{ row }">{{ row.seq || '—' }}</template>
          </el-table-column>
          <el-table-column label="地址简称" min-width="140">
            <template #default="{ row }"><b>{{ row.address_short || '—' }}</b></template>
          </el-table-column>
          <el-table-column label="国家" width="110">
            <template #default="{ row }">
              <el-tag v-if="countryOf(row.address_id)" size="small"
                :type="countryOf(row.address_id) === 'hongkong' ? 'warning' : 'primary'">
                {{ countryLabel(countryOf(row.address_id)!) }}
              </el-tag>
              <span v-else>—</span>
            </template>
          </el-table-column>
          <el-table-column label="地址详细信息(中文)" min-width="240">
            <template #default="{ row }"><span class="addr-detail">{{ row.detail_cn || '—' }}</span></template>
          </el-table-column>
          <el-table-column label="地址详细信息(英文)" min-width="240">
            <template #default="{ row }"><span class="addr-detail">{{ row.detail_en || '—' }}</span></template>
          </el-table-column>
          <el-table-column label="默认地址" width="120" align="center">
            <template #default="{ row }">
              <span v-if="row.is_default" class="addr-default-flag">★ 默认</span>
              <el-button v-else link type="primary" size="small" @click="setUsageDefault(row)">☆ 设为默认</el-button>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="90" align="center">
            <template #default="{ row }">
              <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
                {{ row.status === 'active' ? '生效' : '失效' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="180" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="toggleUsageStatus(row)">
                {{ row.status === 'active' ? '停用' : '启用' }}
              </el-button>
              <el-button link type="danger" size="small" @click="removeUsage(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="addr-subtable__foot">
          共 {{ companyUsages.length }} 条地址记录 · 换地址不删旧记录，标「失效」保留历史
        </div>
      </div>

      <template #footer>
        <span class="dialog-foot-hint">
          {{
            dialogMode === 'view'
              ? '只读视图：字段不可修改，不会写入数据库'
              : pdfImportMode
                ? 'PDF 导入：核对后保存，按注册编号更新已有主体'
                : '编辑视图：字段可修改'
          }}
        </span>
        <el-button @click="dialogVisible = false">
          {{ dialogMode === 'view' ? '关闭' : '取消' }}
        </el-button>
        <el-button v-if="dialogMode === 'view'" @click="switchToEdit">编辑此主体</el-button>
        <el-button v-if="dialogMode !== 'view'" type="primary" :loading="saving" @click="handleSave">
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 弹窗内嵌：新增地址（地址使用记录） -->
    <el-dialog v-model="addrDialogVisible" title="新增地址（地址使用记录）" width="560px"
      append-to-body :close-on-click-modal="false">
      <div class="addr-add-note">在基础地址中选一条，填序号，设置默认与状态。</div>
      <el-form label-width="110px" size="small">
        <el-form-item label="选择地址" required>
          <el-input :model-value="addrForm.addressShort" readonly placeholder="点击选择基础地址（单选）"
            class="addr-pick-trigger" @click="openPick" />
        </el-form-item>
        <el-form-item label="序号">
          <el-input v-model="addrForm.seq" placeholder="如：01 / A / 3" />
        </el-form-item>
        <el-form-item label="设为默认">
          <el-switch v-model="addrForm.isDefault" />
          <span class="addr-form-hint">该公司唯一；设为默认会自动生效</span>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="addrForm.status" style="width: 100%">
            <el-option label="生效" value="active" />
            <el-option label="失效" value="invalid" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addrDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveAddrAdd">保存</el-button>
      </template>
    </el-dialog>

    <!-- 基础地址单选弹窗 -->
    <el-dialog v-model="pickVisible" title="选择基础地址（单选）" width="min(1100px, 94vw)"
      append-to-body :close-on-click-modal="false">
      <el-input v-model="pickKeyword" placeholder="简称 / 中介 / 城市 / 地区 / 地址1" clearable
        style="width: 300px; margin-bottom: 12px" />
      <el-table :data="filteredPickAddresses" size="small" border height="440" highlight-current-row
        @row-click="onPickRow">
        <el-table-column width="50" align="center">
          <template #default="{ row }">
            <span class="addr-radio" :class="{ on: pickedAddrId === row.id }"></span>
          </template>
        </el-table-column>
        <el-table-column label="地址简称" prop="address_short" min-width="150" />
        <el-table-column label="国家" width="110">
          <template #default="{ row }">
            <el-tag size="small" :type="row.country === 'hongkong' ? 'warning' : 'primary'">
              {{ countryLabel(row.country) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="城市" prop="city" min-width="100" />
        <el-table-column label="地区" prop="district" min-width="100" />
        <el-table-column label="地址1" prop="address1" min-width="220" />
        <el-table-column label="地址2" prop="address2" min-width="180" />
      </el-table>
      <template #footer>
        <span class="addr-pick-tip">{{ pickedAddr ? '已选：' + pickedAddr.address_short : '未选择' }}</span>
        <el-button @click="pickVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmPick">确定</el-button>
      </template>
    </el-dialog>

    <!-- 本地 PDF 导入：文件不上传服务器 -->
    <CompanyPdfImportDialog v-model="pdfImportVisible" @apply="onPdfApply" />
    <!-- 保存公司主体后：单条地址匹配建议，人工确认后才写入 -->
    <AddressMatchDialog
      v-model="matchVisible"
      trigger="company_save"
      :company-ids="matchCompanyIds"
    />
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  REGION_LABELS,
  createCompany,
  deleteCompany,
  getRegionCounts,
  listCompanies,
  updateCompany,
  upsertCompany,
  type Company,
  type CompanyPayload,
  type Region,
  type RegionCounts,
} from '@/api/company'
import CompanyPdfImportDialog from './CompanyPdfImportDialog.vue'
import AddressMatchDialog from '@/components/AddressMatchDialog.vue'
import {
  listAddressUsages,
  createAddressUsage,
  updateAddressUsage,
  deleteAddressUsage,
  listAddresses,
  ADDRESS_COUNTRY_LABELS,
  type AddressUsage,
  type AddressUsageStatus,
  type AddressCountry,
  type BasicAddress,
} from '@/api/address'

const loading = ref(false)
const saving = ref(false)
// 保存公司主体后自动给出地址匹配建议（弹窗人工确认后才写使用记录）
const matchVisible = ref(false)
const matchCompanyIds = ref<number[]>([])
const companies = ref<Company[]>([])
const filterRegion = ref<Region | ''>('')
const keyword = ref('')
/** 侧边栏计数来自 /companies/region-counts：按全量数据统计，不受列表 limit/筛选影响。 */
const regionCounts = ref<RegionCounts>({ total: 0 })
/** view = 只读查看（防误编辑）；edit = 编辑；create = 新建 / PDF 导入。 */
const dialogMode = ref<'view' | 'edit' | 'create'>('create')
/** 大屏最多 2400px，窄屏自动收窄，避免写死宽度在 1080p 上横向溢出。 */
const dialogWidth = 'min(2400px, 94vw)'
const dialogTitle = computed(() =>
  dialogMode.value === 'view'
    ? '查看公司主体'
    : dialogMode.value === 'edit'
      ? '编辑公司主体'
      : '新建公司主体',
)

const dialogVisible = ref(false)
const pdfImportVisible = ref(false)
/** 本次新建是否由 PDF 导入触发：是则保存走 upsert（按注册编号更新已有记录）。 */
const pdfImportMode = ref(false)
const editing = ref<Company | null>(null)
const formRef = ref<FormInstance>()

// ---- 公司主体弹窗内嵌地址子表（记录该公司曾使用的全部地址）----
const subLoading = ref(false)
const companyUsages = ref<AddressUsage[]>([])
const allAddresses = ref<BasicAddress[]>([])

const addrDialogVisible = ref(false)
const addrForm = reactive({
  addressId: null as number | null,
  addressShort: '',
  seq: '',
  isDefault: false,
  status: 'active' as AddressUsageStatus,
})
const pickVisible = ref(false)
const pickKeyword = ref('')
const pickedAddrId = ref<number | null>(null)
const filteredPickAddresses = computed(() => {
  const kw = pickKeyword.value.trim().toLowerCase()
  if (!kw) return allAddresses.value
  return allAddresses.value.filter((a) =>
    [a.address_short, a.agent, a.city, a.district, a.address1, a.address2]
      .join(' ').toLowerCase().includes(kw),
  )
})
const pickedAddr = computed(() => allAddresses.value.find((a) => a.id === pickedAddrId.value) || null)

function countryLabel(c: AddressCountry) {
  return ADDRESS_COUNTRY_LABELS[c] || c
}
function countryOf(addressId: number): AddressCountry | null {
  const a = allAddresses.value.find((x) => x.id === addressId)
  return a ? a.country : null
}

async function loadAllAddresses() {
  try { allAddresses.value = await listAddresses({ limit: 500 }) } catch { allAddresses.value = [] }
}

async function loadCompanyUsages(companyId: number) {
  subLoading.value = true
  try { companyUsages.value = await listAddressUsages({ company_id: companyId, limit: 500 }) }
  catch { companyUsages.value = [] }
  finally { subLoading.value = false }
}

async function setUsageDefault(row: AddressUsage) {
  try {
    await updateAddressUsage(row.id, { is_default: true, status: 'active' })
    ElMessage.success('已设为默认地址')
    if (editing.value) await loadCompanyUsages(editing.value.id)
  } catch (e: any) { ElMessage.error(e?.response?.data?.detail || '操作失败') }
}
async function toggleUsageStatus(row: AddressUsage) {
  const next: AddressUsageStatus = row.status === 'active' ? 'invalid' : 'active'
  try {
    await updateAddressUsage(row.id, { status: next })
    ElMessage.success(next === 'active' ? '已生效' : '已失效')
    if (editing.value) await loadCompanyUsages(editing.value.id)
  } catch (e: any) { ElMessage.error(e?.response?.data?.detail || '操作失败') }
}
async function removeUsage(row: AddressUsage) {
  try { await ElMessageBox.confirm('确定删除这条地址使用记录？', '提示', { type: 'warning' }) } catch { return }
  try {
    await deleteAddressUsage(row.id)
    ElMessage.success('已删除')
    if (editing.value) await loadCompanyUsages(editing.value.id)
  } catch (e: any) { ElMessage.error(e?.response?.data?.detail || '删除失败') }
}

function openAddrAdd() {
  addrForm.addressId = null; addrForm.addressShort = ''; addrForm.seq = ''
  addrForm.isDefault = !companyUsages.value.some((r) => r.is_default)
  addrForm.status = 'active'
  addrDialogVisible.value = true
}
function openPick() {
  pickedAddrId.value = addrForm.addressId
  pickKeyword.value = ''
  pickVisible.value = true
}
function onPickRow(row: BasicAddress) { pickedAddrId.value = row.id }
function confirmPick() {
  if (!pickedAddrId.value) { ElMessage.warning('请先选择一条基础地址'); return }
  const a = allAddresses.value.find((x) => x.id === pickedAddrId.value)
  if (!a) return
  addrForm.addressId = a.id; addrForm.addressShort = a.address_short
  pickVisible.value = false
}
async function saveAddrAdd() {
  if (!addrForm.addressId) { ElMessage.warning('请先选择基础地址'); return }
  if (!editing.value) return
  try {
    await createAddressUsage({
      company_id: editing.value.id,
      address_id: addrForm.addressId,
      seq: addrForm.seq.trim() || null,
      is_default: addrForm.isDefault,
      status: addrForm.isDefault ? 'active' : addrForm.status,
    })
    ElMessage.success('已新增地址')
    addrDialogVisible.value = false
    await loadCompanyUsages(editing.value.id)
  } catch (e: any) { ElMessage.error(e?.response?.data?.detail || '新增失败') }
}
const form = reactive({
  region: 'mainland' as Region,
  company_name: '',
  short_name: '',
  company_name_en: '',
  entity_type: '',
  credit_code: '',
  legal_rep: '',
  established_date: '',
  registered_capital: undefined as number | undefined,
  currency: '',
  registered_address: '',
  business_scope: '',
  tax_type: '',
  bank_name: '',
  remark: '',
  // ---- 香港公司 PDF 导入补充信息（13 项 + 溯源）----
  br_certificate_no: '',
  br_valid_from: '',
  br_valid_until: '',
  br_fee_hkd: '',
  share_count: '',
  paid_up_capital: '',
  company_secretary: '',
  secretary_br_no: '',
  tcsp_licence_no: '',
  legal_status: '',
  nnc1_sign_date: '',
  contact_email: '',
  contact_phone: '',
  source_doc_sha256: '',
  source_doc_imported_at: '',
})

const PDF_EXTRA_KEYS = [
  'br_certificate_no', 'br_valid_from', 'br_valid_until', 'br_fee_hkd',
  'share_count', 'paid_up_capital', 'company_secretary', 'secretary_br_no',
  'tcsp_licence_no', 'legal_status', 'nnc1_sign_date', 'contact_email', 'contact_phone',
] as const

const pdfExtraFilledCount = computed(() =>
  PDF_EXTRA_KEYS.filter((k) => (form[k] || '').trim()).length,
)

const rules: FormRules = {
  company_name: [{ required: true, message: '请输入公司名称', trigger: 'blur' }],
  region: [{ required: true, message: '请选择注册地区', trigger: 'change' }],
}

const entityTypeOptions = [
  '有限责任公司',
  '股份有限公司',
  '私人有限公司',
  '私人股份有限公司',
  '公众有限公司',
]
const taxTypeOptions = [
  '一般纳税人',
  '小规模纳税人',
  '香港利得税-正常',
  '香港利得税-待报税',
]

async function loadCompanies() {
  loading.value = true
  try {
    const [rows, counts] = await Promise.all([
      listCompanies({
        limit: 200,
        region: filterRegion.value || undefined,
        keyword: keyword.value || undefined,
      }),
      getRegionCounts().catch(() => ({ total: 0 } as RegionCounts)),
    ])
    companies.value = rows
    regionCounts.value = counts
  } finally {
    loading.value = false
  }
}

/** 侧边栏点击：与列表筛选共用 filterRegion，立即重新拉取。 */
function selectRegion(value: string) {
  filterRegion.value = (value || '') as Region | ''
  loadCompanies()
}

function openCreate() {
  editing.value = null
  pdfImportMode.value = false
  dialogMode.value = 'create'
  Object.assign(form, {
    region: 'mainland',
    company_name: '',
    short_name: '',
    company_name_en: '',
    entity_type: '',
    credit_code: '',
    legal_rep: '',
    established_date: '',
    registered_capital: undefined,
    currency: '',
    registered_address: '',
    business_scope: '',
    tax_type: '',
    bank_name: '',
    remark: '',
    br_certificate_no: '',
    br_valid_from: '',
    br_valid_until: '',
    br_fee_hkd: '',
    share_count: '',
    paid_up_capital: '',
    company_secretary: '',
    secretary_br_no: '',
    tcsp_licence_no: '',
    legal_status: '',
    nnc1_sign_date: '',
    contact_email: '',
    contact_phone: '',
    source_doc_sha256: '',
    source_doc_imported_at: '',
  })
  companyUsages.value = []
  dialogVisible.value = true
}

/** PDF 本地解析结果 → 预填新建表单（含补充信息），保存时走 upsert。 */
function onPdfApply(payload: Partial<CompanyPayload>) {
  openCreate()
  Object.assign(form, payload)
  pdfImportMode.value = true
  dialogVisible.value = true
  ElMessage.success('已填入 PDF 解析结果（含补充信息），请核对后点「确定」保存')
}

function openView(row: Company) {
  openEdit(row)
  dialogMode.value = 'view'
}

/** 只读查看 → 显式切换到编辑，避免误改。 */
function switchToEdit() {
  dialogMode.value = 'edit'
}

function openEdit(row: Company) {
  editing.value = row
  pdfImportMode.value = false
  dialogMode.value = 'edit'
  Object.assign(form, {
    region: row.region,
    company_name: row.company_name,
    short_name: row.short_name || '',
    company_name_en: row.company_name_en || '',
    entity_type: row.entity_type || '',
    credit_code: row.credit_code || '',
    legal_rep: row.legal_rep || '',
    established_date: row.established_date || '',
    registered_capital:
      row.registered_capital != null ? Number(row.registered_capital) : undefined,
    currency: row.currency || '',
    registered_address: row.registered_address || '',
    business_scope: row.business_scope || '',
    tax_type: row.tax_type || '',
    bank_name: row.bank_name || '',
    remark: row.remark || '',
    br_certificate_no: row.br_certificate_no || '',
    br_valid_from: row.br_valid_from || '',
    br_valid_until: row.br_valid_until || '',
    br_fee_hkd: row.br_fee_hkd || '',
    share_count: row.share_count || '',
    paid_up_capital: row.paid_up_capital || '',
    company_secretary: row.company_secretary || '',
    secretary_br_no: row.secretary_br_no || '',
    tcsp_licence_no: row.tcsp_licence_no || '',
    legal_status: row.legal_status || '',
    nnc1_sign_date: row.nnc1_sign_date || '',
    contact_email: row.contact_email || '',
    contact_phone: row.contact_phone || '',
    source_doc_sha256: row.source_doc_sha256 || '',
    source_doc_imported_at: row.source_doc_imported_at || '',
  })
  dialogVisible.value = true
  loadCompanyUsages(row.id)
}

async function handleSave() {
  if (dialogMode.value === 'view') return // 只读视图不允许保存
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const data = {
      company_name: form.company_name,
      short_name: form.short_name || null,
      company_name_en: form.company_name_en || null,
      region: form.region,
      entity_type: form.entity_type || null,
      credit_code: form.credit_code || null,
      legal_rep: form.legal_rep || null,
      established_date: form.established_date || null,
      registered_capital: form.registered_capital ?? null,
      currency: form.currency || null,
      registered_address: form.registered_address || null,
      business_scope: form.business_scope || null,
      tax_type: form.tax_type || null,
      bank_name: form.bank_name || null,
      remark: form.remark || null,
      br_certificate_no: form.br_certificate_no || null,
      br_valid_from: form.br_valid_from || null,
      br_valid_until: form.br_valid_until || null,
      br_fee_hkd: form.br_fee_hkd || null,
      share_count: form.share_count || null,
      paid_up_capital: form.paid_up_capital || null,
      company_secretary: form.company_secretary || null,
      secretary_br_no: form.secretary_br_no || null,
      tcsp_licence_no: form.tcsp_licence_no || null,
      legal_status: form.legal_status || null,
      nnc1_sign_date: form.nnc1_sign_date || null,
      contact_email: form.contact_email || null,
      contact_phone: form.contact_phone || null,
      source_doc_sha256: form.source_doc_sha256 || null,
    }
    let savedCompanyId: number | null = null
    if (editing.value) {
      const res = await updateCompany(editing.value.id, data)
      savedCompanyId = res.id
      ElMessage.success('保存成功')
    } else if (pdfImportMode.value) {
      const res = await upsertCompany(data)
      savedCompanyId = res.id
      ElMessage.success(
        res.action === 'updated'
          ? `已按注册编号更新现有公司主体（ID ${res.id}）`
          : `创建成功（ID ${res.id}）`,
      )
    } else {
      const res = await createCompany(data)
      savedCompanyId = res.id
      ElMessage.success('创建成功')
    }
    pdfImportMode.value = false
    dialogVisible.value = false
    await loadCompanies()
    // 触发时机 A：只匹配刚保存的这一条；取消弹窗不影响公司主体已保存成功
    if (savedCompanyId && data.registered_address) {
      matchCompanyIds.value = [savedCompanyId]
      matchVisible.value = true
    }
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: Company) {
  await updateCompany(row.id, { status: row.status === 'active' ? 'disabled' : 'active' })
  ElMessage.success(row.status === 'active' ? '已停用' : '已启用')
  await loadCompanies()
}

async function handleDelete(row: Company) {
  try {
    await ElMessageBox.confirm(
      `确定删除公司主体「${row.company_name}」吗？已被店铺引用时将无法删除。`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  try {
    await deleteCompany(row.id)
    ElMessage.success('删除成功')
    await loadCompanies()
  } catch (err: any) {
    // 后端 409 会带上引用该主体的店铺名单，直接展示给用户
    const detail = err?.response?.data?.detail
    ElMessage.error(typeof detail === 'string' ? detail : '删除失败，请稍后重试')
  }
}

onMounted(() => {
  loadCompanies()
  loadAllAddresses()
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

.pdf-extra-collapse {
  margin-top: 8px;
  --el-collapse-border-color: var(--el-border-color-lighter);
}

.pdf-extra-title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-weight: 500;
}

.pdf-hash {
  display: block;
  color: var(--el-text-color-secondary);
  font-size: 12px;
  line-height: 18px;
}

/* ---- 左右布局：注册地区侧边栏 + 列表（与货盘产品页一致） ---- */
.company-layout {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.region-card {
  width: 210px;
  flex-shrink: 0;
}

.region-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 500;
}

.region-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 10px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
}

.region-item:hover {
  background: var(--el-fill-color-light);
}

.region-item--active {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-weight: 500;
}

.region-item--sub {
  padding-left: 22px;
  font-weight: 400;
}

.region-count {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color);
  border-radius: 9px;
  padding: 1px 7px;
  min-width: 22px;
  text-align: center;
}

.region-item--active .region-count {
  background: #fff;
  color: var(--el-color-primary);
}

.region-tip {
  margin-top: 10px;
  padding: 8px 10px;
  border-radius: 4px;
  background: var(--el-fill-color-light);
  font-size: 11px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

.list-card {
  flex: 1;
  min-width: 0;
}

/* ---- 2400px 弹窗：表单多列栅格，避免单列被拉成两米长 ---- */
.company-form {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0 18px;
  align-items: start;
}

.company-form > .el-form-item {
  min-width: 0;
}

.company-form > .pdf-extra-collapse {
  grid-column: 1 / -1;
  margin-top: 8px;
}

/* 折叠内容在子组件内部，用 :deep 穿透 scoped */
.company-form :deep(.el-collapse-item__content) {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0 18px;
  align-items: start;
}

.company-form :deep(.el-collapse-item__content > .el-form-item) {
  min-width: 0;
}

.company-form :deep(.el-collapse-item__content > .el-form-item:last-child) {
  grid-column: 1 / -1;
}

.dialog-foot-hint {
  margin-right: auto;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.addr-subtable { margin-top: 4px; border-top: 1px solid var(--el-border-color-lighter); padding-top: 14px; }
.addr-subtable__bar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.addr-subtable__title { font-size: 14px; font-weight: 600; }
.addr-subtable__title small { font-size: 11px; color: var(--el-text-color-secondary); font-weight: 400; margin-left: 8px; }
.addr-subtable__foot { margin-top: 8px; font-size: 12px; color: var(--el-text-color-secondary); }
.addr-detail { white-space: normal; line-height: 1.5; }
.addr-default-flag { color: #f5a623; font-weight: 600; }
.addr-add-note { font-size: 12px; color: var(--el-color-primary); background: var(--el-color-primary-light-9); border-left: 3px solid var(--el-color-primary); padding: 8px 10px; margin-bottom: 14px; line-height: 1.6; }
.addr-pick-trigger :deep(.el-input__inner) { cursor: pointer; background: var(--el-color-primary-light-9); color: var(--el-color-primary); }
.addr-form-hint { font-size: 11px; color: var(--el-text-color-secondary); margin-left: 10px; }
.addr-radio { display: inline-block; width: 16px; height: 16px; border: 1px solid #dcdfe6; border-radius: 50%; position: relative; }
.addr-radio.on { border-color: var(--el-color-primary); }
.addr-radio.on::after { content: ''; position: absolute; width: 8px; height: 8px; border-radius: 50%; background: var(--el-color-primary); top: 3px; left: 3px; }
.addr-pick-tip { float: left; color: var(--el-text-color-secondary); line-height: 32px; }

@media (max-width: 1800px) {
  .company-form,
  .company-form :deep(.el-collapse-item__content) {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 1300px) {
  .company-form,
  .company-form :deep(.el-collapse-item__content) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 820px) {
  .company-layout {
    flex-direction: column;
  }
  .region-card {
    width: 100%;
  }
  .company-form,
  .company-form :deep(.el-collapse-item__content) {
    grid-template-columns: 1fr;
  }
}
</style>
