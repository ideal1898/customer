<template>
  <div class="ziniao-page">
    <aside class="zn-sidebar">
      <div class="zn-sidebar__title">API列表</div>
      <div class="zn-sidebar__search">
        <el-input v-model="apiSearch" placeholder="搜索接口" size="small" clearable />
      </div>
      <div class="zn-api-list">
        <div
          v-for="api in visibleApis"
          :key="api.key"
          class="zn-api-item"
          :class="{ active: currentKey === api.key }"
          @click="selectApi(api.key)"
        >
          <el-icon class="zn-api-icon"><Connection /></el-icon>
          <div class="zn-api-text">
            <div class="zn-api-name">{{ api.name }}</div>
            <div class="zn-api-sub">{{ api.sub }}</div>
          </div>
        </div>
        <el-empty v-if="!visibleApis.length" description="无可用接口" :image-size="50" />
      </div>
    </aside>

    <section class="zn-body">
      <div class="zn-head">
        <div>
          <div class="zn-crumb">紫鸟信息 / 紫鸟浏览器数据清单</div>
          <h2 class="zn-title">{{ currentMeta?.name || "紫鸟浏览器数据清单" }}</h2>
        </div>
        <el-button @click="loadRows" :icon="Refresh">刷新</el-button>
      </div>

      <div v-if="currentMeta" class="zn-url">
        <el-tag size="small" type="primary">POST</el-tag>
        <code>{{ urlMap[currentKey] }}</code>
      </div>

      <div v-if="currentKey" class="zn-filter">
        <template v-for="f in filterFields[currentKey]" :key="f.key">
          <div v-if="currentKey === 'price' && f.key === 'proxyId'" class="zn-field">
            <label>{{ f.label }}<span class="zn-hint">（留空 = 全部云平台设备）</span></label>
            <div class="zn-picker">
              <el-input v-model="form[f.key]" readonly placeholder="点击选择设备（可留空）" style="width:190px" @click="openDevicePicker" />
              <el-button @click="openDevicePicker">选择设备</el-button>
              <el-button @click="clearDevice">清空</el-button>
            </div>
          </div>
          <div v-else class="zn-field">
            <label>{{ f.label }}<span v-if="f.required" class="zn-req">*</span></label>
            <el-input v-model="form[f.key]" :placeholder="f.placeholder || ''" size="default" clearable />
          </div>
        </template>
        <el-button v-if="canSync" type="primary" :icon="RefreshRight" :loading="syncing" @click="handleSync">同步获取数据</el-button>
        <el-button :icon="Search" @click="handleQuery">查询</el-button>
        <el-button @click="resetForm">重置</el-button>
      </div>

      <div class="zn-content" :class="{ 'with-platform': hasPlatform }">
        <aside v-if="hasPlatform" class="zn-plat-sidebar">
          <div class="zn-plat-head">
            <div class="zn-plat-title">平台分类</div>
            <div class="zn-plat-sub">父级分组 / 所属平台</div>
            <el-input v-model="platformSearch" size="small" placeholder="搜索平台..." clearable class="zn-plat-search" />
          </div>
          <div class="zn-plat-list">
            <div class="zn-plat-item all" :class="{ active: !platformFilter }" @click="selectPlatform('')">
              <span class="zn-plat-name">全部平台</span>
              <span class="zn-plat-num">{{ platformData?.total || 0 }}</span>
            </div>
            <template v-for="g in filteredPlatformGroups" :key="g.name">
              <div class="zn-plat-group" :class="{ active: platformFilter === 'g:' + g.name }" @click="selectPlatform('g:' + g.name)">
                <span class="zn-plat-caret" :class="{ open: !collapsedGroups[g.name] }" @click.stop="toggleGroup(g.name)">
                  <el-icon><ArrowRight /></el-icon>
                </span>
                <span class="zn-plat-name">{{ g.name }}</span>
                <span class="zn-plat-num">{{ g.count }}</span>
              </div>
              <div v-if="!collapsedGroups[g.name]" class="zn-plat-children">
                <div v-for="c in g.children" :key="c.name" class="zn-plat-item leaf"
                     :class="{ active: platformFilter === c.name }" @click="selectPlatform(c.name)" :title="c.name">
                  <span class="zn-plat-name">{{ c.name }}</span>
                  <span class="zn-plat-num">{{ c.count }}</span>
                </div>
              </div>
            </template>
            <el-empty v-if="!filteredPlatformGroups.length" description="无匹配平台" :image-size="40" />
          </div>
        </aside>

        <div class="zn-table-wrap">
          <div v-if="isPrice && priceStats" class="zn-price-stats">
            <div class="zn-pstat">
              <div class="zn-pstat-label">设备台数</div>
              <div class="zn-pstat-value">{{ priceStats.count }}</div>
              <div class="zn-pstat-sub">已购云平台设备</div>
            </div>
            <div class="zn-pstat">
              <div class="zn-pstat-label">总价格</div>
              <div class="zn-pstat-value up">{{ money(priceStats.total_price) }}</div>
              <div class="zn-pstat-sub">全部设备续费价格合计</div>
            </div>
            <div class="zn-pstat renew">
              <div class="zn-pstat-label">自动续费价格</div>
              <div class="zn-pstat-value renew">{{ money(priceStats.renew_price) }}</div>
              <div class="zn-pstat-sub">{{ priceStats.renew_count }} 台已开启自动续费</div>
            </div>
            <div class="zn-pstat normal">
              <div class="zn-pstat-label">非自动续费价格</div>
              <div class="zn-pstat-value">{{ money(priceStats.normal_price) }}</div>
              <div class="zn-pstat-sub">{{ priceStats.count - priceStats.renew_count }} 台未开启自动续费</div>
            </div>
          </div>
          <div v-if="platformFilter" class="zn-plat-tip">
            当前筛选：<b>{{ filterLabel }}</b><span v-if="platformFilter.startsWith('g:')" class="zn-plat-tip-tag">分组</span>
            · 共 {{ total }} 条 · <span class="zn-plat-clear" @click="selectPlatform(platformFilter)">清除筛选</span>
          </div>
          <el-table :data="groupedRows" v-loading="loading" border stripe size="small" height="100%"
                    :row-class-name="groupRowClass" :span-method="groupSpanMethod"
                    empty-text="暂无数据，点击「同步获取数据」拉取">
            <el-table-column v-for="col in columns[currentKey]" :key="col.prop"
                             :prop="col.prop" :label="col.label" :min-width="col.width || 140" show-overflow-tooltip>
              <template #default="{ row }">
                <span v-if="row.__group" class="zn-group-cell">
                  <span class="zn-group-name">{{ row.proxy_name }}</span>
                  <span class="zn-group-label">设备 ID</span><b>{{ row.proxy_id || '-' }}</b>
                  <span class="zn-group-label">设备 IP</span><b>{{ row.device_ip }}</b>
                  <span class="zn-group-label">设备金额</span><b class="zn-group-price">{{ row.price }}</b>
                  <span class="zn-group-count">{{ row.count }} 个账号</span>
                </span>
                <span v-else :class="cellClass(col, row)">{{ cellText(col, row) }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>

      <div class="zn-foot">
        <span>共 {{ total }} 条记录 · 数据来自紫鸟浏览器{{ isStore ? ' · 按设备分组，分组行显示设备名称/金额/IP' : '' }}</span>
        <el-pagination v-if="!isStore" v-model:current-page="page" v-model:page-size="limit" :total="total"
                       :page-sizes="[10, 20, 50, 100]" layout="sizes, prev, pager, next, jumper"
                       background @size-change="loadRows" @current-change="loadRows" />
      </div>
    </section>

    <!-- 价格接口：选择云平台设备 -->
    <el-dialog v-model="devicePickerVisible" title="选择云平台设备" width="720px" :close-on-click-modal="false">
      <div class="zn-picker-tip">仅列出云平台设备（可查续费价格）· 不选直接关闭则同步全部</div>
      <el-input v-model="deviceSearch" placeholder="搜索设备 ID / 名称 / IP..." clearable class="zn-picker-search" />
      <el-table :data="filteredCloudDevices" height="380" border stripe size="small" @row-click="pickDevice">
        <el-table-column width="46">
          <template #default="{ row }">
            <span class="zn-radio" :class="{ on: pickedDeviceId === String(row.proxy_id) }"></span>
          </template>
        </el-table-column>
        <el-table-column prop="proxy_id" label="设备 ID" width="120" />
        <el-table-column prop="proxy_name" label="设备名称" min-width="170" />
        <el-table-column prop="ip" label="设备 IP" width="140" />
        <el-table-column prop="proxy_type" label="代理类型" width="110">
          <template #default="{ row }">{{ proxyTypeMap[String(row.proxy_type)] || row.proxy_type }}</template>
        </el-table-column>
      </el-table>
      <template #footer>
        <div class="zn-picker-foot">
          <span class="zn-picker-hint">{{ pickedDevice ? '已选：' + pickedDevice.proxy_id + ' · ' + pickedDevice.proxy_name : '未选择（同步全部云平台设备）' }}</span>
          <el-button @click="clearDevice">清空选择</el-button>
          <el-button type="primary" @click="confirmDevice">确定</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue"
import { ElMessage } from "element-plus"
import { ArrowRight, Connection, Refresh, RefreshRight, Search } from "@element-plus/icons-vue"
import {
  getMeta, listZiniao, syncZiniao, getPlatformGroups,
  type ApiKey, type ZiniaoApiMeta, type PlatformGroupsResult,
} from "@/api/ziniao"
import { hasPermission, hasAnyPermission } from "@/utils/permission"

interface FilterField { key: string; label: string; required?: boolean; placeholder?: string }
interface Column { prop: string; label: string; width?: number; dict?: string }

// 枚举值按紫鸟接口文档翻译成中文（前端展示层处理，不改库里的原始码值）
const proxyTypeMap: Record<string, string> = {"0": "站群", "1": "云平台", "2": "自有设备", "3": "VPS", "4": "虚拟机", "5": "本地设备"}
const ptypeMap: Record<string, string> = {"0": "HTTP", "1": "HTTPS", "2": "SOCKS5"}
const deviceDelMap: Record<string, string> = {"0": "正常", "2": "回收站"}
const renewalMap: Record<string, string> = {"0": "关闭", "1": "开启"}
const renewYNMap: Record<string, string> = {"0": "否", "1": "是"}
const levelMap: Record<string, string> = {"0": "老板", "1": "经理", "2": "员工", "3": "超级管理员"}
const staffDelMap: Record<string, string> = {"0": "正常", "1": "禁用", "2": "删除"}

const dictMap: Record<string, Record<string, string>> = {
  proxyType: proxyTypeMap, ptype: ptypeMap, deviceDel: deviceDelMap,
  renewal: renewalMap, renewYN: renewYNMap, level: levelMap, staffDel: staffDelMap,
}

function cellText(col: Column, row: Record<string, unknown>): string {
  const raw = row[col.prop]
  if (raw === null || raw === undefined || raw === "") return "-"
  if (col.dict && dictMap[col.dict]) return dictMap[col.dict][String(raw)] ?? String(raw)
  return String(raw)
}

function cellClass(col: Column, row: Record<string, unknown>): string {
  const raw = String(row[col.prop] ?? "")
  if (col.dict === "deviceDel" || col.dict === "staffDel") return raw === "0" ? "zn-tag ok" : "zn-tag warn"
  if (col.dict === "renewal" || col.dict === "renewYN") return raw === "1" ? "zn-tag ok" : "zn-tag muted"
  return ""
}

// 账号设备分组：分组行整行合并 + 独立样式
function groupRowClass({ row }: { row: Record<string, unknown> }): string {
  return isStore.value && row.__group ? "zn-group-row" : ""
}
function groupSpanMethod({ row, columnIndex }: { row: Record<string, unknown>; columnIndex: number }) {
  if (!isStore.value || !row.__group) return { colspan: 1, rowspan: 1 }
  const colCount = columns[currentKey.value].length
  return columnIndex === 0 ? { colspan: colCount, rowspan: 1 } : { colspan: 0, rowspan: 0 }
}

const urlMap: Record<ApiKey, string> = {
  device: "POST /superbrowser/rest/v1/erp/ip/page",
  price: "POST /superbrowser/rest/v1/erp/proxy/purchased_package_info",
  store: "POST /superbrowser/rest/v1/erp/store/list",
  store_user: "POST /superbrowser/rest/v1/erp/store/user/list",
  user_store: "POST /superbrowser/rest/v1/erp/store/list/by/user",
  staff: "POST /superbrowser/rest/v1/erp/staff/list",
}

const columns: Record<ApiKey, Column[]> = {
  device: [
    { prop: "proxy_id", label: "设备 ID", width: 110 },
    { prop: "ip", label: "设备 IP", width: 130 },
    { prop: "proxy_name", label: "设备名称", width: 160 },
    { prop: "proxy_type", label: "代理类型", width: 100, dict: "proxyType" },
    { prop: "ptype", label: "协议", width: 90, dict: "ptype" },
    { prop: "port", label: "端口", width: 90 },
    { prop: "delflag", label: "回收站", width: 90, dict: "deviceDel" },
    { prop: "is_renewal", label: "自动续费", width: 100, dict: "renewal" },
    { prop: "expiry", label: "过期时间", width: 170 },
    { prop: "synced_at", label: "同步时间", width: 170 },
  ],
  price: [
    { prop: "proxy_id", label: "设备 ID", width: 130 },
    { prop: "proxy_name", label: "设备名称", width: 160 },
    { prop: "region_cloud_id", label: "套餐 ID", width: 120 },
    { prop: "price", label: "续费价格", width: 120 },
    { prop: "is_renewal", label: "是否自动续费", width: 120, dict: "renewYN" },
    { prop: "expiry", label: "到期时间", width: 170 },
    { prop: "synced_at", label: "同步时间", width: 170 },
  ],
  // 账号列表按设备分组：分组行显示设备名称/金额/IP，明细行只保留账号信息
  store: [
    { prop: "store_id", label: "账号 ID", width: 140 },
    { prop: "name", label: "账号名称", width: 160 },
    { prop: "username", label: "平台登录账号", width: 150 },
    { prop: "platform", label: "所属平台", width: 130 },
    { prop: "lastusetime", label: "最后登录", width: 170 },
    { prop: "synced_at", label: "同步时间", width: 170 },
  ],
  store_user: [
    { prop: "store_name", label: "账号名称", width: 180 },
    { prop: "platform", label: "所属平台", width: 130 },
    { prop: "ip", label: "设备 IP", width: 130 },
    { prop: "staff_name", label: "员工姓名", width: 130 },
    { prop: "staff_username", label: "员工账号", width: 130 },
    { prop: "level", label: "角色", width: 110, dict: "level" },
    { prop: "platform_username", label: "平台登录账号", width: 180 },
    { prop: "synced_at", label: "同步时间", width: 170 },
  ],
  user_store: [
    { prop: "store_id", label: "账号 ID", width: 150 },
    { prop: "store_name", label: "账号名称", width: 160 },
    { prop: "proxy_id", label: "设备 ID", width: 120 },
    { prop: "ip_expiry_time", label: "设备过期时间", width: 170 },
    { prop: "platform_name", label: "平台名称", width: 180 },
    { prop: "enterprise_name", label: "企业简称", width: 120 },
  ],
  staff: [
    { prop: "user_id", label: "用户 ID", width: 150 },
    { prop: "username", label: "用户名", width: 130 },
    { prop: "name", label: "联系人", width: 110 },
    { prop: "level", label: "角色类型", width: 120, dict: "level" },
    { prop: "mobile", label: "手机号", width: 130 },
    { prop: "auth_phone", label: "登录手机号", width: 140 },
    { prop: "delflag", label: "状态", width: 90, dict: "staffDel" },
  ],
}

const filterFields: Record<ApiKey, FilterField[]> = {
  device: [
    { key: "ipAddr", label: "设备地址", placeholder: "IP 地址" },
  ],
  price: [{ key: "proxyId", label: "设备 ID", placeholder: "点击选择设备（可留空同步全部）" }],
  store: [
    { key: "storeName", label: "账号名称", placeholder: "账号名称" },
    { key: "ip", label: "设备 IP", placeholder: "设备 IP" },
  ],
  store_user: [
    { key: "storeIdList", label: "账号 ID 列表", placeholder: "留空 = 同步全部账号（多个用逗号分隔）" },
  ],
  user_store: [
    { key: "userId", label: "用户 ID", placeholder: "留空 = 同步全部用户（紫鸟用户 ID）" },
    { key: "storeName", label: "账号名称", placeholder: "账号名称" },
  ],
  staff: [
    { key: "username", label: "用户账号", placeholder: "用户账号" },
    { key: "name", label: "真实姓名", placeholder: "真实姓名" },
    { key: "page", label: "页码" },
    { key: "limit", label: "每页条数" },
  ],
}

const apis = ref<ZiniaoApiMeta[]>([])
const apiSearch = ref("")
const currentKey = ref<ApiKey>("device")
const rows = ref<Record<string, unknown>[]>([])
const total = ref(0)
const page = ref(1)
const limit = ref(20)
const loading = ref(false)
const syncing = ref(false)
const form = reactive<Record<string, string>>({})

// ===== 账号列表：按设备分组（分组行显示设备名称/金额/IP）=====
// proxy_id -> { proxy_name, device_ip, price }
const deviceMeta = ref<Record<string, Record<string, string>>>({})
const isStore = computed(() => currentKey.value === "store")
const isPrice = computed(() => currentKey.value === "price")

// ===== 价格查询：全量价格统计（后端返回，不受分页影响）=====
interface PriceStats { count: number; total_price: number; renew_price: number; renew_count: number; normal_price: number }
const priceStats = ref<PriceStats | null>(null)
const money = (n: number | undefined) => `¥${Number(n || 0).toFixed(2)}`

// 分组后的展示行：有设备的在前（按设备名排序），未关联设备的排最后
const groupedRows = computed(() => {
  if (!isStore.value) return rows.value
  const groups = new Map<string, Record<string, unknown>[]>()
  for (const r of rows.value) {
    const pid = String(r.proxy_id ?? "")
    if (!groups.has(pid)) groups.set(pid, [])
    groups.get(pid)!.push(r)
  }
  const keys = [...groups.keys()].sort((a, b) => {
    const ha = !!a && a !== "0", hb = !!b && b !== "0"
    if (ha !== hb) return ha ? -1 : 1
    const na = deviceMeta.value[a]?.proxy_name || "", nb = deviceMeta.value[b]?.proxy_name || ""
    return na.localeCompare(nb, "zh")
  })
  const out: Record<string, unknown>[] = []
  for (const pid of keys) {
    const meta = deviceMeta.value[pid] || {}
    out.push({
      __group: true,
      proxy_id: pid,
      proxy_name: meta.proxy_name || "未关联设备",
      device_ip: meta.device_ip || "-",
      price: meta.price || "-",
      count: groups.get(pid)!.length,
    })
    out.push(...groups.get(pid)!)
  }
  return out
})

async function loadDeviceMeta() {
  if (!isStore.value) return
  try {
    const [devRes, priceRes] = await Promise.all([
      listZiniao("device", { page: 1, limit: 200, keyword: "" }),
      listZiniao("price", { page: 1, limit: 200, keyword: "" }),
    ])
    const meta: Record<string, Record<string, string>> = {}
    for (const d of devRes.items || []) {
      const pid = String(d.proxy_id ?? "")
      meta[pid] = {
        proxy_name: String(d.proxy_name ?? ""),
        device_ip: String(d.ip ?? ""),
        price: "-",
      }
    }
    for (const p of priceRes.items || []) {
      const pid = String(p.proxy_id ?? "")
      if (!meta[pid]) meta[pid] = { proxy_name: String(p.proxy_name ?? ""), device_ip: "-", price: "-" }
      const raw = p.price
      meta[pid].price = raw !== null && raw !== undefined && raw !== ""
        ? "¥" + Number(raw).toFixed(2) : "-"
    }
    deviceMeta.value = meta
  } catch (e: any) {
    // 设备元数据失败不影响账号列表展示
  }
}

// ===== 平台分类侧边栏（仅账号类三接口）=====
const platformKeys: ApiKey[] = ["store", "store_user", "user_store"]
const hasPlatform = computed(() => platformKeys.includes(currentKey.value))
const platformGroups = ref<Record<string, PlatformGroupsResult>>({})
const platformFilter = ref("")            // ''=全部 | 'g:分组名'=父级 | 具体平台名
const platformSearch = ref("")
const collapsedGroups = reactive<Record<string, boolean>>({})
const platformData = computed(() => platformGroups.value[currentKey.value])

const filteredPlatformGroups = computed(() => {
  const kw = platformSearch.value.trim().toLowerCase()
  const groups = platformData.value?.groups || []
  if (!kw) return groups
  return groups
    .map((g) => ({
      ...g,
      children: g.children.filter((c) => c.name.toLowerCase().includes(kw) || g.name.toLowerCase().includes(kw)),
    }))
    .filter((g) => g.children.length)
})
const filterLabel = computed(() =>
  platformFilter.value.startsWith("g:") ? platformFilter.value.slice(2) : platformFilter.value)

function selectPlatform(val: string) {
  platformFilter.value = platformFilter.value === val ? "" : val
  page.value = 1
  loadRows()
}
function toggleGroup(name: string) { collapsedGroups[name] = !collapsedGroups[name] }

async function loadPlatformGroups() {
  try {
    platformGroups.value = await getPlatformGroups()
  } catch (e: any) {
    // 分组统计失败不影响主列表
  }
}

// 价格接口：云平台设备选择弹窗
const devicePickerVisible = ref(false)
const deviceSearch = ref("")
const cloudDevices = ref<Record<string, unknown>[]>([])
const pickedDeviceId = ref("")

const filteredCloudDevices = computed(() => {
  const kw = deviceSearch.value.trim().toLowerCase()
  return cloudDevices.value.filter((d) =>
    !kw || String(d.proxy_id).toLowerCase().includes(kw)
      || String(d.proxy_name || "").toLowerCase().includes(kw)
      || String(d.ip || "").toLowerCase().includes(kw))
})
const pickedDevice = computed(() =>
  cloudDevices.value.find((d) => String(d.proxy_id) === pickedDeviceId.value))

async function openDevicePicker() {
  devicePickerVisible.value = true
  deviceSearch.value = ""
  pickedDeviceId.value = form.proxyId || ""
  if (!cloudDevices.value.length) {
    try {
      // 拉全部设备，前端只保留云平台（proxyType=1）
      const res = await listZiniao("device", { page: 1, limit: 200, keyword: "" })
      cloudDevices.value = (res.items || []).filter((d) => String(d.proxy_type) === "1")
    } catch (e: any) {
      ElMessage.error(e?.response?.data?.detail || "加载设备列表失败")
    }
  }
}
function pickDevice(row: Record<string, unknown>) { pickedDeviceId.value = String(row.proxy_id) }
function confirmDevice() {
  form.proxyId = pickedDeviceId.value
  devicePickerVisible.value = false
}
function clearDevice() {
  pickedDeviceId.value = ""
  form.proxyId = ""
  devicePickerVisible.value = false
}

const visibleApis = computed(() =>
  apis.value.filter((a) => {
    const kw = apiSearch.value.trim().toLowerCase()
    return (!kw || a.name.toLowerCase().includes(kw) || a.sub.toLowerCase().includes(kw))
  }),
)
const currentMeta = computed(() => apis.value.find((a) => a.key === currentKey.value))
const canSync = computed(() => hasPermission("ziniao:" + currentKey.value + ":sync"))

function initForm() {
  Object.keys(form).forEach((k) => delete form[k])
  for (const f of filterFields[currentKey.value]) {
    form[f.key] = f.key === "page" ? "1" : f.key === "limit" ? "20" : ""
  }
}

function selectApi(key: ApiKey) {
  currentKey.value = key
  page.value = 1
  platformFilter.value = ""
  platformSearch.value = ""
  initForm()
  loadRows()
}

function buildParams() {
  const params: Record<string, unknown> = { page: page.value, limit: limit.value }
  for (const f of filterFields[currentKey.value]) {
    const v = form[f.key]
    if (v && f.key !== "page" && f.key !== "limit") params[f.key] = v
  }
  return params
}

async function loadRows() {
  loading.value = true
  try {
    // 账号列表按设备分组展示，需一次拉全（后端 limit 上限 200，账号总量远小于此）
    const params: { page: number; limit: number; keyword: string; platform?: string; group?: string } = {
      page: isStore.value ? 1 : page.value,
      limit: isStore.value ? 200 : limit.value,
      keyword: "",
    }
    if (hasPlatform.value && platformFilter.value) {
      if (platformFilter.value.startsWith("g:")) params.group = platformFilter.value.slice(2)
      else params.platform = platformFilter.value
    }
    const res = await listZiniao(currentKey.value, params)
    rows.value = res.items || []
    total.value = res.total || 0
    priceStats.value = isPrice.value ? ((res as any).stats ?? null) : null
    if (isStore.value) await loadDeviceMeta()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || "加载失败")
  } finally {
    loading.value = false
  }
}

