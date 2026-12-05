<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">店铺管理</span>
        <div class="card-header__actions">
          <el-select
            v-model="filterPlatform"
            placeholder="全部平台"
            clearable
            style="width: 130px"
            @change="loadShops"
          >
            <el-option
              v-for="(label, value) in PLATFORM_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </el-select>
          <el-input
            v-model="keyword"
            placeholder="店铺名称 / 公司主体 / 地址 / 手机号"
            clearable
            style="width: 220px"
            @keyup.enter="loadShops"
            @clear="loadShops"
          />
          <el-button type="primary" @click="openCreate">新建店铺</el-button>
        </div>
      </div>
    </template>

    <div class="shop-layout">
      <aside class="type-sidebar">
        <div class="type-sidebar__title">店铺筛选导航</div>
        <button class="type-item root-item" :class="{ active: isNavAll }" @click="navClear">
          <span class="nav-caret leaf">▶</span>全部店铺 <span>{{ navTree?.all_shop_ids.length ?? shops.length }}</span>
        </button>
        <template v-if="navTree">
          <div class="nav-group-title" @click="navOpenAll = !navOpenAll">
            <span class="nav-caret" :class="{ open: navOpenAll }">▶</span>产品分类
          </div>
          <div v-show="navOpenAll">
            <div v-for="cat in navTree.categories" :key="cat.id" class="nav-branch">
              <button
                class="type-item nav-lv1"
                :class="{ active: navSel.cat === cat.id && !navSel.brand }"
                @click="navFilterCat(cat.id)"
              >
                <span class="nav-caret" :class="{ open: isCatOpen(cat.id), leaf: !cat.brands.length }" @click.stop="toggleCat(cat.id)">▶</span>
                <span class="nav-name">{{ cat.name }}</span><span>{{ cat.count }}</span>
              </button>
              <div v-show="isCatOpen(cat.id)">
                <div v-for="brand in cat.brands" :key="brand.id" class="nav-branch">
                  <button
                    class="type-item nav-lv2"
                    :class="{ active: navSel.cat === cat.id && navSel.brand === brand.id && !navSel.type }"
                    @click="navFilterBrand(cat.id, brand.id)"
                  >
                    <span class="nav-caret" :class="{ open: isBrandOpen(cat.id, brand.id) }" @click.stop="toggleBrand(cat.id, brand.id)">▶</span>
                    <span class="nav-name">{{ brand.name }}</span><span>{{ brand.count }}</span>
                  </button>
                  <div v-show="isBrandOpen(cat.id, brand.id)">
                    <button
                      v-for="t in brand.account_types"
                      :key="t.name"
                      class="type-item nav-lv3"
                      :class="{ active: navSel.cat === cat.id && navSel.brand === brand.id && navSel.type === t.name }"
                      @click="navFilterType(cat.id, brand.id, t.name)"
                    >
                      <i class="nav-bullet" :class="bulletClass(t.name)"></i>
                      <span class="nav-name">{{ t.name }}</span><span>{{ t.count }}</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </template>
        <div v-else class="nav-empty">加载中…</div>
      </aside>
      <div class="shop-main">
    <el-table v-loading="loading" :data="filteredShops" row-key="id" stripe border>
      <el-table-column type="expand">
        <template #default="{ row }">
          <div class="sites-panel">
            <div class="sites-panel__bar">
              <span class="sites-panel__title">站点（{{ row.sites?.length || 0 }}）</span>
              <el-button size="small" type="primary" plain @click="openSiteCreate(row)">
                添加站点
              </el-button>
            </div>
            <el-table :data="row.sites" size="small" border>
              <el-table-column prop="site" label="站点" width="110">
                <template #default="{ row: site }">
                  <el-tag size="small">{{ site.site }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="country" label="国家/地区" min-width="120">
                <template #default="{ row: site }">{{ site.country || '—' }}</template>
              </el-table-column>
              <el-table-column prop="currency" label="币种" width="90">
                <template #default="{ row: site }">{{ site.currency || '—' }}</template>
              </el-table-column>
              <el-table-column label="卖家号" min-width="150">
                <template #default="{ row: site }">
                  <span v-if="site.seller_id" style="font-family:monospace;font-size:12px">
                    {{ site.seller_id }}
                    <el-tag v-if="site.region_code" size="small" type="info" style="margin-left:4px">
                      {{ site.region_code }}
                    </el-tag>
                  </span>
                  <span v-else style="color:#c0c4cc">—</span>
                </template>
              </el-table-column>
              <el-table-column label="状态" width="90">
                <template #default="{ row: site }">
                  <el-tag :type="site.status === 'active' ? 'success' : 'info'" size="small">
                    {{ site.status === 'active' ? '正常' : '停用' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="remark" label="备注" min-width="140">
                <template #default="{ row: site }">{{ site.remark || '—' }}</template>
              </el-table-column>
              <el-table-column label="操作" width="140" fixed="right">
                <template #default="{ row: site }">
                  <el-button link type="primary" @click="openSiteEdit(row, site)">编辑</el-button>
                  <el-button link type="primary" @click="handleSiteToggle(row, site)">
                    {{ site.status === 'active' ? '停用' : '启用' }}
                  </el-button>
                  <el-button link type="danger" @click="handleSiteDelete(row, site)">
                    删除
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="shop_name" label="店铺名称" min-width="140" />
      <el-table-column prop="shop_code" label="店铺编码" min-width="150" show-overflow-tooltip>
        <template #default="{ row }">
          <code style="font-size:12px;color:#409eff">{{ row.shop_code || '—' }}</code>
        </template>
      </el-table-column>
      <el-table-column label="平台" width="110">
        <template #default="{ row }">
          <el-tag :type="platformTagType(row.platform)" size="small">
            {{ PLATFORM_LABELS[row.platform as Platform] || row.platform }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="公司主体" min-width="150">
        <template #default="{ row }">{{ row.company_name || row.company || '—' }}</template>
      </el-table-column>
      <el-table-column label="账号类型" width="110">
        <template #default="{ row }">
          <el-tag size="small" :type="accountTypeTagType(row.account_type)">
            {{ row.account_type || '—' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="seller_id" label="卖家标识" min-width="130">
        <template #default="{ row }">{{ row.seller_id || '—' }}</template>
      </el-table-column>
      <el-table-column prop="address" label="店铺地址" min-width="150" show-overflow-tooltip>
        <template #default="{ row }">{{ row.address || '—' }}</template>
      </el-table-column>
      <el-table-column prop="credit_card" label="信用卡" min-width="140" show-overflow-tooltip>
        <template #default="{ row }">{{ row.credit_card || '—' }}</template>
      </el-table-column>
      <el-table-column prop="phone" label="手机号" min-width="120">
        <template #default="{ row }">{{ row.phone || '—' }}</template>
      </el-table-column>
      <el-table-column prop="card_holder" label="持有人" min-width="100">
        <template #default="{ row }">{{ row.card_holder || '—' }}</template>
      </el-table-column>
      <el-table-column label="负责人" width="110">
        <template #default="{ row }">{{ ownerName(row.owner_id) }}</template>
      </el-table-column>
      <el-table-column label="站点数" width="90" align="center">
        <template #default="{ row }">{{ row.sites?.length || 0 }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
            {{ row.status === 'active' ? '正常' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="130">
        <template #default="{ row }">{{ row.remark || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="140" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="handleToggle(row)">
            {{ row.status === 'active' ? '停用' : '启用' }}
          </el-button>
          <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
      </div>
    </div>

    <!-- 店铺 新建/编辑 弹窗（五页签） -->
    <el-dialog
      v-model="shopDialogVisible"
      :title="editingShop ? `编辑店铺（${shopForm.shop_name || editingShop.shop_name}）` : '新建店铺'"
      :width="shopDialogWidth"
      top="4vh"
      class="shop-edit-dialog"
      :close-on-click-modal="false"
    >
      <el-tabs v-model="shopActiveTab" class="shop-tabs">
        <!-- 页签1：基本信息 -->
        <el-tab-pane label="基本信息" name="base">
          <el-form ref="shopFormRef" :model="shopForm" :rules="shopRules" label-width="100px">
            <el-row :gutter="16">
              <el-col :span="12">
                <el-form-item v-if="editingShop" label="ID">
                  <div class="ro-box">{{ editingShop.id }}</div>
                </el-form-item>
                <el-form-item v-if="editingShop" label="店铺编码">
                  <div class="ro-box">{{ editingShop.shop_code }} <span class="ro-hint">系统生成·不可修改</span></div>
                </el-form-item>
                <el-form-item label="店铺名称" prop="shop_name">
                  <el-input v-model="shopForm.shop_name" placeholder="如：亚马逊-US旗舰店" />
                </el-form-item>
                <el-form-item label="平台" prop="platform">
                  <el-select v-model="shopForm.platform" :disabled="!!editingShop" style="width: 100%">
                    <el-option
                      v-for="(label, value) in PLATFORM_LABELS"
                      :key="value"
                      :label="label"
                      :value="value"
                    />
                  </el-select>
                </el-form-item>
                <el-form-item v-if="!editingShop" label="店铺编码">
                  <div class="code-preview">
                    <code v-if="shopCodePreview">{{ shopCodePreview }}</code>
                    <span v-else style="color:#c0c4cc">输入店铺名称后自动生成</span>
                    <div v-if="!shopCodeRuleAvailable" style="color:#f56c6c;font-size:12px;margin-top:4px">
                      该平台暂无编码规则，创建时会被拒绝并给出可复制的修复提示词
                    </div>
                  </div>
                </el-form-item>
                <el-form-item label="公司主体">
                  <div class="company-picker">
                    <el-input :model-value="selectedCompanyName" readonly placeholder="点击「选择」挑选公司主体" />
                    <el-button @click="openCompanyPicker">选择</el-button>
                    <el-button v-if="shopForm.company_id || selectedCompanyName" @click="clearCompany">
                      清除
                    </el-button>
                  </div>
                </el-form-item>
                <el-form-item label="卖家标识">
                  <el-input v-model="shopForm.seller_id" placeholder="平台卖家 ID / Merchant ID" />
                </el-form-item>
                <el-form-item label="店铺地址">
                  <el-input v-model="shopForm.address" placeholder="店铺详细地址" />
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="持有人">
                  <el-input v-model="shopForm.card_holder" placeholder="信用卡持有人姓名" />
                </el-form-item>
                <el-form-item label="信用卡">
                  <el-input v-model="shopForm.credit_card" placeholder="信用卡号" />
                </el-form-item>
                <el-form-item label="手机号">
                  <el-input v-model="shopForm.phone" placeholder="联系手机号" />
                </el-form-item>
                <el-form-item label="负责人">
                  <el-select
                    v-model="shopForm.owner_id"
                    clearable
                    filterable
                    placeholder="未指定"
                    style="width: 100%"
                  >
                    <el-option
                      v-for="u in userOptions"
                      :key="u.id"
                      :label="u.full_name || u.username"
                      :value="u.id"
                    />
                  </el-select>
                </el-form-item>
                <el-form-item label="账号类型">
                  <el-select v-model="shopForm.account_type" style="width: 100%">
                    <el-option v-for="t in ACCOUNT_TYPE_OPTIONS" :key="t" :label="t" :value="t" />
                  </el-select>
                </el-form-item>
                <el-form-item label="状态">
                  <el-select v-model="shopForm.status" style="width: 100%">
                    <el-option label="正常" value="active" />
                    <el-option label="停用" value="disabled" />
                  </el-select>
                </el-form-item>
                <el-form-item label="站点数">
                  <div class="ro-box">{{ editingShop?.sites?.length || 0 }} 个（在「站点管理」页签维护）</div>
                </el-form-item>
                <el-form-item label="备注">
                  <el-input v-model="shopForm.remark" type="textarea" :rows="3" />
                </el-form-item>
              </el-col>
            </el-row>
          </el-form>
        </el-tab-pane>

        <!-- 页签2：站点管理 -->
        <el-tab-pane :label="`站点管理（${editingShop?.sites?.length || 0}）`" name="sites">
          <div class="tab-toolbar">
            <el-button type="primary" size="small" @click="openSiteCreate(editingShop!)">+ 添加站点</el-button>
            <span class="tab-hint">站点编辑在独立弹窗中完成，保存后自动刷新此处</span>
          </div>
          <el-table :data="editingShop?.sites || []" size="small" border stripe>
            <el-table-column prop="site" label="站点" width="110" />
            <el-table-column prop="country" label="国家/地区" min-width="120">
              <template #default="{ row }">{{ row.country || '—' }}</template>
            </el-table-column>
            <el-table-column prop="currency" label="币种" width="90">
              <template #default="{ row }">{{ row.currency || '—' }}</template>
            </el-table-column>
            <el-table-column label="卖家号" min-width="180">
              <template #default="{ row }">
                <span v-if="row.seller_id" style="font-family:monospace;font-size:12px">{{ row.seller_id }}</span>
                <el-tag v-if="row.region_code" size="small" type="info" style="margin-left:4px">{{ row.region_code }}</el-tag>
                <span v-if="!row.seller_id" style="color:#c0c4cc">—</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
                  {{ row.status === 'active' ? '正常' : '停用' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="remark" label="备注" min-width="140">
              <template #default="{ row }">{{ row.remark || '—' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="140" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openSiteEdit(editingShop!, row)">编辑</el-button>
                <el-button link type="danger" @click="handleSiteDeleteFromTab(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 页签3：信用卡信息 -->
        <el-tab-pane :label="`信用卡信息（${shopCards.length}）`" name="cards">
          <div class="tab-toolbar">
            <el-button type="primary" size="small" @click="openCardPicker">+ 添加信用卡</el-button>
            <span class="tab-hint">从财务模块已有的信用卡中选择关联（支持一卡多店）</span>
          </div>
          <el-table :data="shopCards" size="small" border stripe v-loading="resLoading">
            <el-table-column prop="card_name" label="卡简称" min-width="140" />
            <el-table-column prop="card_no" label="卡号" min-width="150">
              <template #default="{ row }"><span style="font-family:monospace;font-size:12px">{{ row.card_no || '—' }}</span></template>
            </el-table-column>
            <el-table-column prop="bank_name" label="发卡银行" min-width="120">
              <template #default="{ row }">{{ row.bank_name || '—' }}</template>
            </el-table-column>
            <el-table-column prop="owner_entity" label="持有主体" min-width="150">
              <template #default="{ row }">{{ row.owner_entity || '—' }}</template>
            </el-table-column>
            <el-table-column label="主体类型" width="100">
              <template #default="{ row }">{{ row.account_nature === 'personal' ? '个人' : row.account_nature === 'company' ? '公司' : '—' }}</template>
            </el-table-column>
            <el-table-column label="启用" width="80">
              <template #default="{ row }">
                <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '停用' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="link_remark" label="店铺备注" min-width="130">
              <template #default="{ row }">{{ row.link_remark || '—' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="140" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="handleCardRemark(row)">备注</el-button>
                <el-button link type="danger" @click="handleCardRemove(row)">解除</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无信用卡，点「添加信用卡」关联" :image-size="60" /></template>
          </el-table>
        </el-tab-pane>

        <!-- 页签4：设备信息（手机号 + 紫鸟 两个表格） -->
        <el-tab-pane label="设备信息" name="devices">
          <div class="tab-hint tab-hint--block">紫鸟环境暂未建表，下方紫鸟表格为样式预留；手机号表格为真实数据。</div>
          <!-- 表格A：手机号 -->
          <div class="sub-table-bar"><b>手机号（{{ shopPhones.length }}）</b><el-button type="primary" size="small" @click="openPhonePicker">+ 添加手机号</el-button></div>
          <el-table :data="shopPhones" size="small" border stripe v-loading="resLoading">
            <el-table-column prop="tel_no" label="云号号码" min-width="130" />
            <el-table-column prop="team_remark" label="团队备注" min-width="130">
              <template #default="{ row }">{{ row.team_remark || '—' }}</template>
            </el-table-column>
            <el-table-column prop="number_type" label="云号类型" min-width="110">
              <template #default="{ row }">{{ row.number_type || '—' }}</template>
            </el-table-column>
            <el-table-column prop="status" label="云号状态" width="110">
              <template #default="{ row }">{{ row.status || '—' }}</template>
            </el-table-column>
            <el-table-column prop="activate_status" label="激活状态" width="110">
              <template #default="{ row }">{{ row.activate_status || '—' }}</template>
            </el-table-column>
            <el-table-column prop="days_left" label="可用天数" width="90">
              <template #default="{ row }">{{ row.days_left ?? '—' }}</template>
            </el-table-column>
            <el-table-column prop="expire_date" label="到期日期" width="110">
              <template #default="{ row }">{{ row.expire_date || '—' }}</template>
            </el-table-column>
            <el-table-column label="自动续费" width="90">
              <template #default="{ row }"><el-tag :type="row.auto_renew ? 'success' : 'info'" size="small">{{ row.auto_renew ? '是' : '否' }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="package_name" label="套餐" width="90">
              <template #default="{ row }">{{ row.package_name || '—' }}</template>
            </el-table-column>
            <el-table-column prop="source" label="来源" width="110">
              <template #default="{ row }">{{ row.source || '—' }}</template>
            </el-table-column>
            <el-table-column prop="collected_by" label="采集人" width="100">
              <template #default="{ row }">{{ row.collected_by || '—' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="140" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="handlePhoneRemark(row)">备注</el-button>
                <el-button link type="danger" @click="handlePhoneRemove(row)">解除</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无手机号，点「添加手机号」关联" :image-size="60" /></template>
          </el-table>
          <!-- 表格B：紫鸟（样式预留，无表） -->
          <div class="sub-table-bar sub-table-bar--zniao"><b>紫鸟环境（样式预留·暂不建表）</b><el-button size="small" disabled>+ 添加紫鸟环境</el-button></div>
          <el-table :data="[]" size="small" border>
            <el-table-column prop="name" label="环境名" min-width="150" />
            <el-table-column prop="team_remark" label="团队备注" min-width="130" />
            <el-table-column prop="type" label="环境类型" width="120" />
            <el-table-column prop="status" label="状态" width="100" />
            <el-table-column prop="source" label="采集来源" width="120" />
            <el-table-column prop="collected_by" label="采集人" width="100" />
            <el-table-column prop="last_collected" label="最近采集" width="140" />
            <el-table-column prop="remark" label="备注" min-width="130" />
            <el-table-column label="操作" width="140" fixed="right" />
            <template #empty><el-empty description="紫鸟环境暂未建表，仅保留样式" :image-size="60" /></template>
          </el-table>
        </el-tab-pane>

        <!-- 页签5：店铺规划：账号类型 + 品牌信息 + 产品分类 合并为一张明细表 -->
        <el-tab-pane label="店铺规划" name="plan">
          <div class="plan-tip">
            账号类型、品牌信息、产品分类合并在一张规划明细表中按行列示；一行代表一条「品牌 + 父级产品分类」规划记录，产品分类只选父级（L1）。
          </div>
          <div class="sub-table-bar">
            <b>店铺规划明细（{{ planItems.length }}）</b>
            <el-button type="primary" size="small" @click="openPlanBrandPicker">+ 新增规划</el-button>
          </div>
          <el-table :data="planItems" size="small" border stripe v-loading="planLoading">
            <el-table-column label="账号类型" width="120">
              <template #default>
                <el-select v-model="shopForm.account_type" size="small" @change="handleAccountTypeChange">
                  <el-option v-for="t in ACCOUNT_TYPE_OPTIONS" :key="t" :label="t" :value="t" />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="品牌名称" min-width="140">
              <template #default="{ row }"><span style="font-weight:600">{{ row.brand.name }}</span></template>
            </el-table-column>
            <el-table-column label="注册号" min-width="110">
              <template #default="{ row }">{{ row.brand.registration_no || '—' }}</template>
            </el-table-column>
            <el-table-column label="国际分类" width="90">
              <template #default="{ row }">{{ row.brand.nice_classes || '—' }}</template>
            </el-table-column>
            <el-table-column label="商标状态" width="110">
              <template #default="{ row }">
                <el-tag size="small" :type="row.brand.status_live ? 'success' : 'info'">{{ row.brand.status_text || '—' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="产品分类" min-width="160">
              <template #default="{ row }"><span class="cat-lv1">{{ row.category.name }}</span></template>
            </el-table-column>
            <el-table-column label="层级" width="90">
              <template #default><el-tag size="small" type="primary">L1 父级</el-tag></template>
            </el-table-column>
            <el-table-column label="子类型" width="100">
              <template #default="{ row }">{{ subTypeLabel(row.category.sub_type) }}</template>
            </el-table-column>
            <el-table-column label="分类状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.category.status === 'active' ? 'success' : 'warning'">{{ statusLabel(row.category.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="90" fixed="right">
              <template #default="{ row }">
                <el-button link type="danger" @click="handleRemoveItem(row)">移除</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无规划，点「新增规划」选择品牌与父级分类" :image-size="50" /></template>
          </el-table>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <el-button @click="shopDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleShopSave">确定</el-button>
      </template>
    </el-dialog>

    <!-- 站点 新建/编辑 弹窗 -->
    <el-dialog
      v-model="siteDialogVisible"
      :title="editingSite ? `编辑站点（${editingSite.site}）` : `添加站点（${siteShopName}）`"
      width="420px"
    >
      <el-form ref="siteFormRef" :model="siteForm" :rules="siteRules" label-width="90px">
        <el-form-item label="站点" prop="site">
          <el-input v-model="siteForm.site" placeholder="如：US / UK / DE / JP" />
        </el-form-item>
        <el-form-item label="国家/地区">
          <el-input v-model="siteForm.country" placeholder="如：美国 / 德国" />
        </el-form-item>
        <el-form-item label="币种">
          <el-input v-model="siteForm.currency" placeholder="如：USD / EUR / JPY" />
        </el-form-item>
        <el-form-item label="卖家号">
          <el-input v-model="siteForm.seller_id" placeholder="该站点组的卖家号" />
        </el-form-item>
        <el-form-item label="区域码">
          <el-select v-model="siteForm.region_code" clearable placeholder="未设置" style="width: 100%">
            <el-option label="NA 北美" value="NA" />
            <el-option label="EU 欧洲" value="EU" />
            <el-option label="ME 中东" value="ME" />
            <el-option label="FE 远东" value="FE" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="siteForm.status" style="width: 100%">
            <el-option label="正常" value="active" />
            <el-option label="停用" value="disabled" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="siteForm.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="siteDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSiteSave">确定</el-button>
      </template>
    </el-dialog>

    <!-- 信用卡选择弹窗（关联已有信用卡） -->
    <el-dialog v-model="cardPickerVisible" title="选择信用卡关联" width="900px" append-to-body>
      <div class="picker-toolbar">
        <el-input v-model="cardPickerKeyword" placeholder="卡简称 / 卡号 / 银行" clearable style="width: 260px" />
        <span class="tab-hint">单选 · 从财务模块已有信用卡中选择，可一卡多店</span>
      </div>
      <el-table :data="filteredCardOptions" height="360" border stripe row-key="id">
        <el-table-column width="56" align="center">
          <template #default="{ row }">
            <el-radio v-model="pickerCardId" :value="row.id" aria-label="选择" />
          </template>
        </el-table-column>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="card_name" label="卡简称" min-width="150" />
        <el-table-column prop="card_no" label="卡号" min-width="150">
          <template #default="{ row }">{{ row.card_no || '—' }}</template>
        </el-table-column>
        <el-table-column prop="bank_name" label="银行" min-width="120">
          <template #default="{ row }">{{ row.bank_name || '—' }}</template>
        </el-table-column>
        <el-table-column prop="owner_entity" label="持有主体" min-width="150">
          <template #default="{ row }">{{ row.owner_entity || '—' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '停用' }}</el-tag>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="cardPickerVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmCardPicker">确定</el-button>
      </template>
    </el-dialog>

    <!-- 手机号选择弹窗（关联已有云号） -->
    <el-dialog v-model="phonePickerVisible" title="选择手机号关联" width="900px" append-to-body>
      <div class="picker-toolbar">
        <el-input v-model="phonePickerKeyword" placeholder="号码 / 团队备注 / 类型" clearable style="width: 260px" />
        <span class="tab-hint">单选 · 从已有云号中选择，可一号多店</span>
      </div>
      <el-table :data="filteredPhoneOptions" height="360" border stripe row-key="id">
        <el-table-column width="56" align="center">
          <template #default="{ row }">
            <el-radio v-model="pickerPhoneId" :value="row.id" aria-label="选择" />
          </template>
        </el-table-column>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="tel_no" label="云号号码" min-width="150" />
        <el-table-column prop="team_remark" label="团队备注" min-width="160">
          <template #default="{ row }">{{ row.team_remark || '—' }}</template>
        </el-table-column>
        <el-table-column prop="number_type" label="类型" min-width="120">
          <template #default="{ row }">{{ row.number_type || '—' }}</template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="110">
          <template #default="{ row }">{{ row.status || '—' }}</template>
        </el-table-column>
        <el-table-column prop="source" label="来源" width="120">
          <template #default="{ row }">{{ row.source || '—' }}</template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="phonePickerVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmPhonePicker">确定</el-button>
      </template>
    </el-dialog>

    <!-- 公司主体单选弹窗 -->
    <el-dialog v-model="companyPickerVisible" title="选择公司主体" width="820px" append-to-body>
      <div class="picker-toolbar">
        <el-input
          v-model="companyKeyword"
          placeholder="公司名称 / 英文名 / 信用代码"
          clearable
          style="width: 260px"
          @keyup.enter="loadCompaniesForPicker"
          @clear="loadCompaniesForPicker"
        />
        <el-select
          v-model="companyRegion"
          clearable
          placeholder="全部地区"
          style="width: 130px"
          @change="loadCompaniesForPicker"
        >
          <el-option
            v-for="(label, value) in REGION_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </el-select>
        <el-button @click="loadCompaniesForPicker">搜索</el-button>
        <span class="picker-hint">单选 · 点击行首圆圈选中</span>
      </div>
      <el-table
        v-loading="companyLoading"
        :data="companyOptions"
        height="360"
        border
        stripe
        row-key="id"
      >
        <el-table-column width="56" align="center">
          <template #default="{ row }">
            <el-radio v-model="pickerSelectedId" :value="row.id" aria-label="选择" />
          </template>
        </el-table-column>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="company_name" label="公司名称" min-width="180" show-overflow-tooltip />
        <el-table-column label="注册地区" width="110">
          <template #default="{ row }">
            {{ REGION_LABELS[row.region as Region] || row.region }}
          </template>
        </el-table-column>
        <el-table-column prop="credit_code" label="信用代码/注册编号" min-width="170" show-overflow-tooltip>
          <template #default="{ row }">{{ row.credit_code || '—' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
              {{ row.status === 'active' ? '正常' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="companyPickerVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmCompanyPicker">确定</el-button>
      </template>
    </el-dialog>

    <!-- 店铺规划：品牌选择弹窗 -->
    <el-dialog v-model="brandPickerVisible" title="新增规划 · 第 1 步：选择品牌" width="760px" append-to-body>
      <div class="picker-toolbar">
        <el-input v-model="brandPickerKeyword" placeholder="品牌名称 / 注册号" clearable style="width: 240px" />
        <span class="picker-hint">品牌来自品牌管理（商标库），选择后进入下一步</span>
      </div>
      <el-table :data="filteredBrandOptions" size="small" border height="360" @row-click="handlePickPlanBrand">
        <el-table-column prop="name" label="品牌名称" min-width="130" />
        <el-table-column prop="registration_no" label="注册号" min-width="110" />
        <el-table-column prop="nice_classes" label="类别" width="80" />
        <el-table-column prop="owner_name" label="权利人" min-width="180" show-overflow-tooltip />
        <el-table-column label="操作" width="90">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="handlePickPlanBrand(row)">选择</el-button>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无可选品牌" :image-size="50" /></template>
      </el-table>
    </el-dialog>

    <!-- 店铺规划：产品分类选择弹窗 -->
    <el-dialog v-model="categoryPickerVisible" title="新增规划 · 第 2 步：选择产品分类（仅父级）" width="760px" append-to-body>
      <div class="picker-toolbar">
        <el-input v-model="categoryPickerKeyword" placeholder="父级分类名称" clearable style="width: 240px" />
        <span class="picker-hint">分类来自新品项目分类树，仅可选 L1 父级分类</span>
      </div>
      <el-table :data="filteredCategoryOptions" size="small" border height="360" @row-click="handlePickPlanCategory">
        <el-table-column prop="name" label="分类名称" min-width="160" />
        <el-table-column label="层级" width="90">
          <template #default="{ row }">{{ row.level === 1 ? 'L1 父级' : 'L2 子级' }}</template>
        </el-table-column>
        <el-table-column prop="parent_name" label="父级" min-width="120" />
        <el-table-column label="子类型" width="100">
          <template #default="{ row }">{{ subTypeLabel(row.sub_type) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="90">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="handlePickPlanCategory(row)">添加</el-button>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无可选分类" :image-size="50" /></template>
      </el-table>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { listUsers } from '@/api/user'
import type { UserInfo } from '@/api/auth'
import { listCreditCards, type CreditCard } from '@/api/finance'
import {
  listCompanies,
  REGION_LABELS,
  type Company,
  type Region,
} from '@/api/company'
import {
  PLATFORM_LABELS,
  createShop,
  createSite,
  deleteShop,
  deleteSite,
  listShops,
  updateShop,
  updateSite,
  // 店铺关联资源
  listShopCreditCards,
  addShopCreditCard,
  updateShopCreditCardRemark,
  removeShopCreditCard,
  listShopPhones,
  addShopPhone,
  updateShopPhoneRemark,
  removeShopPhone,
  listTelnums,
  // 店铺规划（合并明细表：品牌 + 父级产品分类）
  ACCOUNT_TYPE_OPTIONS,
  getShopNavTree,
  type NavTree,
  listPlanBrandOptions,
  listPlanCategoryOptions,
  getShopPlanItems,
  addShopPlanItem,
  removeShopPlanItem,
  type PlanBrand,
  type PlanCategory,
  type PlanItem,
  type Platform,
  type Shop,
  type ShopSite,
  type ShopCreditCard,
  type ShopPhone,
  type TelnumItem,
} from '@/api/shop'

const loading = ref(false)
/** 大屏最多 2200px，窄屏自动收窄，避免写死宽度导致保存按钮被挤出视口。 */
const shopDialogWidth = 'min(2200px, 94vw)'
const saving = ref(false)
const shops = ref<Shop[]>([])
const userOptions = ref<UserInfo[]>([])
const filterPlatform = ref<Platform | ''>('')
const keyword = ref('')
// 侧边栏三级导航：产品分类 → 品牌 → 账号类型
const navTree = ref<NavTree | null>(null)
const navSel = reactive<{ cat: number | null; brand: number | null; type: string | null }>({
  cat: null, brand: null, type: null,
})
const navOpen = reactive({ all: true, cats: {} as Record<number, boolean>, brands: {} as Record<string, boolean> })

// ===== 店铺编辑弹窗：页签 =====
const shopActiveTab = ref('base')

// ===== 店铺规划（新增页签）=====
const planLoading = ref(false)
const planItems = ref<PlanItem[]>([])
const brandPickerVisible = ref(false)
const brandPickerKeyword = ref('')
const brandOptions = ref<PlanBrand[]>([])
const categoryPickerVisible = ref(false)
const categoryPickerKeyword = ref('')
const categoryOptions = ref<PlanCategory[]>([])
const pendingPlanBrand = ref<PlanBrand | null>(null)

// ===== 店铺关联资源：信用卡 / 手机号 =====
const resLoading = ref(false)
const shopCards = ref<ShopCreditCard[]>([])
const shopPhones = ref<ShopPhone[]>([])
// 信用卡选择弹窗
const cardPickerVisible = ref(false)
const cardPickerKeyword = ref('')
const cardOptions = ref<CreditCard[]>([])
const pickerCardId = ref<number | null>(null)
const filteredCardOptions = computed(() => {
  const kw = cardPickerKeyword.value.trim().toLowerCase()
  if (!kw) return cardOptions.value
  return cardOptions.value.filter((c) =>
    [c.card_name, c.card_no, c.bank_name, c.owner_entity].some((v) => v?.toLowerCase().includes(kw))
  )
})
// 手机号选择弹窗
const phonePickerVisible = ref(false)
const phonePickerKeyword = ref('')
const phoneOptions = ref<TelnumItem[]>([])
const pickerPhoneId = ref<number | null>(null)
const filteredPhoneOptions = computed(() => {
  const kw = phonePickerKeyword.value.trim().toLowerCase()
  if (!kw) return phoneOptions.value
  return phoneOptions.value.filter((t) =>
    [t.tel_no, t.team_remark, t.number_type].some((v) => v?.toLowerCase().includes(kw))
  )
})

// 公司主体选择弹窗（单选）
const companyPickerVisible = ref(false)
const companyLoading = ref(false)
const companyOptions = ref<Company[]>([])
const companyKeyword = ref('')
const companyRegion = ref<Region | ''>('')
const pickerSelectedId = ref<number | null>(null)
const companyNameMap = reactive(new Map<number, string>())

const shopDialogVisible = ref(false)
const editingShop = ref<Shop | null>(null)
const shopFormRef = ref<FormInstance>()
const shopForm = reactive({
  shop_name: '',
  platform: 'amazon' as Platform,
  company_id: null as number | null,
  company_name: '',
  company: '',
  seller_id: '',
  address: '',
  credit_card: '',
  phone: '',
  card_holder: '',
  owner_id: null as number | null,
  account_type: '主店铺' as string,
  status: 'active' as 'active' | 'disabled',
  remark: '',
})
const shopRules: FormRules = {
  shop_name: [{ required: true, message: '请输入店铺名称', trigger: 'blur' }],
  platform: [{ required: true, message: '请选择平台', trigger: 'change' }],
}

const siteDialogVisible = ref(false)
const editingSite = ref<ShopSite | null>(null)
const siteShop = ref<Shop | null>(null)
const siteFormRef = ref<FormInstance>()
const siteForm = reactive({
  site: '',
  country: '',
  currency: '',
  seller_id: '',
  region_code: '' as string,
  status: 'active' as 'active' | 'disabled',
  remark: '',
})
const siteRules: FormRules = {
  site: [{ required: true, message: '请输入站点编码', trigger: 'blur' }],
}
const siteShopName = computed(() => siteShop.value?.shop_name || '')

const SHOP_CODE_PREFIX: Record<Platform, string | undefined> = {
  amazon: 'amz_',
  tiktok: undefined,
  walmart: undefined,
}
const shopCodeRuleAvailable = computed(() => !!SHOP_CODE_PREFIX[shopForm.platform])
const shopCodePreview = computed(() => {
  const prefix = SHOP_CODE_PREFIX[shopForm.platform]
  if (!prefix || !shopForm.shop_name) return ''
  const name = shopForm.shop_name.trim().replace(/\s+/g, '_').replace(/[^\w\u4e00-\u9fff-]/g, '')
  return prefix + (name || 'unnamed')
})

const selectedCompanyName = computed(() =>
  shopForm.company_id != null
    ? companyNameMap.get(shopForm.company_id) || shopForm.company_name || `公司主体 #${shopForm.company_id}`
    : shopForm.company || '',
)

const ownerMap = computed(() => {
  const map = new Map<number, string>()
  userOptions.value.forEach((u) => map.set(u.id, u.full_name || u.username))
  return map
})
const ownerName = (ownerId?: number | null) =>
  ownerId != null ? ownerMap.value.get(ownerId) || `用户${ownerId}` : '—'

const platformTagType = (platform: string) =>
  platform === 'amazon' ? 'warning' : platform === 'tiktok' ? 'danger' : 'primary'

// ---- 侧边栏三级导航：产品分类 → 品牌 → 账号类型 ----
const isNavAll = computed(() => navSel.cat === null && navSel.brand === null && navSel.type === null)
const navAllowedIds = computed<Set<number> | null>(() => {
  if (!navTree.value || isNavAll.value) return null
  const cats = navTree.value.categories
  if (navSel.type !== null && navSel.brand !== null) {
    const brand = cats.find((c) => c.id === navSel.cat)?.brands.find((b) => b.id === navSel.brand)
    const at = brand?.account_types.find((t) => t.name === navSel.type)
    return new Set(at?.shop_ids || [])
  }
  if (navSel.brand !== null) {
    const brand = cats.find((c) => c.id === navSel.cat)?.brands.find((b) => b.id === navSel.brand)
    return new Set(brand?.shop_ids || [])
  }
  if (navSel.cat !== null) {
    const cat = cats.find((c) => c.id === navSel.cat)
    return new Set(cat?.shop_ids || [])
  }
  return null
})
const filteredShops = computed(() => {
  const ids = navAllowedIds.value
  return ids ? shops.value.filter((s) => ids.has(s.id)) : shops.value
})
const navOpenAll = computed({
  get: () => navOpen.all,
  set: (v: boolean) => { navOpen.all = v },
})
const isCatOpen = (catId: number) => navOpen.cats[catId] !== false
const isBrandOpen = (catId: number, brandId: number) => navOpen.brands[`${catId}_${brandId}`] !== false
const toggleCat = (catId: number) => { navOpen.cats[catId] = !isCatOpen(catId) }
const toggleBrand = (catId: number, brandId: number) => {
  const k = `${catId}_${brandId}`
  navOpen.brands[k] = !isBrandOpen(catId, brandId)
}
const bulletClass = (t: string) =>
  t === '主店铺' ? 'b-main' : t === '分销店铺' ? 'b-dist' : 'b-test'
function navClear() { navSel.cat = null; navSel.brand = null; navSel.type = null }
function navFilterCat(id: number) {
  const on = !(navSel.cat === id && navSel.brand === null)
  if (on) { navSel.cat = id; navSel.brand = null; navSel.type = null } else navClear()
  navOpen.cats[id] = true
}
function navFilterBrand(catId: number, brandId: number) {
  const on = !(navSel.cat === catId && navSel.brand === brandId && navSel.type === null)
  if (on) { navSel.cat = catId; navSel.brand = brandId; navSel.type = null } else navClear()
  navOpen.cats[catId] = true
  navOpen.brands[`${catId}_${brandId}`] = true
}
function navFilterType(catId: number, brandId: number, type: string) {
  const on = !(navSel.cat === catId && navSel.brand === brandId && navSel.type === type)
  if (on) { navSel.cat = catId; navSel.brand = brandId; navSel.type = type } else navClear()
  navOpen.cats[catId] = true
  navOpen.brands[`${catId}_${brandId}`] = true
}
async function loadNavTree() {
  try {
    navTree.value = await getShopNavTree()
  } catch {
    navTree.value = { all_shop_ids: [], categories: [] }
  }
}
const accountTypeTagType = (t?: string | null) =>
  t === '主店铺' ? 'primary' : t === '分销店铺' ? 'success' : 'warning'

// ---- 店铺规划表格 ----
const filteredBrandOptions = computed(() => {
  const kw = brandPickerKeyword.value.trim().toLowerCase()
  return brandOptions.value.filter(
    (b) => !kw || [b.name, b.registration_no, b.owner_name].some((v) => v?.toLowerCase().includes(kw)),
  )
})
const filteredCategoryOptions = computed(() => {
  const kw = categoryPickerKeyword.value.trim().toLowerCase()
  const used = new Set(
    planItems.value
      .filter((i) => i.brand.id === pendingPlanBrand.value?.id)
      .map((i) => i.category.id),
  )
  return categoryOptions.value.filter(
    (c) => !used.has(c.id) && (!kw || c.name.toLowerCase().includes(kw)),
  )
})
const subTypeLabel = (t?: string | null) =>
  ({ form: '款式 form', scene: '场景 scene', spec: '规格 spec' } as Record<string, string>)[t || ''] || '—'
const statusLabel = (s: string) =>
  ({ active: '正常', researching: '调研中', draft: '草稿' } as Record<string, string>)[s] || s

async function loadShopPlanItems(shopId: number) {
  planLoading.value = true
  try {
    planItems.value = (await getShopPlanItems(shopId)).items
  } catch {
    planItems.value = []
  } finally {
    planLoading.value = false
  }
}

async function openPlanBrandPicker() {
  brandPickerKeyword.value = ''
  pendingPlanBrand.value = null
  brandPickerVisible.value = true
  try {
    brandOptions.value = await listPlanBrandOptions()
  } catch {
    brandOptions.value = []
  }
}

async function handlePickPlanBrand(row: PlanBrand) {
  pendingPlanBrand.value = row
  brandPickerVisible.value = false
  categoryPickerKeyword.value = ''
  categoryPickerVisible.value = true
  try {
    categoryOptions.value = await listPlanCategoryOptions()
  } catch {
    categoryOptions.value = []
  }
}

async function handlePickPlanCategory(row: PlanCategory) {
  if (!editingShop.value || !pendingPlanBrand.value) return
  try {
    const res = await addShopPlanItem(editingShop.value.id, pendingPlanBrand.value.id, row.id)
    planItems.value = res.items
    categoryPickerVisible.value = false
    ElMessage.success(`已新增规划：${pendingPlanBrand.value.name} + ${row.name}`)
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '新增失败')
  }
}

async function handleRemoveItem(row: PlanItem) {
  if (!editingShop.value) return
  try {
    await ElMessageBox.confirm(
      `确定移除规划「${row.brand.name} + ${row.category.name}」吗？`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  try {
    planItems.value = (await removeShopPlanItem(editingShop.value.id, row.id)).items
    ElMessage.success('已移除规划')
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '移除失败')
  }
}

async function handleAccountTypeChange(t: string) {
  if (!editingShop.value) {
    shopForm.account_type = t
    return
  }
  try {
    await updateShop(editingShop.value.id, { account_type: t })
    shopForm.account_type = t
    await loadShops()
    ElMessage.success(`账号类型已切换为「${t}」`)
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '切换失败')
  }
}

async function loadShops() {
  loading.value = true
  try {
    shops.value = await listShops({
      limit: 200,
      platform: filterPlatform.value || undefined,
      keyword: keyword.value || undefined,
    })
    void loadNavTree()
  } finally {
    loading.value = false
  }
}

async function loadUsers() {
  try {
    userOptions.value = await listUsers({ limit: 200 })
  } catch {
    userOptions.value = []
  }
}

async function loadCompaniesForPicker() {
  companyLoading.value = true
  try {
    const rows = await listCompanies({
      limit: 500,
      keyword: companyKeyword.value || undefined,
      region: companyRegion.value || undefined,
    })
    companyOptions.value = rows
    rows.forEach((c) => companyNameMap.set(c.id, c.company_name))
  } catch {
    companyOptions.value = []
  } finally {
    companyLoading.value = false
  }
}

function openCompanyPicker() {
  pickerSelectedId.value = shopForm.company_id
  companyKeyword.value = ''
  companyRegion.value = ''
  companyPickerVisible.value = true
  void loadCompaniesForPicker()
}

function confirmCompanyPicker() {
  if (pickerSelectedId.value == null) {
    ElMessage.warning('请选择一个公司主体')
    return
  }
  const picked = companyOptions.value.find((c) => c.id === pickerSelectedId.value)
  shopForm.company_id = pickerSelectedId.value
  shopForm.company_name = picked?.company_name || ''
  if (picked) companyNameMap.set(picked.id, picked.company_name)
  companyPickerVisible.value = false
}

function clearCompany() {
  shopForm.company_id = null
  shopForm.company_name = ''
  shopForm.company = ''
}

function openCreate() {
  editingShop.value = null
  shopActiveTab.value = 'base'
  shopCards.value = []
  shopPhones.value = []
  Object.assign(shopForm, {
    shop_name: '',
    platform: 'amazon',
    company_id: null,
    company_name: '',
    company: '',
    seller_id: '',
    address: '',
    credit_card: '',
    phone: '',
    card_holder: '',
    owner_id: null,
    account_type: '主店铺',
    status: 'active',
    remark: '',
  })
  planItems.value = []
  shopDialogVisible.value = true
}

function openEdit(row: Shop) {
  editingShop.value = row
  shopActiveTab.value = 'base'
  Object.assign(shopForm, {
    shop_name: row.shop_name,
    platform: row.platform,
    company_id: row.company_id ?? null,
    company_name: row.company_name || '',
    company: row.company || '',
    seller_id: row.seller_id || '',
    address: row.address || '',
    credit_card: row.credit_card || '',
    phone: row.phone || '',
    card_holder: row.card_holder || '',
    owner_id: row.owner_id ?? null,
    account_type: row.account_type || '主店铺',
    status: row.status || 'active',
    remark: row.remark || '',
  })
  shopDialogVisible.value = true
  void loadShopResources(row.id)
  void loadShopPlanItems(row.id)
}

// 加载店铺关联资源（信用卡 + 手机号）
async function loadShopResources(shopId: number) {
  resLoading.value = true
  try {
    const [cards, phones] = await Promise.all([
      listShopCreditCards(shopId),
      listShopPhones(shopId),
    ])
    shopCards.value = cards
    shopPhones.value = phones
  } catch {
    shopCards.value = []
    shopPhones.value = []
  } finally {
    resLoading.value = false
  }
}

async function handleShopSave() {
  if (!shopFormRef.value) return
  const valid = await shopFormRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const data = {
      shop_name: shopForm.shop_name,
      platform: shopForm.platform,
      company_id: shopForm.company_id,
      // 绑定 ID 后不再写历史文本；未绑定时保留旧文本兼容
      company: shopForm.company_id == null ? shopForm.company || null : null,
      seller_id: shopForm.seller_id || null,
      address: shopForm.address || null,
      credit_card: shopForm.credit_card || null,
      phone: shopForm.phone || null,
      card_holder: shopForm.card_holder || null,
      owner_id: shopForm.owner_id,
      account_type: shopForm.account_type,
      status: shopForm.status,
      remark: shopForm.remark || null,
    }
    if (editingShop.value) {
      await updateShop(editingShop.value.id, data)
      ElMessage.success('保存成功')
    } else {
      try {
        await createShop({ ...data, sites: [] })
      } catch (err: any) {
        const detail = err?.response?.data?.detail || err?.response?.data
        if (detail && detail.code === 'SHOP_CODE_RULE_MISSING') {
          await ElMessageBox.alert(
            `<div style="line-height:1.9">
               <p>${detail.human_text || detail.message || ''}</p>
               <p style="color:#909399">当前已支持平台：${(detail.supported_platforms || []).join(' / ')}</p>
               <p style="color:#e6a23c">这不是你填错了，是该平台还没配编码规则。点下方按钮复制整段提示词发给 AI，说「我来补充 id 生成规则」即可。</p>
               <pre style="background:#f5f7fa;padding:10px;max-height:220px;overflow:auto;white-space:pre-wrap;font-size:12px">${detail.ai_prompt || ''}</pre>
             </div>`,
            '无法生成店铺编码',
            { dangerouslyUseHTMLString: true, confirmButtonText: '复制提示词并关闭' },
          )
          try { await navigator.clipboard.writeText(detail.ai_prompt || '') } catch { /* ignore */ }
          return
        }
        if (detail && detail.code === 'SHOP_CODE_CONFLICT') {
          ElMessage.error(detail.message || '店铺编码已存在')
          return
        }
        throw err
      }
      ElMessage.success('创建成功')
    }
    shopDialogVisible.value = false
    await loadShops()
  } finally {
    saving.value = false
  }
}

async function handleToggle(row: Shop) {
  await updateShop(row.id, { status: row.status === 'active' ? 'disabled' : 'active' })
  ElMessage.success(row.status === 'active' ? '已停用' : '已启用')
  await loadShops()
}

async function handleDelete(row: Shop) {
  try {
    await ElMessageBox.confirm(
      `确定删除店铺「${row.shop_name}」吗？其下 ${row.sites?.length || 0} 个站点会一并删除。`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await deleteShop(row.id)
  ElMessage.success('删除成功')
  await loadShops()
}

function openSiteCreate(shop: Shop) {
  siteShop.value = shop
  editingSite.value = null
  Object.assign(siteForm, {
    site: '', country: '', currency: '', seller_id: '', region_code: '', status: 'active', remark: '',
  })
  siteDialogVisible.value = true
}

function openSiteEdit(shop: Shop, site: ShopSite) {
  siteShop.value = shop
  editingSite.value = site
  Object.assign(siteForm, {
    site: site.site,
    country: site.country || '',
    currency: site.currency || '',
    seller_id: site.seller_id || '',
    region_code: site.region_code || '',
    status: site.status || 'active',
    remark: site.remark || '',
  })
  siteDialogVisible.value = true
}

async function handleSiteSave() {
  if (!siteFormRef.value || !siteShop.value) return
  const valid = await siteFormRef.value.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const data = {
      site: siteForm.site.trim().toUpperCase(),
      country: siteForm.country || null,
      currency: siteForm.currency ? siteForm.currency.trim().toUpperCase() : null,
      seller_id: siteForm.seller_id || null,
      region_code: siteForm.region_code || null,
      status: siteForm.status,
      remark: siteForm.remark || null,
    }
    if (editingSite.value) {
      await updateSite(siteShop.value.id, editingSite.value.id, data)
      ElMessage.success('保存成功')
    } else {
      await createSite(siteShop.value.id, data)
      ElMessage.success('站点已添加')
    }
    siteDialogVisible.value = false
    await loadShops()
    // 同步弹窗内嵌的站点表：editingShop 指向旧的 row，刷新后替换引用
    if (editingShop.value) {
      const fresh = shops.value.find((s) => s.id === editingShop.value!.id)
      if (fresh) editingShop.value = fresh
    }
  } finally {
    saving.value = false
  }
}

// 页签内删除站点（复用原删除逻辑）
async function handleSiteDeleteFromTab(site: ShopSite) {
  if (!editingShop.value) return
  try {
    await ElMessageBox.confirm(
      `确定删除站点「${site.site}」吗？`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await deleteSite(editingShop.value.id, site.id)
  ElMessage.success('删除成功')
  await loadShops()
  const fresh = shops.value.find((s) => s.id === editingShop.value!.id)
  if (fresh) editingShop.value = fresh
}

async function handleSiteToggle(shop: Shop, site: ShopSite) {
  await updateSite(shop.id, site.id, {
    status: site.status === 'active' ? 'disabled' : 'active',
  })
  ElMessage.success(site.status === 'active' ? '已停用' : '已启用')
  await loadShops()
}

async function handleSiteDelete(shop: Shop, site: ShopSite) {
  try {
    await ElMessageBox.confirm(
      `确定删除店铺「${shop.shop_name}」的站点「${site.site}」吗？`,
      '提示',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await deleteSite(shop.id, site.id)
  ElMessage.success('删除成功')
  await loadShops()
}

// ===== 信用卡关联操作 =====
async function openCardPicker() {
  if (!editingShop.value) return
  pickerCardId.value = null
  cardPickerKeyword.value = ''
  cardPickerVisible.value = true
  try {
    cardOptions.value = await listCreditCards()
  } catch {
    cardOptions.value = []
  }
}

async function confirmCardPicker() {
  if (!editingShop.value || pickerCardId.value == null) {
    ElMessage.warning('请选择一张信用卡')
    return
  }
  try {
    await addShopCreditCard(editingShop.value.id, pickerCardId.value)
    ElMessage.success('信用卡已关联')
    cardPickerVisible.value = false
    await loadShopResources(editingShop.value.id)
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '关联失败')
  }
}

async function handleCardRemark(row: ShopCreditCard) {
  if (!editingShop.value) return
  try {
    const { value } = await ElMessageBox.prompt('店铺维度的备注（不影响财务模块的主备注）', '关联备注', {
      inputValue: row.link_remark || '',
    })
    await updateShopCreditCardRemark(editingShop.value.id, row.link_id, value || null)
    ElMessage.success('备注已更新')
    await loadShopResources(editingShop.value.id)
  } catch { /* 取消 */ }
}

async function handleCardRemove(row: ShopCreditCard) {
  if (!editingShop.value) return
  try {
    await ElMessageBox.confirm(`确定解除信用卡「${row.card_name}」与本店铺的关联吗？`, '提示', { type: 'warning' })
  } catch { return }
  await removeShopCreditCard(editingShop.value.id, row.link_id)
  ElMessage.success('已解除')
  await loadShopResources(editingShop.value.id)
}

// ===== 手机号关联操作 =====
async function openPhonePicker() {
  if (!editingShop.value) return
  pickerPhoneId.value = null
  phonePickerKeyword.value = ''
  phonePickerVisible.value = true
  try {
    const res = await listTelnums(500)
    phoneOptions.value = res.rows || []
  } catch {
    phoneOptions.value = []
  }
}

async function confirmPhonePicker() {
  if (!editingShop.value || pickerPhoneId.value == null) {
    ElMessage.warning('请选择一个手机号')
    return
  }
  try {
    await addShopPhone(editingShop.value.id, pickerPhoneId.value)
    ElMessage.success('手机号已关联')
    phonePickerVisible.value = false
    await loadShopResources(editingShop.value.id)
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '关联失败')
  }
}

async function handlePhoneRemark(row: ShopPhone) {
  if (!editingShop.value) return
  try {
    const { value } = await ElMessageBox.prompt('店铺维度的备注', '关联备注', {
      inputValue: row.link_remark || '',
    })
    await updateShopPhoneRemark(editingShop.value.id, row.link_id, value || null)
    ElMessage.success('备注已更新')
    await loadShopResources(editingShop.value.id)
  } catch { /* 取消 */ }
}

async function handlePhoneRemove(row: ShopPhone) {
  if (!editingShop.value) return
  try {
    await ElMessageBox.confirm(`确定解除手机号「${row.tel_no}」与本店铺的关联吗？`, '提示', { type: 'warning' })
  } catch { return }
  await removeShopPhone(editingShop.value.id, row.link_id)
  ElMessage.success('已解除')
  await loadShopResources(editingShop.value.id)
}

onMounted(() => {
  loadShops()
  loadUsers()
  void loadCompaniesForPicker()
})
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

.sites-panel {
  padding: 4px 16px 12px 48px;
}

.sites-panel__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.sites-panel__title {
  font-size: 13px;
  font-weight: 500;
  color: #606266;
}
.code-preview{background:#f7f9fc;border:1px dashed #c9d9ee;border-radius:4px;padding:8px 10px;min-height:34px;width:100%}
.code-preview code{font-family:ui-monospace,Monaco,Consolas,monospace;font-size:13px;color:#409eff;font-weight:600}
.company-picker{display:flex;align-items:center;gap:6px;width:100%}
.picker-toolbar{display:flex;align-items:center;gap:8px;margin-bottom:10px}
.picker-hint{margin-left:auto;color:#909399;font-size:12px}
/* 四页签相关 */
.shop-tabs :deep(.el-tabs__header){margin-bottom:16px}
.ro-box{background:#f5f7fa;border:1px solid #ebeef5;border-radius:4px;padding:0 10px;height:32px;line-height:32px;color:#606266;font-family:ui-monospace,Monaco,Consolas,monospace;font-size:12px;width:100%}
.ro-hint{color:#909399;font-family:inherit;margin-left:8px}
.tab-toolbar{display:flex;align-items:center;gap:12px;margin-bottom:12px}
.tab-hint{color:#909399;font-size:12px}
.tab-hint--block{display:block;margin-bottom:12px;padding:8px 10px;background:#fdf6ec;border:1px solid #f5dab1;border-radius:4px;color:#a86b16}
.sub-table-bar{display:flex;align-items:center;justify-content:space-between;margin:4px 0 10px}
.sub-table-bar b{font-size:14px;color:#303133}
.sub-table-bar--zniao{margin-top:24px;padding-top:16px;border-top:1px dashed #dcdfe6}
/* 侧边栏三级导航：产品分类 → 品牌 → 账号类型（店铺管理） */
.shop-layout{display:flex;gap:16px;align-items:stretch}
.type-sidebar{width:210px;flex:0 0 210px;border:1px solid #ebeef5;border-radius:4px;padding:8px;background:#fafafa;max-height:calc(100vh - 190px);overflow-y:auto}
.type-sidebar__title{font-size:13px;font-weight:600;color:#606266;padding:6px 8px 10px}
.type-item{display:flex;justify-content:space-between;align-items:center;gap:4px;width:100%;border:0;background:transparent;padding:6px 8px;border-radius:4px;color:#606266;font-size:13px;text-align:left;cursor:pointer}
.type-item:hover{background:#ecf5ff;color:#409eff}
.type-item.active{background:#ecf5ff;color:#409eff;font-weight:600}
.type-item>span:last-child{color:#909399;font-size:12px;flex:0 0 auto}
.nav-name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nav-caret{width:11px;flex:0 0 11px;color:#909399;font-size:9px;display:inline-block;transition:transform .15s}
.nav-caret.open{transform:rotate(90deg)}
.nav-caret.leaf{visibility:hidden}
.nav-group-title{display:flex;align-items:center;gap:4px;font-size:12px;font-weight:600;color:#303133;padding:8px 8px 4px;cursor:pointer;user-select:none}
.nav-lv1{padding-left:18px}
.nav-lv2{padding-left:34px;color:#505266}
.nav-lv3{padding-left:56px;font-size:12px;color:#606266}
.nav-bullet{width:7px;height:7px;border-radius:2px;flex:0 0 7px;display:inline-block}
.nav-bullet.b-main{background:#409eff}
.nav-bullet.b-dist{background:#67c23a}
.nav-bullet.b-test{background:#e6a23c}
.nav-empty{padding:10px 8px;color:#909399;font-size:12px}
.shop-main{flex:1;min-width:0;overflow-x:auto}
/* 店铺规划页签 */
.plan-tip{background:#ecf5ff;border:1px solid #d9ecff;border-radius:4px;padding:10px 12px;color:#4a7fb5;font-size:12.5px;line-height:1.8;margin-bottom:14px}
.plan-tip b{color:#409eff}
.plan-account{display:flex;align-items:center;gap:12px;margin-bottom:14px;padding:10px 12px;background:#f5f7fa;border-radius:4px;flex-wrap:wrap}
.plan-account__label{font-weight:600;color:#303133}
.acct-opts{display:flex;gap:8px;flex-wrap:wrap}
.acct-opt{border:1px solid #dcdfe6;background:#fff;border-radius:4px;padding:6px 14px;color:#606266;cursor:pointer;font-size:13px}
.acct-opt:hover{border-color:#409eff;color:#409eff}
.acct-opt.sel{border-color:#409eff;background:#ecf5ff;color:#409eff;font-weight:600}
.sub-table-bar--cat{margin-top:22px;padding-top:16px;border-top:1px dashed #dcdfe6}
.cat-lv1{font-weight:600;color:#303133}
.cat-lv2{padding-left:16px;color:#606266}
</style>

<style>
/* 店铺编辑弹窗：内容区随视口高度滚动，底部按钮始终可见 */
.shop-edit-dialog.el-dialog {
  max-height: 92vh;
  display: flex;
  flex-direction: column;
}
.shop-edit-dialog .el-dialog__header,
.shop-edit-dialog .el-dialog__footer {
  flex: 0 0 auto;
}
.shop-edit-dialog .el-dialog__body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
}
</style>
