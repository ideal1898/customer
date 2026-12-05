<template>
  <div class="page">
    <el-card shadow="never">
      <template #header>
        <div class="hd">
          <span>核销明细</span>
          <el-tag size="small" type="info">请款申请单 × 请款池 / OA 审批 / 记账凭证</el-tag>
        </div>
      </template>

      <el-alert type="info" :closable="false" show-icon class="tip">
        <template #title>
          自动核销只走三条确定性关联（请款池生成关系 / OA 审批 sp_no / 记账凭证 source_no），金额不等也核销、差额留作未核销余额；
          无关联字段的单据通过「手动指定核销」处理。核销额取双方未核销余额较小值，反核销追加冲销流水全程可追溯。
        </template>
      </el-alert>

      <el-tabs v-model="state.tab" @tab-change="onTabChange" class="tabs">
        <el-tab-pane label="请款申请单 × 请款池单据" name="pool" />
        <el-tab-pane label="请款申请单 × OA 审批单" name="oa" />
        <el-tab-pane label="请款申请单 × 记账凭证" name="voucher" />
      </el-tabs>

      <div class="stats">
        <div class="stat"><div class="label">核销明细（有效）</div><div class="value">{{ stats.detailCount }}<small>条</small></div><div class="sub">自动 {{ stats.autoCount }} · 人工 {{ stats.manualCount }}</div></div>
        <div class="stat done"><div class="label">已核销金额</div><div class="value">¥{{ money(stats.doneAmount) }}</div><div class="sub">当前 Tab 口径</div></div>
        <div class="stat warn"><div class="label">未核销金额</div><div class="value">¥{{ money(stats.remainAmount) }}</div><div class="sub">部分核销 {{ stats.partialCount }} 笔</div></div>
        <div class="stat ok"><div class="label">核销完成率</div><div class="value">{{ stats.completionRate }}<small>%</small></div><div class="sub">请款申请单口径</div></div>
      </div>

      <div class="toolbar">
        <el-button type="primary" :loading="state.loading" @click="onAuto">⚡ 一键自动核销</el-button>
        <el-button type="success" :disabled="!(state.selReq.length && state.selSrc.length)" @click="onManual">✍ 手动指定核销</el-button>
        <el-button @click="load">↺ 刷新</el-button>
        <span class="spacer" />
        <span class="sel-info">{{ selInfo }}</span>
      </div>

      <div class="compare">
        <div class="pane">
          <div class="pane-hd"><i style="background:#409eff" />请款申请单 <span class="cnt">({{ overview.requests.length }})</span><span class="hint">勾选后与右侧单据核销</span></div>
          <el-table :data="overview.requests" size="small" height="360" @selection-change="onReqSelect" ref="reqTableRef">
            <el-table-column type="selection" width="42" :selectable="(r:any)=>r.woStatus!=='done'" />
            <el-table-column label="请款申请单号 / 用途" min-width="180">
              <template #default="{ row }">
                <div class="no">{{ row.no }}</div><div class="sub">{{ row.purpose }}</div>
              </template>
            </el-table-column>
            <el-table-column label="申请人" width="72" prop="applicant" />
            <el-table-column label="请款金额" width="118" align="right">
              <template #default="{ row }"><div class="money">¥{{ money(row.cny) }}</div><div class="sub" v-if="row.cur!=='CNY'">{{ row.cur }} {{ money(row.amount) }}</div></template>
            </el-table-column>
            <el-table-column label="已核 / 未核" width="150">
              <template #default="{ row }">
                <div class="amt-line"><span>已核 ¥{{ money(row.woDone) }}</span><span>未核 ¥{{ money(row.woRemain) }}</span></div>
                <el-progress :percentage="pct(row.woDone,row.cny)" :show-text="false" :stroke-width="4" :color="progressColor(row.woDone,row.cny)" />
              </template>
            </el-table-column>
            <el-table-column label="状态" width="88">
              <template #default="{ row }"><el-tag size="small" :type="statusTag(row.woStatus)">{{ statusLabel(row.woStatus) }}</el-tag></template>
            </el-table-column>
          </el-table>
        </div>

        <div class="pane">
          <div class="pane-hd"><i style="background:#67c23a" />{{ srcName }} <span class="cnt">({{ overview.sources.length }})</span><span class="hint">来源单据</span></div>
          <el-table :data="overview.sources" size="small" height="360" @selection-change="onSrcSelect" ref="srcTableRef">
            <el-table-column type="selection" width="42" :selectable="(s:any)=>s.woStatus!=='done'" />
            <el-table-column label="单号 / 摘要" min-width="180">
              <template #default="{ row }">
                <div class="no">{{ row.no }}</div><div class="sub">{{ row.title }}</div>
              </template>
            </el-table-column>
            <el-table-column label="关联字段" width="140">
              <template #default="{ row }"><span class="link-key">{{ row.requestNo || row.sourceNo || row.spNo || '—' }}</span></template>
            </el-table-column>
            <el-table-column label="金额" width="110" align="right">
              <template #default="{ row }"><div class="money">¥{{ money(row.cny) }}</div></template>
            </el-table-column>
            <el-table-column label="已核 / 未核" width="150">
              <template #default="{ row }">
                <div class="amt-line"><span>已核 ¥{{ money(row.woDone) }}</span><span>未核 ¥{{ money(row.woRemain) }}</span></div>
                <el-progress :percentage="pct(row.woDone,row.cny)" :show-text="false" :stroke-width="4" :color="progressColor(row.woDone,row.cny)" />
              </template>
            </el-table-column>
            <el-table-column label="状态" width="88">
              <template #default="{ row }"><el-tag size="small" :type="statusTag(row.woStatus)">{{ statusLabel(row.woStatus) }}</el-tag></template>
            </el-table-column>
          </el-table>
        </div>
      </div>

      <div class="detail-card">
        <div class="detail-hd">📋 核销明细表 <code>finance_writeoff_detail</code><span class="cnt">共 {{ overview.details.length }} 条流水</span></div>
        <el-table :data="overview.details" size="small" border>
          <el-table-column label="#" type="index" width="46" />
          <el-table-column label="核销单号" width="140" prop="writeoff_no" />
          <el-table-column label="请款申请单" width="150" prop="req_no" />
          <el-table-column label="来源单据" min-width="170">
            <template #default="{ row }"><div class="no">{{ row.src_no }}</div><div class="sub">{{ srcLabel(row.src_type) }}</div></template>
          </el-table-column>
          <el-table-column label="核销金额" width="120" align="right">
            <template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template>
          </el-table-column>
          <el-table-column label="来源" width="100">
            <template #default="{ row }"><el-tag size="small" :type="row.source==='关联自动'?'success':'warning'">{{ row.source }}</el-tag></template>
          </el-table-column>
          <el-table-column label="核销依据" min-width="220" prop="basis" show-overflow-tooltip />
          <el-table-column label="状态" width="82">
            <template #default="{ row }"><el-tag size="small" :type="row.status==='有效'?'success':'info'">{{ row.status }}</el-tag></template>
          </el-table-column>
          <el-table-column label="操作人 / 时间" width="160">
            <template #default="{ row }"><div class="sub">{{ row.created_by_name }}</div><div class="sub">{{ row.created_at }}</div></template>
          </el-table-column>
          <el-table-column label="操作" width="80" fixed="right">
            <template #default="{ row }">
              <el-button v-if="row.status==='有效'" link type="danger" size="small" @click="onReverse(row)">反核销</el-button>
              <span v-else class="sub">—</span>
            </template>
          </el-table-column>
        </el-table>
        <div class="empty" v-if="!overview.details.length">暂无核销明细。点「一键自动核销」体验，或勾选左右单据手动指定。</div>
      </div>
    </el-card>

    <el-dialog v-model="state.manualDlg" title="手动指定核销" width="720px" destroy-on-close>
      <el-alert type="warning" :closable="false" show-icon class="tip">
        <template #title>将勾选的 {{ state.selReq.length }} 张请款申请单与 {{ state.selSrc.length }} 张来源单据逐条核销；一对多/多对一请用不同金额拆分，核销额取双方未核销余额较小值。</template>
      </el-alert>
      <div class="pair-box">
        <div v-for="r in selReqRows" :key="r.id" class="pair-line"><span class="lbl">请款申请单</span><span class="val">{{ r.no }} · {{ r.purpose }}</span><span class="amt">¥{{ money(r.cny) }}</span><span class="rem">未核 ¥{{ money(r.woRemain) }}</span></div>
        <div v-for="s in selSrcRows" :key="s.id" class="pair-line"><span class="lbl">来源单</span><span class="val">{{ s.no }} · {{ s.title }}</span><span class="amt">¥{{ money(s.cny) }}</span><span class="rem">未核 ¥{{ money(s.woRemain) }}</span></div>
      </div>
      <div class="form-grid">
        <div class="frow"><label>核销方式</label><el-input v-model="manual.source" disabled /></div>
        <div class="frow"><label>核销依据</label><el-input v-model="manual.basis" placeholder="如：手工对齐历史单据" /></div>
        <div class="frow"><label>备注</label><el-input v-model="manual.remark" placeholder="可选" /></div>
      </div>
      <template #footer>
        <el-button @click="state.manualDlg=false">取消</el-button>
        <el-button type="primary" :loading="state.saving" @click="submitManual">确认核销</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  autoWriteoff, getWriteoffOverview, manualWriteoff, reverseWriteoff,
  SRC_LABELS, type WriteoffOverview, type WriteoffDetail,
} from '@/api/writeoff'