async function handleQuery() {
  page.value = 1
  await loadRows()
}

function resetForm() {
  initForm()
  page.value = 1
  loadRows()
}

async function handleSync() {
  for (const f of filterFields[currentKey.value]) {
    if (f.required && !form[f.key]) {
      ElMessage.warning("请填写" + f.label)
      return
    }
  }
  syncing.value = true
  try {
    const res = await syncZiniao(currentKey.value, buildParams())
    if (!res.ok) {
      ElMessage.error(res.error || "同步失败")
      return
    }
    const batchTip = res.batch ? "批量同步完成，" : "同步完成，"
    ElMessage.success(
      batchTip + "共 " + (res.total ?? 0) + " 条（新增 " + (res.created ?? 0) + " / 更新 " + (res.updated ?? 0) + "）"
      + (res.failed ? "，失败 " + res.failed + " 项" : ""),
    )
    page.value = 1
    platformFilter.value = ""
    await loadRows()
    await loadPlatformGroups()  // 同步后刷新平台分组计数
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || "同步失败")
  } finally {
    syncing.value = false
  }
}

onMounted(async () => {
  if (!hasAnyPermission("ziniao:")) {
    ElMessage.warning("当前账号无权访问紫鸟信息")
    return
  }
  try {
    const meta = await getMeta()
    apis.value = (meta.apis || []).filter((a) => hasPermission("ziniao:" + a.key + ":view"))
    const first = apis.value[0]
    if (first) currentKey.value = first.key
    initForm()
    await Promise.all([loadRows(), loadPlatformGroups()])
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || "加载接口配置失败")
  }
})
</script>

