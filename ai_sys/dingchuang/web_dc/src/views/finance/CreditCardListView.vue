<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">信用卡信息</span>
        <div class="card-header__actions">
          <el-input
            v-model="keyword"
            placeholder="卡号 / 银行名称 / 卡简称 / 持卡人"
            clearable
            style="width: 260px"
          />
          <el-button type="primary" @click="openCreate">新建信用卡</el-button>
        </div>
      </div>
    </template>

    <el-table v-loading="loading" :data="filtered" stripe border>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column label="信用卡卡号" min-width="190" show-overflow-tooltip>
        <template #default="{ row }">{{ row.card_no || '—' }}</template>
      </el-table-column>
      <el-table-column label="银行名称" min-width="170" show-overflow-tooltip>
        <template #default="{ row }">{{ row.bank_name || '—' }}</template>
      </el-table-column>
      <el-table-column prop="card_name" label="卡简称" min-width="150" />
      <el-table-column label="持卡人" min-width="160" show-overflow-tooltip>
        <template #default="{ row }">{{ row.owner_entity || '—' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="备注" min-width="130" show-overflow-tooltip>
        <template #default="{ row }">{{ row.remark || '—' }}</template>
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
      :title="editing ? '编辑信用卡' : '新建信用卡'"
      width="480px"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="信用卡卡号" prop="card_no">
          <el-input v-model="form.card_no" placeholder="手工填写，如 5324 2210 0000 1234" />
        </el-form-item>
        <el-form-item label="银行名称" prop="bank_name">
          <el-input v-model="form.bank_name" placeholder="手工填写，如 中国银行深圳分行" />
        </el-form-item>
        <el-form-item label="卡简称" prop="card_name">
          <el-input v-model="form.card_name" placeholder="手工填写，如 中行-美元卡" />
        </el-form-item>
        <el-form-item label="持卡人" prop="owner_entity">
          <el-input v-model="form.owner_entity" placeholder="手工填写持卡人姓名" />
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
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  createCreditCard,
  deleteCreditCard,
  listCreditCards,
  updateCreditCard,
  type CreditCard,
} from '@/api/finance'

const loading = ref(false)
const saving = ref(false)
const cards = ref<CreditCard[]>([])
const keyword = ref('')
const dialogVisible = ref(false)
const editing = ref<CreditCard | null>(null)
const formRef = ref<FormInstance>()

const form = ref({
  card_name: '',
  bank_name: '',
  card_no: '',
  owner_entity: '',
  remark: '',
})

const rules: FormRules = {
  card_name: [{ required: true, message: '请填写卡简称', trigger: 'blur' }],
}

// 信用卡列表接口暂不支持服务端关键字过滤，数据量小，前端本地过滤
const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return cards.value
  return cards.value.filter((row) =>
    [row.card_no, row.bank_name, row.card_name, row.owner_entity]
      .filter((value): value is string => Boolean(value))
      .some((value) => value.toLowerCase().includes(kw)),
  )
})

async function loadCards() {
  loading.value = true
  try {
    cards.value = await listCreditCards()
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = { card_name: '', bank_name: '', card_no: '', owner_entity: '', remark: '' }
  dialogVisible.value = true
}

function openEdit(row: CreditCard) {
  editing.value = row
  form.value = {
    card_name: row.card_name,
    bank_name: row.bank_name || '',
    card_no: row.card_no || '',
    owner_entity: row.owner_entity || '',
    remark: row.remark || '',
  }
  dialogVisible.value = true
}

async function handleSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const data = {
    card_name: form.value.card_name.trim(),
    bank_name: form.value.bank_name.trim() || null,
    card_no: form.value.card_no.trim() || null,
    // 信用卡持有主体固定为个人（持卡人姓名），不提供公司下拉
    account_nature: 'personal' as const,
    owner_entity: form.value.owner_entity.trim() || null,
    remark: form.value.remark.trim() || null,
  }

  saving.value = true
  try {
    if (editing.value) {
      await updateCreditCard(editing.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createCreditCard(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    await loadCards()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: CreditCard) {
  await updateCreditCard(row.id, { is_active: !row.is_active })
  ElMessage.success(row.is_active ? '已停用' : '已启用')
  await loadCards()
}

async function handleDelete(row: CreditCard) {
  try {
    await ElMessageBox.confirm(
      `确定删除信用卡「${row.card_name}」吗？删除后不可恢复。`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await deleteCreditCard(row.id)
  ElMessage.success('删除成功')
  await loadCards()
}

onMounted(loadCards)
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
</style>
