<template>
  <div class="page">
    <el-card shadow="never" class="card">
      <template #header>
        <div class="card-head">
          <span class="card-head__title">{{ pageTitle }}</span>
          <el-tooltip
            placement="bottom"
            :content="
              isPicks
                ? '从「品类ASIN库」勾选加入的重点监控名单，销售数据仍取自最新快照'
                : '数据来源：工具数据导入 → 商品查询中已打「产品分类」的 ASIN，同一 ASIN 只取最新一天快照'
            "
          >
            <el-tag size="small" type="info" effect="plain">
              {{ isPicks ? '名单：勾选加入' : '来源：商品查询 · 已分类' }}
            </el-tag>
          </el-tooltip>
          <span class="card-head__count">当前 {{ total }} 个</span>
          <div class="card-head__actions">
            <ColumnSettingsPopover
              :columns="settingItems"
              :sort-by="sortBy"
              :sort-order="sortOrder"
              :sortable-keys="sortableKeys"
              note="费用列旺/淡季共用同一套顺序；设置按浏览器本地记忆"
              @toggle="handleColumnToggle"
              @move="handleColumnMove"
              @reset="resetColumnSettings"
              @sort-change="handleColumnSort"
            />
            <el-button :loading="exporting" @click="handleExport">
              <el-icon><Download /></el-icon>{{ exporting ? exportProgress || '导出中…' : '导出 Excel' }}
            </el-button>
            <el-button :loading="loading" @click="refreshAll">
              <el-icon><Refresh /></el-icon>刷新
            </el-button>
          </div>
        </div>
      </template>

      <div class="workspace">
        <aside class="sidebar">
          <div class="sidebar__col">
            <div class="sidebar__title">产品分类</div>
            <ul class="nav-list">
              <li
                class="nav-item"
                :class="{ 'nav-item--active': query.category_id === undefined }"
                @click="pickCategory(null)"
              >
                <span class="nav-item__label">全部 ASIN</span>
                <span class="nav-item__count">{{ totalAsin }}</span>
              </li>
              <template v-for="group in categoryNav" :key="group.category_id">
                <li
                  class="nav-item"
                  :class="{
                    'nav-item--parent': group.children.length > 0,
                    'nav-item--active': query.category_id === group.category_id,
                  }"
                  :title="group.children.length ? '含子分类合计' : ''"
                  @click="pickCategory(group.category_id)"
                >
                  <span class="nav-item__label">{{ group.category_name }}</span>
                  <span class="nav-item__count">{{ group.count }}</span>
                </li>
                <li
                  v-for="child in group.children"
                  :key="child.category_id"
                  class="nav-item nav-item--child"
                  :class="{ 'nav-item--active': query.category_id === child.category_id }"
                  @click="pickCategory(child.category_id)"
                >
                  <span class="nav-item__label" :title="child.category_name">
                    {{ child.category_name }}
                  </span>
                  <span class="nav-item__count">{{ child.count }}</span>
                </li>
              </template>
              <li v-if="!summary.categories.length" class="nav-empty">
                还没有 ASIN，去「商品查询」给商品打上产品分类
              </li>
            </ul>
          </div>
        </aside>

        <div class="workspace__main">
          <div v-if="!isPicks" class="season-scope">
            <span class="season-scope__label">盈亏费用</span>
            <span
              class="season-tab"
              :class="{ 'season-tab--active': feeSeason === 'np' }"
              @click="feeSeason = 'np'"
            >淡季</span>
            <span
              class="season-tab"
              :class="{ 'season-tab--active': feeSeason === 'pk' }"
              @click="feeSeason = 'pk'"
            >旺季</span>
            <span class="season-scope__hint">尺寸/重量已统一换算为 cm / g，无费用数据的行为空</span>
          </div>

          <div v-if="!isPicks" class="fee-scope">
            <span class="fee-scope__label">费用采集</span>
            <span
              v-for="tab in feeStatusTabs"
              :key="tab.value || 'all'"
              class="fee-tab"
              :class="{ 'fee-tab--active': query.fee_status === tab.value }"
              @click="pickFeeStatus(tab.value)"
            >
              {{ tab.label }}
              <span class="fee-tab__count">{{ tab.count }}</span>
            </span>
          </div>

          <div class="market-scope">
            <div class="market-scope__row">
              <span class="market-scope__label">范围</span>
              <span
                class="market-tab"
                :class="{ 'market-tab--active': !query.market && !query.region }"
                @click="pickMarketAll"
              >
                全部
                <span class="market-tab__count">{{ allMarketsCount }}</span>
              </span>
              <span
                v-for="group in marketRegionGroups"
                :key="group.code"
                class="market-tab"
                :class="{ 'market-tab--active': !query.market && query.region === group.code }"
                @click="pickRegion(group.code)"
              >
                {{ group.label }}
                <span class="market-tab__count">{{ group.count }}</span>
              </span>
            </div>
            <div v-if="activeRegionGroup" class="market-scope__row">
              <span class="market-scope__label">站点</span>
              <span
                class="market-tab"
                :class="{ 'market-tab--active': !query.market }"
                @click="pickRegionAll"
              >
                全部
                <span class="market-tab__count">{{ activeRegionGroup.count }}</span>
              </span>
              <span
                v-for="item in activeRegionGroup.markets"
                :key="item.market"
                class="market-tab"
                :class="{ 'market-tab--active': query.market === item.market }"
                @click="pickMarket(item.market)"
              >
                {{ item.label }}
                <span class="market-tab__count">{{ item.count }}</span>
              </span>
            </div>
          </div>

          <div class="filters">
            <el-input
              v-model="query.keyword"
              placeholder="ASIN / 标题 / 品牌 / SKU"
              clearable
              style="width: 240px"
              @keyup.enter="handleFilterChange"
              @clear="handleFilterChange"
            />
            <el-select
              v-model="query.brand"
              placeholder="全部品牌"
              clearable
              filterable
              style="width: 170px"
              @change="handleFilterChange"
            >
              <el-option v-for="brand in brands" :key="brand" :label="brand" :value="brand" />
            </el-select>
            <el-select
              v-model="smallFilter"
              placeholder="全部类目"
              clearable
              filterable
              style="width: 200px"
              @change="handleFilterChange"
            >
              <el-option
                v-for="item in smallCategoryOptions"
                :key="item.value"
                :label="`${item.label}（${item.count}）`"
                :value="item.value"
              />
              <el-option
                v-if="summary.uncategorized_small_count"
                label="未归类（无小类目）"
                :value="UNCATEGORIZED_SMALL"
              />
            </el-select>
            <el-button type="primary" @click="handleFilterChange">查询</el-button>
            <el-button @click="resetFilters">重置</el-button>
            <el-checkbox
              v-if="!isPicks"
              v-model="query.latest_only"
              @change="handleFilterChange"
            >
              只看最新批次
            </el-checkbox>
            <span v-if="!isPicks && summary.stale_total" class="stale-hint">
              {{ summary.stale_total }} 个 ASIN 已掉出最新批次
            </span>
            <el-button
              v-if="!isPicks"
              type="warning"
              plain
              :disabled="!selection.length"
              @click="openAddPicks"
            >
              <el-icon><Star /></el-icon>加入竞品库{{ selection.length ? `（${selection.length}）` : '' }}
            </el-button>
            <el-button
              v-if="!isPicks"
              type="primary"
              plain
              :disabled="!selection.length"
              :loading="queueSaving"
              @click="pushToFeeQueue"
            >
              <el-icon><Download /></el-icon>FBA费用采集{{ selection.length ? `（${selection.length}）` : '' }}
            </el-button>
            <el-tooltip
              v-if="!isPicks"
              content="把勾选的 ASIN 拼成逗号分隔文本，可粘贴到卖家精灵、1688 等批量框"
              placement="top"
            >
              <el-button plain :disabled="!selection.length" @click="openAsinCopy">
                <el-icon><CopyDocument /></el-icon>复制 ASIN{{ selection.length ? `（${selection.length}）` : '' }}
              </el-button>
            </el-tooltip>
            <el-button
              v-if="isPicks"
              type="danger"
              plain
              :disabled="!selection.length"
              @click="removeSelectedPicks"
            >
              移出竞品库{{ selection.length ? `（${selection.length}）` : '' }}
            </el-button>
          </div>

          <el-table
            ref="libraryTable"
            v-loading="loading"
            :data="rows"
            row-key="id"
            :default-sort="{
              prop: sortBy ? actualKeyOf(sortBy) : 'category_small_bsr',
              order: sortOrder === 'desc' ? 'descending' : 'ascending',
            }"
            border
            stripe
            :height="tableHeight"
            :empty-text="
              isPicks
                ? '竞品库还是空的：去「品类ASIN库」勾选 ASIN 后点「加入竞品库」'
                : '暂无 ASIN：在「商品查询」里给商品设置产品分类后会自动出现在这里'
            "
            @sort-change="onSortChange"
            @selection-change="onSelectionChange"
          >
            <el-table-column v-if="!isPicks" type="selection" width="42" />
            <el-table-column
              v-for="column in orderedColumns"
              :key="column.key"
              :prop="column.key"
              :label="column.label"
              :width="column.width"
              :sortable="column.sortable ? 'custom' : false"
              show-overflow-tooltip
            >
              <template #default="{ row }">
                <el-tag
                  v-if="column.key === 'category_name'"
                  size="small"
                  type="primary"
                  effect="plain"
                >
                  {{ row.category_name }}
                </el-tag>
                <el-tooltip
                  v-else-if="column.key === 'pick_flag'"
                  :content="row.pick_remark || '已加入竞品库'"
                  :disabled="!row.pick_flag"
                  placement="top"
                >
                  <span class="pick-flag">
                    <el-icon v-if="row.pick_flag" color="#f59e0b"><Star /></el-icon>
                    <span v-else class="pick-flag__none">—</span>
                  </span>
                </el-tooltip>
                <el-tooltip
                  v-else-if="column.key === 'created_at' && row.in_latest_batch === false"
                  :content="`不在 ${row.market} 站最新批次（${row.market_batch_date}）里，显示的是它最后出现那天的数据`"
                  placement="top"
                >
                  <el-tag size="small" type="warning" effect="plain">
                    {{ row.created_at }}（已掉榜）
                  </el-tag>
                </el-tooltip>
                <span v-else-if="column.key === 'airfryer_qt'" class="capacity-cell">
                  <span v-if="row.airfryer_qt != null" class="capacity-cell__main">
                    {{ Number(row.airfryer_qt).toFixed(2) }}
                  </span>
                  <span v-else class="capacity-cell__none">—</span>
                </span>
                <span v-else-if="column.key === 'airfryer_l'" class="capacity-cell capacity-cell--alt">
                  <span v-if="row.airfryer_qt != null">
                    {{ (Number(row.airfryer_qt) * LITRE_PER_QT).toFixed(2) }}
                  </span>
                  <span v-else class="capacity-cell__none">—</span>
                </span>
                <span v-else-if="column.key === 'airfryer_qt2'" class="capacity-cell">
                  <span v-if="row.airfryer_qt2 != null" class="capacity-cell__main">
                    {{ Number(row.airfryer_qt2).toFixed(2) }}
                  </span>
                  <span v-else class="capacity-cell__none">—</span>
                </span>
                <span v-else-if="column.key === 'airfryer_qt2_l'" class="capacity-cell capacity-cell--alt">
                  <span v-if="row.airfryer_qt2 != null">
                    {{ (Number(row.airfryer_qt2) * LITRE_PER_QT).toFixed(2) }}
                  </span>
                  <span v-else class="capacity-cell__none">—</span>
                </span>
                <CellValue
                  v-else-if="column.key === 'image_url' || column.key === 'main_image_url'"
                  :value="row.image_url || row.main_image_url"
                  type="image"
                  :column="column.key"
                />
                <el-link
                  v-else-if="column.key === 'asin' && productHref(row)"
                  :href="productHref(row)"
                  target="_blank"
                  rel="noopener"
                  type="primary"
                  :underline="true"
                >
                  {{ row.asin }}
                </el-link>
                <el-link
                  v-else-if="column.key === 'category_small_bsr' && row.category_small_url"
                  :href="String(row.category_small_url)"
                  target="_blank"
                  rel="noopener"
                  type="primary"
                  :underline="true"
                  title="打开亚马逊类目榜单"
                >
                  {{ row.category_small_bsr }}
                </el-link>
                <CellValue
                  v-else
                  :value="row[column.key]"
                  :type="column.type"
                  :column="column.key"
                />
              </template>
            </el-table-column>
            <el-table-column label="操作" :width="isPicks ? 190 : 170" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openDetail(row)">详情</el-button>
                <el-button v-if="!isPicks" link type="primary" @click="openCategory(row)">分类</el-button>
                <el-button link type="primary" @click="openSpec(row)">规格</el-button>
                <el-button
                  v-if="isPicks"
                  link
                  type="danger"
                  @click="removeOnePick(row)"
                >移出</el-button>
              </template>
            </el-table-column>
          </el-table>

          <div class="pager">
            <el-pagination
              v-model:current-page="query.page"
              v-model:page-size="query.page_size"
              :total="total"
              :page-sizes="[20, 50, 100, 200]"
              layout="total, sizes, prev, pager, next, jumper"
              background
              @size-change="load"
              @current-change="load"
            />
          </div>
        </div>
      </div>
    </el-card>

    <el-drawer v-model="drawerVisible" size="52%" title="ASIN 详情">
      <template #header>
        <div class="drawer-head">
          <span class="drawer-head__title">ASIN 详情</span>
          <el-tag v-if="current" size="small" type="info">
            {{ marketLabel(current.market) }}
          </el-tag>
          <el-tag v-if="current" size="small">{{ current.asin }}</el-tag>
          <div class="drawer-head__actions">
            <el-link
              v-if="current && productHref(current)"
              :href="productHref(current)"
              target="_blank"
              rel="noopener"
              type="primary"
              :underline="false"
            >
              打开亚马逊页面
            </el-link>
          </div>
        </div>
      </template>

      <div v-if="current" class="detail">
        <div class="detail__head">
          <el-image
            v-if="current.main_image_url || current.image_url"
            :src="String(current.main_image_url || current.image_url)"
            :preview-src-list="[String(current.main_image_url || current.image_url)]"
            preview-teleported
            fit="contain"
            class="detail__image"
          />
          <div class="detail__meta">
            <div class="detail__title">{{ current.title || '无标题' }}</div>
            <div class="detail__tags">
              <el-tag size="small" type="primary" effect="plain">
                {{ current.category_name }}
              </el-tag>
              <el-tag v-if="current.brand" size="small" type="info" effect="plain">
                {{ current.brand }}
              </el-tag>
              <el-tag v-if="current.grade" size="small" type="warning" effect="plain">
                评级 {{ current.grade }}
              </el-tag>
            </div>
            <div class="detail__cat">
              <span class="detail__cat-label">产品分类</span>
              <el-tree-select
                :model-value="current.category_id ?? null"
                :data="categoryTree"
                clearable
                check-strictly
                :render-after-expand="false"
                placeholder="未分类"
                style="width: 220px"
                :loading="categorySaving"
                @change="(val: number | null) => changeCategory(current, val)"
              />
              <span class="detail__cat-hint">
                改分类即同步「商品查询」，清空则移出品类ASIN库；父级只做汇总，不可选
              </span>
            </div>
          </div>
        </div>

        <div class="fgroup">
          <div class="fgroup__title">
            FBA 费用 · {{ feeSeason === 'pk' ? '旺季' : '淡季' }}
            <el-tag v-if="current?.has_fee" size="small" type="success" effect="plain">
              {{ current.sc_currency }} · {{ current.sc_last_captured_at }}
            </el-tag>
            <el-tag v-else size="small" type="info" effect="plain">无费用数据</el-tag>
          </div>
          <div class="fgroup__grid">
            <div v-for="col in feeColumns" :key="col.key" class="fitem">
              <span class="fitem__label">{{ col.label }}</span>
              <div class="fitem__value">
                <CellValue :value="current[col.key]" :type="col.type" :column="col.key" />
              </div>
            </div>
          </div>
        </div>

        <div v-for="group in DETAIL_GROUPS" :key="group.title" class="fgroup">
          <div class="fgroup__title">{{ group.title }}</div>
          <div class="fgroup__grid">
            <div v-for="field in group.fields" :key="field.key" class="fitem">
              <span class="fitem__label">{{ field.label }}</span>
              <div class="fitem__value">
                <CellValue
                  :value="current[field.key]"
                  :type="field.type"
                  :column="field.key"
                />
              </div>
            </div>
          </div>
        </div>
        <div class="fgroup">
          <div class="fgroup__title fgroup__title--action">
            <span>自维护规格</span>
            <el-button link type="primary" size="small" @click="openSpec(current)">维护</el-button>
          </div>
          <div v-if="current?.spec" class="fgroup__grid">
            <div class="fitem">
              <span class="fitem__label">单产品尺寸</span>
              <div class="fitem__value">{{ current.spec.size_text || '—' }}</div>
            </div>
            <div class="fitem">
              <span class="fitem__label">单产品重量</span>
              <div class="fitem__value">{{ gramText(current.spec.weight_g) }}</div>
            </div>
            <div class="fitem">
              <span class="fitem__label">套装件数</span>
              <div class="fitem__value">
                {{ current.spec.qty_per_set ? `${current.spec.qty_per_set} 个/套` : '—' }}
              </div>
            </div>
            <div class="fitem">
              <span class="fitem__label">整套重量</span>
              <div class="fitem__value">{{ gramText(current.spec.set_weight_g) }}</div>
            </div>
            <div class="fitem">
              <span class="fitem__label">体积重</span>
              <div class="fitem__value">
                {{ current.spec.volumetric_weight_kg != null
                  ? `${current.spec.volumetric_weight_kg} kg`
                  : '—' }}
              </div>
            </div>
            <div class="fitem">
              <span class="fitem__label">最后维护</span>
              <div class="fitem__value">
                {{ current.spec.updated_by_name || '—' }}
                <span v-if="current.spec.updated_at" class="fitem__sub">
                  {{ current.spec.updated_at }}
                </span>
              </div>
            </div>
          </div>
          <div v-else class="spec-empty">
            还没有维护规格，点「维护」录入单产品长宽高、单产品重量与套装件数
          </div>
        </div>
      </div>
    </el-drawer>

    <el-dialog v-model="catVisible" title="设置产品分类" width="420px">
      <div class="dialog-tip">
        {{ catTarget?.asin }}（{{ marketLabel(catTarget?.market) }}）· 当前分类：{{
          catTarget?.category_name || '未分类'
        }}
      </div>
      <el-tree-select
        v-model="catValue"
        :data="categoryTree"
        placeholder="选择子分类"
        clearable
        check-strictly
        :render-after-expand="false"
        style="width: 100%"
      />
      <div class="dialog-hint">
        分类来自「新品开发 → 新品项目」，清除分类后该 ASIN 会从品类ASIN库移除。父级只做汇总，商品请归到子分类。
      </div>
      <template #footer>
        <el-button @click="catVisible = false">取消</el-button>
        <el-button :loading="categorySaving" @click="changeCategory(catTarget, null, true)">
          清除分类
        </el-button>
        <el-button
          type="primary"
          :loading="categorySaving"
          @click="changeCategory(catTarget, catValue)"
        >
          确定归类
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="specVisible"
      :title="capacityOnlyProfile ? 'ASIN 炸锅内胆容量1/2（自维护）' : 'ASIN 规格（自维护）'"
      width="560px"
    >
      <div class="dialog-tip">
        {{ specTarget?.asin }}（{{ marketLabel(specTarget?.market) }}）· {{ specTarget?.title || '无标题' }}
      </div>
      <el-form label-width="112px" @submit.prevent>
        <el-form-item v-if="!capacityOnlyProfile" label="单产品长宽高">
          <div class="spec-size-row">
            <el-input-number
              v-model="specForm.length_cm"
              :min="0"
              :max="9999"
              :precision="2"
              :controls="false"
              placeholder="长"
            />
            <span class="spec-size-sep">×</span>
            <el-input-number
              v-model="specForm.width_cm"
              :min="0"
              :max="9999"
              :precision="2"
              :controls="false"
              placeholder="宽"
            />
            <span class="spec-size-sep">×</span>
            <el-input-number
              v-model="specForm.height_cm"
              :min="0"
              :max="9999"
              :precision="2"
              :controls="false"
              placeholder="高"
            />
            <span class="spec-unit">cm</span>
          </div>
        </el-form-item>
        <el-form-item v-if="!capacityOnlyProfile" label="单产品重量">
          <el-input-number
            v-model="specForm.weight_g"
            :min="0"
            :max="99999999"
            :precision="2"
            :controls="false"
            placeholder="单件重量"
            style="width: 200px"
          />
          <span class="spec-unit">g</span>
        </el-form-item>
        <el-form-item v-if="!capacityOnlyProfile" label="套装件数">
          <el-input-number
            v-model="specForm.qty_per_set"
            :min="1"
            :max="9999"
            :precision="0"
            :controls="false"
            placeholder="一套几个"
            style="width: 200px"
          />
          <span class="spec-unit">个/套</span>
        </el-form-item>
        <el-form-item v-if="hasCapacityProfile" label="内胆容量1">
          <el-input-number
            v-model="capacityInput"
            :min="0"
            :max="9999"
            :precision="2"
            :controls="false"
            :placeholder="specForm.capacity_unit === 'l' ? 'L' : 'qt'"
            style="width: 130px"
          />
          <el-radio-group v-model="specForm.capacity_unit" size="small" style="margin-left: 8px">
            <el-radio-button value="qt">qt</el-radio-button>
            <el-radio-button value="l">L</el-radio-button>
          </el-radio-group>
          <el-button
            link
            type="primary"
            size="small"
            style="margin-left: 8px"
            :loading="specExtracting"
            @click="extractOneSpec"
          >
            从标题抓取
          </el-button>
          <div class="spec-source">
            <span v-if="specForm.airfryer_qt != null">
              折算：{{ Number(specForm.airfryer_qt).toFixed(2) }} qt ＝
              {{ (Number(specForm.airfryer_qt) * LITRE_PER_QT).toFixed(2) }} L
            </span>
            <span v-if="specForm.capacity_raw">　原文：{{ specForm.capacity_raw }}</span>
          </div>
        </el-form-item>
        <el-form-item v-if="hasCapacityProfile" label="内胆容量2">
          <el-input-number
            v-model="capacityInput2"
            :min="0"
            :max="9999"
            :precision="2"
            :controls="false"
            :placeholder="specForm.capacity_unit === 'l' ? 'L' : 'qt'"
            style="width: 130px"
          />
          <span class="spec-unit" style="margin-left: 8px">单位同上（手工填写，不参与抓取）</span>
        </el-form-item>
        <el-form-item label="备注">
          <el-input
            v-model="specForm.remark"
            maxlength="255"
            show-word-limit
            placeholder="测量口径、批次等"
          />
        </el-form-item>
      </el-form>
      <div v-if="!capacityOnlyProfile" class="spec-preview">
        <span>单产品尺寸：{{ specPreview.size }}</span>
        <span>体积：{{ specPreview.volume }}</span>
        <span>体积重：{{ specPreview.volumetric }}</span>
        <span>整套重量：{{ specPreview.setWeight }}</span>
      </div>
      <template #footer>
        <el-button
          v-if="specTarget?.spec"
          type="danger"
          plain
          :loading="specSaving"
          @click="clearSpec"
        >
          清除规格
        </el-button>
        <el-button @click="specVisible = false">取消</el-button>
        <el-button type="primary" :loading="specSaving" @click="saveSpec">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="addPickVisible" title="加入竞品库" width="460px">
      <div class="dialog-tip">
        将把选中的 {{ pickItems.length }} 个 ASIN 加入竞品库（已加入过的会自动跳过）。
      </div>
      <div class="pick-preview">
        <el-tag
          v-for="item in pickItems"
          :key="item.market + item.asin"
          size="small"
          effect="plain"
        >
          {{ item.market }} · {{ item.asin }}
        </el-tag>
      </div>
      <el-form label-width="60px" @submit.prevent>
        <el-form-item label="备注">
          <el-input
            v-model="pickRemark"
            maxlength="255"
            show-word-limit
            placeholder="为什么盯它（可选，应用到本批全部）"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addPickVisible = false">取消</el-button>
        <el-button type="primary" :loading="pickSaving" @click="confirmAddPicks">
          确定加入
        </el-button>
      </template>
    </el-dialog>

    <!-- 复制 ASIN：勾选行 -> 逗号分隔文本，一键复制 -->
    <el-dialog v-model="asinCopyVisible" title="复制 ASIN" width="620px">
      <div class="dialog-tip">
        已选 <b>{{ asinCopyRows.length }}</b> 个 ASIN<template
          v-if="asinCopyRows.length > asinCopyList.length"
        >，去重后 <b>{{ asinCopyList.length }}</b> 个</template>，逗号分隔，可直接粘贴到卖家精灵 / 1688 / 亚马逊后台的批量框。
      </div>
      <el-alert
        v-if="asinCopyMarkets.length > 1"
        class="asin-copy-alert"
        type="warning"
        :closable="false"
        show-icon
        :title="`勾选里包含多个站点（${asinCopyMarkets.join(' / ')}）：ASIN 只在同一站点内有效，如需分站使用请先按站点筛选。`"
      />
      <el-input
        :model-value="asinCopyText"
        type="textarea"
        readonly
        :rows="7"
        resize="vertical"
        class="asin-copy-box"
      />
      <div class="asin-copy-meter" :class="{ 'is-over': asinCopyText.length > 1000 }">
        <span>{{ asinCopyList.length }} 个 ASIN · {{ asinCopyText.length }} 个字符</span>
        <span>部分批量框上限 1000 字符</span>
      </div>
      <template #footer>
        <el-button @click="asinCopyVisible = false">关闭</el-button>
        <el-button type="primary" :loading="asinCopying" @click="doCopyAsins">
          {{ asinCopyDone ? '已复制' : '复制' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CopyDocument, Download, Star } from '@element-plus/icons-vue'
import { createFeeTaskBatch } from '@/api/amazonFeeTask'
import {
  OTHER_REGION,
  SPR_MARKETS,
  SPR_REGIONS,
  getFilterOptions,
  marketLabel,
  regionOf,
  setProductCategory,
  type CategoryOption,
  type FieldType,
} from '@/api/toolData'
import {
  addCompetitorPicks,
  deleteCompetitorSpec,
  extractCompetitorSpec,
  getCompetitorSummary,
  listCompetitors,
  removeCompetitorPick,
  removeCompetitorPicks,
  saveCompetitorSpec,
  type CompetitorPickItem,
  type CompetitorProduct,
  type CompetitorQuery,
  type CompetitorSpec,
  type CompetitorSummary,
  type FeeSeason,
} from '@/api/newProduct'
import CellValue from '@/views/tool-data/CellValue.vue'
import ColumnSettingsPopover from '@/views/workspace/components/ColumnSettingsPopover.vue'
import { useColumnSettings, type ColumnSettingDef, type SortPayload } from '@/composables/useColumnSettings'
// 复制 ASIN：线上是纯 HTTP 环境，navigator.clipboard 不可用，统一走带降级的 copyText
import { copyText } from '@/utils/diagnostic'
import { exportToXlsx, datedFileName, type ExportColumn, type ExportNote } from '@/utils/analysisExport'

const props = defineProps<{ /** 竞品库模式（picksMode=true）：只看已勾选名单 */ picksMode?: boolean }>()
const isPicks = computed(() => !!props.picksMode)
const router = useRouter()
const route = useRoute()
const pageTitle = computed(() => (isPicks.value ? '竞品库' : '品类ASIN库'))

/** 列表行：商品快照 + 扁平化后的自维护规格，供 el-table 直接按 key 渲染 */
type CompetitorRow = CompetitorProduct & {
  spec_size_text?: string | null
  spec_weight_g?: number | null
  spec_qty_per_set?: number | null
  /** 炸锅内胆容量1 qt（整机本体容量或配件适配容量，标题抓取/手工），仅硅胶盘-空气炸锅展示 */
  airfryer_qt?: number | null
  /** 炸锅内胆容量2 qt（手工填写） */
  airfryer_qt2?: number | null
  /** 容量原意单位：qt / l / ml，来自标题原文或手工录入时所选 */
  capacity_unit?: string | null
  /** 竞品名单：已加入标记（★）与加入时间/加入人/备注扁平化 */
  pick_flag?: boolean
  picked_at?: string | null
  pick_remark?: string | null
  pick_by_name?: string | null
}

interface ColumnDef {
  key: string
  label: string
  width: number
  type: FieldType
  sortable?: boolean
}

/** 默认列顺序与「工具数据导入 → 商品查询」保持一致，自维护规格等字段排在后面 */
const COLUMNS: ColumnDef[] = [
  { key: 'market', label: '站点', width: 90, type: 'text' },
  { key: 'category_small_bsr', label: '小类BSR', width: 100, type: 'number', sortable: true },
  { key: 'category_large_bsr', label: '大类BSR', width: 100, type: 'number', sortable: true },
  { key: 'image_url', label: '图片', width: 68, type: 'image' },
  { key: 'asin', label: 'ASIN', width: 125, type: 'text' },
  { key: 'category_name', label: '产品分类', width: 150, type: 'text' },
  { key: 'brand', label: '品牌', width: 130, type: 'text' },
  { key: 'price', label: '价格', width: 100, type: 'money' },
  { key: 'monthly_sales', label: '月销量', width: 100, type: 'number', sortable: true },
  { key: 'monthly_revenue', label: '月销售额', width: 120, type: 'money', sortable: true },
  { key: 'rating', label: '评分', width: 90, type: 'number', sortable: true },
  { key: 'rating_count', label: '评分数', width: 100, type: 'number', sortable: true },
  { key: 'title', label: '标题', width: 300, type: 'text' },
  // 自维护规格：尺寸合并展示，重量与套装件数单独成列
  { key: 'spec_size_text', label: '单产品尺寸', width: 140, type: 'text' },
  { key: 'spec_weight_g', label: '单产品重量(g)', width: 130, type: 'number' },
  { key: 'spec_qty_per_set', label: '套装件数', width: 100, type: 'number' },
  { key: 'child_sales', label: '子体销量', width: 100, type: 'number', sortable: true },
  { key: 'listed_days', label: '上架天数', width: 100, type: 'number', sortable: true },
  { key: 'seller_count', label: '卖家数', width: 90, type: 'number', sortable: true },
  { key: 'created_at', label: '快照日期', width: 110, type: 'date', sortable: true },
]

/** 「硅胶盘-空气炸锅」只认炸锅容量，不维护这三项，表格里也不展示（双耳结构要全展示） */
const CAPACITY_ONLY_SPEC_KEYS = new Set(['spec_size_text', 'spec_weight_g', 'spec_qty_per_set'])

/** 列表按模式微调：品类ASIN库加「竞品」标记列，竞品库在末尾加「加入时间」等列 */
const visibleColumns = computed<ColumnDef[]>(() => {
  let cols = [...COLUMNS]
  if (capacityOnlyProfile.value) {
    cols = cols.filter((c) => !CAPACITY_ONLY_SPEC_KEYS.has(c.key))
  }
  if (hasCapacityProfile.value) {
    const at = cols.findIndex((c) => c.key === 'price')
    // 容量拆两列：qt 是库里存的基准值（可排序），L 是按固定汇率折算的展示列
    cols.splice(
      at,
      0,
      { key: 'airfryer_qt', label: '内胆容量1(qt)', width: 124, type: 'number', sortable: true },
      { key: 'airfryer_l', label: '内胆容量1(L)', width: 118, type: 'number' },
      { key: 'airfryer_qt2', label: '内胆容量2(qt)', width: 124, type: 'number', sortable: true },
      { key: 'airfryer_qt2_l', label: '内胆容量2(L)', width: 118, type: 'number' },
    )
  }
  if (isPicks.value) {
    cols.push(
      { key: 'picked_at', label: '加入时间', width: 110, type: 'date' },
      { key: 'pick_by_name', label: '加入人', width: 90, type: 'text' },
      { key: 'pick_remark', label: '备注', width: 160, type: 'text' },
    )
  } else {
    const at = cols.findIndex((c) => c.key === 'category_name')
    cols.splice(at + 1, 0, { key: 'pick_flag', label: '竞品', width: 64, type: 'text' })
  }
  return cols
})

/** 费用列字段名前缀：淡季 np_ / 旺季 pk_（由 feeSeason 决定，切页签即时切换显示） */
const feePrefix = computed(() => feeSeason.value === 'pk' ? 'pk' : 'np')
/** 费用列定义：按选中季拼字段名。三边降序(cm)/重量g + 4 类费用，共 8 列 */
const FEE_COL_DEFS: { suffix: string; label: string; width: number; type: FieldType }[] = [
  { suffix: 'longest_cm', label: '最长边', width: 82, type: 'number' },
  { suffix: 'second_cm', label: '次长边', width: 82, type: 'number' },
  { suffix: 'shortest_cm', label: '最短边', width: 82, type: 'number' },
  { suffix: 'weight_g', label: '重量(g)', width: 90, type: 'number' },
  { suffix: 'fee_referral', label: '佣金', width: 88, type: 'money' },
  { suffix: 'fee_fulfillment', label: '配送费', width: 92, type: 'money' },
  { suffix: 'fee_storage', label: '仓储费', width: 92, type: 'money' },
  { suffix: 'fee_digitalservices', label: '数字服务费', width: 104, type: 'money' },
]
const feeColumns = computed<ColumnDef[]>(() =>
  FEE_COL_DEFS.map((d) => ({
    key: `${feePrefix.value}_${d.suffix}`,
    label: d.label,
    width: d.width,
    type: d.type,
  }))
)
/** 表格实际展示列：费用列插在产品分类后面，紧邻业务字段 */
const displayColumns = computed<ColumnDef[]>(() => {
  const base = visibleColumns.value
  const at = base.findIndex((c) => c.key === 'category_name')
  const insertAt = at >= 0 ? at + 1 : base.length
  const cols = [...base]
  cols.splice(insertAt, 0, ...feeColumns.value)
  return cols
})

// ---------- 列设置：显隐 + 拖拽顺序 + 排序依据（与分析面板同一套逻辑） ----------
/** el-table 实例：列设置改排序时同步表头高亮 */
const libraryTable = ref<{ sort: (prop: string, order: string) => void } | null>(null)
/** 列设置主动派发的表头回显目标，命中则跳过一次 sort-change */
let echoSort: { prop: string; order: string } | null = null

/**
 * 费用列的字段名随旺/淡季变化（np_xxx / pk_xxx），列设置统一用「稳定 key」记忆，
 * 切季不会丢失顺序与显隐。其他列 key 本身就是稳定的，原样使用。
 */
function stableKeyOf(key: string): string {
  const matched = /^(?:np|pk)_(.+)$/.exec(key)
  return matched ? `fee:${matched[1]}` : key
}

/** 稳定 key → 当前实际字段名（排序参数要用真实字段名传给后端） */
function actualKeyOf(stableKey: string): string {
  return stableKey.startsWith('fee:')
    ? `${feePrefix.value}_${stableKey.slice(4)}`
    : stableKey
}

/** 所有模式下可能出现的列，按默认展示顺序排列成一个静态超集（初次使用顺序与现状完全一致） */
const ALL_COLUMN_ORDER: string[] = [
  'market', 'category_small_bsr', 'category_large_bsr', 'image_url', 'asin',
  'category_name',
  'fee:longest_cm', 'fee:second_cm', 'fee:shortest_cm', 'fee:weight_g',
  'fee:fee_referral', 'fee:fee_fulfillment', 'fee:fee_storage', 'fee:fee_digitalservices',
  'pick_flag',
  'brand',
  'airfryer_qt', 'airfryer_l', 'airfryer_qt2', 'airfryer_qt2_l',
  'price', 'monthly_sales', 'monthly_revenue', 'rating', 'rating_count', 'title',
  'spec_size_text', 'spec_weight_g', 'spec_qty_per_set',
  'child_sales', 'listed_days', 'seller_count', 'created_at',
  'picked_at', 'pick_by_name', 'pick_remark',
]
const LABEL_ENTRIES: [string, string][] = [
  ...COLUMNS.map((c): [string, string] => [c.key, c.label]),
  ...FEE_COL_DEFS.map((d): [string, string] => [`fee:${d.suffix}`, d.label]),
  ['airfryer_qt', '内胆容量1(qt)'],
  ['airfryer_l', '内胆容量1(L)'],
  ['airfryer_qt2', '内胆容量2(qt)'],
  ['airfryer_qt2_l', '内胆容量2(L)'],
  ['picked_at', '加入时间'],
  ['pick_by_name', '加入人'],
  ['pick_remark', '备注'],
  ['pick_flag', '竞品'],
]
const LABEL_BY_KEY: Record<string, string> = Object.fromEntries(LABEL_ENTRIES)
const ALL_COLUMN_DEFS: ColumnSettingDef[] = ALL_COLUMN_ORDER.map((key) => ({
  key,
  label: LABEL_BY_KEY[key] ?? key,
}))

/** 排序变更统一走这里：写进现有 query 重新拉数据（与表头点击排序同一条通道） */
function applySort(payload: SortPayload) {
  query.order_by = payload.sortBy ? actualKeyOf(payload.sortBy) : 'category_small_bsr'
  query.order = payload.sortOrder ?? 'asc'
  query.page = 1
  load()
  // 列设置改的排序也要让表头高亮跟上；sort() 会派发一次 sort-change，按目标值识别并跳过
  nextTick(() => {
    const prop = query.order_by || 'category_small_bsr'
    const order = query.order === 'desc' ? 'descending' : 'ascending'
    echoSort = { prop, order }
    libraryTable.value?.sort(prop, order)
    queueMicrotask(() => {
      echoSort = null
    })
  })
}

const {
  items: columnItems,
  sortBy,
  sortOrder,
  toggleColumn,
  moveColumn,
  resetColumns: resetColumnSettings,
  setSort,
  syncSort,
} = useColumnSettings({
  storageKey: 'competitor-library-columns-v1',
  columns: ALL_COLUMN_DEFS,
  onSortChange: applySort,
})

/** 当前模式下实际存在的列的稳定 key（浮层只列这些，避免显示不适用的列） */
const availableKeys = computed(
  () => new Set(displayColumns.value.map((col) => stableKeyOf(col.key))),
)
const settingItems = computed(() =>
  columnItems.value.filter((item) => availableKeys.value.has(item.key)),
)

/** 可作为排序依据的列：与表头可点击排序的列保持一致 */
const sortableKeys = computed(() =>
  displayColumns.value.filter((col) => col.sortable).map((col) => stableKeyOf(col.key)),
)

/** 表格渲染列：按用户设置的顺序重排，并过滤掉隐藏列 */
const orderedColumns = computed<ColumnDef[]>(() => {
  const rank = new Map(columnItems.value.map((item, index) => [item.key, index]))
  const hidden = new Set(
    columnItems.value.filter((item) => !item.visible).map((item) => item.key),
  )
  return displayColumns.value
    .filter((col) => !hidden.has(stableKeyOf(col.key)))
    .slice()
    .sort(
      (a, b) =>
        (rank.get(stableKeyOf(a.key)) ?? Number.MAX_SAFE_INTEGER) -
        (rank.get(stableKeyOf(b.key)) ?? Number.MAX_SAFE_INTEGER),
    )
})

/** 浮层传的是当前可用列子集，把子集索引换算成超集索引后再重排 */
function handleColumnMove(from: number, to: number) {
  const fromKey = settingItems.value[from]?.key
  const toKey = settingItems.value[to]?.key
  if (!fromKey || !toKey) return
  const iFrom = columnItems.value.findIndex((item) => item.key === fromKey)
  const iTo = columnItems.value.findIndex((item) => item.key === toKey)
  if (iFrom >= 0 && iTo >= 0) moveColumn(iFrom, iTo)
}

/** 隐藏列时保证「当前模式下」至少留一列可见（composable 的保护基于超集，会漏掉这种情况） */
function handleColumnToggle(key: string, checked: boolean) {
  if (!checked) {
    const visibleHere = settingItems.value.filter((item) => item.visible).length
    if (visibleHere <= 1) {
      ElMessage.warning('至少保留一列')
      return
    }
  }
  toggleColumn(key, checked)
}

function handleColumnSort(by: string | null, order: 'asc' | 'desc') {
  setSort(by, order)
}

const DETAIL_GROUPS: { title: string; fields: { key: string; label: string; type: FieldType }[] }[] = [
  {
    title: '销售表现',
    fields: [
      { key: 'price', label: '价格', type: 'money' },
      { key: 'prime_price', label: 'Prime 价', type: 'money' },
      { key: 'monthly_sales', label: '月销量', type: 'number' },
      { key: 'monthly_revenue', label: '月销售额', type: 'money' },
      { key: 'monthly_sales_growth_rate', label: '月销增长率', type: 'percent' },
      { key: 'child_sales', label: '子体销量', type: 'number' },
      { key: 'variant_count', label: '变体数', type: 'number' },
      { key: 'gross_margin', label: '毛利率', type: 'percent' },
      { key: 'fba_fee', label: 'FBA 费用', type: 'money' },
    ],
  },
  {
    title: '排名与口碑',
    fields: [
      { key: 'category_large', label: '大类目', type: 'text' },
      { key: 'category_large_bsr', label: '大类 BSR', type: 'number' },
      { key: 'category_small', label: '小类目', type: 'text' },
      { key: 'category_small_bsr', label: '小类 BSR', type: 'number' },
      { key: 'rating', label: '评分', type: 'number' },
      { key: 'rating_count', label: '评分数', type: 'number' },
      { key: 'qa_count', label: 'Q&A 数', type: 'number' },
      { key: 'grade', label: '评级', type: 'text' },
      { key: 'lqs', label: 'LQS', type: 'number' },
    ],
  },
  {
    title: '上架与卖家',
    fields: [
      { key: 'listed_at', label: '上架时间', type: 'date' },
      { key: 'listed_days', label: '上架天数', type: 'number' },
      { key: 'seller_count', label: '卖家数', type: 'number' },
      { key: 'buybox_seller', label: 'Buybox 卖家', type: 'text' },
      { key: 'fulfillment', label: '配送方式', type: 'text' },
      { key: 'seller_location', label: '卖家所属地', type: 'text' },
      { key: 'is_amazon_choice', label: "Amazon's Choice", type: 'bool' },
      { key: 'is_best_seller', label: 'Best Seller', type: 'bool' },
      { key: 'created_at', label: '快照日期', type: 'date' },
    ],
  },
  {
    title: '规格',
    fields: [
      { key: 'item_size_converted', label: '商品尺寸', type: 'text' },
      { key: 'item_weight_converted', label: '商品重量', type: 'text' },
      { key: 'package_size_converted', label: '包装尺寸', type: 'text' },
      { key: 'package_size_segment', label: '包装尺寸分段', type: 'text' },
      { key: 'package_weight_converted', label: '包装重量', type: 'text' },
      { key: 'category_path', label: '类目路径', type: 'text' },
      { key: 'sku', label: 'SKU', type: 'text' },
    ],
  },
]

const rows = ref<CompetitorRow[]>([])
const total = ref(0)
const loading = ref(false)
const brands = ref<string[]>([])
/** 勾选的行（品类ASIN库加入 / 竞品库移出都用它） */
const selection = ref<CompetitorRow[]>([])
/** 改分类用的全量分类候选（来自新品项目，不随站点筛选收窄） */
const categoryOptions = ref<CategoryOption[]>([])
const summary = ref<CompetitorSummary>({
  total: 0,
  stale_total: 0,
  categories: [],
  markets: [],
  category_small_options: [],
  uncategorized_small_count: 0,
  fee_status: { never: 0, failed: 0, done_no_fee: 0, pending: 0, total: 0 },
})

/** 分类侧栏：侧栏统计已是「父级汇总 + 子级明细」，这里按父级分组渲染两级 */
const categoryNav = computed(() => {
  const all = summary.value.categories || []
  const ids = new Set(all.map((item) => item.category_id))
  // 父级缺统计的子级提到顶层，避免这类分类在侧栏点不到
  const roots = all.filter((item) => !item.parent_id || !ids.has(item.parent_id))
  return roots.map((root) => ({
    ...root,
    children: all.filter((item) => item.parent_id === root.category_id),
  }))
})

/** 分类选择器：父级只做分组、不可选，ASIN 必须归到具体子分类 */
const categoryTree = computed(() => {
  const all = categoryOptions.value
  const ids = new Set(all.map((item) => item.id))
  const roots = all.filter((item) => !item.parent_id || !ids.has(item.parent_id))
  return roots.map((root) => {
    const children = all.filter((item) => item.parent_id === root.id)
    return {
      value: root.id,
      label: children.length ? `${root.name}（父级，仅汇总）` : root.name,
      disabled: children.length > 0,
      children: children.length
        ? children.map((child) => ({ value: child.id, label: child.name }))
        : undefined,
    }
  })
})

const query = reactive<CompetitorQuery>({
  market: '',
  region: '',
  keyword: '',
  brand: '',
  category_small: '',
  uncategorized_small: false,
  category_id: undefined,
  latest_only: false,
  fee_status: undefined,
  order_by: 'category_small_bsr',
  order: 'asc',
  page: 1,
  // 默认一页 100 条：勾选复制 ASIN 时一页内基本能勾完，不用翻页
  page_size: 100,
})

/** FBA 费用旺/淡季切换：默认淡季(np)。纯前端展示切换，不触发接口请求（两组数据已随列表一次返回） */
const feeSeason = ref<FeeSeason>('np')

/** FBA 费用采集状态页签：角标来自 summary，跟随站点/分类筛选范围 */
const feeStatusTabs = computed(() => {
  const fs = summary.value.fee_status || { never: 0, failed: 0, done_no_fee: 0, pending: 0, total: 0 }
  return [
    { label: '全部', value: undefined, count: summary.value.total },
    { label: '已采集', value: 'has_fee', count: Math.max(0, summary.value.total - fs.total) },
    { label: '未采集', value: 'missing', count: fs.total },
    { label: '从未提交', value: 'never', count: fs.never },
    { label: '采集中', value: 'pending', count: fs.pending },
    { label: '失败/取消', value: 'failed', count: fs.failed },
    { label: '成功无费用', value: 'done_no_fee', count: fs.done_no_fee },
  ]
})

/** 切换采集状态页签：重置到第一页并刷新列表 */
function pickFeeStatus(status: string | undefined) {
  query.fee_status = status
  query.page = 1
  load()
  // 分面统计：费用页签自身不影响费用角标，但站点/分类角标要跟着联动
  loadSummary()
}

/** 「未归类」在下拉里的占位值，避免和真实类目名冲突 */
const UNCATEGORIZED_SMALL = '__uncategorized_small__'

/** 卖家精灵偶发把多个类目粘成一条（换行分隔），展示收成一行，筛选仍用原值 */
function smallCategoryLabel(name: string) {
  return name.replace(/\s*[\r\n]+\s*/g, ' / ')
}

/** 类目下拉选项：跟随当前站点/区域统计，条数降序 */
const smallCategoryOptions = computed(() =>
  (summary.value.category_small_options || []).map((item) => ({
    value: item.name,
    label: smallCategoryLabel(item.name),
    count: item.count,
  })),
)

/** 下拉与查询参数双向映射：「未归类」和具体类目互斥 */
const smallFilter = computed<string>({
  get() {
    if (query.uncategorized_small) return UNCATEGORIZED_SMALL
    return query.category_small || ''
  },
  set(value: string) {
    if (value === UNCATEGORIZED_SMALL) {
      query.uncategorized_small = true
      query.category_small = ''
    } else {
      query.uncategorized_small = false
      query.category_small = value || ''
    }
  },
})

const tableHeight = 'calc(100vh - 300px)'

/** 站点（第二层标签）：只列有 ASIN 的站点，按 SPR_MARKETS 的固定顺序展示 */
const marketOptions = computed(() => {
  const order = (code: string) => {
    const index = SPR_MARKETS.findIndex((m) => m.code === code)
    return index < 0 ? SPR_MARKETS.length : index
  }
  return summary.value.markets
    .map((item) => {
      const hit = SPR_MARKETS.find((m) => m.code === item.market)
      return { market: item.market, label: hit ? hit.label : item.market, count: item.count }
    })
    .sort((a, b) => order(a.market) - order(b.market))
})

/** 第二层：按区域分行，每行「全部」= 该区域合计，后面跟该区域下有数据的国家 */
const marketRegionGroups = computed(() => {
  const groups = SPR_REGIONS.map((region) => {
    const markets = marketOptions.value.filter((item) => region.markets.includes(item.market))
    return {
      code: region.code,
      label: region.label.replace(/站点$/, ''),
      markets,
      count: markets.reduce((acc, item) => acc + item.count, 0),
    }
  })
  const others = marketOptions.value.filter((item) => {
    const code = regionOf(item.market)
    return !code || code === OTHER_REGION
  })
  if (others.length) {
    groups.push({
      code: OTHER_REGION,
      label: '其他',
      markets: others,
      count: others.reduce((acc, item) => acc + item.count, 0),
    })
  }
  return groups.filter((group) => group.markets.length)
})

/** 容量抓取规则只对这些分类开放（后端白名单也是精确匹配） */
const CAPACITY_PROFILE_CATEGORIES = new Set(['硅胶盘-空气炸锅', '硅胶盘-双耳结构'])

/** 只认炸锅容量、不维护长宽高/重量/件数的分类（硅胶盘-空气炸锅） */
const CAPACITY_ONLY_CATEGORY = '硅胶盘-空气炸锅'

/** 当前选中的产品分类名（「全部 ASIN」时为空串） */
const currentCategoryName = computed(() => {
  const id = query.category_id
  if (!id) return ''
  return (
    summary.value.categories.find((item) => item.category_id === id)?.category_name ||
    categoryOptions.value.find((item) => item.id === id)?.name ||
    ''
  )
})

/** 抓取按钮仅限配置了容量规则的分类（硅胶盘-空气炸锅 / 双耳结构），其他分类不显示、后端也拒绝执行 */
const hasCapacityProfile = computed(() =>
  CAPACITY_PROFILE_CATEGORIES.has(currentCategoryName.value.trim()),
)

/** 硅胶盘-空气炸锅：只认炸锅容量，表格与弹窗都不展示长宽高/重量/件数 */
const capacityOnlyProfile = computed(
  () => currentCategoryName.value.trim() === CAPACITY_ONLY_CATEGORY,
)

/** 当前选中的区域（按区域标签选中的那个），用于展开第二层国家 */
const activeRegionGroup = computed(() =>
  marketRegionGroups.value.find((group) => group.code === query.region),
)

/** 全站合计（第一层「全部」上的数量） */
const allMarketsCount = computed(() =>
  summary.value.markets.reduce((acc, item) => acc + item.count, 0),
)

/** 「全部 ASIN」数量：选中站点取该站点，选中区域取区域合计，否则全站合计 */
const totalAsin = computed(() => {
  if (query.market) {
    return marketOptions.value.find((item) => item.market === query.market)?.count ?? 0
  }
  if (query.region) {
    return marketRegionGroups.value.find((group) => group.code === query.region)?.count ?? 0
  }
  return allMarketsCount.value
})

const drawerVisible = ref(false)
const current = ref<CompetitorRow | null>(null)

const catVisible = ref(false)
const catTarget = ref<CompetitorRow | null>(null)
const catValue = ref<number | null>(null)
const categorySaving = ref(false)

/** 规格弹窗：长宽高 cm / 单产品重量 g / 套装件数 / 炸锅内胆容量 qt（硅胶盘-空气炸锅） */
interface SpecForm {
  length_cm?: number
  width_cm?: number
  height_cm?: number
  weight_g?: number
  qty_per_set?: number
  airfryer_qt?: number
  airfryer_qt2?: number
  /** 录入时选的单位：qt 或 l，只影响显示与回填，落库统一按 qt */
  capacity_unit: 'qt' | 'l'
  capacity_raw: string
  remark: string
}

const specVisible = ref(false)
/** 规格弹窗 target */
type SpecTargetRow = Pick<CompetitorRow, 'market' | 'asin'> & {
  title?: string | null
  spec?: CompetitorSpec | null
}
const specTarget = ref<CompetitorRow | SpecTargetRow | null>(null)
const specSaving = ref(false)
const specExtracting = ref(false)
/** 打开弹窗时的容量来源，保存时值没改就沿用（避免把自动提取标成手工） */
const specOriginSource = ref<string | null>(null)
const specOriginQt = ref<number | undefined>(undefined)
const specForm = reactive<SpecForm>({
  length_cm: undefined,
  width_cm: undefined,
  height_cm: undefined,
  weight_g: undefined,
  qty_per_set: undefined,
  airfryer_qt: undefined,
  airfryer_qt2: undefined,
  capacity_unit: 'qt',
  capacity_raw: '',
  remark: '',
})

/** 1 qt = 0.9463529 L：容量统一按 qt 落库，输入/展示时按所选单位换算 */
const LITRE_PER_QT = 0.9463529

function round2(value: number): number {
  return Math.round(value * 100) / 100
}

/** 容量输入框：按当前单位显示，写回时统一折成 qt（切单位只改显示，不动基准值） */
const capacityInput = computed<number | undefined>({
  get() {
    const qt = specForm.airfryer_qt
    if (qt == null) return undefined
    return round2(specForm.capacity_unit === 'l' ? qt * LITRE_PER_QT : qt)
  },
  set(value) {
    if (value == null) {
      specForm.airfryer_qt = undefined
      return
    }
    specForm.airfryer_qt = round2(specForm.capacity_unit === 'l' ? value / LITRE_PER_QT : value)
  },
})

/** 内胆容量2 输入框：单位与容量1 共用同一个选择，写回时统一折成 qt */
const capacityInput2 = computed<number | undefined>({
  get() {
    const qt = specForm.airfryer_qt2
    if (qt == null) return undefined
    return round2(specForm.capacity_unit === 'l' ? qt * LITRE_PER_QT : qt)
  },
  set(value) {
    if (value == null) {
      specForm.airfryer_qt2 = undefined
      return
    }
    specForm.airfryer_qt2 = round2(specForm.capacity_unit === 'l' ? value / LITRE_PER_QT : value)
  },
})

/** 列表行补上扁平化的规格/竞品名单字段，el-table 才能直接按 key 渲染 */
function decorateRow(row: CompetitorProduct): CompetitorRow {
  const spec = row.spec
  return {
    ...row,
    spec_size_text: spec?.size_text || '',
    spec_weight_g: spec?.weight_g != null ? Number(spec.weight_g) : null,
    spec_qty_per_set: spec?.qty_per_set ?? null,
    airfryer_qt: spec?.airfryer_qt != null ? Number(spec.airfryer_qt) : null,
    airfryer_qt2: spec?.airfryer_qt2 != null ? Number(spec.airfryer_qt2) : null,
    capacity_unit: spec?.capacity_unit || 'qt',
    pick_flag: !!row.picked,
    picked_at: row.picked_at ?? null,
    pick_remark: row.pick_remark ?? null,
    pick_by_name: row.pick_by_name ?? null,
  }
}

async function load() {
  loading.value = true
  try {
    const data = await listCompetitors({
      ...query,
      picked: isPicks.value || undefined,
    })
    rows.value = data.items.map(decorateRow)
    total.value = data.total
    selection.value = []
  } finally {
    loading.value = false
  }
}

// ---------- 导出 Excel：当前筛选 + 当前排序命中的全部行（不受分页限制） ----------
/** 后端单页上限 500；导出按此分页拉全量，分批并发避免一次压太多请求 */
const EXPORT_PAGE_SIZE = 500
const EXPORT_CONCURRENCY = 4
const exporting = ref(false)
const exportProgress = ref('')

/** 单元格取值与表格模板逐列对齐：数值写 number 保证 Excel 可计算，派生列现算 */
function exportCell(row: CompetitorRow, key: string): number | string | null {
  switch (key) {
    case 'airfryer_l':
      return row.airfryer_qt != null ? Number(row.airfryer_qt) * LITRE_PER_QT : null
    case 'airfryer_qt2_l':
      return row.airfryer_qt2 != null ? Number(row.airfryer_qt2) * LITRE_PER_QT : null
    case 'pick_flag':
      return row.pick_flag ? '★' : null
    case 'market':
      return marketLabel(row.market)
    case 'image_url':
    case 'main_image_url': {
      const rec = row as unknown as Record<string, unknown>
      const url = rec.image_url || rec.main_image_url
      return url == null || url === '' ? null : String(url)
    }
    case 'created_at':
      return row.in_latest_batch === false
        ? `${row.created_at ?? '—'}（已掉榜）`
        : row.created_at ?? null
    default: {
      const raw = (row as unknown as Record<string, unknown>)[key]
      if (raw == null || raw === '') return null
      return typeof raw === 'number' || typeof raw === 'string' ? raw : String(raw)
    }
  }
}

/** 口径说明里的「当前筛选」摘要 */
function exportFilterSummary(): string {
  const bits: string[] = []
  const marketText = query.market
    ? marketLabel(query.market)
    : query.region
      ? (SPR_REGIONS.find((r) => r.code === query.region)?.label || query.region)
      : '全部站点'
  bits.push(`站点：${marketText}`)
  if (query.keyword) bits.push(`关键词：${query.keyword}`)
  if (query.brand) bits.push(`品牌：${query.brand}`)
  if (query.category_small) bits.push(`小类目：${query.category_small}`)
  if (query.category_id != null) {
    const name = categoryOptions.value.find((c) => c.id === query.category_id)?.name
    bits.push(`产品分类：${name || query.category_id}`)
  }
  if (query.uncategorized_small) bits.push('只看无小类目')
  if (query.latest_only) bits.push('只看最新批次')
  if (query.fee_status) bits.push(`FBA费用状态：${query.fee_status}`)
  if (isPicks.value) bits.push('范围：竞品库（已勾选名单）')
  return bits.join('；')
}

/**
 * 导出当前筛选全量：不取当前页数据，而是按当前 query（含排序）逐页拉取全部命中行，
 * 再按当前可见列顺序/显隐生成 xlsx，并附口径说明 sheet。
 */
async function handleExport() {
  if (exporting.value) return
  exporting.value = true
  exportProgress.value = '导出中…'
  try {
    const params: CompetitorQuery = {
      ...query,
      picked: isPicks.value || undefined,
      page: 1,
      page_size: EXPORT_PAGE_SIZE,
    }
    const first = await listCompetitors(params)
    const totalCount = first.total || 0
    if (!totalCount) {
      ElMessage.warning('当前筛选没有可导出的数据')
      return
    }
    const pages = Math.ceil(totalCount / EXPORT_PAGE_SIZE)
    const rawRows: CompetitorProduct[] = [...first.items]
    const rest: number[] = []
    for (let p = 2; p <= pages; p++) rest.push(p)
    exportProgress.value = `导出中 1/${pages}`
    for (let i = 0; i < rest.length; i += EXPORT_CONCURRENCY) {
      const batch = rest.slice(i, i + EXPORT_CONCURRENCY)
      const results = await Promise.all(
        batch.map((p) => listCompetitors({ ...params, page: p })),
      )
      results.forEach((r) => rawRows.push(...r.items))
      exportProgress.value = `导出中 ${Math.min(1 + i + batch.length, pages)}/${pages}`
    }

    const exportRows = rawRows.map(decorateRow)
    const columns: ExportColumn[] = orderedColumns.value.map((col) => ({
      key: col.key,
      label: col.label,
      width: Math.max(10, Math.round(col.width / 8)),
    }))
    const sortKey = query.order_by || 'category_small_bsr'
    const orderLabel = `${LABEL_BY_KEY[stableKeyOf(sortKey)] ?? sortKey} ${query.order === 'desc' ? '降序' : '升序'}`
    const seasonText = feeSeason.value === 'pk' ? '旺季(pk_)' : '淡季(np_)'
    const notes: ExportNote[] = [
      {
        label: '导出范围',
        text: `当前筛选条件命中的全部记录（共 ${exportRows.length} 条），不受分页限制；列顺序、列显隐与当前页面一致。排序：${orderLabel}。`,
      },
      {
        label: '数据来源',
        text: isPicks.value
          ? '竞品库：从「品类ASIN库」勾选加入的重点监控名单，销售数据仍取自最新快照。'
          : '工具数据导入 → 商品查询中已打「产品分类」的 ASIN，同一 (站点, ASIN) 只取最新一天快照。',
      },
      { label: '筛选条件', text: exportFilterSummary() },
      {
        label: '费用列口径',
        text: `FBA 费用按旺/淡季分两组字段，当前导出为${seasonText}；三边按数值降序排列，费用单位随站点币种。`,
      },
      {
        label: '容量口径',
        text: '内胆容量1/2(qt) 为库内基准值；L 列按 1 qt = 0.9463529 L 折算；未维护写 —。',
      },
      {
        label: '快照日期',
        text: '「（已掉榜）」表示该 ASIN 已不在所属站点最新批次，数值取它最后一次出现那天的快照。',
      },
      {
        label: '数值与空值',
        text: '数值列为 Excel 可计算数字（原始值，未做千分位舍入），空值统一显示为 —；图片列导出的是图片链接。',
      },
    ]

    const nameParts = [pageTitle.value]
    if (query.market) nameParts.push(query.market)
    else if (query.region) nameParts.push(query.region)
    if (query.category_id != null) {
      const name = categoryOptions.value.find((c) => c.id === query.category_id)?.name
      if (name) nameParts.push(name)
    }
    const safePrefix = nameParts.join('_').replace(/[\\/:*?"<>|]/g, '_').slice(0, 60)

    exportToXlsx({
      rows: exportRows,
      columns,
      getCell: exportCell,
      sheetName: pageTitle.value,
      fileName: datedFileName(safePrefix),
      title: `${pageTitle.value}（当前筛选全量 · 共 ${exportRows.length} 条 · ${orderLabel}）`,
      notes,
    })
    ElMessage.success(`已导出 ${exportRows.length} 条（共 ${pages} 页数据）`)
  } catch (err) {
    const msg = err instanceof Error ? err.message : '未知错误'
    ElMessage.error(`导出失败：${msg}`)
  } finally {
    exporting.value = false
    exportProgress.value = ''
  }
}

async function loadSummary() {
  summary.value = await getCompetitorSummary({
    market: query.market || undefined,
    region: query.region || undefined,
    picked: isPicks.value || undefined,
    category_id: query.category_id,
    fee_status: query.fee_status,
  })
  // 类目下拉跟着站点/区域收窄：已选类目不在新范围里就清掉，避免查出空白
  if (query.category_small) {
    const names = (summary.value.category_small_options || []).map((item) => item.name)
    if (!names.includes(query.category_small)) {
      query.category_small = ''
      query.page = 1
      load()
    }
  }
}

async function loadOptions() {
  const options = await getFilterOptions(query.market || undefined, query.region || undefined)
  brands.value = options.brands
  categoryOptions.value = options.categories
}

function handleFilterChange() {
  query.page = 1
  load()
}

function pickCategory(categoryId: number | null) {
  query.category_id = categoryId ?? undefined
  query.page = 1
  load()
  // 采集状态角标跟随分类范围，切分类时同步刷新统计
  loadSummary()
}

/** 第一层「全部」：不限站点与区域 */
function pickMarketAll() {
  if (!query.market && !query.region) return
  query.market = ''
  query.region = ''
  query.page = 1
  load()
  loadSummary()
  loadOptions()
}

/** 第一层区域标签：选中后展开第二层国家，再点一次取消 */
function pickRegion(code: string) {
  if (!query.market && query.region === code) {
    query.region = ''
  } else {
    query.region = code
    query.market = ''
  }
  query.page = 1
  load()
  loadSummary()
  loadOptions()
}

/** 第二层「全部」：保持当前区域，清掉具体国家 */
function pickRegionAll() {
  if (!query.market) return
  query.market = ''
  query.page = 1
  load()
  loadSummary()
  loadOptions()
}

/** 第二层：点国家标签（区域保持选中，第二层不收起） */
function pickMarket(market: string) {
  query.market = market
  query.page = 1
  load()
  loadSummary()
  loadOptions()
}

function onSortChange(payload: { prop?: string; order?: string | null }) {
  // 列设置改排序时由 sort() 主动派发的那一次回显，状态已同步，跳过避免重复请求
  if (
    echoSort &&
    payload.prop === echoSort.prop &&
    payload.order === echoSort.order
  ) {
    echoSort = null
    return
  }
  if (!payload.prop || !payload.order) {
    query.order_by = 'category_small_bsr'
    query.order = 'asc'
    // 表头取消排序：同步回列设置状态（静默，不重复拉数据）
    syncSort(null, 'asc')
  } else {
    query.order_by = payload.prop
    query.order = payload.order === 'ascending' ? 'asc' : 'desc'
    syncSort(stableKeyOf(payload.prop), query.order === 'desc' ? 'desc' : 'asc')
  }
  query.page = 1
  load()
}

function resetFilters() {
  query.market = ''
  query.region = ''
  query.keyword = ''
  query.brand = ''
  query.category_small = ''
  query.uncategorized_small = false
  query.category_id = undefined
  query.latest_only = false
  query.order_by = 'category_small_bsr'
  query.order = 'asc'
  query.page = 1
  // 重置筛选同时把排序恢复默认，列设置显示同步回默认（静默，不额外拉数据）
  syncSort(null, 'asc')
  load()
  loadSummary()
  loadOptions()
}

/**
 * 行商品页链接。ASIN 列直接做成超链接，不再单独占一列「亚马逊」。
 * 取值顺序：后端按站点生成的 amazon 链接 → 导入的详情页链接 → 前端按站点域名兜底拼。
 */
function productHref(row: CompetitorRow): string {
  const direct = row.amazon_url || row.product_url
  if (direct) return String(direct)
  const domain = SPR_MARKETS.find((item) => item.code === row.market)?.domain
  return domain && row.asin ? `https://www.${domain}/dp/${row.asin}` : ''
}

function openDetail(row: CompetitorRow) {
  current.value = row
  drawerVisible.value = true
}

function openCategory(row: CompetitorRow) {
  catTarget.value = row
  catValue.value = row.category_id ?? null
  catVisible.value = true
}

/** 统一改分类入口：target 为行对象，categoryId 为 null 表示清除 */
async function changeCategory(
  target: CompetitorRow | null,
  categoryId: number | null,
  clearing = false,
) {
  if (!target) return
  const next = clearing ? null : categoryId ?? null
  if (!clearing && next === null) {
    ElMessage.warning('请先选择产品分类')
    return
  }
  categorySaving.value = true
  try {
    const res = await setProductCategory(target.id, next)
    if (res.category_id) {
      ElMessage.success(`已归入「${res.category_name}」`)
    } else {
      ElMessage.success('已清除分类，该 ASIN 已移出品类ASIN库')
    }
    catVisible.value = false
    await Promise.all([load(), loadSummary()])
  } finally {
    categorySaving.value = false
  }
}

/** 数字 / 字符串 / null → 表单可用的 number | undefined */
function toNum(value: number | string | null | undefined): number | undefined {
  if (value === null || value === undefined || value === '') return undefined
  const n = Number(value)
  return Number.isFinite(n) ? n : undefined
}

/** 克数展示：超过 1kg 转 kg，读起来直观 */
function gramText(value: number | string | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return n >= 1000 ? `${(n / 1000).toFixed(2)} kg` : `${n} g`
}

function openSpec(row: CompetitorRow | SpecTargetRow | null) {
  if (!row) return
  specTarget.value = row
  const spec = row.spec
  specForm.length_cm = toNum(spec?.length_cm)
  specForm.width_cm = toNum(spec?.width_cm)
  specForm.height_cm = toNum(spec?.height_cm)
  specForm.weight_g = toNum(spec?.weight_g)
  specForm.qty_per_set = toNum(spec?.qty_per_set)
  specForm.airfryer_qt = toNum(spec?.airfryer_qt)
  specForm.airfryer_qt2 = toNum(spec?.airfryer_qt2)
  specForm.capacity_unit = spec?.capacity_unit === 'l' ? 'l' : 'qt'
  specForm.capacity_raw = spec?.capacity_raw || ''
  specOriginSource.value = spec?.capacity_source ?? null
  specOriginQt.value = specForm.airfryer_qt
  specForm.remark = spec?.remark || ''
  specVisible.value = true
}

/** 从标题提取单个 ASIN 的容量：直接落库并回填弹窗 */
async function extractOneSpec() {
  const target = specTarget.value
  if (!target) return
  specExtracting.value = true
  try {
    const spec = await extractCompetitorSpec(target.market, target.asin, true)
    specForm.airfryer_qt = toNum(spec?.airfryer_qt)
    specForm.capacity_unit = spec?.capacity_unit === 'l' ? 'l' : 'qt'
    specForm.capacity_raw = spec?.capacity_raw || ''
    specOriginSource.value = spec?.capacity_source ?? 'regex'
    specOriginQt.value = specForm.airfryer_qt
    ElMessage.success('已抓取容量')
    await load()
  } catch (err: any) {
    ElMessage.warning(err?.response?.data?.detail || '标题里没找到容量')
  } finally {
    specExtracting.value = false
  }
}

/** 弹窗底部实时派生：体积 / 体积重（÷6000）/ 整套重量 */
const specPreview = computed(() => {
  const { length_cm: l, width_cm: w, height_cm: h, weight_g: g, qty_per_set: q } = specForm
  const sizeReady = l != null && w != null && h != null
  const volume = sizeReady ? l * w * h : null
  const setWeight = g != null && q ? g * q : null
  return {
    size: sizeReady ? `${l}×${w}×${h} cm` : '—',
    volume: volume != null ? `${volume.toFixed(2)} cm³` : '—',
    volumetric: volume != null ? `${(volume / 6000).toFixed(3)} kg` : '—',
    setWeight: gramText(setWeight),
  }
})

async function saveSpec() {
  const target = specTarget.value
  if (!target) return
  specSaving.value = true
  try {
    const qt = specForm.airfryer_qt ?? null
    // 值没改动就沿用原来源，避免把自动提取误标成手工
    const untouched = qt === (specOriginQt.value ?? null) && specOriginSource.value
    const source = qt == null ? null : untouched ? specOriginSource.value : 'manual'
    await saveCompetitorSpec(target.market, target.asin, {
      length_cm: specForm.length_cm ?? null,
      width_cm: specForm.width_cm ?? null,
      height_cm: specForm.height_cm ?? null,
      weight_g: specForm.weight_g ?? null,
      qty_per_set: specForm.qty_per_set ?? null,
      airfryer_qt: qt,
      airfryer_qt2: specForm.airfryer_qt2 ?? null,
      capacity_unit: qt == null && specForm.airfryer_qt2 == null ? null : specForm.capacity_unit,
      capacity_raw: specForm.capacity_raw.trim() || null,
      capacity_source: source,
      remark: specForm.remark.trim() || null,
    })
    ElMessage.success('规格已保存')
    specVisible.value = false
    await load()
  } finally {
    specSaving.value = false
  }
}

async function clearSpec() {
  const target = specTarget.value
  if (!target) return
  try {
    await ElMessageBox.confirm(
      capacityOnlyProfile.value
        ? `确定清除 ${target.asin} 的炸锅内胆容量1/2？`
        : `确定清除 ${target.asin} 的规格？长宽高、重量、套装件数会一起删除。`,
      '清除规格',
      { type: 'warning', confirmButtonText: '清除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  specSaving.value = true
  try {
    await deleteCompetitorSpec(target.market, target.asin)
    ElMessage.success('已清除规格')
    specVisible.value = false
    await load()
  } finally {
    specSaving.value = false
  }
}

/** --- 竞品名单：勾选加入 / 移出 --- */

function onSelectionChange(rows: CompetitorRow[]) {
  selection.value = rows
}

/** --- 复制 ASIN：勾选行 -> 逗号分隔文本 --- */

const asinCopyVisible = ref(false)
/** 打开弹窗时的勾选快照：弹窗开着时再改表格勾选，不影响已生成的文本 */
const asinCopyRows = ref<CompetitorRow[]>([])
const asinCopying = ref(false)
const asinCopyDone = ref(false)
let asinCopyTimer: ReturnType<typeof setTimeout> | null = null

/** 去重后的 ASIN：按勾选顺序保留首次出现，统一转大写 */
const asinCopyList = computed(() => {
  const seen = new Set<string>()
  asinCopyRows.value.forEach((row) => {
    const asin = (row.asin || '').trim().toUpperCase()
    if (asin) seen.add(asin)
  })
  return [...seen]
})

const asinCopyText = computed(() => asinCopyList.value.join(','))

/** 勾选涉及的站点：多于一个时提示 ASIN 不能跨站混用 */
const asinCopyMarkets = computed(() => [...new Set(asinCopyRows.value.map((row) => row.market))])

function openAsinCopy() {
  if (!selection.value.length) return
  asinCopyRows.value = [...selection.value]
  asinCopyDone.value = false
  asinCopyVisible.value = true
}

async function doCopyAsins() {
  if (!asinCopyList.value.length) return
  asinCopying.value = true
  try {
    await copyText(asinCopyText.value)
    asinCopyDone.value = true
    ElMessage.success(`已复制 ${asinCopyList.value.length} 个 ASIN`)
    if (asinCopyTimer) clearTimeout(asinCopyTimer)
    asinCopyTimer = setTimeout(() => {
      asinCopyDone.value = false
    }, 1600)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '复制失败，请手动选中文本复制')
  } finally {
    asinCopying.value = false
  }
}

/** 待加入竞品库的清单（勾选行里还没加入的） */
const pickItems = computed<CompetitorPickItem[]>(() =>
  selection.value
    .filter((row) => !row.pick_flag)
    .map((row) => ({ market: row.market, asin: row.asin })),
)

const addPickVisible = ref(false)
const pickRemark = ref('')
const pickSaving = ref(false)

function openAddPicks() {
  if (!pickItems.value.length) {
    ElMessage.warning('选中的 ASIN 都已在竞品库里')
    return
  }
  pickRemark.value = ''
  addPickVisible.value = true
}

async function confirmAddPicks() {
  if (!pickItems.value.length) return
  pickSaving.value = true
  try {
    const remark = pickRemark.value.trim() || null
    const res = await addCompetitorPicks(
      pickItems.value.map((item) => ({ ...item, remark })),
    )
    ElMessage.success(
      `已加入 ${res.changed} 个${res.skipped ? `，跳过 ${res.skipped} 个（已在竞品库）` : ''}`,
    )
    addPickVisible.value = false
    await Promise.all([load(), loadSummary()])
  } finally {
    pickSaving.value = false
  }
}

async function removeSelectedPicks() {
  if (!selection.value.length) return
  try {
    await ElMessageBox.confirm(
      `确定把选中的 ${selection.value.length} 个 ASIN 移出竞品库？名单记录会删除，规格数据保留。`,
      '移出竞品库',
      { type: 'warning', confirmButtonText: '移出', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  pickSaving.value = true
  try {
    const res = await removeCompetitorPicks(
      selection.value.map((row) => ({ market: row.market, asin: row.asin })),
    )
    ElMessage.success(`已移出 ${res.changed} 个`)
    await Promise.all([load(), loadSummary()])
  } finally {
    pickSaving.value = false
  }
}

async function removeOnePick(row: CompetitorRow) {
  try {
    await ElMessageBox.confirm(
      `确定把 ${row.asin} 移出竞品库？名单记录会删除，规格数据保留。`,
      '移出竞品库',
      { type: 'warning', confirmButtonText: '移出', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  const res = await removeCompetitorPick(row.market, row.asin)
  if (res.changed) {
    ElMessage.success('已移出')
    await Promise.all([load(), loadSummary()])
  }
}

/** --- FBA 费用采集：勾选 ASIN 入队，插件再去亚马逊逐条采 --- */

/** 把跳过原因按条数归并，如「今日已采集 3 条、已在队列中 2 条」 */
function skipReasonSummary(skipped: { reason: string }[]): string {
  const by: Record<string, number> = {}
  skipped.forEach((s) => {
    by[s.reason] = (by[s.reason] || 0) + 1
  })
  return Object.entries(by)
    .map(([reason, count]) => `${reason} ${count} 条`)
    .join('、')
}

const queueSaving = ref(false)

async function pushToFeeQueue() {
  if (!selection.value.length) {
    ElMessage.warning('请先勾选 ASIN')
    return
  }
  const bySite: Record<string, number> = {}
  selection.value.forEach((row) => {
    bySite[row.market] = (bySite[row.market] || 0) + 1
  })
  const dist = Object.entries(bySite)
    .map(([code, count]) => `${code} ${count} 条`)
    .join(' / ')

  try {
    await ElMessageBox.confirm(
      `把选中的 ${selection.value.length} 个 ASIN 加入 FBA 费用采集队列（${dist}）。加入后在「新品开发 → FBA计算器 → 采集队列」查看，再用浏览器插件自动采集。`,
      'FBA费用采集',
      { type: 'info', confirmButtonText: '加入队列', cancelButtonText: '取消' },
    )
  } catch {
    return
  }

  queueSaving.value = true
  try {
    const res = await createFeeTaskBatch(
      selection.value.map((row) => ({ site: row.market, asin: row.asin })),
    )
    if (res.created) {
      const skippedTip = res.skipped.length
        ? `，跳过 ${res.skipped.length} 条（${skipReasonSummary(res.skipped)}）`
        : ''
      ElMessage.success(`已加入采集队列 ${res.created} 条${skippedTip}`)
      try {
        await ElMessageBox.confirm(
          `已加入采集队列 ${res.created} 条。现在去 FBA计算器的采集队列查看？`,
          '加入成功',
          { type: 'success', confirmButtonText: '去采集队列', cancelButtonText: '留在这里' },
        )
        router.push({ path: '/new-product/fba-calculator', query: { tab: 'queue' } })
      } catch {
        /* 用户选择留下 */
      }
    } else if (res.skipped.length && res.skipped.every((s) => s.reason === '今日已采集')) {
      ElMessage.warning(
        `所选 ${res.skipped.length} 个 ASIN 今日均已采集，未重复入队。如需重采，请到「FBA计算器 → 已采集费用」点「强制再采一次」`,
      )
    } else {
      ElMessage.warning(`没有新增：${skipReasonSummary(res.skipped) || '选中的 ASIN 都已在队列中'}`)
    }
  } finally {
    queueSaving.value = false
  }
}

async function refreshAll() {
  await Promise.all([load(), loadSummary(), loadOptions()])
}

onMounted(async () => {
  // 支持从外部带参进入（如容量分析的 ASIN 数跳转）：/new-product/competitors?market=US
  const qMarket = typeof route.query.market === 'string' ? route.query.market : ''
  if (qMarket) {
    query.market = qMarket
    query.region = regionOf(qMarket)
  }
  // 已持久化的列设置排序，先应用到 query 再拉数据，保证表头高亮与数据顺序一致
  if (sortBy.value) {
    query.order_by = actualKeyOf(sortBy.value)
    query.order = sortOrder.value
  }
  await refreshAll()
})
</script>

<style scoped>
.page {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.card {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.card-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.card-head__title {
  font-size: 16px;
  font-weight: 600;
}

.card-head__count {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.card-head__actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

.workspace {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 12px;
}

.workspace__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.sidebar {
  flex: 0 0 190px;
  width: 190px;
  display: flex;
  gap: 8px;
  max-height: calc(100vh - 210px);
}

.sidebar__col {
  flex: 1 1 0;
  min-width: 0;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  background: var(--el-fill-color-blank);
  overflow: hidden;
}

.sidebar__title {
  padding: 8px 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color-light);
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.nav-list {
  flex: 1;
  margin: 0;
  padding: 4px;
  list-style: none;
  overflow-y: auto;
}

.nav-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 6px 8px;
  border-radius: 4px;
  font-size: 13px;
  line-height: 1.4;
  color: var(--el-text-color-regular);
  cursor: pointer;
  user-select: none;
}

.nav-item:hover {
  background: var(--el-fill-color-light);
}

.nav-item--active {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  font-weight: 600;
}

.nav-item__label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-item__count {
  flex: 0 0 auto;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}

.nav-item--active .nav-item__count {
  color: var(--el-color-primary);
}

/* 站点两级：区域行（可点选整个区域、可折叠）+ 子站点行 */

/* 分类两级：父级行（含子级合计）+ 子级行缩进 */
.nav-item--parent {
  color: var(--el-text-color-primary);
  font-weight: 600;
}

.nav-item--child {
  padding-left: 20px;
  font-size: 12px;
}

/* 站点双标签：第一层 全部/站点，第二层 全部/具体国家 */
.market-scope {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-bottom: 8px;
  margin-bottom: 8px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.market-scope__row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.market-scope__label {
  flex: 0 0 40px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.market-tab {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 12px;
  border: 1px solid var(--el-border-color);
  border-radius: 14px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--el-text-color-regular);
  cursor: pointer;
  user-select: none;
  transition:
    color 0.15s ease,
    border-color 0.15s ease,
    background 0.15s ease;
}

.market-tab:hover {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary-light-5);
}

.market-tab--active {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  font-weight: 600;
}

.market-tab__count {
  font-size: 12px;
  font-weight: 400;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}

.market-tab--active .market-tab__count {
  color: var(--el-color-primary);
}

.market-scope__empty {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.season-scope {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.season-scope__label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-right: 2px;
}

.season-scope__hint {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
  margin-left: 4px;
}

.season-tab {
  display: inline-flex;
  align-items: center;
  padding: 3px 14px;
  border: 1px solid var(--el-border-color);
  border-radius: 14px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--el-text-color-regular);
  cursor: pointer;
  user-select: none;
  transition:
    color 0.15s ease,
    border-color 0.15s ease,
    background 0.15s ease;
}

.season-tab:hover {
  color: var(--el-color-warning);
  border-color: var(--el-color-warning-light-5);
}

.season-tab--active {
  color: var(--el-color-warning-dark-2);
  border-color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
  font-weight: 600;
}

.fee-scope {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.fee-scope__label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-right: 2px;
}

.fee-tab {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 12px;
  border: 1px solid var(--el-border-color);
  border-radius: 14px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--el-text-color-regular);
  cursor: pointer;
  user-select: none;
  transition:
    color 0.15s ease,
    border-color 0.15s ease,
    background 0.15s ease;
}

.fee-tab:hover {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary-light-5);
}

.fee-tab--active {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  font-weight: 600;
}

.fee-tab__count {
  font-size: 12px;
  font-weight: 400;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}

.fee-tab--active .fee-tab__count {
  color: var(--el-color-primary);
}

.nav-empty {
  padding: 10px 8px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-placeholder);
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 10px;
}

.stale-hint {
  font-size: 12px;
  color: var(--el-color-warning);
  line-height: 1.6;
}

.pager {
  display: flex;
  justify-content: flex-end;
  padding-top: 10px;
}

.drawer-head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.drawer-head__title {
  font-size: 16px;
  font-weight: 600;
  margin-right: 4px;
}

.drawer-head__actions {
  margin-left: auto;
}

.detail__head {
  display: flex;
  gap: 16px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  margin-bottom: 16px;
}

.detail__image {
  width: 120px;
  height: 120px;
  flex: 0 0 120px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
}

.detail__meta {
  flex: 1;
  min-width: 0;
}

.detail__title {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
  margin-bottom: 8px;
}

.detail__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.detail__cat {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.detail__cat-label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.detail__cat-hint {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.fgroup {
  margin-bottom: 18px;
}

.fgroup__title {
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin-bottom: 8px;
  padding-left: 8px;
  border-left: 3px solid var(--el-color-primary);
}

.fgroup__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 16px;
}

.fitem {
  display: flex;
  gap: 8px;
  font-size: 13px;
  line-height: 1.6;
  padding: 3px 0;
  border-bottom: 1px dashed var(--el-border-color-lighter);
}

.fitem__label {
  flex: 0 0 96px;
  color: var(--el-text-color-secondary);
}

.fitem__value {
  flex: 1;
  min-width: 0;
  word-break: break-all;
}

.dialog-tip {
  font-size: 13px;
  line-height: 1.6;
  margin-bottom: 12px;
  color: var(--el-text-color-regular);
}

.dialog-hint {
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

/* --- 自维护规格 --- */
.fgroup__title--action {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.fitem__sub {
  margin-left: 6px;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.spec-empty {
  padding: 10px 12px;
  font-size: 13px;
  color: var(--el-text-color-placeholder);
  background: var(--el-fill-color-lighter);
  border-radius: 4px;
}

.spec-size-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.spec-size-row :deep(.el-input-number) {
  flex: 1;
  min-width: 0;
}

.spec-size-sep,
.spec-unit {
  flex: 0 0 auto;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.spec-unit {
  margin-left: 8px;
}

/* 容量来源提示：显示这条是从标题哪段提取的 */
.spec-source {
  flex: 1 0 100%;
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}

/* 列表里的容量：qt 列按基准值展示，L 列是按 1 qt = 0.9464 L 折算的参考值 */
.capacity-cell {
  display: inline-flex;
  align-items: baseline;
  font-variant-numeric: tabular-nums;
}

.capacity-cell__main {
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.capacity-cell--alt {
  color: var(--el-text-color-regular);
}

.capacity-cell__none {
  color: var(--el-text-color-placeholder);
}

.spec-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  padding: 10px 12px;
  margin-top: 4px;
  font-size: 13px;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-light);
  border-radius: 4px;
}

/* --- 竞品名单 --- */
.pick-flag {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
}

.pick-flag__none {
  color: var(--el-text-color-placeholder);
}

.pick-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 160px;
  overflow-y: auto;
  padding: 8px;
  margin-bottom: 12px;
  background: var(--el-fill-color-lighter);
  border-radius: 4px;
}

/* 复制 ASIN 弹窗 */
.asin-copy-alert {
  margin-bottom: 10px;
}

.asin-copy-box :deep(.el-textarea__inner) {
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 13px;
  line-height: 1.7;
  word-break: break-all;
}

.asin-copy-meter {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 6px;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.asin-copy-meter.is-over {
  color: var(--el-color-warning);
}

</style>