<style scoped>
.ziniao-page { display: flex; height: 100%; min-height: 620px; background: #f5f7fa; }
.zn-sidebar { width: 250px; flex-shrink: 0; background: #fff; border-right: 1px solid #e4e7ed; display: flex; flex-direction: column; }
.zn-sidebar__title { padding: 16px 18px; font-size: 15px; font-weight: 600; border-bottom: 1px solid #f0f2f5; }
.zn-sidebar__search { padding: 12px 14px; }
.zn-api-list { flex: 1; overflow-y: auto; padding: 0 8px; }
.zn-api-item { display: flex; gap: 9px; align-items: flex-start; padding: 10px; border-radius: 8px; cursor: pointer; transition: background .15s; margin-bottom: 2px; }
.zn-api-item:hover { background: #f5f7fa; }
.zn-api-item.active { background: #ecf5ff; }
.zn-api-icon { color: #409eff; margin-top: 2px; flex-shrink: 0; }
.zn-api-text { min-width: 0; }
.zn-api-name { font-size: 13px; font-weight: 600; line-height: 1.4; word-break: break-all; }
.zn-api-item.active .zn-api-name { color: #409eff; }
.zn-api-sub { font-size: 11px; color: #909399; margin-top: 2px; line-height: 1.4; word-break: break-all; }
.zn-body { flex: 1; min-width: 0; padding: 18px 20px; display: flex; flex-direction: column; overflow: hidden; }
.zn-head { display: flex; justify-content: space-between; align-items: flex-start; }
.zn-crumb { font-size: 12px; color: #909399; }
.zn-title { margin: 6px 0 0; font-size: 19px; font-weight: 600; }
.zn-url { margin-top: 12px; display: flex; align-items: center; gap: 8px; background: #f8f9fb; border: 1px solid #ebeef5; border-radius: 6px; padding: 8px 12px; }
.zn-url code { font-size: 12px; color: #606266; }
.zn-filter { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; margin: 14px 0; padding: 14px; background: #fff; border-radius: 8px; }
.zn-field { display: flex; flex-direction: column; gap: 5px; }
.zn-field label { font-size: 12px; color: #606266; }
.zn-req { color: #f56c6c; margin-left: 2px; }
.zn-table-wrap { flex: 1; min-height: 0; background: #fff; border-radius: 8px; overflow: hidden; }
.zn-foot { display: flex; justify-content: space-between; align-items: center; padding-top: 12px; font-size: 12px; color: #909399; }
.zn-hint { color: #909399; margin-left: 4px; font-size: 11px; }
.zn-picker { display: flex; gap: 6px; align-items: center; }
.zn-picker-tip { font-size: 12px; color: #909399; margin-bottom: 10px; }
.zn-picker-search { margin-bottom: 10px; }
.zn-picker-foot { display: flex; align-items: center; justify-content: flex-end; gap: 8px; }
.zn-picker-hint { margin-right: auto; font-size: 12px; color: #606266; }
.zn-radio { display: inline-block; width: 15px; height: 15px; border: 1.5px solid #c0c4cc; border-radius: 50%; position: relative; vertical-align: middle; }
.zn-radio.on { border-color: #409eff; background: #409eff; }
.zn-radio.on::after { content: ""; position: absolute; width: 5px; height: 5px; border-radius: 50%; background: #fff; top: 3px; left: 3px; }
.zn-tag { display: inline-block; padding: 1px 8px; border-radius: 10px; font-size: 12px; }
.zn-tag.ok { background: #f0f9eb; color: #67c23a; }
.zn-tag.warn { background: #fdf6ec; color: #e6a23c; }
.zn-tag.muted { background: #f4f4f5; color: #909399; }

/* ===== 平台分类侧边栏 ===== */
.zn-content { flex: 1; min-height: 0; display: flex; }
.zn-plat-sidebar { width: 190px; flex-shrink: 0; border: 1px solid #e4e7ed; border-radius: 8px; background: #fbfcfe; display: flex; flex-direction: column; margin-right: 12px; overflow: hidden; }
.zn-plat-head { padding: 12px 11px 10px; border-bottom: 1px solid #ebeef5; }
.zn-plat-title { font-size: 13px; font-weight: 600; color: #303133; }
.zn-plat-sub { font-size: 11px; color: #909399; margin-top: 2px; }
.zn-plat-search { margin-top: 9px; }
.zn-plat-list { flex: 1; overflow-y: auto; padding: 6px 6px 10px; }
.zn-plat-group, .zn-plat-item { display: flex; align-items: center; gap: 5px; padding: 7px 8px; border-radius: 6px; cursor: pointer; font-size: 12px; color: #606266; transition: background .15s; margin-bottom: 2px; }
.zn-plat-group:hover, .zn-plat-item:hover { background: #eef3ff; }
.zn-plat-group { font-weight: 600; color: #303133; margin-top: 6px; }
.zn-plat-group.active, .zn-plat-item.active { background: #ecf5ff; color: #409eff; }
.zn-plat-item.all { border-bottom: 1px dashed #e4e7ed; border-radius: 0; padding-bottom: 10px; margin-bottom: 5px; }
.zn-plat-caret { display: inline-flex; transition: transform .18s; color: #909399; }
.zn-plat-caret.open { transform: rotate(90deg); }
.zn-plat-caret .el-icon { font-size: 12px; }
.zn-plat-children { margin-left: 13px; padding-left: 7px; border-left: 1px solid #e4e7ed; }
.zn-plat-item.leaf { font-size: 11.5px; }
.zn-plat-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.zn-plat-num { font-size: 10.5px; color: #909399; background: #f4f4f5; padding: 1px 6px; border-radius: 9px; flex-shrink: 0; }
.zn-plat-group.active .zn-plat-num, .zn-plat-item.active .zn-plat-num { background: #fff; color: #409eff; }
.zn-table-wrap { display: flex; flex-direction: column; }
.zn-plat-tip { padding: 8px 12px; font-size: 12px; color: #606266; background: #f5f7fa; border-bottom: 1px solid #ebeef5; }
.zn-plat-tip b { color: #409eff; }
.zn-plat-tip-tag { font-size: 10px; color: #909399; margin-left: 3px; }
.zn-plat-clear { color: #409eff; cursor: pointer; }
@media (max-width: 1200px) { .zn-plat-sidebar { width: 160px; } }

/* 账号列表：设备分组行 */
:deep(.zn-group-row) > td.el-table__cell {
  background: #f4f7fd !important;
  border-bottom: 1px solid #dfe6f5;
  padding: 0;
}
:deep(.zn-group-row:hover) > td.el-table__cell { background: #eef3fd !important; }
.zn-group-cell { display: inline-flex; align-items: center; gap: 14px; width: 100%; padding: 9px 16px; font-size: 12px; color: #606266; flex-wrap: wrap; }
.zn-group-name { font-weight: 700; font-size: 13px; color: #409eff; display: inline-flex; align-items: center; gap: 7px; }
.zn-group-name::before { content: ''; width: 3px; height: 14px; background: #409eff; border-radius: 2px; }
.zn-group-label { color: #909399; }
.zn-group-cell b { color: #303133; font-weight: 600; }
.zn-group-price { color: #f56c6c !important; }
.zn-group-count { margin-left: auto; background: #e5ecfb; color: #409eff; border-radius: 10px; padding: 2px 10px; font-weight: 600; }
:deep(.zn-group-row + tr) > td.el-table__cell:first-child { padding-left: 30px; }

/* 价格查询：统计条 */
.zn-price-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; padding: 4px 0 14px; }
.zn-pstat { background: #fff; border: 1px solid #ebeef5; border-radius: 8px; padding: 12px 16px; position: relative; overflow: hidden; }
.zn-pstat::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 3px; background: #409eff; }
.zn-pstat.renew::before { background: #67c23a; }
.zn-pstat.normal::before { background: #909399; }
.zn-pstat-label { font-size: 12px; color: #909399; }
.zn-pstat-value { font-size: 22px; font-weight: 700; color: #303133; margin-top: 5px; font-variant-numeric: tabular-nums; }
.zn-pstat-value.up { color: #f56c6c; }
.zn-pstat-value.renew { color: #67c23a; }
.zn-pstat-sub { font-size: 11px; color: #909399; margin-top: 3px; }
@media (max-width: 1200px) { .zn-price-stats { grid-template-columns: repeat(2, 1fr); } }
</style>
