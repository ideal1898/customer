<template>
  <div class="page">
    <el-card shadow="never">
      <template #header>
        <div class="hd"><span>资金流水</span><el-tag size="small" type="info">账户：现金及银行存款</el-tag></div>
      </template>

      <el-alert type="info" :closable="false" show-icon class="tip">
        <template #title>
          资金流水与核销相互独立：核销确认"应付多少"，登记付款记录"实际付了多少"。勾选流水可批量改日期 / 指定资金账号 / 生成请款池项；请款申请单在「请款池」页人工生成后单号自动回填。
        </template>
      </el-alert>

      <div class="stats">
        <div class="stat"><div class="label">有效流水</div><div class="value">{{ summary.flow_count }}<small>笔</small></div><div class="sub">期初 ¥{{ money(summary.opening_balance) }}</div></div>
        <div class="stat in"><div class="label">累计收入</div><div class="value">¥{{ money(summary.total_in) }}</div><div class="sub">手工新增</div></div>
        <div class="stat out"><div class="label">累计支出</div><div class="value">¥{{ money(summary.total_out) }}</div><div class="sub">付款 + 手工支出</div></div>
        <div class="stat bal"><div class="label">账户余额</div><div class="value">¥{{ money(summary.balance) }}</div><div class="sub">已付清 {{ summary.paid_requests }} 笔请款申请单</div></div>
      </div>

      <div class="batch-layout">
        <!-- 左侧筛选栏 -->
        <aside class="side">
          <div class="side__hd">🔎 筛选流水</div>
          <div class="side__grp">
            <div class="side__cap">按持有主体 / 资金账号</div>
            <div class="side-item" :class="{ active: filterAcct === 'all' }" @click="filterAcct = 'all'">
              <span class="lbl">全部账号</span><span class="cnt">{{ flows.length }} 条</span>
            </div>
            <div class="side-item" :class="{ active: filterAcct === 'none' }" @click="filterAcct = 'none'">
              <span class="lbl">未指定账号</span><span class="cnt">{{ acctCount(null) }} 条</span>
            </div>
            <div v-for="g in ownerGroups" :key="g.name" class="owner-grp">
              <div class="owner-head" :class="{ active: isOwnerActive(g.name) }" @click="selectOwner(g.name)">
                <span class="arrow" @click.stop="toggleOwner(g.name)">{{ collapsedOwners[g.name] ? '▶' : '▼' }}</span>
                <span class="owner-name">{{ g.name }}</span>
                <span class="owner-tag">主体</span>
                <span class="cnt">{{ g.count }} 条</span>
              </div>
              <div v-show="!collapsedOwners[g.name]" class="owner-children">
                <div v-for="a in g.list" :key="a.id" class="side-item acct-child" :class="{ active: filterAcct === a.id }" @click="filterAcct = a.id">
                  <span class="lbl">{{ a.name }}</span><span class="cnt">{{ acctCount(a.id) }} 条</span>
                </div>
              </div>
            </div>
          </div>
          <div class="side__grp">
            <div class="side__cap">快捷筛选</div>
            <div class="side-item" :class="{ active: filterQuick === 'checked' }" @click="toggleQuick('checked')">
              <span class="lbl">☑ 已勾选</span><span class="cnt">{{ checkedFlows.length }} 条</span>
            </div>
            <div class="side-item" :class="{ active: filterQuick === 'inpool' }" @click="toggleQuick('inpool')">
              <span class="lbl">已入池(待生成单)</span><span class="cnt">{{ inPoolFlows.length }} 条</span>
            </div>
            <div class="side-item" :class="{ active: filterQuick === 'generated' }" @click="toggleQuick('generated')">
              <span class="lbl">已生成请款申请单</span><span class="cnt">{{ generatedFlows.length }} 条</span>
            </div>
          </div>
        </aside>

        <!-- 右侧主区 -->
        <div class="main">
          <!-- 日期页签 -->
          <div class="date-tabs">
            <button v-for="t in dateTabs" :key="t.key" class="date-tab" :class="{ active: filterDate === t.key }" @click="filterDate = t.key">
              {{ t.label }}<span class="dt-n">{{ t.n }}</span>
            </button>
          </div>

          <div class="toolbar">
            <el-button @click="selectAll">全选</el-button>
            <el-button @click="clearSel">清空</el-button>
            <el-button @click="openDateBar">📅 批量修改交易日期</el-button>
            <el-button @click="openAcctBar">💳 批量指定资金账号</el-button>
            <el-button type="primary" @click="scrollToPool">生成请款池项 →</el-button>
            <span class="spacer" />
            <el-button type="primary" @click="onPay">💰 登记付款</el-button>
            <el-button type="success" @click="onManual">✍ 手工新增流水</el-button>
            <el-button @click="load">↺ 刷新</el-button>
          </div>

          <!-- 批量改日期条 -->
          <div v-if="dateBar" class="inline-bar">
            <label>交易日期</label>
            <el-date-picker v-model="batchDate" type="date" value-format="YYYY-MM-DD" style="width:180px" />
            <el-button type="primary" size="small" @click="applyBatchDate">应用</el-button>
            <el-button size="small" @click="dateBar = false">取消</el-button>
          </div>
          <!-- 批量指定账号条 -->
          <div v-if="acctBar" class="inline-bar">
            <label>资金账号</label>
            <el-select v-model="batchAcct" filterable placeholder="选择资金账号" style="width:260px">
              <el-option v-for="a in accounts" :key="a.id" :label="a.name" :value="a.id" />
            </el-select>
            <el-button type="primary" size="small" @click="applyBatchAcct">应用</el-button>
            <el-button size="small" @click="acctBar = false">取消</el-button>
          </div>

          <div class="sel-info">已勾选 <b>{{ checkedFlows.length }}</b> 条 · 合计 ¥{{ money(checkedAmount) }} ｜ 勾选下方请款申请单可登记付款</div>

          <div class="table-wrap">
            <el-table :data="visibleFlows" size="small" border @selection-change="onFlowSelect" ref="flowTableRef">
              <el-table-column type="selection" width="42" :selectable="(r:any) => !r.pool_item_id && !r.req_id && r.status==='有效'" />
              <el-table-column label="流水号" width="150" prop="flow_no" />
              <el-table-column label="方向" width="80">
                <template #default="{ row }"><el-tag size="small" :type="row.direction==='in'?'success':'danger'">{{ row.direction==='in'?'收入':'支出' }}</el-tag></template>
              </el-table-column>
              <el-table-column label="交易日期" width="110" prop="trans_date" />
              <el-table-column label="金额" width="120" align="right">
                <template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template>
              </el-table-column>
              <el-table-column label="摘要" min-width="160" prop="summary" show-overflow-tooltip />
              <el-table-column label="资金账号" width="150">
                <template #default="{ row }"><span v-if="acctName(row.account_id)">{{ acctName(row.account_id) }}</span><span v-else class="muted">未指定</span></template>
              </el-table-column>
              <el-table-column label="关联请款申请单" width="150" prop="req_no" />
              <el-table-column label="状态" width="104">
                <template #default="{ row }">
                  <el-tag v-if="row.req_no" size="small" type="success">已生成请款单</el-tag>
                  <el-tag v-else-if="row.pool_item_id" size="small" type="warning">已入池</el-tag>
                  <el-tag v-else size="small" type="info">{{ row.status }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="来源" width="100" prop="source" />
              <el-table-column label="操作人" width="100" prop="created_by_name" />
              <el-table-column label="操作" width="160" fixed="right">
                <template #default="{ row }">
                  <template v-if="row.status==='有效'">
                    <el-button link type="primary" size="small" @click="onEdit(row)">编辑</el-button>
                    <el-button v-if="!row.req_id && !row.pool_item_id" link type="danger" size="small" @click="onDelete(row)">删除</el-button>
                    <el-button link type="danger" size="small" @click="onReverse(row)">红冲</el-button>
                  </template>
                  <span v-else class="sub">—</span>
                </template>
              </el-table-column>
            </el-table>
            <div class="empty" v-if="!visibleFlows.length">当前筛选条件下无流水。点「登记付款」或「手工新增流水」开始。</div>
          </div>

          <!-- 生成请款池项 -->
          <div class="pool-card" ref="poolCardRef">
            <div class="pool-hd"><b>生成请款池项</b><span class="cnt">批量指定科目 / 款项分类 / 产品分类，勾选流水后生成「待生成」池项</span></div>
            <div class="pool-form">
              <div class="frow"><label>会计科目</label><el-select v-model="batchSubject" filterable placeholder="选择科目" style="width:100%"><el-option v-for="s in subjects" :key="s.id" :label="s.label" :value="s.code" /></el-select></div>
              <div class="frow"><label>款项分类</label><el-select v-model="batchCat" style="width:100%"><el-option v-for="c in cats" :key="c.code" :label="c.label" :value="c.code" /></el-select></div>
              <div class="frow"><label>产品分类</label><el-select v-model="batchProd" style="width:100%"><el-option v-for="p in productCats" :key="p" :label="p" :value="p" /></el-select></div>
              <div class="frow"><label>申请日期</label><el-date-picker v-model="applyDate" type="date" value-format="YYYY-MM-DD" style="width:100%" /></div>
            </div>
            <div class="pool-preview" v-if="checkedFlows.length">
              <div class="pv-hd">将生成 {{ checkedFlows.length }} 条请款池项（待生成）</div>
              <el-table :data="checkedFlows" size="small" border max-height="260">
                <el-table-column type="index" width="44" />
                <el-table-column label="来源流水" width="150" prop="flow_no" />
                <el-table-column label="事项/用途" min-width="160" prop="summary" show-overflow-tooltip />
                <el-table-column label="科目" width="180">
                  <template #default="{ row }"><el-select v-model="row._subject" filterable size="small" style="width:100%"><el-option v-for="s in subjects" :key="s.id" :label="s.label" :value="s.code" /></el-select></template>
                </el-table-column>
                <el-table-column label="款项分类" width="120">
                  <template #default="{ row }"><el-select v-model="row._cat" size="small" style="width:100%"><el-option v-for="c in cats" :key="c.code" :label="c.label" :value="c.code" /></el-select></template>
                </el-table-column>
                <el-table-column label="产品分类" width="120">
                  <template #default="{ row }"><el-select v-model="row._prod" size="small" style="width:100%"><el-option v-for="p in productCats" :key="p" :label="p" :value="p" /></el-select></template>
                </el-table-column>
                <el-table-column label="金额" width="110" align="right"><template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template></el-table-column>
              </el-table>
            </div>
            <div class="pool-foot">
              <el-button type="success" :disabled="!checkedFlows.length || state.saving" :loading="state.saving" @click="submitToPool">确认生成请款池项</el-button>
              <span class="cnt">生成后到「请款池」页勾选生成请款申请单，单号会自动回填到这里</span>
            </div>
          </div>

          <div class="req-card">
            <div class="req-hd">请款申请单付款状态 <span class="cnt">由付款流水实时汇总，与核销状态解耦</span></div>
            <el-table :data="overview.requests" size="small" border height="320" @selection-change="onReqSelect" ref="reqTableRef">
              <el-table-column type="selection" width="42" :selectable="(r:any) => r.payStatus!=='done'" />
              <el-table-column label="请款申请单号" width="160" prop="no" />
              <el-table-column label="申请人" width="80" prop="applicant" />
              <el-table-column label="用途" min-width="180" prop="purpose" show-overflow-tooltip />
              <el-table-column label="请款金额" width="110" align="right"><template #default="{ row }"><span class="money">¥{{ money(row.cny) }}</span></template></el-table-column>
              <el-table-column label="已付 / 未付" width="200">
                <template #default="{ row }"><div class="amt-line"><span>已付 ¥{{ money(row.paid) }}</span><span>未付 ¥{{ money(row.unpaid) }}</span></div><el-progress :percentage="pct(row.paid,row.cny)" :show-text="false" :stroke-width="4" :color="progressColor(row.paid,row.cny)" /></template>
              </el-table-column>
              <el-table-column label="付款状态" width="150">
                <template #default="{ row }">
                  <button class="pay-btn" :class="row.payStatus" @click="openPayDetail(row)">
                    <i class="pdot"></i>{{ payBtnLabel(row) }}<span class="parrow">▸</span>
                  </button>
                </template>
              </el-table-column>
              <el-table-column label="核销状态" width="92"><template #default="{ row }"><el-tag size="small" :type="statusTag(row.woStatus)">{{ statusLabel(row.woStatus) }}</el-tag></template></el-table-column>
            </el-table>
          </div>
        </div>
      </div>
    </el-card>

    <!-- 付款状态行按钮 → 明细抽屉 -->
    <el-drawer v-model="state.detailDlg" size="520px" :with-header="false" destroy-on-close>
      <div class="dw" v-if="curReq">
        <div class="dw-hd">
          <div><h3>付款明细 · <span class="dwno">{{ curReq.no }}</span></h3><div class="dwsub">{{ curReq.purpose }}</div></div>
          <el-button text class="dw-x" @click="state.detailDlg=false">✕</el-button>
        </div>
        <div class="dw-bd">
          <div class="dwkv">
            <span class="k">申请人</span><span class="v">{{ curReq.applicant }}</span>
            <span class="k">付款状态</span><span class="v"><el-tag size="small" :type="payTag(curReq.payStatus)">{{ statusLabel(curReq.payStatus) }}</el-tag></span>
            <span class="k">核销状态</span><span class="v"><el-tag size="small" :type="statusTag(curReq.woStatus)">{{ statusLabel(curReq.woStatus) }}</el-tag></span>
          </div>
          <div class="dwsum">
            <div class="box"><div class="l">请款金额</div><div class="v">¥{{ money(curReq.cny) }}</div></div>
            <div class="box"><div class="l">已付</div><div class="v" style="color:#67c23a">¥{{ money(curReq.paid) }}</div></div>
            <div class="box"><div class="l">未付</div><div class="v" style="color:#f56c6c">¥{{ money(curReq.unpaid) }}</div></div>
          </div>
          <div class="dwh4">付款流水明细</div>
          <el-table :data="curReq.details || []" size="small" border>
            <el-table-column label="付款日期" width="100"><template #default="{ row }">{{ row.date }}</template></el-table-column>
            <el-table-column label="流水号" min-width="140" prop="no" />
            <el-table-column label="资金账号" min-width="120" prop="account" />
            <el-table-column label="金额" width="100" align="right"><template #default="{ row }"><span class="money">¥{{ money(row.amount) }}</span></template></el-table-column>
            <el-table-column label="摘要" min-width="140" prop="summary" show-overflow-tooltip />
          </el-table>
          <div class="dwempty" v-if="!curReq.details || !curReq.details.length">该请款申请单暂无付款流水，点击下方「登记付款」录入第一笔。</div>
        </div>
        <div class="dwft">
          <el-button @click="state.detailDlg=false">关闭</el-button>
          <el-button type="primary" v-if="curReq.payStatus!=='done'" @click="payFromDetail">登记付款</el-button>
        </div>
      </div>
    </el-drawer>

    <el-dialog v-model="state.payDlg" title="登记付款 · 现金及银行存款" width="640px" destroy-on-close>
      <div class="pair-box">
        <div v-for="r in selReqRows" :key="r.id" class="pair-line"><span class="lbl">请款申请单</span><span class="val">{{ r.no }} · {{ r.purpose }}</span><span class="rem">未付 ¥{{ money(r.unpaid) }}</span></div>
      </div>
      <el-alert type="warning" :closable="false" show-icon class="tip">
        <template #title>本笔付款记入现金及银行存款，不区分银行账户。付款与核销相互独立，是否核销完成不阻断付款，仅作提示。</template>
      </el-alert>
      <div class="form-grid">
        <div class="frow"><label>付款金额</label><el-input-number v-model="pay.amount" :min="0.01" :precision="2" :step="1000" style="width:100%" /></div>
        <div class="frow"><label>付款账户</label><el-input value="现金及银行存款" disabled /></div>
        <div class="frow full"><label>摘要</label><el-input v-model="pay.summary" placeholder="付款用途" /></div>
      </div>
      <template #footer>
        <el-button @click="state.payDlg=false">取消</el-button>
        <el-button type="primary" :loading="state.saving" @click="submitPay">确认付款</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="state.editDlg" title="编辑资金流水" width="600px" destroy-on-close>
      <div class="edit-flow-no" v-if="editTarget">流水号 {{ editTarget.flow_no }}<span v-if="editTarget.req_no"> · 关联请款单 {{ editTarget.req_no }}</span></div>
      <div class="form-grid">
        <div class="frow"><label>方向</label><el-radio-group v-model="editForm.direction"><el-radio-button value="out">支出</el-radio-button><el-radio-button value="in">收入</el-radio-button></el-radio-group></div>
        <div class="frow"><label>交易日期</label><el-date-picker v-model="editForm.trans_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></div>
        <div class="frow"><label>金额</label><el-input-number v-model="editForm.amount" :min="0.01" :precision="2" :step="100" style="width:100%" /></div>
        <div class="frow"><label>资金账号</label><el-select v-model="editForm.account_id" clearable filterable placeholder="未指定" style="width:100%"><el-option v-for="a in accounts" :key="a.id" :label="a.name" :value="a.id" /></el-select></div>
        <div class="frow full"><label>摘要</label><el-input v-model="editForm.summary" maxlength="255" placeholder="付款用途 / 事项说明" /></div>
      </div>
      <template #footer>
        <el-button @click="state.editDlg=false">取消</el-button>
        <el-button type="primary" :loading="state.saving" @click="submitEdit">保存修改</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="state.manualDlg" title="手工新增资金流水" width="600px" destroy-on-close>
      <div class="form-grid">
        <div class="frow"><label>方向</label><el-radio-group v-model="manual.direction"><el-radio-button value="out">支出</el-radio-button><el-radio-button value="in">收入</el-radio-button></el-radio-group></div>
        <div class="frow"><label>金额</label><el-input-number v-model="manual.amount" :min="0.01" :precision="2" :step="100" style="width:100%" /></div>
        <div class="frow"><label>交易日期</label><el-date-picker v-model="manual.trans_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></div>
        <div class="frow"><label>资金账号</label><el-select v-model="manual.account_id" clearable filterable placeholder="可不指定" style="width:100%"><el-option v-for="a in accounts" :key="a.id" :label="a.name" :value="a.id" /></el-select></div>
        <div class="frow"><label>关联请款申请单</label><el-select v-model="manual.req_id" clearable filterable placeholder="可不关联（如利息/手续费）" style="width:100%"><el-option v-for="r in overview.requests" :key="r.id" :label="r.no + ' · ' + r.purpose" :value="r.id" /></el-select></div>
        <div class="frow full"><label>摘要</label><el-input v-model="manual.summary" placeholder="如：银行手续费 / 利息收入 / 供应商退款" /></div>
      </div>
      <template #footer>
        <el-button @click="state.manualDlg=false">取消</el-button>
        <el-button type="primary" :loading="state.saving" @click="submitManual">确认新增</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  batchUpdateCashFlow, cashFlowToPool, createManualFlow, getCashFlowOverview,
  deleteCashFlow, getPoolAccounts, getSubjects, registerPayment, reverseCashFlow, updateCashFlow,
  type CashFlow, type CashFlowOverview, type FundAccountOption, type SubjectOption,
} from '@/api/cash-flow'