const state = reactive({
  tab: 'pool', loading: false, saving: false, manualDlg: false,
  selReq: [] as number[], selSrc: [] as number[],
})
const overview = ref<WriteoffOverview>({ tab: 'pool', requests: [], sources: [], details: [], stats: { detailCount: 0, doneAmount: 0, remainAmount: 0, completionRate: 0, autoCount: 0, manualCount: 0, partialCount: 0 } })
const stats = computed(() => overview.value.stats)
const srcName = computed(() => SRC_LABELS[state.tab] || '来源单据')
const selInfo = computed(() => state.selReq.length || state.selSrc.length ? `已选 ${state.selReq.length} 张请款申请单 / ${state.selSrc.length} 张来源单据` : '未选中单据')
const selReqRows = computed(() => overview.value.requests.filter((r:any) => state.selReq.includes(r.id)))
const selSrcRows = computed(() => overview.value.sources.filter((s:any) => state.selSrc.includes(s.id)))
const manual = reactive({ source: '人工指定', basis: '', remark: '' })
const reqTableRef = ref<any>(null)
const srcTableRef = ref<any>(null)

const money = (n:any) => Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const pct = (done:number, total:number) => total > 0 ? Math.min(100, Math.round(done / total * 100)) : 0
const progressColor = (done:number, total:number) => done >= total - 0.01 ? '#67c23a' : done > 0 ? '#e6a23c' : '#909399'
const statusLabel = (s:string) => ({ none:'未核销', partial:'部分核销', done:'已核销' } as Record<string,string>)[s] || s
const statusTag = (s:string) => (s==='done'?'success':s==='partial'?'warning':'info') as any
const srcLabel = (t:string) => SRC_LABELS[t] || t

