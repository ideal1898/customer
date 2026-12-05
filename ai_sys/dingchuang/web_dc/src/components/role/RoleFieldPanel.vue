<template>
  <div class="panel">
    <div class="panel__toolbar">
      <el-button type="primary" :loading="saving" :disabled="!fields.length" @click="handleSave">
        保存
      </el-button>
      <el-button :disabled="!fields.length" @click="handleReset">重置</el-button>
      <span class="panel__hint">控制该角色可见的业务字段</span>

    </div>

    <el-empty
      v-if="!loading && !fields.length"
      description="暂未启用字段级权限控制"
      :image-size="90"
    />

    <div v-else class="panel__body">
      <el-table v-loading="loading" :data="fields" border stripe height="100%">
      <el-table-column prop="name" label="字段" min-width="180">
        <template #default="{ row }">
          <span>{{ row.name }}</span>
          <span class="field-code">{{ row.code }}</span>
        </template>
      </el-table-column>
      <el-table-column label="模块" width="160">
        <template #default="{ row }">{{ row.module_name || '—' }}</template>
      </el-table-column>
      <el-table-column label="可看" width="120" align="center">
        <template #default="{ row }">
          <el-radio :model-value="scopes[row.id]" label="visible" @change="setScope(row.id, 'visible')">
            可看
          </el-radio>
        </template>
      </el-table-column>
      <el-table-column label="不可看" width="120" align="center">
        <template #default="{ row }">
          <el-radio :model-value="scopes[row.id]" label="hidden" @change="setScope(row.id, 'hidden')">
            不可看
          </el-radio>
        </template>
      </el-table-column>
      <el-table-column label="仅本人可见" width="130" align="center">
        <template #default="{ row }">
          <el-radio :model-value="scopes[row.id]" label="own" @change="setScope(row.id, 'own')">
            仅本人可见
          </el-radio>
        </template>
      </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listFieldDefinitions,
  listRoleFieldPolicies,
  saveRoleFieldPolicies,
  type FieldDefinitionItem,
  type RoleItem,
} from '@/api/role'

const props = defineProps<{ role: RoleItem }>()

const loading = ref(false)
const saving = ref(false)
const fields = ref<FieldDefinitionItem[]>([])
/** field_id → visible / hidden / own */
const scopes = reactive<Record<number, string>>({})

async function load() {
  loading.value = true
  try {
    const [defs, policies] = await Promise.all([
      listFieldDefinitions(),
      listRoleFieldPolicies(props.role.id),
    ])
    fields.value = defs
    for (const key of Object.keys(scopes)) delete scopes[Number(key)]
    // 默认全部可看
    defs.forEach((f) => (scopes[f.id] = 'visible'))
    policies.forEach((p) => (scopes[p.field_id] = p.scope))
  } finally {
    loading.value = false
  }
}

function setScope(fieldId: number, scope: string) {
  scopes[fieldId] = scope
}

function handleReset() {
  fields.value.forEach((f) => (scopes[f.id] = 'visible'))
}

async function handleSave() {
  saving.value = true
  try {
    await saveRoleFieldPolicies(
      props.role.id,
      fields.value.map((f) => ({ field_id: f.id, scope: (scopes[f.id] || 'visible') as any })),
    )
    ElMessage.success('字段权限已保存')
    await load()
  } finally {
    saving.value = false
  }
}

watch(() => props.role.id, load)
onMounted(load)
</script>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.panel__toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  flex-shrink: 0;
}

.field-table {
  flex: 1;
  min-height: 0;
}

.panel__body {
  flex: 1;
  min-height: 0;
}

.panel__hint {
  color: #909399;
  font-size: 12px;
}

.field-code {
  color: #c0c4cc;
  font-size: 12px;
  margin-left: 8px;
}
</style>