const emptySummary = { account:'现金及银行存款', opening_balance:0, balance:0, total_in:0, total_out:0, flow_count:0, paid_requests:0 }
const state = reactive({ selReq: [] as number[], saving: false, payDlg: false, manualDlg: false, detailDlg: false, editDlg: false })
const curReq = ref<any>(null)
const overview = ref<CashFlowOverview>({ flows: [], requests: [], summary: emptySummary })
const summary = computed(() => overview.value.summary)
const flows = computed(() => overview.value.flows)
const selReqRows = computed(() => overview.value.requests.filter((r:any) => state.selReq.includes(r.id)))
const pay = reactive({ amount: 0, summary: '' })
const manual = reactive({ direction: 'out' as 'in'|'out', amount: 0, summary: '', trans_date: '', req_id: null as number|null, account_id: null as number|null })
const editTarget = ref<CashFlow | null>(null)
const editForm = reactive({ direction: 'out' as 'in'|'out', amount: 0, summary: '', trans_date: '', account_id: null as number|null })
const reqTableRef = ref<any>(null)
const flowTableRef = ref<any>(null)
const poolCardRef = ref<any>(null)

// 批量筛选状态
const accounts = ref<FundAccountOption[]>([])
const subjects = ref<SubjectOption[]>([])
const filterAcct = ref<string|number>('all')  // 'all' | 'none' | 账号id | 'owner:主体名'
const collapsedOwners = ref<Record<string, boolean>>({})
const filterDate = ref('all')
const filterQuick = ref('all')
const flowSelected = ref<number[]>([])
const dateBar = ref(false)
const acctBar = ref(false)
const batchDate = ref('')
const batchAcct = ref<number|null>(null)
const batchSubject = ref('')
const batchCat = ref('purchase')
const batchProd = ref('沙发')
const applyDate = ref('')
const cats = [
  { code:'purchase', label:'采购款' },
  { code:'first_leg', label:'头程款' },
  { code:'overseas_warehouse', label:'海外仓款' },
  { code:'operation', label:'运营款' },
]
const productCats = ['沙发','硅胶盘','空气炸锅配件','厨房电器','户外用品','公摊费用','其他']

