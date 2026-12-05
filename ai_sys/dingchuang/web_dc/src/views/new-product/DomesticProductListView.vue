<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">产品库（国内货源）</span>
        <div class="card-header__actions">
          <el-tree-select
            v-model="filterProject"
            :data="projectOptions"
            placeholder="全部项目"
            clearable
            check-strictly
            :render-after-expand="false"
            style="width: 190px"
            @change="load"
          />
          <el-select
            v-model="filterStatus"
            placeholder="全部状态"
            clearable
            style="width: 120px"
            @change="load"
          >
            <el-option
              v-for="item in statusOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-input
            v-model="supplierName"
            placeholder="供应商"
            clearable
            style="width: 140px"
            @keyup.enter="load"
            @clear="load"
          />
          <el-input
            v-model="keyword"
            placeholder="产品名称 / 规格"
            clearable
            style="width: 180px"
            @keyup.enter="load"
            @clear="load"
          />
          <el-button @click="load">查询</el-button>
          <el-button type="primary" @click="openCreate">新增产品</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="rows" row-key="id" stripe border>
      <el-table-column label="图片" width="76" align="center">
        <template #default="{ row }">
          <el-image
            v-if="row.image_url"
            :src="row.image_url"
            :preview-src-list="[row.image_url]"
            preview-teleported
            fit="cover"
            style="width: 48px; height: 48px; border-radius: 4px"
          />
          <span v-else class="muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="产品名称" min-width="180">
        <template #default="{ row }">
          <div>{{ row.name }}</div>
          <div v-if="row.spec" class="muted">{{ row.spec }}</div>
        </template>
      </el-table-column>
      <el-table-column label="单产品尺寸(cm)" width="160">
        <template #default="{ row }">{{ row.size_text || '—' }}</template>
      </el-table-column>
      <el-table-column label="单件重量(g)" width="120" align="right">
        <template #default="{ row }">
          {{ row.weight_g === null || row.weight_g === undefined ? '—' : `${row.weight_g} g` }}
        </template>
      </el-table-column>
      <el-table-column label="采购价" width="110" align="right">
        <template #default="{ row }">
          <span class="price">¥{{ row.price }}</span>
        </template>
      </el-table-column>
      <el-table-column label="起订量" width="90" align="right">
        <template #default="{ row }">{{ row.moq ?? '—' }}</template>
      </el-table-column>
      <el-table-column label="供应商" min-width="170">
        <template #default="{ row }">
          <div class="supplier-line">
            <el-tag
              v-if="row.platform_label"
              size="small"
              effect="plain"
              :title="row.source_item_id || ''"
            >{{ row.platform_label }}</el-tag>
            <span>{{ row.supplier_name || '—' }}</span>
          </div>
          <a
            v-if="row.supplier_url"
            :href="row.supplier_url"
            target="_blank"
            rel="noopener"
            class="link"
          >{{ row.source_item_id ? `查看商品 ${row.source_item_id}` : '查看商品链接' }}</a>
        </template>
      </el-table-column>
      <el-table-column label="项目" min-width="130">
        <template #default="{ row }">{{ row.project_name || '未归档' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusTag(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="130" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog
      v-model="dialogVisible"
      :title="editing ? '编辑国内产品' : '新增国内产品'"
      width="720px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-divider content-position="left">基本信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="产品名称" prop="name">
              <el-input v-model="form.name" placeholder="如：折叠收纳箱 60L" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="规格/型号">
              <el-input v-model="form.spec" placeholder="选填，如：60L 灰色" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="所属项目">
              <el-tree-select
                v-model="form.project_id"
                :data="projectOptions"
                clearable
                check-strictly
                :render-after-expand="false"
                placeholder="选择项目（建议选子级）"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-select v-model="form.status" style="width: 100%">
                <el-option
                  v-for="item in statusOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">单产品尺寸 (cm) 与单件重量 (g)</el-divider>
        <el-row :gutter="12">
          <el-col :span="6">
            <el-form-item label="长" label-width="70px">
              <el-input-number v-model="form.length_cm" :min="0" :precision="1" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="宽" label-width="70px">
              <el-input-number v-model="form.width_cm" :min="0" :precision="1" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="高" label-width="70px">
              <el-input-number v-model="form.height_cm" :min="0" :precision="1" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="重量(g)" label-width="70px">
              <el-input-number v-model="form.weight_g" :min="0" :precision="0" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <div class="form-tip">填单件产品的长宽高与重量（单位：cm / g）；请勿填外箱或包装尺寸，填后列表自动显示为「长×宽×高 cm」。</div>

        <el-divider content-position="left">价格与供应</el-divider>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="采购价 (元)">
              <el-input-number v-model="form.price" :min="0" :precision="2" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="起订量">
              <el-input-number v-model="form.moq" :min="0" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="联系方式">
              <el-input v-model="form.supplier_contact" placeholder="电话 / 微信" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="供应商">
              <el-input v-model="form.supplier_name" placeholder="如：义乌XX日用品厂" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="图片地址">
              <el-input v-model="form.image_url" placeholder="选填，图片 URL" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="商品链接">
          <div class="source-field">
            <el-input
              v-model="form.supplier_url"
              placeholder="粘贴 1688 / 京东 / 淘宝 商品链接，或整段分享文案"
              clearable
              @paste="onSourcePaste"
              @blur="parseSource"
              @clear="resetSourceState"
            >
              <template #append>
                <el-button :loading="sourceParsing" @click="parseSource">解析</el-button>
              </template>
            </el-input>
            <div v-if="sourceState.text" class="source-hint" :class="`source-hint--${sourceState.type}`">
              {{ sourceState.text }}
            </div>
          </div>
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
  </el-card>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  buildProjectTreeOptions,
  createDomesticProduct,
  deleteDomesticProduct,
  listDomesticProducts,
  listProjects,
  parseDomesticSource,
  updateDomesticProduct,
  DOMESTIC_STATUS_LABELS,
  DOMESTIC_STATUS_TAG,
  isParentProject,
  type DomesticProduct,
  type DomesticStatus,
  type Project,
} from '@/api/newProduct'

