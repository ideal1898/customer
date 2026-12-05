<template>
  <div class="page">
    <el-card shadow="never">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          placeholder="搜索编码 / 名称"
          clearable
          style="width: 220px"
          @keyup.enter="load"
          @clear="load"
        />
        <el-select v-model="typeFlag" placeholder="业务类型" clearable style="width: 140px" @change="load">
          <el-option label="普通" value="general" />
          <el-option label="模具" value="mold" />
          <el-option label="样品" value="sample" />
          <el-option label="货盘" value="hp" />
        </el-select>
        <el-button type="primary" @click="load">查询</el-button>
        <div class="toolbar__spacer" />
        <el-button type="primary" @click="openDialog()">新增供应商</el-button>
      </div>

      <el-table v-loading="loading" :data="rows" border stripe>
        <el-table-column prop="code" label="编码" width="120" />
        <el-table-column prop="name" label="名称" min-width="160" />
        <el-table-column label="业务类型" width="160">
          <template #default="{ row }">
            <el-tag v-if="row.types.includes('general')" size="small">普通</el-tag>
            <el-tag v-if="row.types.includes('mold')" size="small" type="warning">模具</el-tag>
            <el-tag v-if="row.types.includes('sample')" size="small" type="success">样品</el-tag>
            <el-tag v-if="row.types.includes('hp')" size="small" type="info">货盘</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="contact_person" label="联系人" width="100" />
        <el-table-column prop="phone" label="电话" width="130" />
        <el-table-column prop="settle_type" label="结算方式" width="100" />
        <el-table-column prop="payment_days" label="账期(天)" width="90" />
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button link :type="row.is_active ? 'warning' : 'success'" @click="toggleActive(row)">
              {{ row.is_active ? '停用' : '启用' }}
            </el-button>
            <el-popconfirm title="确认删除该供应商？" @confirm="remove(row)">
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑供应商' : '新增供应商'" width="560px">
      <el-form :model="form" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="编码">
              <el-input v-model="form.code" disabled :placeholder="form.id ? '' : '保存时自动生成'" />
              <div v-if="!form.id" class="form-tip">保存时自动生成 SUP + 5 位流水（如 SUP00001），无需填写</div>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="名称" required>
              <el-input v-model="form.name" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="业务类型">
          <el-checkbox-group v-model="form.typeList">
            <el-checkbox value="general">普通</el-checkbox>
            <el-checkbox value="mold">模具</el-checkbox>
            <el-checkbox value="sample">样品</el-checkbox>
            <el-checkbox value="hp">货盘</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="联系人"><el-input v-model="form.contact_person" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="电话"><el-input v-model="form.phone" /></el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="税号"><el-input v-model="form.tax_no" /></el-form-item>
        <el-form-item label="地址"><el-input v-model="form.address" /></el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="结算方式">
              <el-select v-model="form.settle_type" clearable style="width: 100%">
                <el-option label="月结" value="月结" />
                <el-option label="票到" value="票到" />
                <el-option label="款到" value="款到" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="账期(天)">
              <el-input-number v-model="form.payment_days" :min="0" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item v-if="form.typeList.includes('hp')" label="PDF 导入规则">
          <div class="pdf-rules">
            <el-select
              v-model="selectedRules"
              multiple
              collapse-tags
              collapse-tags-tooltip
              clearable
              placeholder="下拉选择该供应商适用的解析规则"
              style="width: 100%"
            >
              <el-option
                v-for="r in ruleOptions"
                :key="r.rule_key"
                :label="r.rule_name"
                :value="r.rule_key"
                :disabled="isRuleOccupied(r)"
              >
                <span>{{ r.rule_name }}</span>
                <span v-if="isRuleOccupied(r)" class="pdf-rule-occupied">已被「{{ r.bound_supplier_name }}」占用</span>
                <span v-else class="pdf-rule-desc" style="float: right">{{ r.fingerprint_desc }}</span>
              </el-option>
            </el-select>
            <div class="form-tip" style="margin-top: 6px">
              下拉选择即可，选择顺序即匹配优先级；路径（系列 / 采购价 / 运费 / 颜色编码）自动识别，无需填写。
              一条规则只能由一家供应商使用，已被其他供应商占用的规则不可选。未选规则的供应商在 PDF 导入时会被阻断。
            </div>
          </div>
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="form.remark" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  createSupplier,
  deleteSupplier,
  listSuppliers,
  updateSupplier,
  type Supplier,
} from '@/api/purchase'
import {
  listPdfRuleOptions,
  listPdfRules,
  savePdfRules,
  type PdfRuleOption,
} from '@/api/productHp'