const money = (n:any) => Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const pct = (done:number, total:number) => total > 0 ? Math.min(100, Math.round(done / total * 100)) : 0
const progressColor = (done:number, total:number) => done >= total - 0.01 ? '#67c23a' : done > 0 ? '#e6a23c' : '#909399'
const statusLabel = (s:string) => ({ none:'未付', partial:'部分付款', done:'已付清' } as Record<string,string>)[s] || ({ none:'未核销', partial:'部分核销', done:'已核销' } as Record<string,string>)[s] || s
const statusTag = (s:string) => (s==='done'?'success':s==='partial'?'warning':'info') as any
const payTag = (s:string) => (s==='done'?'success':s==='partial'?'warning':'danger') as any
const payBtnLabel = (r:any) => r.payStatus === 'none' ? '未付 · 去付款' : (r.payStatus === 'partial' ? `部分付款 ${pct(r.paid,r.cny)}%` : '已付清 · 看明细')
function openPayDetail(row:any) { curReq.value = row; state.detailDlg = true }
function payFromDetail() {
  const r = curReq.value
  if (!r) return
  state.detailDlg = false
  state.selReq = [r.id]
  pay.amount = Number(Number(r.unpaid).toFixed(2))
  pay.summary = r.purpose
  state.payDlg = true
}
const acctName = (id:number|null|undefined) => id ? (accounts.value.find(a=>a.id===id)?.name || '') : ''

