<template>
  <div class="page">
    <div class="product-layout">
      <!-- 左侧：双视角分类导航（按供应商 / 按产品类别） -->
      <el-card shadow="never" class="category-card">
        <template #header>
          <div class="category-header">
            <span>产品分类导航</span>
            <el-button link type="primary" @click="dimDialogVisible = true">管理</el-button>
          </div>
        </template>
        <div class="side-view-switch">
          <el-button size="small" :type="sideView === 'supplier' ? 'primary' : 'default'" @click="switchSideView('supplier')">按供应商</el-button>
          <el-button size="small" :type="sideView === 'category' ? 'primary' : 'default'" @click="switchSideView('category')">按产品类别</el-button>
        </div>
        <div
          class="category-item"
          :class="{ 'category-item--active': !filterSupplierId && !filterCategoryId && !filterRealCategoryId }"
          @click="clearCategoryFilter"
        >
          <span>全部货盘产品</span>
        </div>

        <!-- 视角1：供应商 → 产品分组 → 产品类别 -->
        <template v-if="sideView === 'supplier'">
          <div v-for="group in supplierGroups" :key="'sp' + group.id" class="supplier-group">
            <div
              v-if="group.id"
              class="supplier-group__title"
              :class="{ 'supplier-group__title--active': filterSupplierId === group.id }"
              @click="toggleSupplier(group.id)"
            >
              {{ group.name }}
            </div>
            <div v-else class="supplier-group__title supplier-group__title--muted">{{ group.name }}</div>
            <template v-if="filterSupplierId === group.id">
              <div
                v-for="item in group.categories"
                :key="'g' + item.id"
                class="category-item category-item--sub"
                :class="{ 'category-item--active': filterCategoryId === item.id }"
                @click="toggleGroup(item.id)"
              >
                <span>{{ item.name }}</span>
              </div>
              <div
                v-for="cat in group.realCategories"
                :key="'c' + cat.id"
                class="category-item category-item--sub category-item--sub2"
                :class="{ 'category-item--active': filterRealCategoryId === cat.id }"
                @click="toggleRealCategory(cat.id)"
              >
                <span>{{ cat.name }}</span>
              </div>
            </template>
          </div>
        </template>

        <!-- 视角2：产品类别 → 产品分组 → 供应商 -->
        <template v-else>
          <div v-for="cat in categoryOptions" :key="'cat' + cat.id" class="supplier-group">
            <div
              class="supplier-group__title"
              :class="{ 'supplier-group__title--active': filterRealCategoryId === cat.id }"
              @click="toggleRealCategory(cat.id)"
            >
              {{ cat.name }}
            </div>
            <template v-if="filterRealCategoryId === cat.id">
              <div
                v-for="g in activeGroups"
                :key="'cg' + g.id"
                class="category-item category-item--sub"
                :class="{ 'category-item--active': filterCategoryId === g.id }"
                @click="toggleGroup(g.id)"
              >
                <span>{{ g.name }}</span>
              </div>
              <div
                v-for="s in hpSuppliers"
                :key="'cs' + s.id"
                class="category-item category-item--sub category-item--sub2"
                :class="{ 'category-item--active': filterSupplierId === s.id }"
                @click="toggleSupplier(s.id)"
              >
                <span>{{ s.name }}</span>
              </div>
            </template>
          </div>
          <div v-if="!categoryOptions.length" class="category-empty">暂无产品类别，点「管理」新增</div>
        </template>
      </el-card>

      <!-- 右侧：货盘产品列表 -->
      <el-card shadow="never" class="list-card">
        <div class="toolbar">
          <el-input
            v-model="keyword"
            placeholder="搜索编码 / 名称"
            clearable
            style="width: 220px"
            @keyup.enter="load"
            @clear="load"
          />
          <el-select v-model="filterStatus" placeholder="状态" clearable style="width: 120px" @change="load">
            <el-option label="启用" value="active" />
            <el-option label="停用" value="disabled" />
          </el-select>
          <el-select v-model="filterCountry" placeholder="销售国家" clearable filterable style="width: 130px" @change="load">
            <el-option v-for="c in SALES_COUNTRIES" :key="c" :label="c" :value="c" />
          </el-select>
          <el-select v-model="filterSeriesId" placeholder="产品系列" clearable filterable style="width: 130px" @change="load">
            <el-option v-for="s in seriesOptions" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
          <el-button type="primary" @click="load">查询</el-button>
          <div class="toolbar__spacer" />
          <el-popover placement="bottom-end" :width="270" trigger="click">
            <template #reference>
              <el-button link type="info">标准阈值设置</el-button>
            </template>
            <div class="threshold-pop">
              <div class="threshold-pop__title">标准物流判定阈值（USD / LBS）</div>
              <div class="threshold-pop__row"><span>毛重上限 (LBS)</span><el-input-number v-model="stdWeightLimit" :min="1" :max="1000" size="small" /></div>
              <div class="threshold-pop__row"><span>UPS 最长边 (″)</span><el-input-number v-model="stdUpsLongest" :min="1" :max="300" size="small" /></div>
              <div class="threshold-pop__row"><span>FedEx 最长边 (″)</span><el-input-number v-model="stdFedexLongest" :min="1" :max="300" size="small" /></div>
              <div class="threshold-pop__row"><span>围长上限 (″)</span><el-input-number v-model="stdGirthLimit" :min="1" :max="500" size="small" /></div>
              <div class="threshold-pop__tip">改阈值后表格判定实时更新，仅存本地浏览器。</div>
            </div>
          </el-popover>
          <el-button link type="warning" @click="openWfRule">跑水价规则</el-button>
          <el-button type="warning" @click="pdfImportVisible = true">从 PDF 导入</el-button>
          <el-checkbox v-model="onlyMissingCost" size="small" title="勾选后仅补全成本缺失的产品，不覆盖已录入成本">仅补全缺失成本</el-checkbox>
          <el-tooltip content="以勾选的产品作为其所属产品系列的默认成本产品，把采购价+三档物流价复制给同系列产品" placement="bottom">
            <el-button type="primary" plain @click="applySeriesDefault">◎ 默认产品系列成本</el-button>
          </el-tooltip>
          <el-tooltip content="取消勾选产品所属系列的默认产品标记，不改动已复制的成本" placement="bottom">
            <el-button type="danger" plain @click="cancelSeriesDefaultForSelection">取消默认</el-button>
          </el-tooltip>
          <el-button type="primary" @click="openDialog()">+ 新增货盘产品</el-button>
        </div>

        <!-- 批量分配条 -->
        <div v-if="selectedIds.size" class="bulk-bar">
          <span>已选 <b>{{ selectedIds.size }}</b> 条</span>
          <el-button link type="primary" @click="clearSelection">清空选择</el-button>
          <div class="toolbar__spacer" />
          <el-dropdown @command="onBatchCommand">
            <el-button type="primary" size="small">批量分配 ▾</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="category">分配到产品类别</el-dropdown-item>
                <el-dropdown-item command="group">分配到产品分组</el-dropdown-item>
                <el-dropdown-item command="series">分配到产品系列</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>

        <el-table
          v-loading="loading" :data="displayRows" border row-key="rowKey"
          :header-cell-style="{ textAlign: 'center' }"
          :cell-style="cellStyle"
          :span-method="spanMethod"
          :row-class-name="rowClassName"
          @selection-change="onSelectionChange"
        >
          <el-table-column type="selection" width="46" align="center" :selectable="selectableRow" />
          <el-table-column label="产品类别" width="100">
            <template #default="{ row }">
              <template v-if="row.__group">
                <span class="grp-caret" @click="toggleSeries(row.seriesName)">{{ collapsedSeries.has(row.seriesName) ? '▸' : '▾' }}</span>
                <b class="grp-name">产品系列：{{ row.seriesName }}</b>
                <span class="grp-sup">供应商：<template v-if="row.supplierNames.length"><el-tag v-for="n in row.supplierNames" :key="n" type="warning" size="small" effect="light">{{ n }}</el-tag></template><span v-else class="muted">未指定供应商</span></span>
                <span class="grp-cnt">{{ row.items.length }} 条</span>
                <span v-if="groupDefaultCode(row)" class="grp-default">默认 {{ groupDefaultCode(row) }}</span>
                <span v-if="row.seriesName !== '未设系列'" class="grp-actions">
                  <el-button link type="primary" size="small" @click.stop="applySeriesDefaultForGroup(row)">◎ 默认产品系列成本</el-button>
                  <el-button v-if="groupDefaultCode(row)" link type="danger" size="small" @click.stop="cancelSeriesDefaultForGroup(row)">取消默认</el-button>
                </span>
              </template>
              <span v-else>{{ row.category_name || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="产品分组" width="100">
            <template #default="{ row }">
              <template v-if="!row.__group">
                <el-tag v-if="row.group_name" type="primary" size="small" effect="light">{{ row.group_name }}</el-tag>
                <span v-else class="muted">未设分组</span>
              </template>
            </template>
          </el-table-column>
          <el-table-column label="编码" width="104">
            <template #default="{ row }"><span v-if="!row.__group">{{ row.code }}</span></template>
          </el-table-column>
          <el-table-column label="名称" min-width="150">
            <template #default="{ row }"><span v-if="!row.__group">{{ row.name }}</span></template>
          </el-table-column>
          <el-table-column label="销售国家" width="100">
            <template #default="{ row }">
              <template v-if="!row.__group">
                <el-tag v-if="row.sales_country" type="warning" size="small" effect="light">{{ row.sales_country }}</el-tag>
                <span v-else class="muted">—</span>
              </template>
            </template>
          </el-table-column>
          <el-table-column min-width="200">
            <template #header>产品尺寸<br/><span class="th-sub">(cm / inch)</span></template>
            <template #default="{ row }">
              <div v-if="!row.__group" class="unit-cell">
                <span><b>CM</b> {{ dimText(row, 'product_size', 'cm') }}</span>
                <span><b>INCH</b> {{ dimText(row, 'product_size', 'inch') }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="包裹数量" width="80" align="center">
            <template #default="{ row }"><span v-if="!row.__group" class="pkg-count">{{ packagesOf(row).length || row.package_count || 1 }}</span></template>
          </el-table-column>
          <el-table-column min-width="300">
            <template #header>产品包装尺寸<br/><span class="th-sub">（编号 / CM+毛重KG / INCH+毛重LBS）</span></template>
            <template #default="{ row }">
              <div v-if="!row.__group" class="pkg-wrap">
                <div v-for="p in packagesOf(row)" :key="p.package_no" class="pkg-line">
                  <span class="pkg-no">包裹{{ p.package_no }}<template v-if="p.package_name"> · {{ p.package_name }}</template></span>
                  <div class="unit-row"><span class="u">CM</span>{{ pkgDimText(p, 'cm') }}<span class="sep">|</span>毛重 <span class="cur">KG</span> {{ fmtVal(p.gross_weight_kg) }}</div>
                  <div class="unit-row inch-fill"><span class="u">INCH</span>{{ pkgDimText(p, 'inch') }}<span class="sep">|</span>毛重 <span class="cur">LBS</span> {{ fmtVal(p.gross_weight_lbs) }}</div>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column width="112" align="center">
            <template #header>产品系列默认</template>
            <template #default="{ row }">
              <template v-if="!row.__group">
                <el-tag v-if="row.is_series_default" type="success" size="small" effect="dark">★ 系列默认</el-tag>
                <span v-else class="muted">—</span>
              </template>
            </template>
          </el-table-column>
          <el-table-column width="165" align="center">
            <template #header>默认产品成本<br/><span class="th-sub">(旺 / 淡 / 跑水 · USD)</span></template>
            <template #default="{ row }">
              <div v-if="!row.__group">
                <div v-if="seriesDefaultOf(row)" class="price-cell default-cost-cell">
                  <div class="price-line"><span class="price-lb lb-peak">旺季</span><span class="price-val">{{ fmtVal(seriesDefaultOf(row)!.peak) }}</span></div>
                  <div class="price-line"><span class="price-lb lb-off">淡季</span><span class="price-val">{{ fmtVal(seriesDefaultOf(row)!.off) }}</span></div>
                  <div class="price-line"><span class="price-lb lb-wf">跑水</span><span class="price-val">{{ fmtVal(seriesDefaultOf(row)!.water) }}</span></div>
                  <div class="src-tag">来源 {{ seriesDefaultOf(row)!.code }}</div>
                </div>
                <span v-else class="muted">未设默认产品</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column width="160" align="center">
            <template #header>成本价<br/><span class="th-sub">(采购 + 物流 · USD)</span></template>
            <template #default="{ row }">
              <div v-if="!row.__group" class="price-cell cost-cell">
                <div class="price-line"><span class="price-lb lb-peak">旺季</span><span class="price-val" :class="{ 'price-empty': costCalc(row, 'peak').total === null }" :title="costCalc(row, 'peak').tip">{{ fmtVal(costCalc(row, 'peak').total) }}</span></div>
                <div class="price-line"><span class="price-lb lb-off">淡季</span><span class="price-val" :class="{ 'price-empty': costCalc(row, 'off').total === null }" :title="costCalc(row, 'off').tip">{{ fmtVal(costCalc(row, 'off').total) }}</span></div>
                <div class="price-line"><span class="price-lb lb-wf">跑水</span><span class="price-val" :class="{ 'price-empty': costCalc(row, 'water').total === null }" :title="costCalc(row, 'water').tip">{{ fmtVal(costCalc(row, 'water').total) }}</span></div>
              </div>
            </template>
          </el-table-column>
          <el-table-column width="100" align="center">
            <template #header>采购价<br/><span class="th-sub">(USD)</span></template>
            <template #default="{ row }"><span v-if="!row.__group">{{ row.purchase_price ?? '—' }}</span></template>
          </el-table-column>
          <el-table-column width="215" align="center">
            <template #header>物流价<br/><span class="th-sub">(旺季 / 淡季 / 跑水 · USD)</span></template>
            <template #default="{ row }">
              <div v-if="!row.__group" class="price-cell">
                <div class="price-line"><span class="price-lb lb-peak">旺季</span><span class="price-val" :class="{ 'price-empty': fmtVal(row.peak_freight ?? row.freight) === '—' }">{{ fmtVal(row.peak_freight ?? row.freight) }}</span></div>
                <div class="price-line"><span class="price-lb lb-off">淡季</span><span class="price-val" :class="{ 'price-empty': fmtVal(row.off_peak_freight) === '—' }">{{ fmtVal(row.off_peak_freight) }}</span></div>
                <div class="price-line">
                  <span class="price-lb lb-wf">跑水</span>
                  <template v-if="row.water_freight != null">
                    <span class="price-val">{{ fmtVal(row.water_freight) }}</span>
                    <span class="wf-auto">自动</span>
                  </template>
                  <template v-else>
                    <span class="price-val price-empty">{{ fmtVal(row.water_freight) }}</span>
                    <span v-if="stdStatus(row, 'ups').text !== '达标'" class="wf-skip">不计算</span>
                  </template>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="UPS 标准" width="90" align="center">
            <template #default="{ row }">
              <el-tag v-if="!row.__group"
                :type="stdStatus(row, 'ups').type" size="small"
                class="link-pill" @click="openDetail(row, 'ups')"
              >{{ stdStatus(row, 'ups').text }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="FedEx 标准" width="90" align="center">
            <template #default="{ row }">
              <el-tag v-if="!row.__group"
                :type="stdStatus(row, 'fedex').type" size="small"
                class="link-pill" @click="openDetail(row, 'fedex')"
              >{{ stdStatus(row, 'fedex').text }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="标准物流超标原因" min-width="280">
            <template #default="{ row }">
              <div v-if="!row.__group" class="reason-col">
                <el-tag :type="combinedStatus(row).type" size="small">{{ combinedStatus(row).text }}</el-tag>
                <template v-if="combinedStatus(row).type === 'danger'">
                  <span v-for="(line, i) in badIssueLines(row)" :key="i" class="reason-line reason-line--bad">{{ line.text }}</span>
                  <span v-if="missingInfo(row).brief" class="reason-line reason-line--warn">另有 {{ missingInfo(row).brief }} 数据待补录</span>
                </template>
                <span v-else-if="combinedStatus(row).type === 'warning'" class="reason-line reason-line--warn">{{ missingInfo(row).detail }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="80" align="center">
            <template #default="{ row }">
              <el-tag v-if="!row.__group" :type="row.status === 'active' ? 'success' : 'info'" size="small">
                {{ row.status === 'active' ? '启用' : '停用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="130" fixed="right" align="center">
            <template #default="{ row }">
              <template v-if="!row.__group">
                <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
                <el-button link :type="row.status === 'active' ? 'warning' : 'success'" @click="toggleActive(row)">
                  {{ row.status === 'active' ? '停用' : '启用' }}
                </el-button>
                <el-popconfirm title="确认删除该货盘产品？" @confirm="remove(row)">
                  <template #reference>
                    <el-button link type="danger">删除</el-button>
                  </template>
                </el-popconfirm>
              </template>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>

    <!-- 新增 / 编辑货盘产品弹窗 -->
    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑货盘产品 · 包裹明细' : '新增货盘产品'" width="1000px" top="4vh">
      <el-form :model="form" label-width="100px">
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="编码" required>
              <el-input v-model="form.code" :disabled="!!form.id" placeholder="如 HP0001" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="名称" required><el-input v-model="form.name" /></el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="单位"><el-input v-model="form.unit" placeholder="如 托 / 份" /></el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="产品类别">
              <el-select v-model="form.category_id" clearable filterable style="width: 100%">
                <el-option v-for="c in categoryOptions" :key="c.id" :label="c.name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="产品分组">
              <el-select v-model="form.group_id" clearable filterable style="width: 100%">
                <el-option v-for="d in groupOptions" :key="d.id" :label="d.name" :value="d.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="产品系列">
              <el-select v-model="form.series_id" clearable filterable style="width: 100%">
                <el-option v-for="d in seriesOptions" :key="d.id" :label="d.name" :value="d.id" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="6">
            <el-form-item label="销售国家">
              <el-select v-model="form.sales_country" clearable filterable placeholder="请选择销售国家" style="width: 100%">
                <el-option v-for="c in SALES_COUNTRIES" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="6">
            <el-form-item label="采购价(USD)"><el-input-number v-model="form.purchase_price" :min="0" :precision="2" style="width: 100%" /></el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="旺季尾程价(USD)"><el-input-number v-model="form.peak_freight" :min="0" :precision="2" style="width: 100%" /></el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="淡季尾程价(USD)"><el-input-number v-model="form.off_peak_freight" :min="0" :precision="2" style="width: 100%" /></el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="跑水物流价(USD)"><el-input-number v-model="form.water_freight" :min="0" :precision="2" style="width: 100%" /></el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">包裹明细（包装尺寸 / 净重 / 毛重按包裹编号）</el-divider>
        <el-form-item label="包裹数量">
          <el-input-number v-model="form.package_count" :min="1" :max="200" size="small" @change="syncPackageRows" />
          <span class="hint-inline">改数量自动补空行 / 截掉末尾行；保存时包裹1 同步回主表旧列。</span>
        </el-form-item>
        <el-table :data="form.packages" border size="small" max-height="320">
          <el-table-column label="包裹编号" width="90" align="center">
            <template #default="{ row }"><b>包裹{{ row.package_no }}</b></template>
          </el-table-column>
          <el-table-column label="包裹名称" width="130" align="center">
            <template #default="{ row }"><el-input v-model="row.package_name" placeholder="如：主箱 / 配件箱" size="small" /></template>
          </el-table-column>
          <el-table-column label="CM 长" width="80"><template #default="{ row }"><el-input-number v-model="row.package_size_length_cm" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="CM 宽" width="80"><template #default="{ row }"><el-input-number v-model="row.package_size_width_cm" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="CM 高" width="80"><template #default="{ row }"><el-input-number v-model="row.package_size_height_cm" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="INCH 长" width="82"><template #default="{ row }"><el-input-number v-model="row.package_size_length_inch" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="INCH 宽" width="82"><template #default="{ row }"><el-input-number v-model="row.package_size_width_inch" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="INCH 高" width="82"><template #default="{ row }"><el-input-number v-model="row.package_size_height_inch" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="净重KG" width="84"><template #default="{ row }"><el-input-number v-model="row.net_weight_kg" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="净重LBS" width="84"><template #default="{ row }"><el-input-number v-model="row.net_weight_lbs" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="毛重KG" width="84"><template #default="{ row }"><el-input-number v-model="row.gross_weight_kg" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="毛重LBS" width="84"><template #default="{ row }"><el-input-number v-model="row.gross_weight_lbs" :controls="false" :precision="2" size="small" /></template></el-table-column>
          <el-table-column label="操作" width="70" align="center" fixed="right">
            <template #default="{ row, $index }">
              <el-button link type="danger" :disabled="form.packages.length <= 1" @click="form.packages.splice($index, 1)">删</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-button size="small" style="margin-top:8px" @click="addPackageRow">+ 增加包裹</el-button>

        <el-form-item label="备注" style="margin-top:14px"><el-input v-model="form.remark" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <!-- 三套维度管理：产品类别 / 产品分组 / 产品系列 -->
    <el-dialog v-model="dimDialogVisible" title="产品类别 / 分组 / 系列" width="720px">
      <el-tabs v-model="dimTab" @tab-change="resetDimForm">
        <el-tab-pane label="产品类别" name="category" />
        <el-tab-pane label="产品分组" name="group" />
        <el-tab-pane label="产品系列" name="series" />
      </el-tabs>
      <el-form :inline="true" :model="dimForm" class="category-form">
        <el-form-item label="名称" required>
          <el-input v-model="dimForm.name" placeholder="名称" style="width: 150px" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="dimForm.sort" :min="0" :precision="0" style="width: 100px" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="dimForm.status" style="width: 96px">
            <el-option label="启用" value="active" />
            <el-option label="停用" value="disabled" />
          </el-select>
        </el-form-item>
        <el-form-item label="关联供应商">
          <el-select v-model="dimForm.supplier_ids" multiple clearable filterable placeholder="可多选" style="width: 230px">
            <el-option v-for="s in supplierOptions" :key="s.id" :label="isHpSupplier(s) ? s.name : s.name + '（非货盘）'" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="categorySaving" @click="saveDim">
            {{ dimForm.id ? '保存修改' : '新增' }}
          </el-button>
          <el-button v-if="dimForm.id" @click="resetDimForm">取消编辑</el-button>
        </el-form-item>
      </el-form>
      <el-table :data="currentDimRows" border size="small" max-height="320">
        <el-table-column prop="name" :label="dimLabel + '名称'" min-width="140" />
        <el-table-column prop="sort" label="排序" width="70" align="right" />
        <el-table-column label="关联供应商" min-width="150">
          <template #default="{ row }">
            <span v-if="row.supplier_ids?.length">{{ supplierNames(row.supplier_ids) }}</span>
            <span v-else class="muted">未分配</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
              {{ row.status === 'active' ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="editDim(row)">编辑</el-button>
            <el-popconfirm :title="`删除后引用该产品${dimLabel}的货盘产品将清空该维度，确认删除？`" @confirm="removeDim(row)">
              <template #reference><el-button link type="danger">删除</el-button></template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
      <div class="category-tip">三套维度与「产品管理」分类完全独立，只在这里维护；每套维度各自维护供应商交叉关系。</div>
    </el-dialog>

    <!-- 判定明细弹窗（UPS / FedEx 按承运商阈值） -->
    <el-dialog v-model="detailVisible" :title="detailTitle" width="900px" top="5vh">
      <div class="hint-box">{{ detailHint }}</div>
      <h4 class="detail-sec-title">① 逐项判定（达标 / 不达标 / 无法判定）</h4>
      <el-table :data="detailLines" border size="small" max-height="260">
        <el-table-column prop="text" label="判定项" min-width="320" />
        <el-table-column label="结果" width="110" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.bad" type="danger" size="small">不达标</el-tag>
            <el-tag v-else-if="row.missing" type="warning" size="small">数据缺失</el-tag>
            <el-tag v-else-if="row.text.includes('无法判定')" type="info" size="small">无法判定</el-tag>
            <el-tag v-else type="success" size="small">达标</el-tag>
          </template>
        </el-table-column>
      </el-table>
      <h4 class="detail-sec-title">② 原始字段（产品尺寸 / 各包裹尺寸与重量，双单位）</h4>
      <el-table :data="detailFields" border size="small" max-height="260">
        <el-table-column prop="name" label="字段组" min-width="180" />
        <el-table-column prop="cm" label="CM / KG" min-width="160" />
        <el-table-column prop="inch" label="INCH / LBS" min-width="160" />
      </el-table>
    </el-dialog>

    <!-- 批量分配弹窗（单维度，下拉可直接新增） -->
    <el-dialog v-model="batchVisible" :title="`批量分配 · ${batchLabel}（${batchIds.length} 条选中）`" width="520px">
      <div class="hint-box">仅修改该产品维度，选中行的其他字段保持不变；保存后列表即时刷新。</div>
      <el-form label-width="100px">
        <el-form-item :label="batchLabel">
          <el-select v-model="batchValueId" filterable clearable placeholder="请选择或新建" style="width: 100%" @change="onBatchSelectChange">
            <el-option v-for="d in batchOptions" :key="d.id" :label="d.name" :value="d.id" />
            <el-option :value="BATCH_NEW_VALUE" :label="`+ 新建${batchLabel}…`" />
          </el-select>
        </el-form-item>
      </el-form>
      <div v-if="batchCreating" class="batch-new-row">
        <el-form label-width="100px">
          <el-form-item label="名称" required>
            <el-input v-model="batchNewName" :placeholder="`输入新${batchLabel}名称`" style="width: 100%" @keyup.enter="createBatchOption" />
          </el-form-item>
          <el-form-item label="归属供应商">
            <el-select v-model="batchNewSupplierIds" multiple filterable clearable placeholder="可多选" style="width: 100%">
              <el-option v-for="s in supplierOptions" :key="s.id" :label="isHpSupplier(s) ? s.name : s.name + '（非货盘）'" :value="s.id" />
            </el-select>
          </el-form-item>
        </el-form>
        <div class="batch-new-actions">
          <el-button size="small" type="primary" :loading="batchCreatingSaving" @click="createBatchOption">添加并自动选中</el-button>
          <span class="muted">{{ batchCreateHint }}</span>
        </div>
      </div>
      <template #footer>
        <el-button @click="batchVisible = false">取消</el-button>
        <el-button type="primary" :loading="batchSaving" @click="applyBatch">确定分配</el-button>
      </template>
    </el-dialog>

    <!-- 跑水物流价规则弹窗 -->
    <el-dialog v-model="wfRuleVisible" title="跑水物流价规则" width="480px">
      <div class="hint-box">规则：按 UPS/FedEx 达标判定结果，对每个包裹计价。达标才算；不达标、待补录一律不计算（留空）。保存后写回全列表 water_freight。</div>
      <el-form label-width="120px">
        <el-form-item label="单包裹价 (USD)">
          <el-input-number v-model="wfRuleForm.unit_price" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="适用条件">
          <el-select v-model="wfRuleForm.apply_condition" style="width: 100%">
            <el-option label="UPS 达标" value="ups" />
            <el-option label="UPS 或 FedEx 任一达标" value="ups_or_fedex" />
            <el-option label="不判断，全部按包裹数算" value="none" />
          </el-select>
        </el-form-item>
      </el-form>
      <div class="wf-rule-preview">当前规则：<b>{{ wfRulePreview }}</b></div>
      <template #footer>
        <el-button @click="wfRuleVisible = false">取消</el-button>
        <el-button type="primary" :loading="wfRuleSaving" @click="saveWfRuleAndRecalc">保存并重算</el-button>
      </template>
    </el-dialog>

    <!-- PDF 批量导入弹窗 -->
    <ProductHpPdfImportDialog
      v-model="pdfImportVisible"
      @imported="load"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  batchAssignProductHp,
  applySeriesDefaultCost,
  cancelSeriesDefault,
  batchWaterFreight,
  getWaterFreightRule,
  saveWaterFreightRule,
  SALES_COUNTRIES,
  createProductHp,
  createProductHpGroup,
  createProductHpSeries,
  deleteProductHp,
  deleteProductHpGroup,
  deleteProductHpSeries,
  listProductHp,
  listProductHpGroups,
  listProductHpSeries,
  updateProductHp,
  updateProductHpGroup,
  updateProductHpSeries,
  type BatchDim,
  type ProductHp,
  type ProductHpDim,
  type ProductHpPackage,
  type ProductHpPayload,
  type ProductHpStatus,
} from '@/api/productHp'
import {
  createProductHpCategory,
  deleteProductHpCategory,
  listProductHpCategories,
  updateProductHpCategory,
  type ProductHpCategory,
  type ProductHpCategoryStatus,
} from '@/api/productHpCategory'
import { listSuppliers, type Supplier } from '@/api/purchase'
import ProductHpPdfImportDialog from '@/components/ProductHpPdfImportDialog.vue'

interface SupplierGroup {
  id: number
  name: string
  categories: ProductHpDim[]      // 该供应商下的产品分组
  realCategories: ProductHpCategory[]  // 该供应商下的产品类别
}

// 表格「按产品系列分组」的展示行（虚拟分组行 + 原产品行）
interface SeriesGroupRow {
  __group: true
  rowKey: string
  seriesName: string
  supplierNames: string[]
  items: ProductHp[]
}
type DisplayRow = SeriesGroupRow | ProductHp

const loading = ref(false)
const saving = ref(false)
const rows = ref<ProductHp[]>([])
const categories = ref<ProductHpCategory[]>([])
const suppliers = ref<Supplier[]>([])
const keyword = ref('')
const filterStatus = ref<ProductHpStatus | ''>('')
const filterCountry = ref<string>('')
const filterCategoryId = ref<number | null>(null)   // 现作「产品分组」筛选
const filterSupplierId = ref<number | null>(null)
const filterRealCategoryId = ref<number | null>(null)  // 产品类别筛选（侧栏视角2）
const filterSeriesId = ref<number | null>(null)        // 产品系列筛选（工具栏）
const sideView = ref<'supplier' | 'category'>('supplier')  // 侧栏视角
const collapsedSeries = ref<Set<string>>(new Set())   // 折叠的系列
const pdfImportVisible = ref(false)

// 维度选项 + 侧栏数据源
const seriesOptions = ref<ProductHpDim[]>([])
const groupOptions = ref<ProductHpDim[]>([])

// 批量分配
const BATCH_NEW_VALUE = -1
const selectedIds = ref<Set<number>>(new Set())
const onlyMissingCost = ref(false)
const batchIds = ref<number[]>([])
const batchVisible = ref(false)
const batchDim = ref<BatchDim>('category')
const batchValueId = ref<number | null>(null)
const batchSaving = ref(false)
const batchCreating = ref(false)
const batchCreatingSaving = ref(false)
const batchNewName = ref('')
const batchNewSupplierIds = ref<number[]>([])
const batchCreateHint = ref('')

// 判定明细弹窗
const detailVisible = ref(false)
const detailTitle = ref('')
const detailHint = ref('')
const detailLines = ref<StdLine[]>([])
const detailFields = ref<Array<{ name: string; cm: string; inch: string }>>([])

// 三套维度管理弹窗
const dimDialogVisible = ref(false)
const dimTab = ref<BatchDim>('category')
const dimForm = reactive({
  id: 0, name: '', sort: 0, status: 'active' as ProductHpCategoryStatus, supplier_ids: [] as number[],
})

// --- 标准物流达标判定（阈值前端可配，localStorage 持久化；不改后端/freight） ---
const STD_KEY = 'hp_std_limits_v1'
const stdWeightLimit = ref(150)
const stdUpsLongest = ref(108)
const stdFedexLongest = ref(119)
const stdGirthLimit = ref(165)

function loadStdLimits() {
  try {
    const raw = localStorage.getItem(STD_KEY)
    if (raw) {
      const o = JSON.parse(raw)
      if (o && typeof o === 'object') {
        if (Number(o.weight) > 0) stdWeightLimit.value = Number(o.weight)
        if (Number(o.ups) > 0) stdUpsLongest.value = Number(o.ups)
        if (Number(o.fedex) > 0) stdFedexLongest.value = Number(o.fedex)
        if (Number(o.girth) > 0) stdGirthLimit.value = Number(o.girth)
      }
    }
  } catch { /* 忽略损坏的本地配置，用默认值 */ }
}
function saveStdLimits() {
  try {
    localStorage.setItem(STD_KEY, JSON.stringify({
      weight: stdWeightLimit.value,
      ups: stdUpsLongest.value,
      fedex: stdFedexLongest.value,
      girth: stdGirthLimit.value,
    }))
  } catch { /* localStorage 不可用时静默 */ }
}
loadStdLimits()
watch([stdWeightLimit, stdUpsLongest, stdFedexLongest, stdGirthLimit], saveStdLimits)

function fmtVal(v: unknown): string {
  if (v === null || v === undefined || v === '') return '—'
  const n = Number(v)
  return Number.isFinite(n) ? n.toFixed(2) : String(v)
}
function numOrNull(v: unknown): number | null {
  if (v === null || v === undefined || v === '') return null
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}
// 成本价 = 采购价 + 对应档物流价（纯前端计算，不新增字段、不改后端）。
// 任一项为空 → 不计算（显示 —，tip 给出缺项）；跑水档沿用「不达标不计算」口径。
function costCalc(row: ProductHp, kind: 'peak' | 'off' | 'water'): { total: number | null; tip: string } {
  const purchase = numOrNull(row.purchase_price)
  const freightKey = kind === 'peak' ? (row.peak_freight ?? row.freight) : kind === 'off' ? row.off_peak_freight : row.water_freight
  const freight = numOrNull(freightKey)
  const label = kind === 'peak' ? '旺季' : kind === 'off' ? '淡季' : '跑水'
  if (kind === 'water' && freight === null && stdStatus(row, 'ups').text !== '达标') {
    return { total: null, tip: '跑水价不计算（UPS 不达标 / 待补录）' }
  }
  if (purchase === null || freight === null) {
    const miss = [purchase === null ? '采购价' : null, freight === null ? label + '物流价' : null].filter(Boolean).join('、')
    return { total: null, tip: miss + ' 未录入，无法计算' }
  }
  const total = Number((purchase + freight).toFixed(2))
  return { total, tip: `${label}成本 = 采购价 ${purchase.toFixed(2)} + ${label}物流价 ${freight.toFixed(2)} = ${total.toFixed(2)}` }
}
function dimText(row: ProductHp, prefix: 'product_size' | 'package_size', unit: 'cm' | 'inch'): string {
  const l = row[`${prefix}_length_${unit}`]
  const w = row[`${prefix}_width_${unit}`]
  const h = row[`${prefix}_height_${unit}`]
  if ([l, w, h].every((v) => v === null || v === undefined || v === '')) return '—'
  return `${fmtVal(l)} × ${fmtVal(w)} × ${fmtVal(h)}`
}

// --- 包裹明细工具：无明细时回退主表旧列生成包裹1 ---
function packagesOf(row: ProductHp): ProductHpPackage[] {
  if (row.packages?.length) return row.packages
  const any = row.package_size_length_cm != null || row.package_size_length_inch != null
    || row.gross_weight_kg != null || row.gross_weight_lbs != null
    || row.net_weight_kg != null || row.net_weight_lbs != null
  if (!any && (row.package_count || 1) <= 1) return []
  return [{
    package_no: 1,
    package_size_length_cm: row.package_size_length_cm,
    package_size_length_inch: row.package_size_length_inch,
    package_size_width_cm: row.package_size_width_cm,
    package_size_width_inch: row.package_size_width_inch,
    package_size_height_cm: row.package_size_height_cm,
    package_size_height_inch: row.package_size_height_inch,
    net_weight_kg: row.net_weight_kg, net_weight_lbs: row.net_weight_lbs,
    gross_weight_kg: row.gross_weight_kg ?? row.gross_weight, gross_weight_lbs: row.gross_weight_lbs,
  }]
}
function pkgDimText(p: ProductHpPackage, unit: 'cm' | 'inch'): string {
  const l = p[`package_size_length_${unit}`]
  const w = p[`package_size_width_${unit}`]
  const h = p[`package_size_height_${unit}`]
  if ([l, w, h].every((v) => v === null || v === undefined || v === '')) return '—'
  return `${fmtVal(l)} × ${fmtVal(w)} × ${fmtVal(h)}`
}
// 尺寸统一换算成 inch：inch 三维齐全直接用；否则 cm 三维齐全时 /2.54 换算。
function pkgDimsInch(p: ProductHpPackage): number[] | null {
  const inch = [
    numOrNull(p.package_size_length_inch),
    numOrNull(p.package_size_width_inch),
    numOrNull(p.package_size_height_inch),
  ]
  if (inch.every((n) => n !== null)) return inch as number[]
  const cm = [
    numOrNull(p.package_size_length_cm),
    numOrNull(p.package_size_width_cm),
    numOrNull(p.package_size_height_cm),
  ]
  if (cm.every((n) => n !== null)) return (cm as number[]).map((n) => Number((n / 2.54).toFixed(2)))
  return null
}
function grossLbs(p: ProductHpPackage): number | null {
  const lbs = numOrNull(p.gross_weight_lbs)
  if (lbs !== null) return lbs
  const kg = numOrNull(p.gross_weight_kg)
  return kg === null ? null : Number((kg * 2.2046226).toFixed(2))
}

interface StdLine { text: string; bad: boolean; missing?: boolean }
interface JudgeResult { bad: string[]; missing: string[] }

function judgeOne(l: number | null, w: number | null, h: number | null, lbs: number | null,
                  carrier: 'ups' | 'fedex'): JudgeResult {
  const bad: string[] = []
  const missing: string[] = []
  if (lbs === null) missing.push('毛重')
  else if (lbs > stdWeightLimit.value) bad.push('超重')
  const longLimit = carrier === 'ups' ? stdUpsLongest.value : stdFedexLongest.value
  if ([l, w, h].some((v) => v === null)) {
    missing.push('包装尺寸')
  } else {
    const vals = [l, w, h] as number[]
    if (vals.some((v) => v > longLimit)) bad.push('超长')
    if (Math.max(...vals) > longLimit) bad.push('超长边')
    if (vals[0] + 2 * vals[1] + 2 * vals[2] > stdGirthLimit.value) bad.push('超围长')
  }
  return { bad, missing }
}
// 逐包裹判定后汇总：不达标 > 待补录 > 达标。空数据不再等于达标。
function stdJudge(row: ProductHp, carrier: 'ups' | 'fedex'): JudgeResult {
  const result: JudgeResult = { bad: [], missing: [] }
  const pkgs = packagesOf(row)
  if (!pkgs.length) {
    result.missing.push('包裹明细')
    return result
  }
  for (const p of pkgs) {
    const d = pkgDimsInch(p)
    const prefix = `包裹${p.package_no}`
    const one = judgeOne(d ? d[0] : null, d ? d[1] : null, d ? d[2] : null, grossLbs(p), carrier)
    one.bad.forEach((x) => result.bad.push(`${prefix}${x}`))
    one.missing.forEach((x) => result.missing.push(`${prefix}${x}未采集`))
  }
  return result
}
function stdStatus(row: ProductHp, carrier: 'ups' | 'fedex'): { type: 'success' | 'danger' | 'warning'; text: string } {
  const r = stdJudge(row, carrier)
  if (r.bad.length) return { type: 'danger', text: '不达标' }
  if (r.missing.length) return { type: 'warning', text: '待补录' }
  return { type: 'success', text: '达标' }
}

// --- 跑水物流价规则：达标判定用前端口径，规则值存后端，算好批量写回 ---
interface WfRuleForm { unit_price: number; apply_condition: 'ups' | 'ups_or_fedex' | 'none' }
const wfRuleVisible = ref(false)
const wfRuleSaving = ref(false)
const wfRuleForm = reactive<WfRuleForm>({ unit_price: 40, apply_condition: 'ups' })
const wfRulePreview = computed(() => {
  const cond = wfRuleForm.apply_condition === 'ups' ? 'UPS 达标'
    : wfRuleForm.apply_condition === 'ups_or_fedex' ? 'UPS 或 FedEx 任一达标'
    : '不判断状态'
  return `包裹数量 × ${wfRuleForm.unit_price} USD，${cond}时计算；不达标 / 待补录不算`
})
async function openWfRule() {
  try {
    const r = await getWaterFreightRule()
    wfRuleForm.unit_price = Number(r.unit_price) || 40
    wfRuleForm.apply_condition = r.apply_condition || 'ups'
  } catch {
    // 接口异常时用默认值，仍允许打开弹窗
  }
  wfRuleVisible.value = true
}
function wfPriceFor(row: ProductHp): number | null {
  const cond = wfRuleForm.apply_condition
  if (cond !== 'none') {
    const upsOk = stdStatus(row, 'ups').type === 'success'
    if (cond === 'ups' && !upsOk) return null
    if (cond === 'ups_or_fedex' && !upsOk && stdStatus(row, 'fedex').type !== 'success') return null
  }
  const count = packagesOf(row).length || Number(row.package_count) || 1
  return Number((count * wfRuleForm.unit_price).toFixed(2))
}
async function saveWfRuleAndRecalc() {
  wfRuleSaving.value = true
  try {
    const rule = { unit_price: Number(wfRuleForm.unit_price) || 0, apply_condition: wfRuleForm.apply_condition }
    await saveWaterFreightRule(rule)
    const items = rows.value.map((row) => ({ id: row.id, water_freight: wfPriceFor(row) }))
    if (items.length) await batchWaterFreight({ items })
    ElMessage.success(`规则已保存，重算 ${items.length} 条跑水物流价`)
    wfRuleVisible.value = false
    await load()
  } finally {
    wfRuleSaving.value = false
  }
}
function reasonLine(name: string, std: string, val: number | null, unit: string, limit: number): StdLine {
  if (val === null) return { text: `${name}　标准≤${std}／产品—／未采集，无法判定`, bad: false, missing: true }
  const over = val - limit
  return {
    text: `${name}　标准≤${std}／产品${val.toFixed(2)}${unit}` + (over > 0 ? `／超+${over.toFixed(2)}${unit} 不达标` : '／达标'),
    bad: over > 0,
  }
}
function reasonLines(row: ProductHp, carrier?: 'ups' | 'fedex'): StdLine[] {
  const lines: StdLine[] = []
  const longLimit = carrier === 'ups' ? stdUpsLongest.value
    : carrier === 'fedex' ? stdFedexLongest.value
    : Math.max(stdUpsLongest.value, stdFedexLongest.value)
  const dimLines = (label: string, l: number | null, w: number | null, h: number | null, src: string) => {
    const vals = [l, w, h].filter((n): n is number => n !== null)
    lines.push(reasonLine(`${label}长(${src})`, `≤${longLimit}″`, l, '″', longLimit))
    lines.push(reasonLine(`${label}宽(${src})`, `≤${longLimit}″`, w, '″', longLimit))
    lines.push(reasonLine(`${label}高(${src})`, `≤${longLimit}″`, h, '″', longLimit))
    lines.push(reasonLine(`${label}最长边(${src})`, `≤${longLimit}″`, vals.length ? Math.max(...vals) : null, '″', longLimit))
    lines.push(reasonLine(`${label}围长(${src})`, `≤${stdGirthLimit.value}″`,
      l !== null && w !== null && h !== null ? l + 2 * w + 2 * h : null, '″', stdGirthLimit.value))
  }
  const pkgs = packagesOf(row)
  if (!pkgs.length) {
    lines.push(reasonLine('包裹1 毛重', `≤${stdWeightLimit.value}LBS`, null, 'LBS', stdWeightLimit.value))
    dimLines('包裹1 ', null, null, null, '包装尺寸')
  } else {
    for (const p of pkgs) {
      const label = `包裹${p.package_no}${p.package_name ? `（${p.package_name}）` : ''} `
      lines.push(reasonLine(`${label}毛重`, `≤${stdWeightLimit.value}LBS`, grossLbs(p), 'LBS', stdWeightLimit.value))
      const d = pkgDimsInch(p)
      dimLines(label, d ? d[0] : null, d ? d[1] : null, d ? d[2] : null, '包装尺寸')
    }
  }
  return lines
}
// 综合状态取 UPS/FedEx 中更严重者：不达标 > 待补录 > 达标。
// UPS 最长边阈值(108″)比 FedEx(119″)更严，其余阈值相同，故 UPS 口径可覆盖全部不达标场景。
function combinedStatus(row: ProductHp): { type: 'success' | 'danger' | 'warning'; text: string } {
  const u = stdJudge(row, 'ups')
  const f = stdJudge(row, 'fedex')
  if (u.bad.length || f.bad.length) return { type: 'danger', text: '不达标' }
  if (u.missing.length || f.missing.length) return { type: 'warning', text: '待补录' }
  return { type: 'success', text: '全部达标' }
}
function badIssueLines(row: ProductHp): StdLine[] {
  return reasonLines(row, 'ups').filter((l) => l.bad)
}
function missingInfo(row: ProductHp): { brief: string; detail: string } {
  const pkgs = packagesOf(row)
  if (!pkgs.length) return { brief: '包裹明细', detail: '包裹明细未采集，无法判定' }
  const parts: Array<{ label: string; miss: string[] }> = []
  for (const p of pkgs) {
    const miss: string[] = []
    if (!pkgDimsInch(p)) miss.push('包装尺寸')
    if (grossLbs(p) === null) miss.push('毛重')
    if (miss.length) {
      const label = `包裹${p.package_no}${p.package_name ? `（${p.package_name}）` : ''}`
      parts.push({ label, miss })
    }
  }
  if (!parts.length) return { brief: '', detail: '' }
  return {
    brief: parts.map((x) => x.label).join('、'),
    detail: `${parts.map((x) => `${x.label} ${x.miss.join('、')}未采集`).join('；')}，无法判定`,
  }
}

// --- 判定明细弹窗 ---
function openDetail(row: ProductHp, carrier: 'ups' | 'fedex') {
  const cname = carrier === 'ups' ? 'UPS' : 'FedEx'
  const lim = carrier === 'ups' ? stdUpsLongest.value : stdFedexLongest.value
  const lines = reasonLines(row, carrier)
  detailTitle.value = `${row.code} · ${cname} 标准判定明细`
  const badCount = lines.filter((l) => l.bad).length
  const missingCount = lines.filter((l) => l.missing).length
  detailHint.value = `${cname} 全部判定（共 ${lines.length} 项，不达标 ${badCount} 项，数据缺失 ${missingCount} 项）。阈值：毛重≤${stdWeightLimit.value}LBS，最长边 ${cname}≤${lim}″，围长≤${stdGirthLimit.value}″。`
  detailLines.value = lines
  const fields: Array<{ name: string; cm: string; inch: string }> = [
    { name: '产品尺寸', cm: dimText(row, 'product_size', 'cm'), inch: dimText(row, 'product_size', 'inch') },
    { name: '产品包装尺寸（旧列/包裹1镜像）', cm: dimText(row, 'package_size', 'cm'), inch: dimText(row, 'package_size', 'inch') },
    { name: '承重', cm: fmtVal(row.load_capacity_kg), inch: fmtVal(row.load_capacity_lbs) },
  ]
  for (const p of packagesOf(row)) {
    const pkgLabel = `包裹${p.package_no}${p.package_name ? `（${p.package_name}）` : ''}`
    fields.push({ name: `${pkgLabel} 包装尺寸`, cm: pkgDimText(p, 'cm'), inch: pkgDimText(p, 'inch') })
    fields.push({ name: `${pkgLabel} 净重`, cm: fmtVal(p.net_weight_kg), inch: fmtVal(p.net_weight_lbs) })
    fields.push({ name: `${pkgLabel} 毛重`, cm: fmtVal(p.gross_weight_kg), inch: fmtVal(p.gross_weight_lbs) })
  }
  detailFields.value = fields
  detailVisible.value = true
}

// 停用的类别不参与表单选择
const categoryOptions = computed(() => categories.value.filter((c) => c.status === 'active'))
// 侧栏按「产品分组」归类，取启用子集
const activeGroups = computed(() => groupOptions.value.filter((g) => g.status === 'active'))

// 业务类型含 hp 的才是货盘供应商
function isHpSupplier(s: Supplier) {
  return (s.types || '').split(',').includes('hp')
}
const hpSuppliers = computed(() => suppliers.value.filter((s) => s.is_active && isHpSupplier(s)))

// 维度管理弹窗的可选供应商：货盘供应商 + 存量已关联但尚未标记货盘的
const supplierOptions = computed(() => {
  const linkedIds = new Set([
    ...categories.value.flatMap((c) => c.supplier_ids ?? []),
    ...groupOptions.value.flatMap((g) => g.supplier_ids ?? []),
    ...seriesOptions.value.flatMap((s) => s.supplier_ids ?? []),
  ])
  return suppliers.value.filter((s) => s.is_active && (isHpSupplier(s) || linkedIds.has(s.id)))
})

// 侧边栏视角1：供应商 → 产品分组 → 产品类别（按各维度×供应商交叉表归类）
const supplierGroups = computed<SupplierGroup[]>(() => {
  const groupsData = activeGroups.value
  const catsData = categoryOptions.value
  const groups: SupplierGroup[] = hpSuppliers.value.map((s) => ({
    id: s.id,
    name: s.name,
    categories: groupsData.filter((g) => (g.supplier_ids ?? []).includes(s.id)),
    realCategories: catsData.filter((c) => (c.supplier_ids ?? []).includes(s.id)),
  }))
  const assigned = new Set(groups.flatMap((g) => g.categories.map((c) => c.id)))
  const unassigned = groupsData.filter((g) => !assigned.has(g.id))
  if (unassigned.length) {
    groups.push({ id: 0, name: '未分配供应商', categories: unassigned, realCategories: catsData.filter((c) => !(c.supplier_ids ?? []).length) })
  }
  return groups
})

// 反查某产品归属的供应商名：类别/分组/系列三个维度各自的 supplier_ids 交叉表并集
function supplierNamesOf(row: ProductHp): string[] {
  const ids = new Set<number>()
  const cat = categories.value.find((c) => c.id === row.category_id)
  const grp = groupOptions.value.find((g) => g.id === row.group_id)
  const ser = seriesOptions.value.find((s) => s.id === row.series_id)
  ;[cat, grp, ser].forEach((d: any) => (d?.supplier_ids ?? []).forEach((id: number) => ids.add(id)))
  return [...ids].map((id) => suppliers.value.find((s) => s.id === id)?.name ?? String(id))
}

// 表格展示行：按产品系列分组，插入虚拟分组行；未设系列归入「未设系列」组
const displayRows = computed<DisplayRow[]>(() => {
  const map = new Map<string, ProductHp[]>()
  rows.value.forEach((r) => {
    const key = r.series_name || '未设系列'
    if (!map.has(key)) map.set(key, [])
    map.get(key)!.push(r)
  })
  const keys = [...map.keys()].sort((a, b) => {
    if (a === '未设系列') return 1
    if (b === '未设系列') return -1
    return a.localeCompare(b)
  })
  const out: DisplayRow[] = []
  keys.forEach((key) => {
    const items = map.get(key)!
    const supNames = [...new Set(items.flatMap((r) => supplierNamesOf(r)))]
    out.push({ __group: true, rowKey: `grp-${key}`, seriesName: key, supplierNames: supNames, items })
    if (!collapsedSeries.value.has(key)) items.forEach((r) => out.push(Object.assign(r, { rowKey: `p-${r.id}` })))
  })
  return out
})
// 共 19 列（含选择列）：选择列 0、产品类别 1 … 操作 18；分组行从第 1 列横跨 18 列至末尾
function spanMethod({ row, columnIndex }: { row: DisplayRow; columnIndex: number }) {
  if ((row as SeriesGroupRow).__group) {
    if (columnIndex === 0) return { rowspan: 1, colspan: 0 }   // 选择列留空
    if (columnIndex === 1) return { rowspan: 1, colspan: 18 } // 产品类别列横跨其后 18 列
    return { rowspan: 0, colspan: 0 }
  }
  return { rowspan: 1, colspan: 1 }
}
function rowClassName({ row }: { row: DisplayRow }) {
  return (row as SeriesGroupRow).__group ? 'series-group-row' : ''
}
// 分组行样式：el-table 内部 tr/td 不带 scoped 属性，scoped CSS 命中不到，
// 故用 cell-style 内联返回，优先级最高、必定生效。
function cellStyle({ row }: { row: DisplayRow }) {
  if ((row as SeriesGroupRow).__group) {
    return { background: '#d6e6ff', textAlign: 'left', color: '#1f4e79', verticalAlign: 'middle' }
  }
  return { textAlign: 'center', verticalAlign: 'middle' }
}
function selectableRow(row: DisplayRow) {
  return !(row as SeriesGroupRow).__group
}
function toggleSeries(name: string) {
  const next = new Set(collapsedSeries.value)
  if (next.has(name)) next.delete(name); else next.add(name)
  collapsedSeries.value = next
}

function supplierNames(ids: number[]) {
  return ids
    .map((id) => suppliers.value.find((s) => s.id === id)?.name ?? String(id))
    .join('、')
}

const dialogVisible = ref(false)
const form = reactive({
  id: 0,
  code: '',
  name: '',
  category_id: undefined as number | undefined,
  series_id: undefined as number | undefined,
  group_id: undefined as number | undefined,
  package_count: 1,
  packages: [] as ProductHpPackage[],
  unit: '',
  purchase_price: undefined as number | undefined,
  peak_freight: undefined as number | undefined,
  off_peak_freight: undefined as number | undefined,
  water_freight: undefined as number | undefined,
  sales_country: undefined as string | undefined,
  freight: undefined as number | undefined,
  currency: 'USD',
  stock_qty: 0,
  safe_stock_qty: 0,
  pcs_per_pallet: 0,
  carton_qty: 0,
  pallet_spec: '',
  gross_weight: 0,
  remark: '',
})

const categorySaving = ref(false)

function blankPackage(no: number): ProductHpPackage { return { package_no: no } }
function syncPackageRows() {
  const target = Math.max(1, Number(form.package_count) || 1)
  while (form.packages.length < target) form.packages.push(blankPackage(form.packages.length + 1))
  if (form.packages.length > target) form.packages.length = target
}
function addPackageRow() {
  form.packages.push(blankPackage(form.packages.length + 1))
  form.package_count = form.packages.length
}

async function loadCategories() {
  categories.value = await listProductHpCategories({ limit: 1000 })
}
async function loadDims() {
  const [s, g] = await Promise.all([listProductHpSeries(), listProductHpGroups()])
  seriesOptions.value = s
  groupOptions.value = g
}

async function loadSuppliers() {
  suppliers.value = await listSuppliers({ is_active: true })
}

async function load() {
  loading.value = true
  try {
    rows.value = await listProductHp({
      keyword: keyword.value || undefined,
      status: filterStatus.value || undefined,
      category_id: filterRealCategoryId.value ?? undefined,
      group_id: filterCategoryId.value ?? undefined,
      series_id: filterSeriesId.value ?? undefined,
      supplier_id: filterSupplierId.value ?? undefined,
      sales_country: filterCountry.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

// 视角1节点：点分组传 supplier_id + group_id；点类别传 supplier_id + category_id（逐级带父级）
function toggleGroup(id: number) {
  filterCategoryId.value = filterCategoryId.value === id ? null : id
  filterRealCategoryId.value = null
  load()
}

function toggleRealCategory(id: number) {
  filterRealCategoryId.value = filterRealCategoryId.value === id ? null : id
  filterCategoryId.value = null
  load()
}

function toggleSupplier(id: number) {
  filterSupplierId.value = filterSupplierId.value === id ? null : id
  filterCategoryId.value = null
  filterRealCategoryId.value = null
  load()
}

function clearCategoryFilter() {
  filterSupplierId.value = null
  filterCategoryId.value = null
  filterRealCategoryId.value = null
  load()
}

function switchSideView(v: 'supplier' | 'category') {
  sideView.value = v
  clearCategoryFilter()
}

function openDialog(row?: ProductHp) {
  form.id = row?.id ?? 0
  form.code = row?.code ?? ''
  form.name = row?.name ?? ''
  form.category_id = row?.category_id ?? undefined
  form.series_id = row?.series_id ?? undefined
  form.group_id = row?.group_id ?? undefined
  form.packages = row?.packages?.length ? row.packages.map((p) => ({ ...p })) : packagesOf(row || { code: '' } as ProductHp).map((p) => ({ ...p }))
  if (!form.packages.length) form.packages = [blankPackage(1)]
  form.package_count = Math.max(1, Number(row?.package_count) || form.packages.length || 1)
  form.unit = row?.unit ?? ''
  form.purchase_price = row && row.purchase_price != null ? Number(row.purchase_price) : undefined
  form.peak_freight = row && row.peak_freight != null ? Number(row.peak_freight)
    : row && row.freight != null ? Number(row.freight) : undefined
  form.off_peak_freight = row && row.off_peak_freight != null ? Number(row.off_peak_freight) : undefined
  form.water_freight = row && row.water_freight != null ? Number(row.water_freight) : undefined
  form.sales_country = row?.sales_country ?? (row ? undefined : '美国')
  form.freight = row && row.freight != null ? Number(row.freight) : undefined
  form.currency = row?.currency || 'USD'
  form.stock_qty = row ? Number(row.stock_qty) : 0
  form.safe_stock_qty = row ? Number(row.safe_stock_qty) : 0
  form.pcs_per_pallet = row?.pcs_per_pallet ?? 0
  form.carton_qty = row?.carton_qty ?? 0
  form.pallet_spec = row?.pallet_spec ?? ''
  form.gross_weight = row ? Number(row.gross_weight ?? 0) : 0
  form.remark = row?.remark ?? ''
  dialogVisible.value = true
}

async function save() {
  if (!form.code.trim() || !form.name.trim()) {
    ElMessage.warning('编码和名称必填')
    return
  }
  saving.value = true
  try {
    const payload: ProductHpPayload = {
      code: form.code.trim(),
      name: form.name.trim(),
      category_id: form.category_id ?? null,
      series_id: form.series_id ?? null,
      group_id: form.group_id ?? null,
      package_count: form.package_count,
      packages: form.packages.map((p, i) => ({ ...p, package_no: i + 1 })),
      unit: form.unit || null,
      purchase_price: form.purchase_price ?? null,
      peak_freight: form.peak_freight ?? null,
      off_peak_freight: form.off_peak_freight ?? null,
      water_freight: form.water_freight ?? null,
      sales_country: form.sales_country || null,
      freight: form.freight ?? form.peak_freight ?? null,
      currency: form.currency || 'USD',
      stock_qty: form.stock_qty,
      safe_stock_qty: form.safe_stock_qty,
      pcs_per_pallet: form.pcs_per_pallet,
      carton_qty: form.carton_qty,
      pallet_spec: form.pallet_spec || null,
      gross_weight: form.gross_weight,
      remark: form.remark || null,
    }
    if (form.id) {
      await updateProductHp(form.id, payload)
    } else {
      await createProductHp(payload)
    }
    ElMessage.success('保存成功')
    dialogVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function toggleActive(row: ProductHp) {
  await updateProductHp(row.id, { status: row.status === 'active' ? 'disabled' : 'active' })
  ElMessage.success(row.status === 'active' ? '已停用' : '已启用')
  await load()
}

async function remove(row: ProductHp) {
  await deleteProductHp(row.id)
  ElMessage.success('已删除')
  await load()
}

// --- 三套维度管理 -------------------------------------------------------

const dimLabel = computed(() => ({ category: '类别', group: '分组', series: '系列' })[dimTab.value])
const currentDimRows = computed<ProductHpDim[]>(() => {
  if (dimTab.value === 'group') return groupOptions.value
  if (dimTab.value === 'series') return seriesOptions.value
  return categories.value as unknown as ProductHpDim[]
})

function resetDimForm() {
  dimForm.id = 0
  dimForm.name = ''
  dimForm.sort = 0
  dimForm.status = 'active'
  dimForm.supplier_ids = []
}
function editDim(row: ProductHpDim) {
  dimForm.id = row.id
  dimForm.name = row.name
  dimForm.sort = row.sort
  dimForm.status = row.status as ProductHpCategoryStatus
  dimForm.supplier_ids = [...(row.supplier_ids ?? [])]
}
const dimApis = {
  category: {
    list: loadCategories,
    create: (p: any) => createProductHpCategory(p),
    update: (id: number, p: any) => updateProductHpCategory(id, p),
    remove: (id: number) => deleteProductHpCategory(id),
  },
  group: {
    list: async () => { groupOptions.value = await listProductHpGroups() },
    create: (p: any) => createProductHpGroup(p),
    update: (id: number, p: any) => updateProductHpGroup(id, p),
    remove: (id: number) => deleteProductHpGroup(id),
  },
  series: {
    list: async () => { seriesOptions.value = await listProductHpSeries() },
    create: (p: any) => createProductHpSeries(p),
    update: (id: number, p: any) => updateProductHpSeries(id, p),
    remove: (id: number) => deleteProductHpSeries(id),
  },
}
async function saveDim() {
  if (!dimForm.name.trim()) { ElMessage.warning('名称必填'); return }
  categorySaving.value = true
  try {
    const payload = {
      name: dimForm.name.trim(), sort: dimForm.sort, status: dimForm.status,
      supplier_ids: [...dimForm.supplier_ids],
    }
    const api = dimApis[dimTab.value]
    if (dimForm.id) await api.update(dimForm.id, payload)
    else await api.create(payload)
    ElMessage.success(`${dimLabel.value}已保存`)
    resetDimForm()
    await api.list()
    await load()
  } finally { categorySaving.value = false }
}
async function removeDim(row: ProductHpDim) {
  await dimApis[dimTab.value].remove(row.id)
  ElMessage.success('已删除')
  if (dimForm.id === row.id) resetDimForm()
  await dimApis[dimTab.value].list()
  await load()
}

// --- 批量分配 -----------------------------------------------------------

// 每个产品系列的成本基准（来自列表中 is_series_default 标记的产品）
const seriesDefaultMap = computed<Map<number, { code: string; peak: number | null; off: number | null; water: number | null }>>(() => {
  const map = new Map<number, { code: string; peak: number | null; off: number | null; water: number | null }>()
  rows.value.forEach((r) => {
    if (!r.is_series_default || r.series_id == null) return
    map.set(r.series_id, {
      code: r.code,
      peak: costCalc(r, 'peak').total,
      off: costCalc(r, 'off').total,
      water: costCalc(r, 'water').total,
    })
  })
  return map
})
function seriesDefaultOf(row: ProductHp) {
  return row.series_id == null ? null : seriesDefaultMap.value.get(row.series_id) ?? null
}

// 以勾选产品作为其所属系列的默认成本产品，批量复制采购价+三档物流价
async function applySeriesDefault() {
  if (!selectedIds.value.size) { ElMessage.warning('请先勾选要作为默认产品的货盘产品'); return }
  const picked = rows.value.filter((r) => selectedIds.value.has(r.id))
  const noSeries = picked.filter((r) => r.series_id == null)
  if (noSeries.length) { ElMessage.warning(`有 ${noSeries.length} 个勾选产品未设置产品系列，请先分配系列`); return }
  const bySeries = new Map<number, ProductHp[]>()
  picked.forEach((r) => {
    const sid = r.series_id as number
    if (!bySeries.has(sid)) bySeries.set(sid, [])
    bySeries.get(sid)!.push(r)
  })
  const dup = [...bySeries.entries()].find(([, items]) => items.length > 1)
  if (dup) {
    const name = seriesOptions.value.find((s) => s.id === dup[0])?.name ?? String(dup[0])
    ElMessage.warning(`系列「${name}」勾选了 ${dup[1].length} 个产品，每个系列只能设一个默认产品，请只保留一个`)
    return
  }
  try {
    let total = 0
    for (const p of picked) {
      const res = await applySeriesDefaultCost({
        default_id: p.id,
        only_missing: onlyMissingCost.value,
      })
      total += res.updated
    }
    ElMessage.success(`已设置 ${picked.length} 个系列默认产品，更新 ${total} 个产品的成本`)
    clearSelection()
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '应用默认产品成本失败')
  }
}

// --- 分组行内的默认产品操作 -------------------------------------------

// 该系列当前被设为默认的产品编码（无则空串）
function groupDefaultCode(g: SeriesGroupRow): string {
  return g.items.find((r) => r.is_series_default)?.code ?? ''
}

// 该系列的 ID；未设系列返回 null
function groupSeriesId(g: SeriesGroupRow): number | null {
  return g.items.find((r) => r.series_id != null)?.series_id ?? null
}

// 分组行按钮：优先用本系列勾选的产品；未勾选时用已有默认产品重新应用
async function applySeriesDefaultForGroup(g: SeriesGroupRow) {
  if (g.seriesName === '未设系列') {
    ElMessage.warning('未设系列的分组不能设置默认产品')
    return
  }
  const picked = g.items.filter((r) => selectedIds.value.has(r.id))
  if (picked.length > 1) {
    ElMessage.warning(`系列「${g.seriesName}」勾选了 ${picked.length} 个产品，请只保留一个`)
    return
  }
  const base = picked[0] ?? g.items.find((r) => r.is_series_default)
  if (!base) {
    ElMessage.warning('请先在本系列中勾选一个产品作为默认产品')
    return
  }
  try {
    const res = await applySeriesDefaultCost({
      default_id: base.id,
      only_missing: onlyMissingCost.value,
    })
    ElMessage.success(`已设「${g.seriesName}」默认产品 ${base.code}，更新 ${res.updated} 个产品成本`)
    clearSelection()
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '应用默认产品成本失败')
  }
}

// 分组行按钮：取消本系列默认标记（成本不变）
async function cancelSeriesDefaultForGroup(g: SeriesGroupRow) {
  const sid = groupSeriesId(g)
  if (sid == null) {
    ElMessage.warning('未设系列的分组没有默认产品')
    return
  }
  try {
    const res = await cancelSeriesDefault(sid)
    ElMessage.success(
      res.cleared ? `已取消「${g.seriesName}」的默认产品（${res.cleared} 条标记）` : `「${g.seriesName}」当前没有默认产品`,
    )
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '取消默认失败')
  }
}

// 工具栏按钮：取消勾选产品所属系列的默认标记
async function cancelSeriesDefaultForSelection() {
  if (!selectedIds.value.size) {
    ElMessage.warning('请先勾选产品，再取消其所属系列的默认产品')
    return
  }
  const sidSet = new Set<number>()
  rows.value.forEach((r) => {
    if (selectedIds.value.has(r.id) && r.series_id != null) sidSet.add(r.series_id)
  })
  if (!sidSet.size) {
    ElMessage.warning('勾选的产品均未设置产品系列')
    return
  }
  try {
    let cleared = 0
    for (const sid of sidSet) {
      const res = await cancelSeriesDefault(sid)
      cleared += res.cleared
    }
    ElMessage.success(
      cleared ? `已取消 ${sidSet.size} 个系列的默认产品（${cleared} 条标记）` : '所选系列当前没有默认产品',
    )
    clearSelection()
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '取消默认失败')
  }
}

function onSelectionChange(rows: ProductHp[]) {
  selectedIds.value = new Set(rows.map((r) => r.id))
}
function clearSelection() { selectedIds.value = new Set() }

const batchOptions = computed<ProductHpDim[]>(() => {
  if (batchDim.value === 'group') return groupOptions.value
  if (batchDim.value === 'series') return seriesOptions.value
  return categories.value as unknown as ProductHpDim[]
})
const batchLabel = computed(() => ({ category: '产品类别', group: '产品分组', series: '产品系列' })[batchDim.value])

function onBatchCommand(cmd: string | number | object) {
  openBatch(String(cmd) as BatchDim)
}
function openBatch(dim: BatchDim) {
  if (!selectedIds.value.size) { ElMessage.warning('请先勾选要分配的产品'); return }
  batchIds.value = [...selectedIds.value]
  batchDim.value = dim
  batchValueId.value = null
  batchCreating.value = false
  batchCreatingSaving.value = false
  batchNewName.value = ''
  batchNewSupplierIds.value = filterSupplierId.value ? [filterSupplierId.value] : []
  batchCreateHint.value = ''
  batchVisible.value = true
}
function onBatchSelectChange(val: number | null) {
  if (val === BATCH_NEW_VALUE) {
    // 只在弹窗内临时展开新增行，避免把哨兵值传给批量分配接口
    batchValueId.value = null
    batchCreating.value = true
    batchNewName.value = ''
    batchCreateHint.value = ''
    return
  }
  batchCreating.value = false
  batchValueId.value = val
}
async function createBatchOption() {
  const name = batchNewName.value.trim()
  if (!name) { batchCreateHint.value = '请输入名称'; return }
  const existed = batchOptions.value.find((d) => d.name === name)
  if (existed) {
    batchValueId.value = existed.id
    batchCreating.value = false
    batchCreateHint.value = '已存在，已直接选中'
    return
  }
  batchCreatingSaving.value = true
  try {
    const api = dimApis[batchDim.value]
    const created = await api.create({
      name, sort: 0, status: 'active', supplier_ids: [...batchNewSupplierIds.value],
    }) as ProductHpDim
    await api.list()
    batchValueId.value = created.id
    batchCreating.value = false
    batchCreateHint.value = `已新增「${name}」并自动选中`
    ElMessage.success(`${batchLabel.value}已新增并选中`)
  } catch (err: any) {
    const detail = err?.response?.data?.detail
    batchCreateHint.value = typeof detail === 'string' ? detail : '新增失败，请重试'
  } finally {
    batchCreatingSaving.value = false
  }
}
async function applyBatch() {
  if (batchCreating.value) { ElMessage.warning('请先添加并选中新值'); return }
  if (!batchValueId.value) { ElMessage.warning('请选择要分配的值'); return }
  const ids = [...batchIds.value]
  if (!ids.length) { ElMessage.warning('勾选状态已失效，请重新勾选后重试'); batchVisible.value = false; return }
  batchSaving.value = true
  try {
    await batchAssignProductHp({
      ids, dim: batchDim.value, value_id: batchValueId.value,
    })
    ElMessage.success(`已对 ${ids.length} 条完成批量分配（${batchLabel.value}）`)
    batchVisible.value = false
    clearSelection()
    await load()
  } finally { batchSaving.value = false }
}

onMounted(async () => {
  await Promise.all([loadCategories(), loadDims(), loadSuppliers()])
  await load()
})
</script>

<style scoped>
.product-layout {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.category-card {
  width: 200px;
  flex-shrink: 0;
}

.category-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.category-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 7px 10px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
}

.category-item:hover {
  background: var(--el-fill-color-light);
}

.category-item--active {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-weight: 500;
}

.category-empty {
  padding: 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.supplier-group {
  margin-top: 6px;
}

.supplier-group__title {
  padding: 6px 10px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
}

.supplier-group__title:hover {
  background: var(--el-fill-color-light);
}

.supplier-group__title--active {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}

.supplier-group__title--muted {
  color: var(--el-text-color-secondary);
  font-weight: 500;
  cursor: default;
}

.category-item--sub {
  padding-left: 22px;
  font-weight: 400;
}

.category-item--sub2 {
  padding-left: 34px;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.side-view-switch {
  display: flex;
  gap: 6px;
  padding: 8px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.side-view-switch .el-button { flex: 1; margin: 0; }

/* 表格按产品系列分组的分组行 */
.series-group-row > td.el-table__cell {
  background: #d6e6ff !important;
}
.series-group-row .cell {
  text-align: left !important;
  color: #1f4e79;
}
.grp-caret {
  display: inline-block;
  width: 16px;
  color: var(--el-color-primary);
  cursor: pointer;
  font-weight: 600;
}
.grp-name { font-size: 13px; }
.grp-sup {
  font-weight: 400;
  margin-left: 14px;
  font-size: 11px;
  color: #7a4a00;
}
.grp-sup .el-tag { margin-left: 4px; }
.grp-cnt {
  color: var(--el-text-color-secondary);
  font-weight: 400;
  margin-left: 14px;
  font-size: 11px;
}
.grp-default {
  color: #1f7a4d;
  font-weight: 600;
  margin-left: 14px;
  font-size: 11px;
}
.grp-actions {
  margin-left: 12px;
  white-space: nowrap;
}
.grp-actions .el-button {
  height: 20px;
  padding: 0 6px;
  margin-left: 4px;
  font-size: 11px;
  vertical-align: middle;
}

.muted {
  color: var(--el-text-color-secondary);
}

.list-card {
  flex: 1;
  min-width: 0;
}

.stock-warning {
  color: var(--el-color-danger);
  font-weight: 500;
}

.unit-cell {
  line-height: 1.5;
  font-size: 12px;
  white-space: nowrap;
}
.unit-cell span { display: block; }
.unit-cell b {
  display: inline-block;
  min-width: 38px;
  color: var(--el-text-color-secondary);
  font-size: 11px;
  font-weight: 500;
}

.reason-col {
  line-height: 1.6;
  font-size: 11px;
  white-space: nowrap;
}
.reason-col .el-tag { margin-bottom: 3px; }
.reason-line { display: block; color: var(--el-text-color-regular); }
.reason-line--bad { color: var(--el-color-danger); font-weight: 500; }
.reason-line--warn { color: var(--el-color-warning); font-weight: 500; }

.threshold-pop__title { font-weight: 600; margin-bottom: 10px; font-size: 13px; }
.threshold-pop__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 12px;
}
.threshold-pop__tip { margin-top: 10px; font-size: 11px; color: var(--el-text-color-secondary); }

.category-form {
  margin-bottom: 8px;
}

.category-tip {
  margin-top: 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

/* ---- 新列表样式 ---- */
.th-sub { font-weight: 400; color: var(--el-text-color-secondary); font-size: 10px; }
.bulk-bar {
  display: flex; align-items: center; gap: 10px;
  margin-bottom: 8px; padding: 6px 10px;
  background: var(--el-color-primary-light-9); border-radius: 4px; font-size: 12px;
}
.unit-cell { text-align: center; }
.unit-cell b { display: inline-block; min-width: 34px; color: var(--el-text-color-secondary); font-weight: 600; }
.link-pill { cursor: pointer; text-decoration: underline dotted; }
.reason-line--bad { color: var(--el-color-danger); font-weight: 600; }
.reason-line--warn { color: var(--el-color-warning); font-weight: 600; }
.reason-ok { color: var(--el-color-success); }
.pkg-count { color: var(--el-color-primary); font-weight: 600; }
.pkg-wrap { display: flex; flex-direction: column; gap: 5px; text-align: left; }
.pkg-line { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; border-bottom: 1px dashed var(--el-border-color-lighter); padding-bottom: 5px; }
.pkg-line:last-child { border-bottom: 0; padding-bottom: 0; }
.pkg-no { background: var(--el-color-primary-light-9); color: var(--el-color-primary); border-radius: 3px; padding: 0 5px; font-weight: 600; white-space: nowrap; }
.unit-row { display: block; line-height: 1.75; white-space: nowrap; font-size: 12px; }
.unit-row .u { display: inline-block; width: 48px; color: var(--el-text-color-secondary); font-weight: 600; }
.unit-row .sep { color: var(--el-border-color); margin: 0 4px; }
.unit-row .cur { color: var(--el-color-warning); font-weight: 600; }
.unit-row.inch-fill { background: #fff7e6; border-left: 3px solid #f59e0b; border-radius: 3px; padding: 1px 8px; margin: 2px 0; width: fit-content; color: #8a4b08; }
.unit-row.inch-fill .u { color: #b45309; }
.unit-row.inch-fill .cur { color: #ad4e00; }
.hint-inline { margin-left: 10px; font-size: 11px; color: var(--el-text-color-secondary); }
.hint-box { font-size: 12px; color: var(--el-text-color-secondary); line-height: 1.7; margin-bottom: 10px; }
.wf-val { color: #b45309; font-weight: 600; }
.wf-auto { display: inline-block; background: #fff7e6; color: #ad4e00; border: 1px solid #f5d7a1; border-radius: 3px; padding: 0 4px; margin-left: 4px; font-size: 10px; }
.price-cell { display: inline-block; text-align: left; min-width: 160px; }
.price-cell .price-line { display: flex; align-items: center; gap: 6px; height: 19px; white-space: nowrap; }
.price-cell .price-lb { display: inline-block; width: 46px; text-align: right; font-size: 10px; border-radius: 2px; padding: 0 3px; }
.price-cell .lb-peak { background: #fff7e6; color: #ad4e00; }
.price-cell .lb-off { background: #eef4ff; color: #4a72b8; }
.price-cell .lb-wf { background: #f0f9eb; color: #529b2e; }
.price-cell .price-val { font-variant-numeric: tabular-nums; font-weight: 600; color: var(--el-text-color-primary); }
.price-cell .price-empty { color: var(--el-text-color-placeholder); font-weight: 400; }
.price-cell.cost-cell { min-width: 118px; }
.default-cost-cell { min-width: 118px; background: #f0f7ff; border-radius: 4px; padding: 2px 4px; }
.src-tag { display: inline-block; margin-top: 2px; font-size: 10px; color: #409eff; }
.default-cost-cell .price-val { font-variant-numeric: tabular-nums; }
.price-cell.cost-cell .price-val { cursor: help; color: #1f4e79; }
.price-cell.cost-cell .price-val.price-empty { color: var(--el-text-color-placeholder); }
.wf-skip { color: var(--el-text-color-placeholder); font-size: 10px; margin-left: 4px; }
.wf-rule-preview { background: var(--el-fill-color-light); border-radius: 4px; padding: 8px 10px; font-size: 12px; line-height: 1.6; }
.wf-rule-preview b { color: #b45309; }
.batch-new-row { border: 1px dashed var(--el-color-primary); background: var(--el-color-primary-light-9); border-radius: 4px; padding: 10px 10px 0; margin-bottom: 12px; }
.batch-new-actions { display: flex; align-items: center; gap: 10px; padding: 0 0 10px 100px; }
.batch-new-actions .muted { font-size: 11px; }
.detail-sec-title { margin: 14px 0 8px; font-size: 13px; color: var(--el-text-color-regular); }
</style>