const loading = ref(false)
const saving = ref(false)
const rows = ref<DomesticProduct[]>([])
const projects = ref<Project[]>([])
const keyword = ref('')
const supplierName = ref('')
const filterProject = ref<number | ''>('')
const projectOptions = computed(() => buildProjectTreeOptions(projects.value))
const filterStatus = ref<DomesticStatus | ''>('')

const statusOptions = (Object.keys(DOMESTIC_STATUS_LABELS) as DomesticStatus[]).map((value) => ({
  value,
  label: DOMESTIC_STATUS_LABELS[value],
}))

const dialogVisible = ref(false)
const editing = ref<DomesticProduct | null>(null)
const formRef = ref<FormInstance>()
const form = reactive({
  name: '',
  spec: '',
  project_id: null as number | null,
  status: 'candidate' as DomesticStatus,
  length_cm: undefined as number | undefined,
  width_cm: undefined as number | undefined,
  height_cm: undefined as number | undefined,
  weight_g: undefined as number | undefined,
  price: 0,
  moq: undefined as number | undefined,
  supplier_name: '',
  supplier_url: '',
  supplier_contact: '',
  image_url: '',
  remark: '',
})
const rules: FormRules = {
  name: [{ required: true, message: '请输入产品名称', trigger: 'blur' }],
}

// --- 商品链接解析 -------------------------------------------------------

const sourceParsing = ref(false)
// 链接已被别的货源占用：拦住保存，避免录重复
const sourceBlocked = ref(false)
const sourceState = reactive<{ type: 'ok' | 'info' | 'warn' | 'error'; text: string }>({
  type: 'info',
  text: '',
})
// 已经解析过的内容，避免 blur 重复请求
let lastParsedText = ''
// 正在进行的解析请求，点确定时需要等它跑完再保存
let parseTask: Promise<void> | null = null

function resetSourceState() {
  sourceState.type = 'info'
  sourceState.text = ''
  sourceBlocked.value = false
  lastParsedText = ''
  parseTask = null
}

/** 粘贴后自动解析：唯一值能取到就直接提示，取不到只提示不阻塞填写 */
async function parseSource() {
  const task = runParse()
  parseTask = task
  try {
    await task
  } finally {
    if (parseTask === task) parseTask = null
  }
}

async function runParse() {
  const text = (form.supplier_url || '').trim()
  if (!text) {
    resetSourceState()
    return
  }
  if (text === lastParsedText) return
  lastParsedText = text
  sourceParsing.value = true
  sourceBlocked.value = false
  try {
    const res = await parseDomesticSource(text, editing.value?.id)
    if (res.occupied_by_id) {
      sourceBlocked.value = true
      sourceState.type = 'error'
      sourceState.text = `该链接已属于货源「${res.occupied_by_name || res.occupied_by_id}」，不能重复录入`
      return
    }
    if (res.supported && res.item_id) {
      sourceState.type = 'ok'
      sourceState.text = `已识别 ${res.platform_label} · ${res.item_id}`
      return
    }
    sourceState.type = 'warn'
    sourceState.text = res.message || `${res.platform_label} 暂不支持自动解析，已保留原始链接`
  } catch {
    // 解析失败不阻塞保存，链接照样存下来
    lastParsedText = ''
    sourceState.type = 'error'
    sourceState.text = '链接解析失败，可先保存，稍后人工核对'
  } finally {
    sourceParsing.value = false
  }
}