// 附加到流水的临时编辑字段
function decoratedFlows(): any[] {
  return flows.value.map((f:any) => ({
    ...f,
    _subject: f._subject ?? batchSubject.value,
    _cat: f._cat ?? batchCat.value,
    _prod: f._prod ?? batchProd.value,
  }))
}

const latestDate = computed(() => flows.value.reduce((m: string, f:any) => (f.trans_date||'') > m ? f.trans_date : m, '0000-00-00'))
const daysBetween = (a:string, b:string) => Math.round((new Date(b).getTime() - new Date(a).getTime()) / 86400000)
const dateTabs = computed(() => {
  const all = flows.value
  const latest = latestDate.value
  const month = latest.slice(0,7)
  const last7 = all.filter((f:any) => { const d = daysBetween(f.trans_date||'', latest); return d >= 0 && d <= 6 })
  const thisMonth = all.filter((f:any) => (f.trans_date||'').slice(0,7) === month)
  const months = [...new Set(all.map((f:any)=>(f.trans_date||'').slice(0,7)).filter(Boolean))].sort().reverse()
  const tabs: {key:string;label:string;n:number}[] = [
    { key:'all', label:'全部', n: all.length },
    { key:'last7', label:'最近 7 天', n: last7.length },
    { key:'month', label:'本月', n: thisMonth.length },
  ]
  months.forEach((m:any) => tabs.push({ key: m, label: `${m.slice(0,4)}年${Number(m.slice(5,7))}月`, n: all.filter((f:any)=>(f.trans_date||'').slice(0,7)===m).length }))
  return tabs
})

