<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ADDRESS_COUNTRY_LABELS,
  createAddress,
  deleteAddress,
  listAddresses,
  updateAddress,
  type AddressCountry,
  type BasicAddress,
  type BasicAddressPayload,
} from '@/api/address'
import AddressMatchDialog from '@/components/AddressMatchDialog.vue'
import { listServiceProviders, type ServiceProvider } from '@/api/serviceProvider'

const loading = ref(false)
const addresses = ref<BasicAddress[]>([])
const serviceProviders = ref<ServiceProvider[]>([])
const keyword = ref('')
const dialogVisible = ref(false)
const matchVisible = ref(false)
const dialogMode = ref<'create' | 'edit' | 'copy'>('create')
const editingId = ref<number | null>(null)
const formRef = ref()

// 侧边栏层级：服务商 → 国家 → 城市 → 地区（叶子=地址简称）
const UNFILLED = '未填写'
const expanded = reactive<Record<string, boolean>>({})
const selectedPath = ref<{ agent?: string; country?: string; city?: string; district?: string }>({})

const form = reactive<BasicAddressPayload>({
  address_short: '',
  agent: '',
  service_provider_id: null,
  country: 'mainland',
  city: '',
  district: '',
  address1: '',
  address2: '',
  address1_en: '',
  address2_en: '',
})

const fv = (v: string | null | undefined) => (v ? v : UNFILLED)
// 服务商展示名：优先后端 JOIN 带出的名称，回退到旧的 agent 文本
const spName = (a: BasicAddress) => a.service_provider_name || a.agent || ''

interface TreeNode {
  key: string
  label: string
  count: number
  children: TreeNode[]
}
const tree = computed<TreeNode[]>(() => {
  const root = new Map<string, TreeNode>()
  const ensure = (map: Map<string, TreeNode>, key: string, label: string): TreeNode => {
    let n = map.get(key)
    if (!n) {
      n = { key, label, count: 0, children: [] }
      map.set(key, n)
    }
    n.count++
    return n
  }
  const childMap = (n: TreeNode) => new Map(n.children.map((c) => [c.key, c]))
  for (const a of addresses.value) {
    const aNode = ensure(root, 'agent:' + fv(spName(a)), fv(spName(a)))
    const cMap = childMap(aNode)
    const cNode = ensure(cMap, 'country:' + a.country, ADDRESS_COUNTRY_LABELS[a.country] || a.country)
    aNode.children = [...cMap.values()]
    const cityMap = childMap(cNode)
    const cityNode = ensure(cityMap, 'city:' + fv(a.city), fv(a.city))
    cNode.children = [...cityMap.values()]
    const dMap = childMap(cityNode)
    ensure(dMap, 'district:' + fv(a.district), fv(a.district))
    cityNode.children = [...dMap.values()]
  }
  return [...root.values()].sort((a, b) =>
    a.label === UNFILLED ? 1 : b.label === UNFILLED ? -1 : a.label.localeCompare(b.label),
  )
})

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return addresses.value.filter((a) => {
    const { agent, country, city, district } = selectedPath.value
    if (agent && fv(spName(a)) !== agent) return false
    if (country && a.country !== country) return false
    if (city && fv(a.city) !== city) return false
    if (district && fv(a.district) !== district) return false
    if (!kw) return true
    return [
      a.address_short, spName(a), a.city, a.district,
      a.address1, a.address2, a.address1_en, a.address2_en,
    ].join(' ').toLowerCase().includes(kw)
  })
})

const load = async () => {
  loading.value = true
  try {
    const [addrs, providers] = await Promise.all([
      listAddresses({ limit: 1000 }),
      listServiceProviders({ is_active: true }),
    ])
    addresses.value = addrs
    // 只保留「地址服务商」类型，供表单下拉选择
    serviceProviders.value = (providers || []).filter((p) =>
      (p.types || '').split(',').includes('地址服务商'),
    )
  } finally {
    loading.value = false
  }
}

