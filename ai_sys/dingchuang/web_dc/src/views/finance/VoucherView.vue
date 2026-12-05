<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">记账凭证</span>
        <div class="card-header__actions">
          <el-select v-model="filterEntity" clearable placeholder="全部主体" style="width: 150px">
            <el-option label="内地公司" value="mainland" />
            <el-option label="中国香港公司" value="hk" />
          </el-select>
          <el-select v-model="filterSource" clearable placeholder="全部凭证类型" style="width: 180px">
            <el-option label="业务凭证（全部）" value="business" />
            <el-option label="其他请款申请单凭证" value="other_payment_request" />
            <el-option label="请款申请单凭证" value="payment_request" />
            <el-option label="收款单凭证" value="receipt" />
            <el-option label="手工凭证" value="manual" />
          </el-select>
          <el-input v-model="keyword" placeholder="凭证号 / 摘要 / 来源单号" clearable style="width: 240px" />
          <el-button type="primary" @click="openForm()">＋ 新增手工凭证</el-button>
        </div>
      </div>
    </template>

    <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px">
      业务凭证由单据审批过账自动生成（请款申请单 / 收款单，带来源单号且不可手工修改）；手工凭证用于调整、补记、计提等无前置单据场景，可录入分录、保存草稿/过账、作废。香港主体按 HKFRS 科目，万里汇手续费单独列借方行。
    </el-alert>

    <!-- 年月页签筛选 -->
    <div class="ym-filter">
      <div class="ym-filter__line">
        <span class="ym-filter__label">年份</span>
        <div class="ym-tabs">
          <button v-for="yt in yearTabs" :key="yt.key" type="button" class="ym-tab"
            :class="{ 'ym-tab--active': filterYear === yt.key }" @click="pickYear(yt.key)">{{ yt.label }}</button>
        </div>
      </div>
      <div class="ym-filter__line">
        <span class="ym-filter__label">年月</span>
        <div class="ym-tabs">
          <button v-for="ym in monthTabs" :key="ym" type="button" class="ym-tab"
            :class="{ 'ym-tab--active': filterYM === ym }" @click="filterYM = ym">{{ ym === 'all' ? (filterYear === 'all' ? '全部年月' : '全年') : ym }}</button>
        </div>
        <span class="ym-filter__tip">{{ filterYear === 'all' ? '已列出全部年份的年月，点选可筛选到某年某月' : '选年份后默认全年，也可点单个月份' }}</span>
      </div>
    </div>

    <div v-if="filtered.length" class="acct-summary">
      <div class="acct-summary__head">
        <span>表头合计 · 按付款账号</span>
        <span class="acct-summary__hint">随筛选条件联动</span>
      </div>
      <div class="acct-summary__grid">
        <div v-for="g in accountGroups" :key="g.name" class="acct-summary__item">
          <div class="acct-summary__label">{{ g.name }}</div>
          <div class="acct-summary__amount">{{ money(g.amount) }}</div>
          <div class="acct-summary__count">{{ g.count }} 张</div>
        </div>
        <div class="acct-summary__item acct-summary__item--total">
          <div class="acct-summary__label">全部账号合计</div>
          <div class="acct-summary__amount">{{ money(accountTotal) }}</div>
          <div class="acct-summary__count">{{ filtered.length }} 张</div>
        </div>
        <div class="acct-summary__item acct-summary__item--expense">
          <div class="acct-summary__label">累计费用支出</div>
          <div class="acct-summary__amount">¥ {{ money(expenseTotal) }}</div>
          <div class="acct-summary__count">{{ expenseCount }} 笔借方分录 · 含押金/购置费</div>
        </div>
      </div>
    </div>

    <!-- 批量操作栏：勾选手工凭证后显示 -->
    <div v-if="selectedRows.length" class="batch-bar">
      <span class="batch-bar__info">已选 <b>{{ selectedRows.length }}</b> 张手工凭证
        <span class="batch-bar__detail">（草稿 {{ postable.length }} · 已过账 {{ unpostable.length }}）</span>
      </span>
      <el-button type="success" size="small" :disabled="!postable.length || batchLoading" :loading="batchLoading" @click="batchPost">批量记账</el-button>
      <el-button type="warning" size="small" :disabled="!unpostable.length || batchLoading" :loading="batchLoading" @click="batchUnpost">批量取消记账</el-button>
      <el-button size="small" link @click="clearSelection">清空选择</el-button>
    </div>

    <el-table v-loading="loading" :data="filtered" stripe border size="small" ref="tableRef"
      @selection-change="onSelectionChange">
      <el-table-column type="selection" width="46" :selectable="selectableRow" />
      <el-table-column prop="voucher_no" label="凭证号" width="160" />
      <el-table-column prop="voucher_date" label="日期" width="110" />
      <el-table-column label="主体" width="110">
        <template #default="{ row }"><el-tag :type="row.entity === 'hk' ? 'warning' : 'primary'" size="small">{{ row.entity_label }}</el-tag></template>
      </el-table-column>
      <el-table-column label="凭证类型" width="140">
        <template #default="{ row }">
          <el-tag :type="typeTagType(row.source_type)" size="small">{{ srcLabel(row.source_type) }}</el-tag>
          <div style="font-size: 11px; color: #909399; margin-top: 2px">{{ kindLabel(row.voucher_kind) }}</div>
        </template>
      </el-table-column>
      <el-table-column label="摘要 / 借贷科目" min-width="320">
        <template #default="{ row }">
          <div class="summary-cell">
            <div class="summary-cell__text">{{ row.summary || '—' }}</div>
            <div v-for="e in (row.entries || [])" :key="e.id || e.line_no" class="summary-cell__entry">
              <span class="entry-dir" :class="e.direction === 'debit' ? 'entry-dir--debit' : 'entry-dir--credit'">{{ e.direction === 'debit' ? '借' : '贷' }}</span>
              <span>{{ e.subject }}</span>
            </div>
            <div v-if="!(row.entries || []).length" class="summary-cell__empty">无分录明细</div>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="发生额" width="130" align="right">
        <template #default="{ row }">{{ row.currency }} {{ money(row.total_debit) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }"><el-tag :type="statusTagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag></template>
      </el-table-column>
      <el-table-column label="制单人" width="130">
        <template #default="{ row }">{{ row.created_by_name || (isManual(row) ? '手工录入' : '系统自动') }}</template>
      </el-table-column>
      <el-table-column prop="source_no" label="来源单号" width="160">
        <template #default="{ row }">{{ row.source_no || '—' }}</template>
      </el-table-column>
      <el-table-column label="来源请款池单号" width="150"><template #default="{ row }"><span style="font-size:12px">{{ row.pool_no || '—' }}</span></template></el-table-column>
      <el-table-column label="产品分类" width="100"><template #default="{ row }">{{ row.product_cat || '—' }}</template></el-table-column>
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">查看凭证</el-button>
          <el-button v-if="isManual(row) && row.status !== 'void'" link type="primary" @click="editManual(row)">编辑</el-button>
          <el-button v-if="isManual(row) && row.status !== 'void'" link type="danger" @click="doVoid(row.id)">作废</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 凭证详情 -->
    <el-dialog v-model="detailVisible" title="记账凭证" width="860px">
      <el-alert
        v-if="current"
        :type="isManual(current) ? 'warning' : 'info'"
        :closable="false"
        show-icon
        style="margin-bottom: 12px"
      >
        {{ isManual(current) ? '手工凭证：手工录入分录，可作废或参照生成新凭证。' : '业务凭证：由单据审批过账自动生成，不可直接修改或作废。' }}
      </el-alert>
      <el-descriptions v-if="current" :column="3" border size="small" style="margin-bottom: 12px">
          <el-descriptions-item label="凭证号">{{ current.voucher_no }}</el-descriptions-item>
          <el-descriptions-item label="日期">{{ current.voucher_date }}</el-descriptions-item>
          <el-descriptions-item label="主体">{{ current.entity_label }}</el-descriptions-item>
          <el-descriptions-item label="凭证类型">
            <el-tag :type="typeTagType(current.source_type)" size="small">{{ srcLabel(current.source_type) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="凭证类别">{{ kindLabel(current.voucher_kind) }}</el-descriptions-item>
          <el-descriptions-item label="来源单号">{{ current.source_no || '—' }}</el-descriptions-item>
          <el-descriptions-item label="币种">{{ current.currency }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ statusLabel(current.status) }}</el-descriptions-item>
          <el-descriptions-item label="制单人">{{ current.created_by_name || (isManual(current) ? '手工录入' : '系统自动') }}</el-descriptions-item>
          <el-descriptions-item label="摘要" :span="3">{{ current.summary }}</el-descriptions-item>
          <el-descriptions-item label="备注/附件号" :span="3">{{ current.remark || '—' }}</el-descriptions-item>
          <el-descriptions-item label="付款账户" :span="3">{{ current.pay_account_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="收款信息" :span="3">{{ current.rcv_name || '—' }} ｜ {{ valueToLabel(current.account_type || '') }} ｜ {{ current.rcv_account || '—' }}</el-descriptions-item>
          <el-descriptions-item label="收款备注" :span="3">{{ current.rcv_remark || '—' }}</el-descriptions-item>
        </el-descriptions>
      <el-table v-if="current" :data="current.entries" size="small" border>
          <el-table-column label="方向" width="60">
            <template #default="{ row }"><el-tag :type="row.direction === 'debit' ? 'success' : 'danger'" size="small">{{ row.direction === 'debit' ? '借' : '贷' }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="subject" label="科目" min-width="260" />
          <el-table-column label="借方" width="130" align="right">
            <template #default="{ row }">{{ row.direction === 'debit' ? money(row.amount) : '—' }}</template>
          </el-table-column>
          <el-table-column label="贷方" width="130" align="right">
            <template #default="{ row }">{{ row.direction === 'credit' ? money(row.amount) : '—' }}</template>
          </el-table-column>
          <el-table-column label="辅助核算" min-width="240">
            <template #default="{ row }">
              <span v-if="row.is_fee">万里汇手续费</span>
              <template v-else-if="row.auxiliaries?.length">
                <el-tag v-for="a in row.auxiliaries" :key="a.dimension_code" size="small" type="info" style="margin-right: 4px">
                  {{ dimName(a.dimension_code) }}：{{ a.ref_code }} {{ a.ref_name }}
                </el-tag>
              </template>
              <span v-else>{{ row.auxiliary || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="说明" min-width="150">
            <template #default="{ row }">{{ row.summary || '—' }}</template>
          </el-table-column>
        </el-table>
      <div v-if="current" style="text-align: right; margin-top: 12px; font-weight: 600">
        合计：借 {{ current.currency }} {{ money(current.total_debit) }} ＝ 贷 {{ money(current.total_credit) }}
      </div>
      <div v-if="current" class="attach-section">
        <div class="attach-title">
          <span>附件</span>
          <el-upload :show-file-list="false" :http-request="handleVoucherUpload" :before-upload="beforeVoucherUpload">
            <el-button link type="primary" size="small" :loading="uploading">上传附件</el-button>
          </el-upload>
        </div>
        <div v-for="att in current.attachments || []" :key="att.id" class="attach-row">
          <el-link type="primary" @click="handleVoucherDownload(att)">{{ att.file_name }}</el-link>
          <span class="sub-text">{{ fileSize(att.file_size) }}</span>
          <el-button link type="danger" size="small" @click="handleVoucherRemove(att)">删除</el-button>
        </div>
        <div v-if="!(current.attachments || []).length" class="sub-text">暂无附件</div>
      </div>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
        <el-button type="primary" :disabled="!current || !isManual(current) || current.status === 'void'" @click="editManual(current)">编辑凭证</el-button>
        <el-button :disabled="!current || current.status === 'void'" @click="copyToManual(current)">参照生成手工凭证</el-button>
        <el-button type="danger" :disabled="!current || !isManual(current) || current.status === 'void'" @click="doVoid(current && current.id)">作废</el-button>
      </template>
    </el-dialog>

    <!-- 新增手工凭证 -->
    <el-dialog v-model="formVisible" :title="editingId ? '编辑手工凭证 ' + editingNo : '新增手工凭证'" width="1180px" :close-on-click-modal="false">
      <el-form :model="form" label-width="86px" size="small">
        <el-row :gutter="12">
          <el-col :span="6">
            <el-form-item label="凭证类别">
              <el-select v-model="form.voucher_kind" style="width: 100%">
                <el-option label="记账凭证（记）" value="journal" />
                <el-option label="收款凭证（收）" value="receipt" />
                <el-option label="付款凭证（付）" value="payment" />
                <el-option label="转账凭证（转）" value="transfer" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="凭证日期">
              <el-date-picker v-model="form.voucher_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="主体">
              <el-select v-model="form.entity" style="width: 100%" :disabled="!!editingId">
                <el-option label="内地公司" value="mainland" />
                <el-option label="中国香港公司" value="hk" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="凭证号">
              <el-input :value="editingNo || '保存后自动生成'" disabled />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="币种">
              <el-select v-model="form.currency" style="width: 100%">
                <el-option label="CNY 人民币" value="CNY" />
                <el-option label="HKD 港币" value="HKD" />
                <el-option label="USD 美元" value="USD" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="汇率">
              <el-input-number v-model="form.exchange_rate" :min="0.000001" :precision="6" :controls="false" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="摘要">
              <el-input v-model="form.summary" placeholder="例如：计提11月办公租金" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注/附件号">
              <el-input v-model="form.remark" placeholder="选填：合同编号、发票号等" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <div class="section-title">分录明细 <span>至少两行；科目只能选启用的末级科目；辅助核算按科目配置自动展开、从档案选择且必填；借贷必须平衡</span></div>
      <el-table :data="formEntries" size="small" border :row-class-name="rowClassName">
        <el-table-column type="index" label="行" width="50" align="center" />
        <el-table-column label="方向" width="92">
          <template #default="{ row, $index }">
            <el-select v-model="row.direction" style="width: 100%" @change="onDirectionChange($index)">
              <el-option label="借" value="debit" />
              <el-option label="贷" value="credit" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="科目" min-width="240">
          <template #default="{ row, $index }">
            <el-select v-model="row.subject" filterable placeholder="请选择末级科目" style="width: 100%" @change="onSubjectChange($index)">
              <el-option v-for="s in subjectOptions" :key="s.value" :label="s.label" :value="s.value" />
            </el-select>
            <div v-if="dimsOf(row.subject).length" class="aux-dims-tip">需填：{{ dimsOf(row.subject).map(d => d.name).join('、') }}</div>
          </template>
        </el-table-column>
        <el-table-column label="辅助核算" min-width="300">
          <template #default="{ row, $index }">
            <div v-if="dimsOf(row.subject).length" class="aux-cell">
              <div v-for="d in dimsOf(row.subject)" :key="d.code" class="aux-field">
                <span class="aux-label">{{ d.name }}</span>
                <!-- 产品分类：改为弹窗选择，列出全部新品项目分类，避免远程搜索下拉反复查找 -->
                <el-input v-if="d.code === 'product_category'"
                  :model-value="row.auxiliaries[d.code]?.name || ''" readonly
                  placeholder="点击选择产品分类" class="cat-picker-trigger" @click="openCatPicker(row, $index)" />
                <el-select v-else v-model="row.auxiliaries[d.code]" filterable remote clearable value-key="ref_id"
                  :remote-method="archiveRemote(d.code)" :loading="archiveLoading[d.code]"
                  :placeholder="`搜索${d.name}档案`" style="flex: 1" @change="touchRow($index)">
                  <el-option v-for="a in archiveOptions[d.code] || []" :key="a.id" :label="`${a.code} ${a.name}`" :value="a" />
                </el-select>
              </div>
            </div>
            <span v-else class="aux-none">—</span>
          </template>
        </el-table-column>
        <el-table-column label="分录说明" min-width="150">
          <template #default="{ row }"><el-input v-model="row.summary" placeholder="选填" /></template>
        </el-table-column>
        <el-table-column label="借方金额" width="130" align="right">
          <template #default="{ row }">
            <el-input-number v-model="row.debit" :min="0" :precision="2" :controls="false" style="width: 100%" />
          </template>
        </el-table-column>
        <el-table-column label="贷方金额" width="130" align="right">
          <template #default="{ row }">
            <el-input-number v-model="row.credit" :min="0" :precision="2" :controls="false" style="width: 100%" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="70" align="center">
          <template #default="{ $index }">
            <el-button link type="danger" @click="removeEntry($index)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div style="margin-top: 8px"><el-button size="small" @click="addEntry">＋ 添加分录行</el-button></div>

      <div class="balance-bar">
        <span>借方合计 <b>{{ money(debitTotal) }}</b></span>
        <span>贷方合计 <b>{{ money(creditTotal) }}</b></span>
        <span>差额 <b :class="balanceOk ? 'ok' : 'bad'">{{ money(Math.abs(diff)) }}</b></span>
        <el-tag :type="balanceOk ? 'success' : 'danger'" size="small">{{ balanceText }}</el-tag>
      </div>

      <template #footer>
        <span class="form-hint">{{ editingId ? '修改保留凭证号/制单人/附件，分录被替换；主体不可改' : '手工凭证不经过分录配置规则，保存后按主体+日期自动编号。' }}</span>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button :loading="formLoading" @click="submitManual('draft')">保存草稿</el-button>
        <el-button type="success" :loading="formLoading" @click="submitManual('posted')">保存并过账</el-button>
      </template>
    </el-dialog>

    <!-- 产品分类选择弹窗：列出全部新品项目分类（含一级/二级），点选即填入当前分录行 -->
    <el-dialog v-model="catPickerVisible" title="选择产品分类" width="640px" append-to-body>
      <el-input v-model="catPickerKeyword" placeholder="输入分类名称过滤" clearable style="margin-bottom: 12px" />
      <el-table :data="filteredCatOptions" height="420" border size="small" highlight-current-row
        :row-class-name="catPickerRowClass" @row-click="pickCategory">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="name" label="产品分类" min-width="300" />
        <el-table-column prop="code" label="ID" width="80" align="center" />
      </el-table>
      <div class="cat-picker-tip">共 {{ filteredCatOptions.length }} 个分类 · 数据来自「产品分类（新品项目）」，与采购单口径一致</div>
      <template #footer>
        <el-button @click="catPickerVisible = false">取消</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox, type UploadRequestOptions } from 'element-plus'
import {
  listSubjects, listDimensions, searchAuxArchives,
  type AccountingSubject, type AuxiliaryDimension, type AuxArchive,
} from '@/api/accounting'
import {
  listVouchers, getVoucher, createManualVoucher, updateManualVoucher, voidVoucher,
  batchPostVouchers, batchUnpostVouchers,
  uploadVoucherAttachment, deleteVoucherAttachment, downloadVoucherAttachment,
  VALUE_TO_ACCOUNT_TYPE, type Voucher, type VoucherAttachment,
  type ManualVoucherPayload, type EntryAuxiliary,
} from '@/api/finance_v2'

type ManualEntry = {
  direction: 'debit' | 'credit'
  subject: string
  auxiliary: string
  summary: string
  debit: number | undefined
  credit: number | undefined
  auxiliaries: Record<string, AuxArchive>
}

const loading = ref(false)
const rows = ref<Voucher[]>([])
const keyword = ref('')
const filterEntity = ref('')
const filterSource = ref('')
// 年月页签：'all' 表示不筛选；否则为 'YYYY' 或 'YYYY-MM'
const filterYear = ref('all')
const filterYM = ref('all')
// 从凭证数据中提取出现的年份（倒序），加上「全部」
const allYears = computed(() => {
  const set = new Set<string>()
  for (const v of rows.value) {
    const y = (v.voucher_date || '').slice(0, 4)
    if (y) set.add(y)
  }
  return [...set].sort((a, b) => b.localeCompare(a))
})
const yearTabs = computed(() => [
  { key: 'all', label: '全部' },
  ...allYears.value.map(y => ({ key: y, label: y + ' 年' })),
])
// 年月页签只列出实际有凭证的年月（空月份不显示）
// 年份「全部」→ 列出所有出现过的年月；否则只列该年出现过的年月
const monthTabs = computed(() => {
  const set = new Set<string>()
  for (const v of rows.value) {
    const d = v.voucher_date || ''
    if (filterYear.value !== 'all' && !d.startsWith(filterYear.value)) continue
    const ym = d.slice(0, 7) // YYYY-MM
    if (/^\d{4}-\d{2}$/.test(ym)) set.add(ym)
  }
  return ['all', ...[...set].sort((a, b) => a.localeCompare(b))]
})
const pickYear = (y: string) => {
  filterYear.value = y
  filterYM.value = 'all' // 换年后年月默认全年
}
const detailVisible = ref(false)
const current = ref<Voucher | null>(null)
const uploading = ref(false)

const formVisible = ref(false)
const formLoading = ref(false)
const editingId = ref<number | null>(null)
const editingNo = ref('')
const subjectOptions = ref<Array<{ value: string; label: string }>>([])
const dimensions = ref<AuxiliaryDimension[]>([])
const subjectAuxMap = ref<Record<string, string[]>>({})
const archiveOptions = reactive<Record<string, AuxArchive[]>>({})
const archiveLoading = reactive<Record<string, boolean>>({})
const errorRows = ref<number[]>([])
const form = reactive({
  entity: 'mainland',
  voucher_date: '',
  voucher_kind: 'journal',
  currency: 'CNY',
  exchange_rate: 1,
  summary: '',
  remark: '',
})
const formEntries = ref<ManualEntry[]>([])

const localToday = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const money = (n: unknown) => Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const dimName = (code: string) => dimensions.value.find(d => d.code === code)?.name || code
// 辅助核算维度完全由会计科目上的配置决定
const dimsOf = (subject: string): AuxiliaryDimension[] => {
  const code = (subject || '').split(/\s+/)[0]
  const codes = subjectAuxMap.value[code] || []
  return codes
    .map(c => dimensions.value.find(d => d.code === c))
    .filter((d): d is AuxiliaryDimension => !!d)
}
const archiveRemote = (code: string) => (q: string) => searchArchive(code, q)
const searchArchive = async (code: string, keyword: string) => {
  archiveLoading[code] = true
  try {
    archiveOptions[code] = await searchAuxArchives(code, keyword || '', 50)
  } catch {
    archiveOptions[code] = []
  } finally {
    archiveLoading[code] = false
  }
}
const touchRow = (index: number) => {
  errorRows.value = errorRows.value.filter(i => i !== index)
}

// ---- 产品分类弹窗选择（全部新品项目分类，替代远程搜索下拉） ----
const catPickerVisible = ref(false)
const catPickerKeyword = ref('')
const catPickerOptions = ref<AuxArchive[]>([])
const catPickerRow = ref<ManualEntry | null>(null)
const catPickerRowIndex = ref(-1)
const filteredCatOptions = computed(() => {
  const kw = catPickerKeyword.value.trim().toLowerCase()
  if (!kw) return catPickerOptions.value
  return catPickerOptions.value.filter(a => a.name.toLowerCase().includes(kw) || a.code.toLowerCase().includes(kw))
})
const catPickerRowClass = ({ row }: { row: AuxArchive }) =>
  catPickerRow.value?.auxiliaries['product_category']?.id === row.id ? 'cat-row-selected' : ''
const openCatPicker = async (row: ManualEntry, index: number) => {
  catPickerRow.value = row
  catPickerRowIndex.value = index
  catPickerKeyword.value = ''
  catPickerVisible.value = true
  try {
    // 一次取全部产品分类（后端上限 100，当前 16 个足够），不做远程搜索
    catPickerOptions.value = await searchAuxArchives('product_category', '', 100)
  } catch {
    catPickerOptions.value = []
  }
}
const pickCategory = (a: AuxArchive) => {
  if (!catPickerRow.value) return
  catPickerRow.value.auxiliaries['product_category'] = a
  touchRow(catPickerRowIndex.value)
  catPickerVisible.value = false
}
const rowClassName = ({ rowIndex }: { rowIndex: number }) =>
  errorRows.value.includes(rowIndex) ? 'aux-error-row' : ''
const onSubjectChange = (index: number) => {
  const e = formEntries.value[index]
  if (!e) return
  const allowed = dimsOf(e.subject).map(d => d.code)
  Object.keys(e.auxiliaries || {}).forEach(k => { if (!allowed.includes(k)) delete e.auxiliaries[k] })
  touchRow(index)
  if (allowed.length) ElMessage.info(`该科目已配置辅助核算维度：${dimsOf(e.subject).map(d => d.name).join('、')}`)
}
const isManual = (v: Voucher) => v.source_type === 'manual'
const srcLabel = (s: string) => ({
  other_payment_request: '其他请款申请单凭证', payment_request: '请款申请单凭证',
  receipt: '收款单凭证', manual: '手工凭证',
} as Record<string, string>)[s] || s
const typeTagType = (s: string) => (s === 'manual' ? 'warning' : s === 'receipt' ? 'success' : s === 'other_payment_request' ? 'info' : 'primary')
const statusLabel = (s: string) => ({ draft: '草稿', posted: '已过账', void: '已作废' } as Record<string, string>)[s] || s
const statusTagType = (s: string) => (s === 'posted' ? 'success' : s === 'void' ? 'info' : 'warning')
const kindLabel = (k?: string) => ({ journal: '记账凭证', receipt: '收款凭证', payment: '付款凭证', transfer: '转账凭证' } as Record<string, string>)[k || 'journal'] || k || '记账凭证'
const valueToLabel = (v: string) => VALUE_TO_ACCOUNT_TYPE[v] || v

const debitTotal = computed(() => formEntries.value.reduce((s, e) => s + (Number(e.debit) || 0), 0))
const creditTotal = computed(() => formEntries.value.reduce((s, e) => s + (Number(e.credit) || 0), 0))
const diff = computed(() => Math.round((debitTotal.value - creditTotal.value) * 100) / 100)
const balanceOk = computed(() => debitTotal.value > 0 && diff.value === 0)
const balanceText = computed(() => {
  if (debitTotal.value === 0 && creditTotal.value === 0) return '尚未录入金额'
  return balanceOk.value ? '借贷平衡' : `借贷不平，差额 ${money(Math.abs(diff.value))}`
})

const filtered = computed(() => rows.value.filter(v => {
  // 年月页签筛选
  if (filterYear.value !== 'all' && !(v.voucher_date || '').startsWith(filterYear.value)) return false
  if (filterYM.value !== 'all' && !(v.voucher_date || '').startsWith(filterYM.value)) return false
  if (filterEntity.value && v.entity !== filterEntity.value) return false
  if (filterSource.value === 'business') {
    if (isManual(v)) return false
  } else if (filterSource.value && v.source_type !== filterSource.value) return false
  if (!keyword.value) return true
  const kw = keyword.value.toLowerCase()
  return [v.voucher_no, v.summary, v.source_no].join(' ').toLowerCase().includes(kw)
}))

// 累计费用支出：当前筛选范围内全部借方分录合计（含押金、购置费、办公费等；贷方为银行存款，不计入）
const expenseEntries = computed(() =>
  filtered.value.flatMap(v => (v.entries || []).filter(e => e.direction === 'debit'))
)
const expenseTotal = computed(() => expenseEntries.value.reduce((s, e) => s + (Number(e.amount) || 0), 0))
const expenseCount = computed(() => expenseEntries.value.length)

const accountGroups = computed(() => {
  const map = new Map<string, { name: string; count: number; amount: number }>()
  for (const v of filtered.value) {
    const name = v.pay_account_name || '未指定付款账号'
    const g = map.get(name) || { name, count: 0, amount: 0 }
    g.count += 1
    g.amount += Number(v.total_debit) || 0
    map.set(name, g)
  }
  return [...map.values()].sort((a, b) => b.amount - a.amount)
})
const accountTotal = computed(() =>
  filtered.value.reduce((sum, v) => sum + (Number(v.total_debit) || 0), 0)
)

const load = async () => {
  loading.value = true
  try { rows.value = await listVouchers() } finally { loading.value = false }
}
const loadSubjects = async () => {
  const list: AccountingSubject[] = await listSubjects({ is_active: true })
  const byId = new Map(list.map(s => [s.id, s]))
  const fullPath = (s: AccountingSubject) => {
    const parts: string[] = []
    let cur: AccountingSubject | undefined = s
    const seen = new Set<number>()
    while (cur && !seen.has(cur.id)) {
      seen.add(cur.id)
      parts.unshift(cur.name)
      cur = cur.parent_id != null ? byId.get(cur.parent_id) : undefined
    }
    return parts.join('/')
  }
  subjectOptions.value = list.filter(s => s.is_leaf).map(s => ({
    value: `${s.code} ${s.name}`, label: `${s.code} ${fullPath(s)}`,
  }))
  subjectAuxMap.value = Object.fromEntries(list.map(s => [s.code, s.auxiliary_codes || []]))
}
const loadDimensions = async () => {
  dimensions.value = await listDimensions({ is_active: true })
}
onMounted(() => { load(); loadSubjects(); loadDimensions() })

const openDetail = async (row: Voucher) => {
  current.value = await getVoucher(row.id)
  detailVisible.value = true
}

const blankEntry = (direction: 'debit' | 'credit' = 'debit'): ManualEntry => ({
  direction, subject: '', auxiliary: '', summary: '', debit: undefined, credit: undefined, auxiliaries: {},
})

const openForm = (editFrom?: Voucher | null, copyFrom?: Voucher | null) => {
  const editing = !!editFrom && !copyFrom
  editingId.value = editing ? editFrom!.id : null
  editingNo.value = editing ? editFrom!.voucher_no : ''
  form.entity = (editFrom || copyFrom)?.entity || 'mainland'
  form.voucher_date = editing ? editFrom!.voucher_date : localToday()
  form.voucher_kind = (editFrom || copyFrom)?.voucher_kind || 'journal'
  form.currency = (editFrom || copyFrom)?.currency || 'CNY'
  form.exchange_rate = editing
    ? Number((editFrom as unknown as { exchange_rate?: number })?.exchange_rate || 1)
    : 1
  form.summary = editing ? editFrom!.summary : (copyFrom ? `参照 ${copyFrom.voucher_no}：${copyFrom.summary}` : '')
  form.remark = (editFrom || copyFrom)?.remark || ''
  const src = editFrom || copyFrom
  formEntries.value = src
    ? src.entries.map(e => ({
        direction: e.direction as 'debit' | 'credit',
        subject: e.subject,
        auxiliary: e.auxiliary || '',
        summary: e.summary || '',
        debit: e.direction === 'debit' ? e.amount : undefined,
        credit: e.direction === 'credit' ? e.amount : undefined,
        auxiliaries: Object.fromEntries(
          (e.auxiliaries || []).map(a => [a.dimension_code, { id: a.ref_id, code: a.ref_code, name: a.ref_name } as AuxArchive]),
        ),
      }))
    : [blankEntry('debit'), blankEntry('credit')]
  errorRows.value = []
  detailVisible.value = false
  formVisible.value = true
}
const editManual = (row?: Voucher | null) => {
  if (row && isManual(row) && row.status !== 'void') openForm(row)
}
const onDirectionChange = (index: number) => {
  const e = formEntries.value[index]
  if (!e) return
  if (e.direction === 'credit' && e.debit) { e.credit = e.debit; e.debit = undefined }
  if (e.direction === 'debit' && e.credit) { e.debit = e.credit; e.credit = undefined }
}
const addEntry = () => formEntries.value.push(blankEntry())
const removeEntry = (index: number) => {
  if (formEntries.value.length <= 2) return ElMessage.warning('至少保留两行分录')
  formEntries.value.splice(index, 1)
}

const submitManual = async (status: 'draft' | 'posted') => {
  if (!form.voucher_date || !form.entity) return ElMessage.warning('凭证日期和主体必填')
  if (!(form.exchange_rate > 0)) return ElMessage.warning('汇率必须大于 0')
  if (!form.summary.trim()) return ElMessage.warning('摘要必填')
  if (formEntries.value.some(e => !e.subject)) return ElMessage.warning('每行分录都要选择科目')
  if (!formEntries.value.some(e => e.direction === 'debit' && Number(e.debit) > 0) ||
      !formEntries.value.some(e => e.direction === 'credit' && Number(e.credit) > 0)) {
    return ElMessage.warning('借贷双方都要有金额')
  }
  if (!balanceOk.value) return ElMessage.warning('借贷不平，请检查金额')

  // 辅助核算由科目配置驱动：该科目配了哪些维度，就必须选齐哪些档案
  const missing: string[] = []
  formEntries.value.forEach((e, i) => {
    for (const d of dimsOf(e.subject)) {
      if (!e.auxiliaries?.[d.code]) missing.push(`第 ${i + 1} 行「${d.name}」`)
    }
  })
  if (missing.length) {
    errorRows.value = formEntries.value
      .map((e, i) => dimsOf(e.subject).some(d => !e.auxiliaries?.[d.code]) ? i : -1)
      .filter(i => i >= 0)
    return ElMessage.warning(`请补齐辅助核算：${missing.slice(0, 3).join('、')}${missing.length > 3 ? ' 等' : ''}`)
  }
  errorRows.value = []

  const payload: ManualVoucherPayload = {
    entity: form.entity,
    voucher_date: form.voucher_date,
    voucher_kind: form.voucher_kind,
    currency: form.currency,
    exchange_rate: form.exchange_rate,
    summary: form.summary.trim(),
    remark: form.remark.trim() || null,
    status,
    entries: formEntries.value.map(e => ({
      direction: e.direction,
      subject: e.subject,
      amount: Number(e.direction === 'debit' ? e.debit : e.credit),
      auxiliary: e.auxiliary.trim() || null,
      summary: e.summary.trim() || null,
      auxiliaries: dimsOf(e.subject).map(d => {
        const a = e.auxiliaries?.[d.code]
        return a ? { dimension_code: d.code, ref_id: a.id, ref_code: a.code, ref_name: a.name } : null
      }).filter((x): x is EntryAuxiliary => !!x),
    })),
  }
  formLoading.value = true
  try {
    const eid = editingId.value
    const saved = eid ? await updateManualVoucher(eid, payload) : await createManualVoucher(payload)
    ElMessage.success(eid
      ? `${saved.voucher_no} 已修改并${status === 'posted' ? '过账' : '存为草稿'}`
      : `${saved.voucher_no} 已${status === 'posted' ? '过账' : '保存为草稿'}`)
    formVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(`保存失败：${(err as Error).message || err}`)
  } finally {
    formLoading.value = false
  }
}


const fileSize = (bytes: number) => {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

const beforeVoucherUpload = (file: File) => {
  if (file.size > 20 * 1024 * 1024) {
    ElMessage.warning('单个附件不能超过 20MB')
    return false
  }
  return true
}

const handleVoucherUpload = async (options: UploadRequestOptions) => {
  if (!current.value) return
  uploading.value = true
  try {
    await uploadVoucherAttachment(current.value.id, options.file as File)
    ElMessage.success('附件已上传')
    current.value = await getVoucher(current.value.id)
    await load()
  } finally {
    uploading.value = false
  }
}

const handleVoucherDownload = async (att: VoucherAttachment) => {
  try {
    await downloadVoucherAttachment(att.id, att.file_name)
  } catch (err) {
    ElMessage.error(`下载失败：${(err as Error).message || err}`)
  }
}

const handleVoucherRemove = async (att: VoucherAttachment) => {
  try {
    await ElMessageBox.confirm(`确定删除附件「${att.file_name}」吗？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  await deleteVoucherAttachment(att.id)
  ElMessage.success('附件已删除')
  if (current.value) current.value = await getVoucher(current.value.id)
  await load()
}

const copyToManual = (row?: Voucher | null) => { if (row) openForm(null, row) }

/* ---------- 批量记账 / 取消记账：仅手工凭证 ---------- */
const tableRef = ref<{ clearSelection: () => void } | null>(null)
const selectedRows = ref<Voucher[]>([])
const batchLoading = ref(false)
// 只有手工凭证可勾选；已作废凭证不参与
const selectableRow = (row: Voucher) => isManual(row) && row.status !== 'void'
const postable = computed(() => selectedRows.value.filter(r => r.status === 'draft'))
const unpostable = computed(() => selectedRows.value.filter(r => r.status === 'posted'))
const onSelectionChange = (rows: Voucher[]) => { selectedRows.value = rows }
const clearSelection = () => { tableRef.value?.clearSelection(); selectedRows.value = [] }
// 筛选条件变化时清空勾选，避免跨筛选误操作
watch([filterYear, filterYM, filterEntity, filterSource, keyword], () => {
  if (selectedRows.value.length) clearSelection()
})

const runBatch = async (kind: 'post' | 'unpost') => {
  const targets = kind === 'post' ? postable.value : unpostable.value
  const label = kind === 'post' ? '批量记账' : '批量取消记账'
  if (!targets.length) return
  let detail = `将对 ${targets.length} 张手工凭证${kind === 'post' ? '记账（过账前会校验借贷平衡）' : '取消记账（退回草稿）'}。`
  if (kind === 'post') detail += '借贷不平的凭证会被跳过，其余正常过账。'
  try {
    await ElMessageBox.confirm(detail, label, { type: 'warning' })
  } catch {
    return
  }
  batchLoading.value = true
  try {
    const ids = targets.map(r => r.id)
    const res = kind === 'post' ? await batchPostVouchers(ids) : await batchUnpostVouchers(ids)
    if (res.failed_count) {
      const reasons = res.failed.slice(0, 3).map(f => `${f.voucher_no || f.id}：${f.reason}`).join('；')
      ElMessage.warning(`${label}完成：成功 ${res.succeeded_count} 张，跳过 ${res.failed_count} 张（${reasons}${res.failed_count > 3 ? ' 等' : ''}）`)
    } else {
      ElMessage.success(`${label}成功：${res.succeeded_count} 张凭证`)
    }
    clearSelection()
    await load()
  } catch (err) {
    ElMessage.error(`${label}失败：${(err as Error).message || err}`)
  } finally {
    batchLoading.value = false
  }
}
const batchPost = () => runBatch('post')
const batchUnpost = () => runBatch('unpost')

const doVoid = async (id?: number | null) => {
  if (!id) return
  try {
    await ElMessageBox.confirm('确认作废该手工凭证？作废后不可恢复。', '提示', { type: 'warning' })
    const updated = await voidVoucher(id)
    ElMessage.success(`${updated.voucher_no} 已作废`)
    detailVisible.value = false
    await load()
  } catch (err) {
    if (err !== 'cancel' && err !== 'close') ElMessage.error(`作废失败：${(err as Error).message || err}`)
  }
}
</script>

<style scoped>
.ym-filter { background: #fff; border: 1px solid #ebeef5; border-radius: 4px; padding: 10px 14px 12px; margin-bottom: 12px; }
.ym-filter__line { display: flex; align-items: flex-start; gap: 12px; padding-top: 8px; }
.ym-filter__line + .ym-filter__line { border-top: 1px dashed #ebeef5; margin-top: 8px; }
.ym-filter__label { flex: 0 0 40px; font-size: 13px; color: #606266; line-height: 30px; }
.ym-filter__tip { font-size: 12px; color: #909399; line-height: 30px; margin-left: 4px; }
.ym-tabs { display: flex; flex-wrap: wrap; gap: 3px; flex: 1; }
.ym-tab { position: relative; border: 0; background: none; padding: 6px 12px 8px; font-size: 13px; color: #606266; cursor: pointer; border-radius: 4px 4px 0 0; font-family: inherit; }
.ym-tab:hover { color: #409eff; background: #f5f9ff; }
.ym-tab--active { color: #409eff; font-weight: 600; }
.ym-tab--active::after { content: ""; position: absolute; left: 6px; right: 6px; bottom: 0; height: 2px; background: #409eff; border-radius: 2px; }
.batch-bar { display: flex; align-items: center; gap: 10px; background: #f4f4f5; border: 1px solid #e9e9eb; border-radius: 4px; padding: 8px 12px; margin-bottom: 12px; }
.batch-bar__info { font-size: 13px; color: #606266; margin-right: auto; }
.batch-bar__info b { color: #409eff; font-size: 15px; }
.batch-bar__detail { font-size: 12px; color: #909399; }
.acct-summary { background: #fff; border: 1px solid #ebeef5; border-radius: 4px; padding: 12px 14px; margin-bottom: 12px; }
.acct-summary__head { display: flex; align-items: baseline; gap: 10px; font-size: 14px; font-weight: 600; margin-bottom: 10px; }
.acct-summary__hint { font-size: 12px; color: #909399; font-weight: 400; }
.acct-summary__grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; }
.acct-summary__item { background: #f5f7fa; border-radius: 4px; padding: 10px 12px; }
.acct-summary__item--total { background: #ecf5ff; border: 1px solid #d9ecff; }
.acct-summary__label { font-size: 12px; color: #606266; margin-bottom: 4px; }
.acct-summary__amount { font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; }
.acct-summary__item--total .acct-summary__amount { color: #409eff; }
.acct-summary__item--expense { background: #fdf6ec; border: 1px solid #f5dab1; }
.acct-summary__item--expense .acct-summary__amount { color: #e6a23c; }
.acct-summary__count { font-size: 12px; color: #909399; margin-top: 2px; }
.card-header { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; }
.card-header__title { font-weight: 600; }
.card-header__actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.summary-cell { line-height: 1.55; }
.summary-cell__text { color: #303133; word-break: break-all; }
.summary-cell__entry { font-size: 11px; color: #606266; margin-top: 2px; }
.summary-cell__empty { font-size: 11px; color: #c0c4cc; }
.entry-dir { display: inline-block; min-width: 16px; padding: 0 3px; margin-right: 4px; border-radius: 2px; font-size: 11px; text-align: center; }
.entry-dir--debit { background: #f0f9eb; color: #529b2e; border: 1px solid #e1f3d8; }
.entry-dir--credit { background: #fdf6ec; color: #b88230; border: 1px solid #faecd8; }
.section-title { font-weight: 600; margin: 4px 0 10px; font-size: 14px; }
.section-title span { font-size: 12px; color: #909399; font-weight: 400; margin-left: 8px; }
.balance-bar { display: flex; gap: 28px; align-items: center; justify-content: flex-end; padding: 12px 4px; font-size: 13px; flex-wrap: wrap; }
.balance-bar b { font-size: 16px; font-variant-numeric: tabular-nums; }
.balance-bar b.ok { color: #67c23a; }
.balance-bar b.bad { color: #f56c6c; }
.form-hint { float: left; font-size: 12px; color: #909399; }
.attach-section { margin-top: 14px; border-top: 1px solid #ebeef5; padding-top: 10px; }
.attach-title { display: flex; align-items: center; gap: 10px; font-weight: 600; margin-bottom: 6px; }
.attach-row { display: flex; align-items: center; gap: 10px; padding: 3px 0; }
.sub-text { font-size: 12px; color: #909399; }
.aux-cell { display: flex; flex-direction: column; gap: 4px; }
.aux-field { display: flex; align-items: center; gap: 5px; }
.aux-label { flex: 0 0 42px; font-size: 12px; color: #409eff; text-align: right; }
.aux-dims-tip { font-size: 11px; color: #409eff; margin-top: 2px; }
.aux-none { color: #c0c4cc; }
:deep(.aux-error-row) { background: #fef0f0 !important; }
.cat-picker-trigger { cursor: pointer; }
:deep(.cat-picker-trigger .el-input__inner) { cursor: pointer; }
.cat-picker-tip { font-size: 12px; color: #909399; margin-top: 8px; }
:deep(.cat-row-selected) { background: #ecf5ff !important; }
</style>