const acctCount = (id:number|null) => flows.value.filter((f:any)=> (f.account_id ?? null) === id).length

// 持有主体 → 资金账号 父子级分组
const UNKNOWN_OWNER = '未指定主体'
const ownerOfAccount = (id:number|null) => {
  if (id == null) return null
  const a = accounts.value.find(x => x.id === id)
  return a ? (a.owner_entity || UNKNOWN_OWNER) : null
}
const ownerGroups = computed(() => {
  const m = new Map<string, FundAccountOption[]>()
  accounts.value.forEach(a => {
    const key = a.owner_entity || UNKNOWN_OWNER
    if (!m.has(key)) m.set(key, [])
    m.get(key)!.push(a)
  })
  return [...m.entries()].map(([name, list]) => ({ name, list, count: list.reduce((s, a) => s + acctCount(a.id), 0) }))
})
const isOwnerActive = (name:string) => filterAcct.value === `owner:${name}`
const selectOwner = (name:string) => { filterAcct.value = `owner:${name}` }
const toggleOwner = (name:string) => { collapsedOwners.value[name] = !collapsedOwners.value[name] }

const checkedFlows = computed(() => decoratedFlows().filter((f:any)=> flowSelected.value.includes(f.id) && !f.pool_item_id && !f.req_id && f.status==='有效'))
const checkedAmount = computed(() => checkedFlows.value.reduce((s:number,f:any)=> s + Number(f.amount||0), 0))
const inPoolFlows = computed(() => flows.value.filter((f:any)=> f.pool_item_id && !f.req_id))
const generatedFlows = computed(() => flows.value.filter((f:any)=> f.req_id))

const visibleFlows = computed(() => decoratedFlows().filter((f:any) => {
  if (filterAcct.value !== 'all') {
    const fv = filterAcct.value
    if (typeof fv === 'string' && fv.startsWith('owner:')) {
      if (ownerOfAccount(f.account_id ?? null) !== fv.slice(6)) return false
    } else {
      const aid = fv === 'none' ? null : Number(fv)
      if ((f.account_id ?? null) !== aid) return false
    }
  }
  if (filterDate.value === 'last7') { const d = daysBetween(f.trans_date||'', latestDate.value); if (d < 0 || d > 6) return false }
  else if (filterDate.value === 'month') { if ((f.trans_date||'').slice(0,7) !== latestDate.value.slice(0,7)) return false }
  else if (filterDate.value !== 'all' && (f.trans_date||'').slice(0,7) !== filterDate.value) return false
  if (filterQuick.value === 'checked' && !flowSelected.value.includes(f.id)) return false
  if (filterQuick.value === 'inpool' && !f.pool_item_id) return false
  if (filterQuick.value === 'generated' && !f.req_id) return false
  return true
}))