function onSourcePaste() {
  // 等粘贴内容回填到 v-model 之后再解析
  nextTick(() => setTimeout(parseSource, 0))
}

function statusLabel(value: string) {
  return DOMESTIC_STATUS_LABELS[value as DomesticStatus] || value
}

function statusTag(value: string) {
  return DOMESTIC_STATUS_TAG[value as DomesticStatus] || 'info'
}

function toNumber(value: number | string | null | undefined) {
  if (value === null || value === undefined || value === '') return undefined
  return Number(value)
}

async function loadProjects() {
  projects.value = await listProjects()
}

async function load() {
  loading.value = true
  try {
    rows.value = await listDomesticProducts({
      project_id: filterProject.value || undefined,
      // 货源链接本身全局唯一，带出子级不需要去重
      include_children: isParentProject(projects.value, filterProject.value) || undefined,
      keyword: keyword.value || undefined,
      supplier_name: supplierName.value || undefined,
      status: filterStatus.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  Object.assign(form, {
    name: '',
    spec: '',
    project_id: filterProject.value || null,
    status: 'candidate',
    length_cm: undefined,
    width_cm: undefined,
    height_cm: undefined,
    weight_g: undefined,
    price: 0,
    moq: undefined,
    supplier_name: '',
    supplier_url: '',
    supplier_contact: '',
    image_url: '',
    remark: '',
  })
  resetSourceState()
  dialogVisible.value = true
}

function openEdit(row: DomesticProduct) {
  editing.value = row
  Object.assign(form, {
    name: row.name,
    spec: row.spec || '',
    project_id: row.project_id ?? null,
    status: row.status,
    length_cm: toNumber(row.length_cm),
    width_cm: toNumber(row.width_cm),
    height_cm: toNumber(row.height_cm),
    weight_g: toNumber(row.weight_g),
    price: Number(row.price) || 0,
    moq: row.moq ?? undefined,
    supplier_name: row.supplier_name || '',
    supplier_url: row.supplier_url || '',
    supplier_contact: row.supplier_contact || '',
    image_url: row.image_url || '',
    remark: row.remark || '',
  })
  resetSourceState()
  if (row.supplier_url) {
    // 已解析过的链接直接回显结果，标住避免重复请求
    lastParsedText = row.supplier_url
    if (row.source_item_id) {
      sourceState.type = 'ok'
      sourceState.text = `已识别 ${row.platform_label || row.source_platform} · ${row.source_item_id}`
    }
  }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  // 直接点确定时可能还没触发过解析：先等正在跑的解析完成，没跑过则补跑一次
  const url = (form.supplier_url || '').trim()
  if (url) {
    if (parseTask) await parseTask
    if (url !== lastParsedText) await parseSource()
  }
  if (sourceBlocked.value) {
    ElMessage.warning('商品链接与已有货源重复，请先处理提示里的冲突')
    return
  }

  saving.value = true
  try {
    const data = {
      name: form.name,
      spec: form.spec || null,
      project_id: form.project_id || null,
      status: form.status,
      length_cm: form.length_cm ?? null,
      width_cm: form.width_cm ?? null,
      height_cm: form.height_cm ?? null,
      weight_g: form.weight_g ?? null,
      price: form.price || 0,
      moq: form.moq ?? null,
      supplier_name: form.supplier_name || null,
      supplier_url: form.supplier_url || null,
      supplier_contact: form.supplier_contact || null,
      image_url: form.image_url || null,
      remark: form.remark || null,
    }
    if (editing.value) {
      await updateDomesticProduct(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createDomesticProduct(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await load()
  } catch {
    // 错误提示由请求拦截器统一弹出（含链接重复的 409）
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: DomesticProduct) {
  try {
    await ElMessageBox.confirm(`确定删除产品「${row.name}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteDomesticProduct(row.id)
  ElMessage.success('删除成功')
  await load()
}

onMounted(async () => {
  await loadProjects()
  await load()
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
  font-size: 12px;
}

.price {
  color: #f56c6c;
  font-weight: 500;
}

.link {
  color: #409eff;
  font-size: 12px;
  text-decoration: none;
}

.link:hover {
  text-decoration: underline;
}

.supplier-line {
  display: flex;
  align-items: center;
  gap: 6px;
}

.source-field {
  width: 100%;
}

.source-hint {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
}

.source-hint--ok {
  color: #67c23a;
}

.source-hint--info {
  color: #909399;
}

.source-hint--warn {
  color: #e6a23c;
}

.source-hint--error {
  color: #f56c6c;
}

.form-tip {
  margin: -8px 0 12px 100px;
  color: #909399;
  font-size: 12px;
}
</style>