async function load() {
  state.loading = true
  try {
    overview.value = await getWriteoffOverview(state.tab)
  } finally { state.loading = false }
}
function onTabChange() { state.selReq = []; state.selSrc = []; reqTableRef.value?.clearSelection?.(); srcTableRef.value?.clearSelection?.(); load() }
function onReqSelect(rows: any[]) { state.selReq = rows.map(r => r.id) }
function onSrcSelect(rows: any[]) { state.selSrc = rows.map(s => s.id) }

async function onAuto() {
  state.loading = true
  try {
    const res = await autoWriteoff(state.tab)
    await load()
    ElMessage({ type: res.matched ? 'success' : 'warning', message: res.messages.join('；') })
  } finally { state.loading = false }
}

function onManual() {
  manual.basis = ''; manual.remark = ''
  state.manualDlg = true
}

async function submitManual() {
  const reqs = selReqRows.value, srcs = selSrcRows.value
  if (!reqs.length || !srcs.length) { ElMessage.warning('请先勾选请款申请单和来源单据'); return }
  // 按勾选顺序一一配对，金额取双方未核销余额较小值；数量不等时以较多的为准循环配对
  const items: any[] = []
  const n = Math.max(reqs.length, srcs.length)
  for (let i = 0; i < n; i++) {
    const r = reqs[i % reqs.length], s = srcs[i % srcs.length]
    const amount = Math.min(Number(r.woRemain), Number(s.woRemain))
    if (amount > 0.01) items.push({ req_id: r.id, src_type: state.tab, src_id: s.id, amount })
  }
  if (!items.length) { ElMessage.warning('所选单据均无可核销余额'); return }
  state.saving = true
  try {
    await manualWriteoff({ items, source: manual.source, basis: manual.basis || undefined, remark: manual.remark || undefined })
    state.manualDlg = false; state.selReq = []; state.selSrc = []
    await load()
    ElMessage.success(`已核销 ${items.length} 笔`)
  } finally { state.saving = false }
}