function toggleQuick(k:string) { filterQuick.value = filterQuick.value === k ? 'all' : k }
function onFlowSelect(rows:any[]) { flowSelected.value = rows.map((r:any)=>r.id) }
function selectAll() { flowTableRef.value?.toggleAllSelection?.(); nextTick(()=>{ flowSelected.value = visibleFlows.value.filter((f:any)=>!f.pool_item_id&&!f.req_id&&f.status==='有效').map((f:any)=>f.id) }) }
function clearSel() { flowSelected.value = []; flowTableRef.value?.clearSelection?.() }
function openDateBar() { if (!checkedFlows.value.length) { ElMessage.warning('请先勾选流水'); return } batchDate.value = latestDate.value; dateBar.value = true; acctBar.value = false }
function openAcctBar() { if (!checkedFlows.value.length) { ElMessage.warning('请先勾选流水'); return } acctBar.value = true; dateBar.value = false }
function scrollToPool() { if (!checkedFlows.value.length) { ElMessage.warning('请先勾选流水'); return } poolCardRef.value?.scrollIntoView?.({ behavior:'smooth', block:'center' }) }

async function applyBatchDate() {
  if (!batchDate.value) { ElMessage.warning('请选择日期'); return }
  const ids = checkedFlows.value.map((f:any)=>f.id)
  try {
    const res = await batchUpdateCashFlow({ ids, trans_date: batchDate.value })
    dateBar.value = false
    await load()
    ElMessage.success(`已把 ${res.updated} 条流水交易日期改为 ${batchDate.value}`)
  } catch (e:any) { ElMessage.error(e?.response?.data?.detail || '批量改日期失败') }
}
async function applyBatchAcct() {
  if (!batchAcct.value) { ElMessage.warning('请选择资金账号'); return }
  const ids = checkedFlows.value.map((f:any)=>f.id)
  try {
    const res = await batchUpdateCashFlow({ ids, account_id: batchAcct.value })
    acctBar.value = false
    await load()
    ElMessage.success(`已把 ${res.updated} 条流水指定到「${acctName(batchAcct.value)}」`)
  } catch (e:any) { ElMessage.error(e?.response?.data?.detail || '批量指定账号失败') }
}

async function submitToPool() {
  const sel = checkedFlows.value
  if (!sel.length) { ElMessage.warning('请先勾选流水'); return }
  const missing = sel.filter((f:any)=>!f._subject)
  if (missing.length) { ElMessage.warning(`有 ${missing.length} 条流水未指定会计科目`); return }
  state.saving = true
  try {
    const items = sel.map((f:any)=>({
      flow_id: f.id,
      subject_code: f._subject || null,
      subject_name: subjects.value.find(s=>s.code===f._subject)?.name || null,
      category: f._cat || 'purchase',
      product_cat: f._prod || null,
      pay_account_id: f.account_id ?? null,
    }))
    const res = await cashFlowToPool({ items, apply_date: applyDate.value || undefined })
    await load()
    clearSel()
    ElMessage.success(`已生成 ${res.created.length} 条请款池项${res.skipped.length ? `，跳过 ${res.skipped.length} 条` : ''}`)
  } catch (e:any) { ElMessage.error(e?.response?.data?.detail || '生成池项失败') }
  finally { state.saving = false }
}

async function load() {
  overview.value = await getCashFlowOverview()
  accounts.value = await getPoolAccounts()
  subjects.value = await getSubjects()
  if (!applyDate.value) applyDate.value = latestDate.value
}
function onReqSelect(rows: any[]) { state.selReq = rows.map(r => r.id) }

function onPay() {
  if (!state.selReq.length) { ElMessage.warning('请先勾选请款申请单'); return }
  const rows = selReqRows.value
  pay.amount = Number(rows.reduce((a:number,r:any)=>a+Number(r.unpaid), 0).toFixed(2))
  pay.summary = rows.length === 1 ? rows[0].purpose : '多笔请款申请单付款'
  state.payDlg = true
}
async function submitPay() {
  if (!pay.amount || pay.amount <= 0) { ElMessage.warning('付款金额必须大于 0'); return }
  state.saving = true
  try {
    const res = await registerPayment({ req_ids: state.selReq, amount: pay.amount, summary: pay.summary })
    state.payDlg = false; state.selReq = []; reqTableRef.value?.clearSelection?.()
    await load()
    ElMessage.success(`登记付款 ${res.length} 笔 · ¥${money(pay.amount)}`)
  } catch (e:any) { ElMessage.error(e?.response?.data?.detail || '登记付款失败') }
  finally { state.saving = false }
}

function onManual() { manual.amount = 0; manual.summary = ''; manual.req_id = null; manual.account_id = null; manual.trans_date = ''; state.manualDlg = true }
async function submitManual() {
  if (!manual.amount || manual.amount <= 0) { ElMessage.warning('金额必须大于 0'); return }
  if (!manual.summary.trim()) { ElMessage.warning('请填写摘要'); return }
  state.saving = true
  try {
    await createManualFlow({ direction: manual.direction, amount: manual.amount, summary: manual.summary.trim(), trans_date: manual.trans_date || undefined, req_id: manual.req_id || undefined, account_id: manual.account_id || undefined })
    state.manualDlg = false; await load()
    ElMessage.success('已新增资金流水')
  } catch (e:any) { ElMessage.error(e?.response?.data?.detail || '新增失败') }
  finally { state.saving = false }
}