// 规则独占：被别的供应商占用则不可选（编辑自己时自己占用的仍可选）
function isRuleOccupied(r: PdfRuleOption): boolean {
  return !!r.bound_supplier_id && r.bound_supplier_id !== form.id
}

const loading = ref(false)
const saving = ref(false)
const rows = ref<Supplier[]>([])
const keyword = ref('')
const typeFlag = ref('')
const dialogVisible = ref(false)
const ruleOptions = ref<PdfRuleOption[]>([])
// 下拉选中的 rule_key 数组；顺序即匹配优先级
const selectedRules = ref<string[]>([])

const form = reactive({
  id: 0,
  code: '',
  name: '',
  typeList: ['general'] as string[],
  contact_person: '',
  phone: '',
  tax_no: '',
  address: '',
  settle_type: '',
  payment_days: undefined as number | undefined,
  remark: '',
})

async function load() {
  loading.value = true
  try {
    rows.value = await listSuppliers({ keyword: keyword.value || undefined, type_flag: typeFlag.value || undefined })
  } finally {
    loading.value = false
  }
}

async function openDialog(row?: Supplier) {
  if (row) {
    Object.assign(form, {
      id: row.id,
      code: row.code,
      name: row.name,
      typeList: row.types.split(',').filter(Boolean),
      contact_person: row.contact_person ?? '',
      phone: row.phone ?? '',
      tax_no: row.tax_no ?? '',
      address: row.address ?? '',
      settle_type: row.settle_type ?? '',
      payment_days: row.payment_days ?? undefined,
      remark: row.remark ?? '',
    })
  } else {
    Object.assign(form, {
      id: 0, code: '', name: '', typeList: ['general'], contact_person: '', phone: '',
      tax_no: '', address: '', settle_type: '', payment_days: undefined, remark: '',
    })
  }
  // 加载规则库 + 该供应商已绑定规则（仅编辑态），按 priority 还原下拉勾选顺序
  selectedRules.value = []
  try {
    if (!ruleOptions.value.length) ruleOptions.value = await listPdfRuleOptions()
    if (row) {
      const bound = await listPdfRules(row.id)
      selectedRules.value = bound
        .filter(b => b.is_active !== false)
        .slice()
        .sort((a, b) => a.priority - b.priority)
        .map(b => b.rule_key)
    }
  } catch { /* 规则库读取失败不阻断供应商编辑 */ }
  dialogVisible.value = true
}

async function save() {
  if (!form.name) {
    ElMessage.warning('请填写供应商名称')
    return
  }
  saving.value = true
  try {
    const payload = {
      name: form.name,
      types: form.typeList.join(',') || 'general',
      contact_person: form.contact_person || null,
      phone: form.phone || null,
      tax_no: form.tax_no || null,
      address: form.address || null,
      settle_type: form.settle_type || null,
      payment_days: form.payment_days ?? null,
      remark: form.remark || null,
    }
    let supplierId = form.id
    if (form.id) await updateSupplier(form.id, payload)
    else {
      const created = await createSupplier(payload)
      supplierId = (created as Supplier)?.id ?? 0
    }
    // 回写 PDF 规则绑定（仅货盘类型；先删后插由后端整单处理，顺序即优先级）
    if (form.typeList.includes('hp') && supplierId) {
      await savePdfRules(supplierId, selectedRules.value.map(key => {
        const opt = ruleOptions.value.find(o => o.rule_key === key)
        return { rule_key: key, rule_name: opt?.rule_name ?? key }
      }))
    }
    ElMessage.success('保存成功')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function toggleActive(row: Supplier) {
  await updateSupplier(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  load()
}

async function remove(row: Supplier) {
  await deleteSupplier(row.id)
  ElMessage.success('已删除')
  load()
}

onMounted(load)
</script>

<style scoped>
.toolbar {
  display: flex;
  gap: 10px;
  margin-bottom: 14px;
}
.toolbar__spacer {
  flex: 1;
}
.form-tip {
  font-size: 12px;
  color: #909399;
  line-height: 1.4;
  padding-top: 2px;
}
.pdf-rules { width: 100%; }
.pdf-rule-occupied {
  font-size: 11px;
  color: #e6a23c;
  float: right;
}
.pdf-rule-desc {
  flex: 1;
  font-size: 11px;
  color: #909399;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