const selectNode = (level: 'agent' | 'country' | 'city' | 'district', key: string) => {
  // key 形如 'country:mainland' / 'agent:xxx'，取冒号后的原值
  const raw = key.slice(key.indexOf(':') + 1)
  const next = { ...selectedPath.value }
  next[level] = next[level] === raw ? undefined : raw
  // 选父级时清空子级
  const order = ['agent', 'country', 'city', 'district']
  const idx = order.indexOf(level)
  for (let i = idx + 1; i < order.length; i++) {
    ;(next as Record<string, string | undefined>)[order[i]] = undefined
  }
  selectedPath.value = next
}

const resetFilter = () => { selectedPath.value = {}; keyword.value = '' }

const openCreate = () => {
  dialogMode.value = 'create'
  editingId.value = null
  Object.assign(form, {
    address_short: '', agent: '', service_provider_id: null, country: 'mainland', city: '', district: '',
    address1: '', address2: '', address1_en: '', address2_en: '',
  })
  dialogVisible.value = true
}
const openEdit = (row: BasicAddress) => {
  dialogMode.value = 'edit'
  editingId.value = row.id
  Object.assign(form, {
    address_short: row.address_short, agent: row.agent || '', service_provider_id: row.service_provider_id ?? null, country: row.country,
    city: row.city || '', district: row.district || '', address1: row.address1 || '',
    address2: row.address2 || '', address1_en: row.address1_en || '', address2_en: row.address2_en || '',
  })
  dialogVisible.value = true
}
const openCopy = (row: BasicAddress) => {
  dialogMode.value = 'copy'
  editingId.value = null
  Object.assign(form, {
    address_short: row.address_short + '(副本)',
    agent: row.agent || '', service_provider_id: row.service_provider_id ?? null, country: row.country,
    city: row.city || '', district: row.district || '', address1: row.address1 || '',
    address2: row.address2 || '', address1_en: row.address1_en || '', address2_en: row.address2_en || '',
  })
  dialogVisible.value = true
}