function onEdit(row: CashFlow) {
  editTarget.value = row
  editForm.direction = row.direction
  editForm.amount = Number(row.amount)
  editForm.summary = row.summary
  editForm.trans_date = row.trans_date
  editForm.account_id = row.account_id ?? null
  state.editDlg = true
}
async function submitEdit() {
  if (!editTarget.value) return
  if (!editForm.amount || editForm.amount <= 0) { ElMessage.warning('金额必须大于 0'); return }
  if (!editForm.summary.trim()) { ElMessage.warning('请填写摘要'); return }
  if (!editForm.trans_date) { ElMessage.warning('请选择交易日期'); return }
  state.saving = true
  try {
    await updateCashFlow(editTarget.value.id, {
      direction: editForm.direction,
      amount: editForm.amount,
      summary: editForm.summary.trim(),
      trans_date: editForm.trans_date,
      account_id: editForm.account_id,
    })
    state.editDlg = false
    await load()
    ElMessage.success('流水已更新')
  } catch (e:any) { ElMessage.error(e?.response?.data?.detail || '修改失败') }
  finally { state.saving = false }
}

async function onDelete(row: CashFlow) {
  try {
    await ElMessageBox.confirm(
      `确认删除流水 ${row.flow_no} · ¥${money(row.amount)}？此操作不可恢复，账户余额将自动重算。`,
      '删除流水', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch { return }
  try {
    await deleteCashFlow(row.id)
    await load()
    ElMessage.success('流水已删除')
  } catch (e:any) { ElMessage.error(e?.response?.data?.detail || '删除失败') }
}

async function onReverse(row: CashFlow) {
  try {
    await ElMessageBox.confirm(`确认红冲 ${row.flow_no} · ¥${money(row.amount)}？账户余额将回退，关联请款申请单付款状态自动重算。`, '红冲流水', { type: 'warning' })
    await reverseCashFlow(row.id)
    await load()
    ElMessage.success('已红冲，账户余额回退')
  } catch (e:any) { if (e !== 'cancel') ElMessage.error(e?.response?.data?.detail || '红冲失败') }
}

onMounted(load)
</script>

<style scoped>
.page { padding: 4px; }
.hd { display:flex; align-items:center; gap:10px; font-weight:600; }
.tip { margin-bottom: 12px; }
.stats { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-bottom:12px; }
.stat { background:#f8fafc; border:1px solid #ebeef5; border-radius:6px; padding:10px 14px; }
.stat .label { color:#909399; font-size:12px; } .stat .value { font-size:22px; font-weight:600; margin:2px 0; }
.stat .value small { font-size:12px; color:#909399; font-weight:400; margin-left:3px; }
.stat .sub { color:#909399; font-size:11px; }
.stat.in .value { color:#67c23a; } .stat.out .value { color:#f56c6c; } .stat.bal .value { color:#409eff; }
.batch-layout { display:flex; gap:12px; align-items:flex-start; }
.side { width:230px; flex:0 0 230px; background:#fafbfc; border:1px solid #ebeef5; border-radius:6px; padding:8px; }
.owner-grp { margin-top:2px; }
.owner-head { display:flex; align-items:center; gap:5px; padding:6px 7px; border-radius:4px; cursor:pointer; font-size:12px; font-weight:600; }
.owner-head:hover { background:#eef3fb; }
.owner-head.active { background:#e6f0ff; color:#409eff; }
.owner-head .arrow { font-size:9px; color:#909399; width:11px; flex:0 0 11px; text-align:center; }
.owner-head .owner-name { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.owner-head .owner-tag { font-size:10px; color:#b88230; background:#fdf6ec; border:1px solid #faecd8; border-radius:3px; padding:0 4px; font-weight:400; }
.owner-children { padding-left:17px; }
.acct-child { padding:5px 8px; }
.side__hd { font-weight:600; font-size:13px; padding:4px 6px 8px; }
.side__grp { margin-bottom:10px; }
.side__cap { color:#909399; font-size:11px; padding:4px 6px; }
.side-item { display:flex; justify-content:space-between; align-items:center; gap:6px; padding:6px 8px; border-radius:4px; cursor:pointer; font-size:12px; }
.side-item:hover { background:#eef3fb; }
.side-item.active { background:#e6f0ff; color:#409eff; font-weight:600; }
.side-item .lbl { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.side-item .cnt { color:#909399; font-size:11px; }
.main { flex:1; min-width:0; }
.date-tabs { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px; }
.date-tab { border:1px solid #dcdfe6; background:#fff; border-radius:4px; height:28px; padding:0 10px; font-size:12px; cursor:pointer; color:#606266; }
.date-tab:hover { border-color:#409eff; color:#409eff; }
.date-tab.active { background:#409eff; border-color:#409eff; color:#fff; }
.date-tab .dt-n { margin-left:5px; opacity:.8; font-size:11px; }
.toolbar { display:flex; align-items:center; gap:8px; margin-bottom:8px; flex-wrap:wrap; }
.toolbar .spacer { flex:1; }
.inline-bar { display:flex; align-items:center; gap:10px; background:#f8fafc; border:1px solid #ebeef5; border-radius:4px; padding:8px 12px; margin-bottom:8px; }
.inline-bar label { font-size:12px; color:#606266; }
.sel-info { color:#606266; font-size:12px; margin-bottom:8px; }
.table-wrap { border-radius:4px; }
.pool-card { margin-top:14px; border:1px solid #ebeef5; border-radius:6px; padding:12px; }
.pool-hd { font-size:13px; margin-bottom:10px; }
.pool-hd .cnt { color:#909399; font-size:12px; font-weight:400; margin-left:10px; }
.pool-form { display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:10px; }
.pool-preview { margin:10px 0; }
.pv-hd { font-size:12px; color:#606266; margin-bottom:6px; }
.pool-foot { display:flex; align-items:center; gap:12px; }
.pool-foot .cnt { color:#909399; font-size:12px; }
.req-card { margin-top:14px; border:1px solid #ebeef5; border-radius:6px; overflow:hidden; }
.req-hd { padding:9px 12px; background:#fafbfc; border-bottom:1px solid #ebeef5; font-weight:600; font-size:13px; }
.req-hd .cnt { color:#909399; font-weight:400; margin-left:10px; font-size:12px; }
.money { font-family:ui-monospace,Menlo,monospace; text-align:right; }
.amt-line { display:flex; justify-content:space-between; font-size:10px; color:#606266; margin-bottom:2px; }
.sub { color:#909399; font-size:10px; }
.muted { color:#c0c4cc; }
.empty { text-align:center; color:#909399; padding:20px; font-size:12px; }
.pair-box { background:#f8fafc; border:1px solid #ebeef5; border-radius:4px; padding:8px 12px; margin-bottom:14px; max-height:160px; overflow:auto; }
.pair-line { display:flex; gap:10px; align-items:center; font-size:12px; line-height:2; }
.pair-line .lbl { color:#909399; width:48px; flex:0 0 48px; } .pair-line .val { flex:1; } .pair-line .rem { color:#e6a23c; text-align:right; }
.edit-flow-no { background:#f8fafc; border:1px solid #ebeef5; border-radius:4px; padding:8px 12px; margin-bottom:14px; font-size:12px; color:#606266; }
.form-grid { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.frow { display:flex; align-items:center; gap:8px; } .frow.full { grid-column:1/-1; }
.frow label { width:90px; flex:0 0 90px; text-align:right; color:#606266; font-size:12px; }
/* 付款状态行按钮 */
.pay-btn { display:inline-flex; align-items:center; gap:5px; height:26px; padding:0 9px; border-radius:4px; border:1px solid; font-size:11.5px; font-weight:600; cursor:pointer; font-family:inherit; white-space:nowrap; transition:.15s; }
.pay-btn .pdot { width:6px; height:6px; border-radius:50%; flex:0 0 6px; }
.pay-btn .parrow { font-size:10px; opacity:.7; }
.pay-btn.none { background:#fef0f0; color:#f56c6c; border-color:#fbc4c4; }
.pay-btn.none .pdot { background:#f56c6c; }
.pay-btn.none:hover { background:#f56c6c; color:#fff; border-color:#f56c6c; }
.pay-btn.none:hover .pdot { background:#fff; }
.pay-btn.partial { background:#fdf6ec; color:#b88230; border-color:#faecd8; }
.pay-btn.partial .pdot { background:#e6a23c; }
.pay-btn.partial:hover { background:#e6a23c; color:#fff; border-color:#e6a23c; }
.pay-btn.partial:hover .pdot { background:#fff; }
.pay-btn.done { background:#f0f9eb; color:#529b2e; border-color:#e1f3d8; }
.pay-btn.done .pdot { background:#67c23a; }
.pay-btn.done:hover { background:#67c23a; color:#fff; border-color:#67c23a; }
.pay-btn.done:hover .pdot { background:#fff; }
/* 明细抽屉 */
.dw { display:flex; flex-direction:column; height:100%; }
.dw-hd { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; padding:4px 0 14px; border-bottom:1px solid #ebeef5; }
.dw-hd h3 { margin:0 0 4px; font-size:16px; } .dw-hd .dwno { color:#409eff; font-weight:600; }
.dw-hd .dwsub { color:#909399; font-size:12px; } .dw-hd .dw-x { padding:2px 6px; font-size:14px; color:#909399; }
.dw-bd { flex:1; overflow:auto; padding-top:16px; }
.dwkv { display:grid; grid-template-columns:80px 1fr; gap:8px 10px; font-size:12px; margin-bottom:16px; }
.dwkv .k { color:#909399; } .dwkv .v { color:#303133; }
.dwsum { display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin-bottom:18px; }
.dwsum .box { border:1px solid #ebeef5; border-radius:5px; padding:10px 11px; }
.dwsum .box .l { font-size:11px; color:#909399; margin-bottom:4px; }
.dwsum .box .v { font-size:16px; font-weight:600; font-variant-numeric:tabular-nums; }
.dwh4 { font-weight:600; font-size:13px; margin-bottom:10px; padding-left:8px; border-left:3px solid #409eff; }
.dwempty { text-align:center; color:#909399; padding:18px; font-size:12px; }
.dwft { display:flex; justify-content:flex-end; gap:10px; padding-top:14px; border-top:1px solid #ebeef5; }
@media (max-width:1100px){ .batch-layout{flex-direction:column;} .side{width:100%;flex:1 1 auto;} .stats{grid-template-columns:repeat(2,1fr);} .pool-form{grid-template-columns:repeat(2,1fr);} .form-grid{grid-template-columns:1fr;} }
</style>