async function onReverse(row: WriteoffDetail) {
  try {
    await ElMessageBox.confirm(`确认反核销 ${row.writeoff_no} · ¥${money(row.amount)}？将追加冲销流水，双方金额自动回退。`, '反核销', { type: 'warning' })
    await reverseWriteoff(row.id)
    await load()
    ElMessage.success('已反核销，双方单据核销金额与状态自动回退')
  } catch (e:any) { if (e !== 'cancel') ElMessage.error(e?.response?.data?.detail || '反核销失败') }
}

onMounted(load)
</script>

<style scoped>
.page { padding: 4px; }
.hd { display:flex; align-items:center; gap:10px; font-weight:600; }
.tip { margin-bottom: 12px; }
.tabs :deep(.el-tabs__header) { margin-bottom: 8px; }
.stats { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin:8px 0 12px; }
.stat { background:#f8fafc; border:1px solid #ebeef5; border-radius:6px; padding:10px 14px; }
.stat .label { color:#909399; font-size:12px; }
.stat .value { font-size:22px; font-weight:600; margin:2px 0; }
.stat .value small { font-size:12px; color:#909399; font-weight:400; margin-left:3px; }
.stat .sub { color:#909399; font-size:11px; }
.stat.done .value { color:#f56c6c; } .stat.warn .value { color:#e6a23c; } .stat.ok .value { color:#67c23a; }
.toolbar { display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.toolbar .spacer { flex:1; } .sel-info { color:#909399; font-size:12px; }
.compare { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.pane { border:1px solid #ebeef5; border-radius:6px; overflow:hidden; }
.pane-hd { display:flex; align-items:center; gap:6px; padding:8px 12px; background:#fafbfc; border-bottom:1px solid #ebeef5; font-weight:600; font-size:13px; }
.pane-hd i { width:8px; height:8px; border-radius:50%; display:inline-block; }
.pane-hd .cnt { color:#909399; font-weight:400; } .pane-hd .hint { margin-left:auto; color:#c0c4cc; font-weight:400; font-size:11px; }
.no { font-family:ui-monospace,Menlo,monospace; font-size:11px; color:#303133; }
.sub { color:#909399; font-size:10px; line-height:1.5; }
.money { font-family:ui-monospace,Menlo,monospace; text-align:right; }
.amt-line { display:flex; justify-content:space-between; font-size:10px; color:#606266; margin-bottom:2px; }
.link-key { color:#409eff; font-size:11px; }
.detail-card { margin-top:14px; border:1px solid #ebeef5; border-radius:6px; overflow:hidden; }
.detail-hd { padding:9px 12px; background:#fafbfc; border-bottom:1px solid #ebeef5; font-weight:600; font-size:13px; }
.detail-hd .cnt { color:#909399; font-weight:400; margin-left:10px; font-size:12px; }
code { font-family:ui-monospace,Menlo,monospace; font-size:11px; background:#ecf5ff; color:#409eff; padding:1px 6px; border-radius:3px; }
.empty { text-align:center; color:#909399; padding:20px; font-size:12px; }
.pair-box { background:#f8fafc; border:1px solid #ebeef5; border-radius:4px; padding:8px 12px; margin-bottom:14px; max-height:180px; overflow:auto; }
.pair-line { display:flex; gap:10px; align-items:center; font-size:12px; line-height:2; }
.pair-line .lbl { color:#909399; width:48px; flex:0 0 48px; } .pair-line .val { flex:1; }
.pair-line .amt { color:#303133; } .pair-line .rem { color:#e6a23c; width:110px; text-align:right; }
.form-grid { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.frow { display:flex; align-items:center; gap:8px; }
.frow label { width:70px; flex:0 0 70px; text-align:right; color:#606266; font-size:12px; }
@media (max-width:1100px){ .compare{grid-template-columns:1fr;} .stats{grid-template-columns:repeat(2,1fr);} }
</style>