const save = async () => {
  if (!form.address_short?.trim()) { ElMessage.warning('请填写地址简称'); return }
  const payload: BasicAddressPayload = {
    address_short: form.address_short.trim(),
    agent: form.agent?.trim() || null,
    service_provider_id: form.service_provider_id ?? null,
    country: form.country,
    city: form.city?.trim() || null,
    district: form.district?.trim() || null,
    address1: form.address1?.trim() || null,
    address2: form.address2?.trim() || null,
    address1_en: form.address1_en?.trim() || null,
    address2_en: form.address2_en?.trim() || null,
  }
  try {
    if (dialogMode.value === 'create' || dialogMode.value === 'copy') {
      await createAddress(payload)
      ElMessage.success(dialogMode.value === 'copy' ? '已复制新增基础地址' : '已新增基础地址')
    } else if (editingId.value) {
      await updateAddress(editingId.value, payload)
      ElMessage.success('已保存')
    }
    dialogVisible.value = false
    await load()
    // 触发时机 C：基础地址保存后，反向补配此前未匹配上的公司主体（先征询，避免打扰）
    // 复制新增同样走新增，复用该征询逻辑
    if (payload.address1) {
      try {
        await ElMessageBox.confirm(
          '基础地址已保存。是否现在重新匹配尚未匹配的公司主体？',
          '反向补配',
          { type: 'info', confirmButtonText: '立即匹配', cancelButtonText: '稍后' },
        )
        matchVisible.value = true
      } catch {
        // 用户选择「稍后」，不做任何操作
      }
    }
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}
const remove = async (row: BasicAddress) => {
  try {
    await ElMessageBox.confirm(`确认删除「${row.address_short}」？`, '提示', { type: 'warning' })
    await deleteAddress(row.id)
    ElMessage.success('已删除')
    await load()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}
onMounted(load)
</script>

<template>
  <div class="page">
    <div class="addr-layout">
      <!-- 左侧：服务商 → 国家 → 城市 → 地区 -->
      <el-card shadow="never" class="side-card">
        <template #header><div class="side-title">地址层级</div></template>
        <div class="tree-body">
          <div class="tree-node level-0" :class="{ active: !Object.keys(selectedPath).length }" @click="resetFilter">
            <span class="tree-label">全部地址</span>
            <span class="tree-count">{{ addresses.length }}</span>
          </div>
          <template v-for="agentNode in tree" :key="agentNode.key">
            <div class="tree-node level-0" :class="{ active: selectedPath.agent === agentNode.label }"
              @click="selectNode('agent', agentNode.key)">
              <span class="tree-toggle" @click.stop="expanded[agentNode.key] = !expanded[agentNode.key]">
                {{ expanded[agentNode.key] ? '▾' : '▸' }}
              </span>
              <span class="tree-label">{{ agentNode.label }}</span>
              <span class="tree-count">{{ agentNode.count }}</span>
            </div>
            <div v-show="expanded[agentNode.key]">
              <template v-for="cNode in agentNode.children" :key="cNode.key">
                <div class="tree-node level-1" :class="{ active: selectedPath.country === cNode.key.slice(cNode.key.indexOf(':') + 1) }"
                  @click="selectNode('country', cNode.key)">
                  <span class="tree-toggle" @click.stop="expanded[cNode.key] = !expanded[cNode.key]">
                    {{ expanded[cNode.key] ? '▾' : '▸' }}
                  </span>
                  <span class="tree-label">{{ cNode.label }}</span>
                  <span class="tree-count">{{ cNode.count }}</span>
                </div>
                <div v-show="expanded[cNode.key]">
                  <template v-for="cityNode in cNode.children" :key="cityNode.key">
                    <div class="tree-node level-2" :class="{ active: selectedPath.city === cityNode.label }"
                      @click="selectNode('city', cityNode.key)">
                      <span class="tree-toggle" @click.stop="expanded[cityNode.key] = !expanded[cityNode.key]">
                        {{ expanded[cityNode.key] ? '▾' : '▸' }}
                      </span>
                      <span class="tree-label">{{ cityNode.label }}</span>
                      <span class="tree-count">{{ cityNode.count }}</span>
                    </div>
                    <div v-show="expanded[cityNode.key]">
                      <div v-for="dNode in cityNode.children" :key="dNode.key"
                        class="tree-node level-3" :class="{ active: selectedPath.district === dNode.label }"
                        @click="selectNode('district', dNode.key)">
                        <span class="tree-label">{{ dNode.label }}</span>
                        <span class="tree-count">{{ dNode.count }}</span>
                      </div>
                    </div>
                  </template>
                </div>
              </template>
            </div>
          </template>
        </div>
        <div class="side-tip">层级由地址字段动态汇总，无需字典表</div>
      </el-card>

      <!-- 右侧：基础地址列表 -->
      <el-card shadow="never" class="list-card">
        <template #header>
          <div class="card-header">
            <span class="card-header__title">地址(基础地址)</span>
            <div class="card-header__actions">
              <el-input v-model="keyword" placeholder="简称 / 服务商 / 城市 / 地区 / 地址" clearable style="width: 240px" />
              <el-button type="primary" @click="openCreate">新增地址</el-button>
            </div>
          </div>
        </template>

        <el-table v-loading="loading" :data="filtered" row-key="id" stripe border>
          <el-table-column prop="id" label="ID" width="65" />
          <el-table-column prop="address_short" label="地址简称" min-width="150" />
          <el-table-column prop="agent" label="服务商" min-width="150">
            <template #default="{ row }">{{ spName(row) || '—' }}</template>
          </el-table-column>
          <el-table-column label="国家" width="100">
            <template #default="{ row }">
              <el-tag :type="row.country === 'mainland' ? 'primary' : 'warning'" size="small">
                {{ ADDRESS_COUNTRY_LABELS[row.country as AddressCountry] }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="城市" min-width="100">
            <template #default="{ row }">{{ row.city || '—' }}</template>
          </el-table-column>
          <el-table-column label="地区" min-width="100">
            <template #default="{ row }">{{ row.district || '—' }}</template>
          </el-table-column>
          <el-table-column label="地址1" min-width="180">
            <template #default="{ row }">{{ row.address1 || '—' }}</template>
          </el-table-column>
          <el-table-column label="地址2" min-width="140">
            <template #default="{ row }">{{ row.address2 || '—' }}</template>
          </el-table-column>
          <el-table-column label="地址1(英文)" min-width="180">
            <template #default="{ row }">{{ row.address1_en || '—' }}</template>
          </el-table-column>
          <el-table-column label="地址2(英文)" min-width="140">
            <template #default="{ row }">{{ row.address2_en || '—' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="190" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
              <el-button link type="warning" @click="openCopy(row)">复制</el-button>
              <el-button link type="danger" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="footer-note">共 {{ filtered.length }} 条</div>
      </el-card>
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="dialogVisible"
      :title="dialogMode === 'create' ? '新增基础地址' : dialogMode === 'copy' ? '复制新增基础地址' : '编辑基础地址'"
      width="620px">
      <el-alert v-if="dialogMode === 'copy'" type="info" :closable="false" show-icon
        title="已带入原地址信息，简称自动加「(副本)」。修改后保存将新增一条地址，原地址不变。"
        style="margin-bottom: 16px" />
      <el-form :model="form" label-width="120px">
        <el-form-item label="地址简称" required><el-input v-model="form.address_short" /></el-form-item>
        <el-form-item label="服务商">
          <el-select v-model="form.service_provider_id" clearable filterable placeholder="从服务商中选择（地址服务商）" style="width: 100%">
            <el-option v-for="p in serviceProviders" :key="p.id" :label="p.name" :value="p.id">
              <span>{{ p.name }}</span>
              <span style="float: right; color: #8492a6; font-size: 13px">{{ p.code }}</span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="国家">
          <el-select v-model="form.country" style="width: 100%">
            <el-option v-for="(label, code) in ADDRESS_COUNTRY_LABELS" :key="code" :label="label" :value="code" />
          </el-select>
        </el-form-item>
        <el-form-item label="城市"><el-input v-model="form.city" /></el-form-item>
        <el-form-item label="地区"><el-input v-model="form.district" /></el-form-item>
        <el-form-item label="地址1"><el-input v-model="form.address1" /></el-form-item>
        <el-form-item label="地址2"><el-input v-model="form.address2" /></el-form-item>
        <el-form-item label="地址1(英文)"><el-input v-model="form.address1_en" /></el-form-item>
        <el-form-item label="地址2(英文)"><el-input v-model="form.address2_en" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <!-- 基础地址变更后反向补配：默认只扫尚无使用记录的公司 -->
    <AddressMatchDialog v-model="matchVisible" trigger="address_change" />
  </div>
</template>

<style scoped>
.page { padding: 20px; }
.addr-layout { display: flex; gap: 16px; align-items: flex-start; min-width: 1080px; }
.side-card { width: 262px; flex: 0 0 262px; }
.list-card { flex: 1; min-width: 0; }
.side-title { font-weight: 600; }
.tree-body { max-height: calc(100vh - 220px); overflow-y: auto; }
.tree-node { display: flex; align-items: center; gap: 4px; padding: 7px 10px; cursor: pointer; min-height: 32px; border-left: 3px solid transparent; }
.tree-node:hover { background: #f5f7fa; }
.tree-node.active { background: #ecf5ff; color: #409eff; border-left-color: #409eff; }
.tree-node.level-0 { padding-left: 10px; font-weight: 600; }
.tree-node.level-1 { padding-left: 24px; }
.tree-node.level-2 { padding-left: 40px; }
.tree-node.level-3 { padding-left: 56px; font-size: 12px; }
.tree-toggle { width: 14px; flex: 0 0 14px; text-align: center; color: #c0c4cc; font-size: 10px; }
.tree-label { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tree-count { font-size: 11px; color: #909399; background: #f0f2f5; border-radius: 10px; padding: 1px 6px; }
.tree-node.active .tree-count { color: #409eff; background: #d9ecff; }
.side-tip { padding-top: 10px; font-size: 11px; color: #c0c4cc; }
.card-header { display: flex; align-items: center; justify-content: space-between; }
.card-header__title { font-weight: 600; font-size: 15px; }
.card-header__actions { display: flex; gap: 8px; }
.footer-note { padding-top: 10px; color: #909399; font-size: 12px; text-align: right; }
</style>
