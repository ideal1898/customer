<template>
  <div class="page">
    <el-card shadow="never" class="card">
      <template #header>
        <div class="card-header">
          <span class="card-header__title">商品查询</span>
          <span class="card-header__count">共 {{ total }} 条</span>
          <div class="card-header__actions">
            <el-button :disabled="!selectedRows.length" @click="batchVisible = true">
              <el-icon><CollectionTag /></el-icon>批量分类{{
                selectedRows.length ? `（${selectedRows.length}）` : ''
              }}
            </el-button>
            <el-button type="primary" @click="importVisible = true">
              <el-icon><Upload /></el-icon>导入
            </el-button>
            <el-button @click="handleTemplate">
              <el-icon><Download /></el-icon>模板
            </el-button>
            <el-button :loading="exporting" @click="handleExport">
              <el-icon><Files /></el-icon>导出
            </el-button>
            <el-popover placement="bottom-end" :width="640" trigger="click">
              <template #reference>
                <el-button>
                  <el-icon><Setting /></el-icon>列设置
                </el-button>
              </template>
              <div class="colset">
                <div class="colset__head">
                  <span>勾选要显示的列（{{ selectedColumns.length }}）</span>
                  <el-button link type="primary" @click="resetColumns">恢复默认</el-button>
                </div>
                <div class="colset__main">
                  <div class="colset__body">
                    <div v-for="group in COLUMN_GROUPS" :key="group.title" class="colset__group">
                      <div class="colset__group-title">{{ group.title }}</div>
                      <el-checkbox
                        v-for="field in group.fields"
                        :key="field.key"
                        :model-value="selectedColumns.includes(field.key)"
                        :label="field.label"
                        @change="(checked: boolean) => toggleColumn(field.key, checked)"
                      />
                    </div>
                  </div>
                  <div class="colset__order">
                    <div class="colset__group-title">列顺序（自左向右，点箭头调整）</div>
                    <div class="colset__order-list">
                      <div
                        v-for="(key, idx) in selectedColumns"
                        :key="key"
                        class="colset__order-item"
                      >
                        <span class="colset__order-name" :title="fieldLabel(key)">
                          {{ idx + 1 }}. {{ fieldLabel(key) }}
                        </span>
                        <span class="colset__order-btns">
                          <el-button
                            link
                            size="small"
                            :disabled="idx === 0"
                            @click="moveColumn(idx, -1)"
                          >
                            <el-icon><ArrowUp /></el-icon>
                          </el-button>
                          <el-button
                            link
                            size="small"
                            :disabled="idx === selectedColumns.length - 1"
                            @click="moveColumn(idx, 1)"
                          >
                            <el-icon><ArrowDown /></el-icon>
                          </el-button>
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </el-popover>
          </div>
        </div>
      </template>

      <div class="workspace">
        <aside class="sidebar">
          <div class="sidebar__col">
            <div class="sidebar__title">
              <span>产品分类</span>
              <el-button
                link
                type="primary"
                class="cat-image-btn"
                :disabled="!query.category_id"
                title="查看当前分类下上传的图片附件"
                @click="openCategoryImages()"
              >
                <el-icon><Picture /></el-icon>图片查看
              </el-button>
            </div>
            <ul class="nav-list">
              <li
                class="nav-item"
                :class="{ 'nav-item--active': !query.category_id && !query.uncategorized }"
                @click="pickCategory(null)"
              >
                <span class="nav-item__label">全部产品</span>
                <span class="nav-item__count">{{ totalAsin }}</span>
              </li>
              <li
                class="nav-item"
                :class="{ 'nav-item--active': query.uncategorized }"
                @click="pickUncategorized()"
              >
                <span class="nav-item__label">未分类</span>
                <span class="nav-item__count">{{ options.uncategorized_count }}</span>
              </li>
              <template v-for="group in categoryNav" :key="group.id">
                <li
                  class="nav-item"
                  :class="{
                    'nav-item--region': group.children.length > 0,
                    'nav-item--active': query.category_id === group.id && !query.uncategorized,
                  }"
                  :title="group.children.length ? '含子分类合计' : ''"
                  @click="pickCategory(group.id)"
                >
                  <span class="nav-item__label">{{ group.name }}</span>
                  <span
                    v-if="!group.children.length"
                    class="nav-item__image"
                    title="查看该分类的图片附件"
                    @click.stop="openCategoryImages(group.id)"
                  >
                    <el-icon><Picture /></el-icon>
                  </span>
                  <span class="nav-item__count">{{ group.count }}</span>
                </li>
                <li
                  v-for="child in group.children"
                  :key="child.id"
                  class="nav-item nav-item--sub"
                  :class="{
                    'nav-item--active': query.category_id === child.id && !query.uncategorized,
                  }"
                  @click="pickCategory(child.id)"
                >
                  <span class="nav-item__label" :title="child.name">{{ child.name }}</span>
                  <span
                    class="nav-item__image"
                    title="查看该分类的图片附件"
                    @click.stop="openCategoryImages(child.id)"
                  >
                    <el-icon><Picture /></el-icon>
                  </span>
                  <span class="nav-item__count">{{ child.count }}</span>
                </li>
              </template>
            </ul>
          </div>
          <div class="sidebar__col sidebar__col--market">
            <div class="sidebar__section sidebar__section--market">
              <div class="sidebar__title">站点</div>
              <ul class="nav-list">
              <li
                class="nav-item"
                :class="{ 'nav-item--active': !query.market && !query.region }"
                @click="pickMarket('')"
              >
                <span class="nav-item__label">全部</span>
                <span class="nav-item__count">{{ totalAsin }}</span>
              </li>
              <template v-for="group in marketGroups" :key="group.code">
                <li
                  class="nav-item nav-item--region"
                  :class="{ 'nav-item--active': query.region === group.code && !query.market }"
                  @click="pickRegion(group)"
                >
                  <span class="nav-item__caret" @click.stop="toggleRegion(group.code)">
                    <el-icon :class="{ 'is-open': expandedRegions.includes(group.code) }">
                      <ArrowRight />
                    </el-icon>
                  </span>
                  <span class="nav-item__label">{{ group.label }}</span>
                  <span class="nav-item__count">{{ group.count }}</span>
                </li>
                <template v-if="expandedRegions.includes(group.code)">
                  <li
                    v-for="item in group.markets"
                    :key="item.market"
                    class="nav-item nav-item--sub"
                    :class="{ 'nav-item--active': query.market === item.market }"
                    @click="pickMarket(item.market)"
                  >
                    <span class="nav-item__label">{{ item.label }}</span>
                    <span class="nav-item__count">{{ item.count }}</span>
                  </li>
                </template>
              </template>
              </ul>
            </div>
            <div class="sidebar__section sidebar__section--small">
              <div class="sidebar__title">
                类目（小类）
                <span class="sidebar__hint">{{ smallScopeLabel }}</span>
              </div>
              <ul class="nav-list">
                <li
                  class="nav-item"
                  :class="{
                    'nav-item--active': !query.category_small && !query.uncategorized_small,
                  }"
                  @click="pickCategorySmall('')"
                >
                  <span class="nav-item__label">全部类目</span>
                  <span class="nav-item__count">{{ smallCategoryTotal }}</span>
                </li>
                <li
                  v-for="item in smallCategoryOptions"
                  :key="item.value"
                  class="nav-item"
                  :class="{
                    'nav-item--active':
                      query.category_small === item.value && !query.uncategorized_small,
                  }"
                  @click="pickCategorySmall(item.value)"
                >
                  <span class="nav-item__label" :title="item.label">{{ item.label }}</span>
                  <span class="nav-item__count">{{ item.count }}</span>
                </li>
                <li
                  v-if="options.uncategorized_small_count"
                  class="nav-item"
                  :class="{ 'nav-item--active': query.uncategorized_small }"
                  title="类目路径缺失，无法归到任何小类目"
                  @click="pickUncategorizedSmall()"
                >
                  <span class="nav-item__label">未归类</span>
                  <span class="nav-item__count">{{ options.uncategorized_small_count }}</span>
                </li>
              </ul>
            </div>
          </div>
        </aside>

        <div class="workspace__main">
          <el-tabs v-model="missingTab" class="missing-tabs" @tab-change="onMissingTabChange">
            <el-tab-pane label="全部" name="all" />
            <el-tab-pane label="无排名" name="rank" />
            <el-tab-pane label="无单价" name="price" />
            <el-tab-pane label="无销售额" name="revenue" />
          </el-tabs>

          <el-tabs v-model="activeTab" class="date-tabs" @tab-change="onTabChange">
            <el-tab-pane
              v-for="tab in dateTabs"
              :key="tab.value"
              :label="tab.label"
              :name="tab.value"
            />
          </el-tabs>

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
              style="width: 160px"
              @change="handleFilterChange"
            >
              <el-option
                v-for="brand in options.brands"
                :key="brand"
                :label="brand"
                :value="brand"
              />
            </el-select>
            <el-select
              v-model="query.category_large"
              placeholder="全部大类"
              clearable
              filterable
              style="width: 170px"
              @change="handleFilterChange"
            >
              <el-option
                v-for="cat in options.categories_large"
                :key="cat"
                :label="cat"
                :value="cat"
              />
            </el-select>
            <el-button type="primary" @click="handleFilterChange">查询</el-button>
            <el-button @click="resetFilters">重置</el-button>
          </div>

      <el-table
        v-loading="loading"
        :data="rows"
        row-key="id"
        :default-sort="{ prop: 'category_small_bsr', order: 'ascending' }"
        border
        stripe
        :height="tableHeight"
        empty-text="暂无数据，点右上角「导入」上传卖家精灵导出文件"
        @sort-change="onSortChange"
        @selection-change="onSelectionChange"
      >
        <el-table-column type="selection" width="44" fixed="left" reserve-selection />
        <el-table-column
          v-for="column in selectedColumns"
          :key="column"
          :prop="column"
          :label="fieldLabel(column)"
          :width="colWidth(column)"
          :sortable="SORTABLE.includes(column) ? 'custom' : false"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            <el-tag
              v-if="column === 'category_name'"
              size="small"
              :type="row.category_name ? 'primary' : 'info'"
              effect="plain"
            >
              {{ row.category_name || '未分类' }}
            </el-tag>
            <CellValue
              v-else-if="column === 'image_url' || column === 'main_image_url'"
              :value="row.image_url || row.main_image_url"
              type="image"
              :column="column"
            />
            <el-link
              v-else-if="column === 'asin' && productHref(row)"
              :href="productHref(row)"
              target="_blank"
              rel="noopener"
              type="primary"
              :underline="true"
            >
              {{ row.asin }}
            </el-link>
            <template v-else-if="column === 'category_small_bsr' && row.category_small_url">
              <el-link
                :href="String(row.category_small_url)"
                target="_blank"
                rel="noopener"
                type="primary"
                :underline="true"
                title="打开亚马逊类目榜单"
              >
                {{ row.category_small_bsr }}
              </el-link>
              <el-tag v-if="isManualValue(row, column)" class="manual-tag" size="small" type="warning" effect="plain" title="手工维护值">手</el-tag>
            </template>
            <template v-else>
              <CellValue :value="row[column]" :type="fieldType(column)" :column="column" />
              <el-tag v-if="isManualValue(row, column)" class="manual-tag" size="small" type="warning" effect="plain" title="手工维护值">手</el-tag>
            </template>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">详情</el-button>
            <el-button link type="primary" @click="openRowCategory(row)">分类</el-button>
            <el-button link type="primary" @click="openManual(row)">维护</el-button>
            <el-button v-if="!isJoined(row)" link type="success" @click="addToPricing(row)">加入定价</el-button>
            <el-button v-else link type="warning" @click="removeFromPricing(row)">移出定价</el-button>
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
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

    <el-drawer v-model="drawerVisible" size="56%" :title="drawerTitle">
      <template #header>
        <div class="drawer-head">
          <span class="drawer-head__title">商品详情</span>
          <el-tag v-if="current" size="small" type="info">{{ marketLabel(current.market) }}</el-tag>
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
            <el-button v-if="!editing" size="small" type="primary" @click="editing = true">
              编辑
            </el-button>
            <template v-else>
              <el-button size="small" @click="resetEdit">取消</el-button>
              <el-button size="small" type="primary" :loading="saving" @click="saveEdit">
                保存
              </el-button>
            </template>
          </div>
        </div>
      </template>

      <div v-if="current" class="detail">
        <div v-for="group in FIELD_GROUPS" :key="group.title" class="fgroup">
          <div class="fgroup__title">{{ group.title }}</div>
          <div class="fgroup__grid">
            <div
              v-for="field in group.fields"
              :key="field.key"
              class="fitem"
              :class="{ 'fitem--wide': field.type === 'wide' || field.type === 'image' }"
            >
              <span class="fitem__label">{{ field.label }}</span>
              <div class="fitem__value">
                <el-tree-select
                  v-if="field.key === 'category_name'"
                  :model-value="current.category_id ?? null"
                  :data="categoryTree"
                  clearable
                  check-strictly
                  :render-after-expand="false"
                  placeholder="未分类"
                  style="width: 100%"
                  :loading="categorySaving"
                  @change="(val: number | null) => handleCategoryChange(val)"
                />
                <template v-else-if="!editing">
                  <CellValue
                    :value="current[field.key]"
                    :type="field.type"
                    :column="field.key"
                  />
                </template>
                <template v-else-if="field.key === 'asin'">
                  <span class="fitem__readonly">{{ current.asin }}（主键不可改）</span>
                </template>
                <template v-else-if="READONLY_KEYS.includes(field.key)">
                  <span class="fitem__readonly">
                    {{ current[field.key] || '—' }}（按站点自动生成）
                  </span>
                </template>
                <el-switch
                  v-else-if="field.type === 'bool'"
                  v-model="editForm[field.key]"
                  size="small"
                />
                <el-date-picker
                  v-else-if="field.type === 'date'"
                  v-model="editForm[field.key]"
                  type="date"
                  value-format="YYYY-MM-DD"
                  placeholder="选择日期"
                  style="width: 100%"
                />
                <el-input
                  v-else-if="field.type === 'wide'"
                  v-model="editForm[field.key]"
                  type="textarea"
                  :rows="3"
                  resize="vertical"
                />
                <el-input
                  v-else-if="field.type === 'number' || field.type === 'money'"
                  v-model="editForm[field.key]"
                  type="number"
                />
                <el-input v-else v-model="editForm[field.key]" />
              </div>
            </div>
          </div>
        </div>

        <div class="fgroup">
          <div class="fgroup__title">系统字段</div>
          <div class="fgroup__grid">
            <div class="fitem">
              <span class="fitem__label">创建日期</span>
              <div class="fitem__value">{{ formatTime(current.created_at) }}</div>
            </div>
            <div class="fitem">
              <span class="fitem__label">更新时间</span>
              <div class="fitem__value">{{ formatTime(current.updated_at) }}</div>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>

    <ImportDialog
      v-model="importVisible"
      @imported="refreshAll"
    />

    <el-dialog v-model="batchVisible" title="批量设置产品分类" width="420px">
      <div class="batch-tip">
        已选 {{ selectedRows.length }} 行（按 ASIN + 站点去重后实际生效
        {{ selectedAsinCount }} 个）。已分类的商品会被直接覆盖。
      </div>
      <el-tree-select
        v-model="batchCategoryId"
        :data="categoryTree"
        placeholder="选择子分类"
        clearable
        check-strictly
        :render-after-expand="false"
        style="width: 100%"
      />
      <div class="batch-hint">
        分类来自「新品开发 → 新品项目」，新增分类请到那边维护。父级只做汇总，商品请归到子分类。
      </div>
      <template #footer>
        <el-button @click="batchVisible = false">取消</el-button>
        <el-button :loading="batchSaving" @click="submitBatch(true)">清除分类</el-button>
        <el-button type="primary" :loading="batchSaving" @click="submitBatch(false)">
          确定归类
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="rowCategoryVisible" title="设置产品分类" width="420px">
      <div class="batch-tip">
        {{ rowCategoryTarget?.asin }}（{{ marketLabel(rowCategoryTarget?.market) }}） ·
        当前分类：{{ rowCategoryTarget?.category_name || '未分类' }}
      </div>
      <el-tree-select
        v-model="rowCategoryId"
        :data="categoryTree"
        placeholder="选择子分类"
        clearable
        check-strictly
        :render-after-expand="false"
        style="width: 100%"
      />
      <div class="batch-hint">
        分类来自「新品开发 → 新品项目」，新增分类请到那边维护。父级只做汇总，商品请归到子分类。
      </div>
      <template #footer>
        <el-button @click="rowCategoryVisible = false">取消</el-button>
        <el-button :loading="rowCategorySaving" @click="submitRowCategory(true)">清除分类</el-button>
        <el-button type="primary" :loading="rowCategorySaving" @click="submitRowCategory(false)">
          确定归类
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="manualVisible" title="维护手工数据" width="500px">
      <div v-if="manualTarget" class="batch-tip">
        {{ manualTarget.asin }}（{{ marketLabel(manualTarget.market) }}）
        <span class="manual-target-title">{{ manualTarget.title || '' }}</span>
      </div>
      <div class="batch-hint">
        卖家精灵快照缺排名/单价/销售额时可用手工数据兑底：页面优先显示卖家精灵，没有才显示这里维护的值；该
        ASIN 所有日期快照同步生效。
      </div>
      <el-form label-width="80px" style="margin-top: 12px">
        <el-form-item label="排名">
          <el-input-number
            v-model="manualForm.category_small_bsr"
            :min="1"
            :step="1"
            step-strictly
            controls-position="right"
            placeholder="小类BSR排名"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="单价">
          <el-input-number
            v-model="manualForm.price"
            :min="0"
            :precision="2"
            controls-position="right"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="销售额">
          <el-input-number
            v-model="manualForm.monthly_revenue"
            :min="0"
            :precision="2"
            controls-position="right"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="manualForm.remark" type="textarea" :rows="2" maxlength="500" />
        </el-form-item>
      </el-form>
      <div v-if="manualTarget?.manual_operator" class="batch-hint">
        上次维护：{{ manualTarget.manual_operator }} ·
        {{ formatTime(manualTarget.manual_updated_at) }}
      </div>
      <template #footer>
        <el-button @click="manualVisible = false">取消</el-button>
        <el-button :loading="manualSaving" @click="submitManual(true)">清除手工值</el-button>
        <el-button type="primary" :loading="manualSaving" @click="submitManual(false)">
          保存
        </el-button>
      </template>
    </el-dialog>

    <!-- 产品分类图片附件查看 -->
    <el-dialog
      v-model="imageGalleryVisible"
      :title="`图片查看 · ${imageGalleryName}`"
      width="820px"
      top="6vh"
      class="cat-image-dialog"
      @closed="clearGalleryUrls"
    >
      <div class="gallery-tip">该分类下上传的图片附件（图片格式），第一张为封面。点击图片可放大查看。</div>
      <div v-loading="imageGalleryLoading" class="gallery-grid">
        <div v-for="img in galleryImages" :key="img.id" class="gallery-item">
          <el-image
            v-if="imageUrls[img.id]"
            :src="imageUrls[img.id]"
            :preview-src-list="galleryPreviewList"
            :initial-index="galleryPreviewList.indexOf(imageUrls[img.id])"
            preview-teleported
            fit="cover"
            class="gallery-thumb"
          >
            <template #error><div class="gallery-placeholder">加载失败</div></template>
          </el-image>
          <div v-else class="gallery-thumb gallery-placeholder">加载中…</div>
          <span v-if="img.is_cover" class="gallery-cover">封面</span>
          <div class="gallery-name" :title="img.file_name">{{ img.file_name }}</div>
        </div>
      </div>
      <div v-if="!imageGalleryLoading && !galleryImages.length" class="gallery-empty">
        该分类暂无图片附件。可到「新品开发 → 新品项目」选中该子级项目上传图片。
      </div>
      <template #footer>
        <el-button @click="imageGalleryVisible = false">关闭</el-button>
      </template>
    </el-dialog>

  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowRight, Picture } from '@element-plus/icons-vue'
import {
  downloadProjectImage,
  listProjectImages,
  type ProjectImage,
} from '@/api/newProduct'
import {
  joinPricingAsin,
  listJoinedAsins,
  unjoinPricingAsin,
} from '@/api/hpPricing'
import {
  COLUMN_GROUPS,
  FIELD_GROUPS,
  OTHER_REGION,
  SPR_MARKETS,
  SPR_REGIONS,
  batchSetProductCategory,
  deleteSellerspriteProduct,
  downloadTemplate,
  exportProducts,
  fieldLabel,
  fieldType,
  getFilterOptions,
  listSellerspriteProducts,
  marketLabel,
  regionOf,
  setProductCategory,
  updateSellerspriteProduct,
  upsertManualData,
  type FilterOptions,
  type ProductQuery,
  type SellerspriteProduct,
} from '@/api/toolData'
import CellValue from '../CellValue.vue'
import ImportDialog from '../ImportDialog.vue'

const router = useRouter()
/** 已加入定价的 ASIN 集合：key = market + '|' + asin */
const joinedAsinSet = ref<Set<string>>(new Set())
const joinedKey = (market: string, asin: string) => `${market}|${asin}`
const isJoined = (row: any) => joinedAsinSet.value.has(joinedKey(row.market, row.asin))
async function loadJoinedAsins(){
  try {
    const list = await listJoinedAsins()
    joinedAsinSet.value = new Set(list.map(x => joinedKey(x.market, x.asin)))
  } catch { /* 忽略：不影响主列表 */ }
}
async function addToPricing(row: any){
  if(!row.category_name){ ElMessage.warning('该商品未设置产品分类，请先点「分类」设置后再加入'); return; }
  try {
    await joinPricingAsin({ asin: row.asin, market: row.market, category_name: row.category_name })
    joinedAsinSet.value = new Set([...joinedAsinSet.value, joinedKey(row.market, row.asin)])
    ElMessage.success(`已加入货盘销售定价（${row.category_name}）`)
  } catch {
    ElMessage.error('加入定价失败')
    return
  }
  router.push({ path:'/product-hp-pricing', query:{ series: row.category_name } })
}
async function removeFromPricing(row: any){
  try {
    await unjoinPricingAsin({ asin: row.asin, market: row.market })
    const next = new Set(joinedAsinSet.value)
    next.delete(joinedKey(row.market, row.asin))
    joinedAsinSet.value = next
    ElMessage.success('已移出货盘销售定价')
  } catch {
    ElMessage.error('移出定价失败')
  }
}

const COLUMN_STORAGE_KEY = 'spr_product_columns_v3'
/** 旧版本地列配置：默认列顺序调整后统一丢弃，回落到新的默认列 */
const LEGACY_COLUMN_STORAGE_KEYS = ['spr_product_columns', 'spr_product_columns_v2']
/** 默认列（自左向右）：站点 → 小类BSR → 大类BSR → 图片 → ASIN → 产品分类 → 品牌 → 价格 → 月销量 → 月销售额 → 评分 → 评分数 */
const DEFAULT_COLUMNS = [
  'market',
  'category_small_bsr',
  'category_large_bsr',
  'image_url',
  'asin',
  'category_name',
  'brand',
  'price',
  'monthly_sales',
  'monthly_revenue',
  'rating',
  'rating_count',
]

/** 由站点推导、不允许手工编辑的字段 */
const READONLY_KEYS = ['currency', 'amazon_url']

const SORTABLE = [
  'updated_at',
  'created_at',
  'price',
  'child_sales',
  'monthly_sales',
  'monthly_revenue',
  'rating',
  'rating_count',
  'category_large_bsr',
  'category_small_bsr',
  'listed_at',
  'seller_count',
  'category_name',
]

const ALL_COLUMNS = COLUMN_GROUPS.flatMap((group) => group.fields.map((f) => f.key))

const rows = ref<SellerspriteProduct[]>([])
const loading = ref(false)
const total = ref(0)
const exporting = ref(false)
const importVisible = ref(false)

// --- 产品分类图片附件查看 ---
const imageGalleryVisible = ref(false)
const imageGalleryLoading = ref(false)
const imageGalleryName = ref('')
const galleryImages = ref<ProjectImage[]>([])
const imageUrls = ref<Record<number, string>>({})
const options = ref<FilterOptions>({
  markets: [],
  market_options: [],
  latest_count: 0,
  brands: [],
  categories_large: [],
  categories_small: [],
  categories: [],
  category_small_options: [],
  uncategorized_small_count: 0,
  uncategorized_count: 0,
  batches: [],
  date_options: [],
})

const ALL_TAB = 'all'
const activeTab = ref('')

/** 缺数据页签：全部 / 无排名 / 无单价 / 无销售额 */
const ALL_MISSING_TAB = 'all'
const missingTab = ref(ALL_MISSING_TAB)

function onMissingTabChange(value: string | number) {
  const tab = String(value)
  query.missing = tab === ALL_MISSING_TAB ? '' : tab
  query.page = 1
  load()
}

/** 三列生效值的手工来源字段：命中说明该格显示的是手工维护值 */
const MANUAL_SOURCE_KEYS: Record<string, string> = {
  category_small_bsr: 'rank_source',
  price: 'price_source',
  monthly_revenue: 'revenue_source',
}

function isManualValue(row: SellerspriteProduct, column: string) {
  const key = MANUAL_SOURCE_KEYS[column]
  return !!key && row[key] === 'manual'
}

/** 最近 7 天的日期页签：今天/昨天/前天/MM-DD，末尾追加「最新批次」 */
const dateTabs = computed(() => {
  const list = (options.value.date_options || []).map((item, idx) => ({
    value: item.batch_date,
    label: `${dayLabel(item.batch_date, idx)}（${item.count}）`,
  }))
  return [...list, { value: ALL_TAB, label: `最新批次（${options.value.latest_count || 0}）` }]
})

function dayLabel(day: string, idx: number) {
  if (idx === 0) return '今天'
  if (idx === 1) return '昨天'
  if (idx === 2) return '前天'
  return day ? day.slice(5) : ''
}

/** 默认落在最近有数据的那一天，7 天内都没数据才留在今天 */
function defaultTab() {
  const list = options.value.date_options || []
  const hit = list.find((item) => item.count > 0)
  return hit ? hit.batch_date : list[0]?.batch_date || ALL_TAB
}

function onTabChange(value: string | number) {
  const tab = String(value)
  query.batch_date = tab === ALL_TAB ? '' : tab
  query.page = 1
  load()
  // 侧栏的站点数与分类数按页签日期统计，切页签必须重新取筛选值
  loadOptions()
}

const query = reactive<ProductQuery>({
  market: '',
  region: '',
  keyword: '',
  brand: '',
  category_large: '',
  category_small: '',
  category_id: undefined,
  uncategorized: false,
  uncategorized_small: false,
  missing: '',
  batch_date: '',
  order_by: 'category_small_bsr',
  order: 'asc',
  page: 1,
  page_size: 50,
})

/** 站点侧栏：只列出有数据的站点，数量按 站点+ASIN 去重 */
const marketOptions = computed(() =>
  (options.value.market_options || []).map((item) => {
    const hit = SPR_MARKETS.find((m) => m.code === item.market)
    return { market: item.market, label: hit ? hit.label : item.market, count: item.count }
  }),
)

/**
 * 卖家精灵偶发把多个类目粘成一条（换行分隔），展示时收成一行，
 * 但筛选仍用原始值，保证和库里的 category_small 精确匹配。
 */
function smallCategoryLabel(name: string) {
  return name.replace(/\s*[\r\n]+\s*/g, ' / ')
}

/** 类目侧栏：跟随当前站点/区域/日期页签统计，条数降序 */
const smallCategoryOptions = computed(() =>
  (options.value.category_small_options || []).map((item) => ({
    value: item.name,
    label: smallCategoryLabel(item.name),
    count: item.count,
  })),
)

/** 「全部类目」的计数：各类目之和 + 未归类 */
const smallCategoryTotal = computed(
  () =>
    smallCategoryOptions.value.reduce((acc, item) => acc + item.count, 0) +
    (options.value.uncategorized_small_count || 0),
)

/** 类目列的统计范围提示，避免误以为始终是全站数据 */
const smallScopeLabel = computed(() => {
  if (query.market) return marketLabel(query.market)
  if (query.region) return '本区域'
  return '全部站点'
})

/** 点一次筛选，再点一次回「全部类目」 */
function pickCategorySmall(name: string) {
  query.category_small = name && query.category_small !== name ? name : ''
  query.uncategorized_small = false
  query.page = 1
  load()
}

function pickUncategorizedSmall() {
  query.uncategorized_small = !query.uncategorized_small
  query.category_small = ''
  query.page = 1
  load()
}

/** 站点两级分组：区域行自带合计，子行是具体站点；没有数据的区域不显示 */
const marketGroups = computed(() => {
  const groups = SPR_REGIONS.map((region) => {
    const markets = marketOptions.value.filter((item) => region.markets.includes(item.market))
    return {
      code: region.code,
      label: region.label,
      selectable: true,
      markets,
      count: markets.reduce((acc, item) => acc + item.count, 0),
    }
  })
  const others = marketOptions.value.filter((item) => !regionOf(item.market) || regionOf(item.market) === OTHER_REGION)
  if (others.length) {
    groups.push({
      code: OTHER_REGION,
      label: '其他站点',
      // 未归类的站点没有统一区域语义，只能按站点单选
      selectable: false,
      markets: others,
      count: others.reduce((acc, item) => acc + item.count, 0),
    })
  }
  return groups.filter((group) => group.markets.length)
})

/** 展开的区域：默认展开有数据的区域，选中站点/区域时保证其所在区域可见 */
const expandedRegions = ref<string[]>([])
const expandInited = ref(false)

function syncExpand() {
  if (!expandInited.value) {
    expandedRegions.value = marketGroups.value.map((group) => group.code)
    expandInited.value = true
  }
  const active = query.region || (query.market ? regionOf(query.market) : '')
  if (active && !expandedRegions.value.includes(active)) {
    expandedRegions.value = [...expandedRegions.value, active]
  }
}

function toggleRegion(code: string) {
  expandedRegions.value = expandedRegions.value.includes(code)
    ? expandedRegions.value.filter((item) => item !== code)
    : [...expandedRegions.value, code]
}

/** 点区域 = 筛选该区域下全部站点；再点一次取消回「全部」 */
function pickRegion(group: { code: string; selectable: boolean }) {
  if (!group.selectable) {
    toggleRegion(group.code)
    return
  }
  if (query.region === group.code && !query.market) {
    query.region = ''
  } else {
    query.region = group.code
    query.market = ''
  }
  query.page = 1
  load()
  loadOptions()
}

/** 「全部产品」数量：选中站点取该站点，选中区域取区域合计，否则全站合计 */
const totalAsin = computed(() => {
  if (query.market) {
    return marketOptions.value.find((item) => item.market === query.market)?.count ?? 0
  }
  if (query.region) {
    const group = marketGroups.value.find((item) => item.code === query.region)
    return group ? group.count : 0
  }
  return marketOptions.value.reduce((acc, item) => acc + item.count, 0)
})

/** 分类树：父级在前、子级缩进。父级已作废的子级提到顶层，避免数据点不到 */
const categoryNav = computed(() => {
  const all = options.value.categories || []
  const ids = new Set(all.map((item) => item.id))
  const roots = all.filter((item) => !item.parent_id || !ids.has(item.parent_id))
  return roots.map((root) => ({
    ...root,
    children: all.filter((item) => item.parent_id === root.id),
  }))
})

/** 分类选择器：父级只做分组、不可选，商品必须归到具体子分类 */
const categoryTree = computed(() =>
  categoryNav.value.map((root) => ({
    value: root.id,
    label: root.children.length ? `${root.name}（父级，仅汇总）` : root.name,
    disabled: root.children.length > 0,
    children: root.children.length
      ? root.children.map((child) => ({ value: child.id, label: child.name }))
      : undefined,
  })),
)

/** 分类侧栏：点分类只改分类维度，不动站点与日期页签 */
function pickCategory(categoryId: number | null) {
  query.category_id = categoryId ?? undefined
  query.uncategorized = false
  query.page = 1
  load()
}

function pickUncategorized() {
  query.category_id = undefined
  query.uncategorized = true
  query.page = 1
  load()
}

/** 弹窗预览用的 blob URL 列表（按图片顺序） */
const galleryPreviewList = computed(() =>
  galleryImages.value.map((img) => imageUrls.value[img.id]).filter(Boolean),
)

function clearGalleryUrls() {
  Object.values(imageUrls.value).forEach((url) => window.URL.revokeObjectURL(url))
  imageUrls.value = {}
}

/** 打开某分类的图片附件弹窗；不传 id 时用当前选中的分类 */
async function openCategoryImages(projectId?: number) {
  const id = projectId ?? query.category_id
  if (!id) {
    ElMessage.warning('请先在左侧选择一个产品分类')
    return
  }
  // 父级只做汇总、本身不挂图片，引导到子级
  const parent = categoryNav.value.find((g) => g.id === id && g.children.length > 0)
  if (parent) {
    ElMessage.warning('该分类为父级，图片挂在子级项目上，请点开子级分类查看')
    return
  }
  const cat = options.value.categories.find((c) => c.id === id)
  imageGalleryName.value = cat?.name ?? '分类'
  galleryImages.value = []
  clearGalleryUrls()
  imageGalleryVisible.value = true
  imageGalleryLoading.value = true
  try {
    const list = await listProjectImages(id)
    galleryImages.value = list
    const urls: Record<number, string> = {}
    await Promise.all(
      list.map(async (row) => {
        const blob = await downloadProjectImage(row.id)
        urls[row.id] = window.URL.createObjectURL(blob)
      }),
    )
    // 弹窗可能已被关闭，此时释放掉，避免泄漏
    if (imageGalleryVisible.value) imageUrls.value = urls
    else Object.values(urls).forEach((url) => window.URL.revokeObjectURL(url))
  } catch {
    galleryImages.value = []
    clearGalleryUrls()
    ElMessage.error('图片加载失败')
  } finally {
    imageGalleryLoading.value = false
  }
}

/** 站点侧栏：切站点后分类数量随之变化，要重拉筛选项 */
function pickMarket(market: string) {
  query.market = market
  // 站点与区域互斥：选具体站点就清掉区域，回「全部」则两者都清空
  query.region = ''
  query.page = 1
  load()
  loadOptions()
}

const selectedRows = ref<SellerspriteProduct[]>([])
/** 选中的行可能是同一 ASIN 的多天快照，实际生效数量按 站点+ASIN 去重 */
const selectedAsinCount = computed(
  () => new Set(selectedRows.value.map((row) => `${row.market}|${row.asin}`)).size,
)

const batchVisible = ref(false)
const batchCategoryId = ref<number | null>(null)
const batchSaving = ref(false)
const categorySaving = ref(false)

/** 单行分类弹窗（与批量分类同款，只作用于当前 ASIN） */
const rowCategoryVisible = ref(false)
const rowCategoryTarget = ref<SellerspriteProduct | null>(null)
const rowCategoryId = ref<number | null>(null)
const rowCategorySaving = ref(false)

const selectedColumns = ref<string[]>(loadColumns())
const tableHeight = computed(() => 'calc(100vh - 300px)')

const drawerVisible = ref(false)
const current = ref<SellerspriteProduct | null>(null)
const editing = ref(false)
const saving = ref(false)
const editForm = reactive<Record<string, any>>({})

const drawerTitle = computed(() =>
  current.value ? `${current.value.asin} · ${current.value.title || '无标题'}` : '',
)

function parseColumns(raw: string): string[] | null {
  try {
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed) || !parsed.length) return null
    const keys = parsed.filter((key: string) => ALL_COLUMNS.includes(key))
    return keys.length ? keys : null
  } catch {
    return null
  }
}

function loadColumns(): string[] {
  const saved = localStorage.getItem(COLUMN_STORAGE_KEY)
  if (saved) {
    const parsed = parseColumns(saved)
    if (parsed) return parsed
  }
  // 旧版列配置的字段和默认顺序都变了，直接丢弃，统一回落到新的默认列
  LEGACY_COLUMN_STORAGE_KEYS.forEach((key) => localStorage.removeItem(key))
  return [...DEFAULT_COLUMNS]
}

/** 列设置：调整已显示列的顺序（自左向右），改动即时生效并保存 */
function moveColumn(index: number, dir: -1 | 1) {
  const target = index + dir
  if (target < 0 || target >= selectedColumns.value.length) return
  const next = [...selectedColumns.value]
  ;[next[index], next[target]] = [next[target], next[index]]
  selectedColumns.value = next
  persistColumns()
}

function persistColumns() {
  localStorage.setItem(COLUMN_STORAGE_KEY, JSON.stringify(selectedColumns.value))
}

function toggleColumn(key: string, checked: boolean) {
  if (checked) {
    if (!selectedColumns.value.includes(key)) selectedColumns.value.push(key)
  } else {
    if (selectedColumns.value.length === 1) {
      ElMessage.warning('至少保留一列')
      return
    }
    selectedColumns.value = selectedColumns.value.filter((item) => item !== key)
  }
  persistColumns()
}

function resetColumns() {
  selectedColumns.value = [...DEFAULT_COLUMNS]
  persistColumns()
}

function colWidth(key: string): number | undefined {
  if (key === 'title' || key === 'title_translated') return 280
  if (key === 'asin' || key === 'parent_asin' || key === 'sku') return 130
  if (key === 'category_name') return 160
  if (key === 'image_url' || key === 'main_image_url') return 68
  if (key === 'category_path') return 220
  const type = fieldType(key)
  if (type === 'url') return 90
  if (type === 'bool') return 100
  if (type === 'wide') return 240
  if (type === 'date') return 110
  if (type === 'money' || type === 'number') return 112
  return 150
}

/**
 * 行商品页链接。ASIN 列直接做成超链接，不再单独占一列「打开」。
 * 以行所属站点为准：后端生成的 amazon_url → 前端按站点域名兜底拼。
 * 导入的详情页链接只在域名与站点一致时才采信，避免历史脏数据跳到别的国家站。
 */
function linkHost(url: string): string {
  try {
    return new URL(url).host.replace(/^www\./, '')
  } catch {
    return ''
  }
}

function productHref(row: SellerspriteProduct): string {
  const domain = SPR_MARKETS.find((item) => item.code === row.market)?.domain
  const built =
    (row.amazon_url as string) ||
    (domain && row.asin ? `https://www.${domain}/dp/${row.asin}` : '')
  const direct = row.product_url ? String(row.product_url) : ''
  if (!direct) return built
  // 站点未收录时无法校验域名，沿用原链接
  if (!domain) return direct
  return linkHost(direct) === domain ? direct : built
}

function formatTime(value?: string | null) {
  return value ? value.slice(0, 19).replace('T', ' ') : '—'
}

async function load() {
  loading.value = true
  try {
    const data = await listSellerspriteProducts({ ...query })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function loadOptions() {
  // 日期页签是统计口径的一部分：切页签后侧栏计数也要跟着变，所以把 batch_date 一起传
  options.value = await getFilterOptions(
    query.market || undefined,
    query.region || undefined,
    query.batch_date || undefined,
  )
  syncExpand()
  // 类目列表跟着站点/区域/页签收窄：已选类目不在新范围里就清掉，避免查出空白列表
  if (query.category_small) {
    const names = (options.value.category_small_options || []).map((item) => item.name)
    if (!names.includes(query.category_small)) {
      query.category_small = ''
      query.page = 1
      load()
    }
  }
  const values = dateTabs.value.map((tab) => tab.value)
  if (!values.includes(activeTab.value)) {
    activeTab.value = defaultTab()
    query.batch_date = activeTab.value === ALL_TAB ? '' : activeTab.value
  }
}

function handleFilterChange() {
  query.page = 1
  load()
  loadOptions()
}

function resetFilters() {
  query.market = ''
  query.region = ''
  query.keyword = ''
  query.brand = ''
  query.category_large = ''
  query.category_small = ''
  query.category_id = undefined
  query.uncategorized = false
  query.uncategorized_small = false
  query.missing = ''
  missingTab.value = ALL_MISSING_TAB
  query.batch_date = ''
  query.order_by = 'category_small_bsr'
  query.order = 'asc'
  query.page = 1
  activeTab.value = defaultTab()
  query.batch_date = activeTab.value === ALL_TAB ? '' : activeTab.value
  load()
  loadOptions()
}

function onSelectionChange(selection: SellerspriteProduct[]) {
  selectedRows.value = selection
}

/** 详情抽屉里改分类：选完即存，不进编辑态（分类不在主表，走独立接口） */
async function handleCategoryChange(categoryId: number | null) {
  if (!current.value) return
  categorySaving.value = true
  try {
    const res = await setProductCategory(current.value.id, categoryId ?? null)
    current.value.category_id = res.category_id ?? null
    current.value.category_name = res.category_name ?? null
    const hit = rows.value.find((row) => row.id === current.value?.id)
    if (hit) {
      hit.category_id = res.category_id ?? null
      hit.category_name = res.category_name ?? null
    }
    ElMessage.success(categoryId ? `已归入「${res.category_name}」` : '已清除分类')
    loadOptions()
  } finally {
    categorySaving.value = false
  }
}

/** 批量归类：clearing=true 表示批量清除分类 */
async function submitBatch(clearing: boolean) {
  if (!selectedRows.value.length) return
  if (!clearing && !batchCategoryId.value) {
    ElMessage.warning('请先选择产品分类')
    return
  }
  batchSaving.value = true
  try {
    const res = await batchSetProductCategory(
      selectedRows.value.map((row) => row.id),
      clearing ? null : batchCategoryId.value ?? null,
    )
    ElMessage.success(
      clearing ? `已清除 ${res.updated} 个 ASIN 的分类` : `已归类 ${res.updated} 个 ASIN`,
    )
    batchVisible.value = false
    batchCategoryId.value = null
    await load()
    await loadOptions()
  } finally {
    batchSaving.value = false
  }
}

/** 打开单行分类弹窗：带出该行（该 ASIN）当前分类 */
function openRowCategory(row: SellerspriteProduct) {
  rowCategoryTarget.value = row
  rowCategoryId.value = row.category_id ?? null
  rowCategoryVisible.value = true
}

/** 单行归类：与批量分类同一接口，只作用于当前 ASIN；clearing=true 表示清除 */
async function submitRowCategory(clearing: boolean) {
  const row = rowCategoryTarget.value
  if (!row) return
  if (!clearing && !rowCategoryId.value) {
    ElMessage.warning('请先选择产品分类')
    return
  }
  rowCategorySaving.value = true
  try {
    const res = await setProductCategory(row.id, clearing ? null : rowCategoryId.value ?? null)
    row.category_id = res.category_id ?? null
    row.category_name = res.category_name ?? null
    ElMessage.success(clearing ? '已清除分类' : `已归入「${res.category_name}」`)
    rowCategoryVisible.value = false
    // 正在看「只看未分类」时，归类后该行应从列表消失，重新拉一次
    if (query.uncategorized && !clearing) await load()
    loadOptions()
  } finally {
    rowCategorySaving.value = false
  }
}

/** 手工维护弹窗（排名/单价/销售额兑底，按 站点+ASIN 生效） */
const manualVisible = ref(false)
const manualTarget = ref<SellerspriteProduct | null>(null)
const manualSaving = ref(false)
const manualForm = reactive<{
  category_small_bsr: number | null
  price: number | null
  monthly_revenue: number | null
  remark: string
}>({
  category_small_bsr: null,
  price: null,
  monthly_revenue: null,
  remark: '',
})

function openManual(row: SellerspriteProduct) {
  manualTarget.value = row
  manualForm.category_small_bsr = row.manual_category_small_bsr ?? null
  manualForm.price = row.manual_price ?? null
  manualForm.monthly_revenue = row.manual_monthly_revenue ?? null
  manualForm.remark = row.manual_remark || ''
  manualVisible.value = true
}

/** clearing=true 表示清除手工值（传 null，后端全空时删行） */
async function submitManual(clearing: boolean) {
  const row = manualTarget.value
  if (!row) return
  manualSaving.value = true
  try {
    const payload = clearing
      ? { category_small_bsr: null, price: null, monthly_revenue: null, remark: null }
      : {
          category_small_bsr: manualForm.category_small_bsr,
          price: manualForm.price,
          monthly_revenue: manualForm.monthly_revenue,
          remark: manualForm.remark || null,
        }
    const updated = await upsertManualData(row.id, payload)
    // 生效值与手工原值同步回行内；缺数据页签下维护完该行应消失，重新拉一次
    Object.assign(row, updated)
    ElMessage.success(clearing ? '已清除手工数据' : '已保存手工数据')
    manualVisible.value = false
    if (query.missing) await load()
  } finally {
    manualSaving.value = false
  }
}

function onSortChange(payload: { prop?: string; order?: string | null }) {
  if (!payload.prop || !payload.order) {
    query.order_by = 'category_small_bsr'
    query.order = 'asc'
  } else {
    query.order_by = payload.prop
    query.order = payload.order === 'ascending' ? 'asc' : 'desc'
  }
  query.page = 1
  load()
}

function resetEdit() {
  editing.value = false
  Object.keys(editForm).forEach((key) => delete editForm[key])
  if (!current.value) return
  FIELD_GROUPS.forEach((group) =>
    group.fields.forEach((field) => {
      const raw = current.value?.[field.key]
      if (field.type === 'bool') {
        editForm[field.key] = Boolean(raw)
      } else if (field.type === 'date') {
        editForm[field.key] = raw ? String(raw).slice(0, 10) : ''
      } else {
        editForm[field.key] = raw === null || raw === undefined ? '' : String(raw)
      }
    }),
  )
}

function openDetail(row: SellerspriteProduct) {
  current.value = row
  resetEdit()
  drawerVisible.value = true
}

async function saveEdit() {
  if (!current.value) return
  const payload: Record<string, unknown> = {}
  FIELD_GROUPS.forEach((group) =>
    group.fields.forEach((field) => {
      // 分类不在主表，走 /category 接口；asin 是主键
      if (field.key === 'asin' || field.key === 'category_name') return
      if (READONLY_KEYS.includes(field.key)) return
      const raw = editForm[field.key]
      if (field.type === 'bool') {
        payload[field.key] = Boolean(raw)
      } else if (raw === '' || raw === null || raw === undefined) {
        payload[field.key] = null
      } else if (field.type === 'number' || field.type === 'money') {
        const num = Number(raw)
        payload[field.key] = Number.isNaN(num) ? null : num
      } else {
        payload[field.key] = raw
      }
    }),
  )
  saving.value = true
  try {
    const updated = await updateSellerspriteProduct(current.value.id, payload)
    current.value = updated
    editing.value = false
    ElMessage.success('已保存')
    load()
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: SellerspriteProduct) {
  try {
    await ElMessageBox.confirm(
      `确定删除 ${row.asin} 这条数据吗？删除后可重新导入恢复。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await deleteSellerspriteProduct(row.id)
  ElMessage.success('已删除')
  load()
  loadOptions()
}

async function handleTemplate() {
  await downloadTemplate()
}

async function handleExport() {
  exporting.value = true
  try {
    await exportProducts({ ...query })
    ElMessage.success('已开始下载')
  } finally {
    exporting.value = false
  }
}

async function refreshAll() {
  await loadOptions()
  await load()
}

onMounted(async () => {
  await loadOptions()
  await load()
  await loadJoinedAsins()
})
</script>

<style scoped>
.page {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.date-tabs {
  margin-bottom: 0;
}

.date-tabs :deep(.el-tabs__header) {
  margin-bottom: 10px;
}

/* 缺数据页签（无排名/无单价/无销售额）：压在日期页签上方，紧凑展示 */
.missing-tabs :deep(.el-tabs__header) {
  margin-bottom: 0;
}

.missing-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
}

.manual-tag {
  margin-left: 4px;
}

.manual-target-title {
  display: block;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding-top: 12px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.card-header__title {
  font-size: 15px;
  font-weight: 500;
}

.card-header__count {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.card-header__actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.pager {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}

.colset__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  font-size: 13px;
}

.colset__main {
  display: flex;
  gap: 14px;
  padding-top: 8px;
}

.colset__body {
  width: 54%;
  max-height: 380px;
  overflow-y: auto;
  padding-top: 0;
  box-sizing: border-box;
}

.colset__order {
  width: 46%;
  box-sizing: border-box;
  border-left: 1px solid var(--el-border-color-lighter);
  padding-left: 14px;
}

.colset__order-list {
  max-height: 380px;
  overflow-y: auto;
}

.colset__order-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1px 4px;
  border-radius: 4px;
  font-size: 12px;
  line-height: 22px;
}

.colset__order-item:hover {
  background: var(--el-fill-color-light);
}

.colset__order-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.colset__order-btns :deep(.el-button + .el-button) {
  margin-left: 2px;
}

.colset__group {
  margin-bottom: 10px;
}

.colset__group-title {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-bottom: 4px;
}

.colset__group :deep(.el-checkbox) {
  width: 48%;
  margin-right: 0;
}

.colset__group :deep(.el-checkbox__label) {
  font-size: 12px;
}

.drawer-head {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.drawer-head__title {
  font-size: 15px;
  font-weight: 500;
}

.drawer-head__actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 10px;
}

.detail {
  padding-bottom: 24px;
}

.fgroup {
  margin-bottom: 18px;
}

.fgroup__title {
  font-size: 13px;
  font-weight: 500;
  color: var(--el-color-primary);
  padding: 6px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
  margin-bottom: 10px;
}

.fgroup__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 18px;
}

.fitem--wide {
  grid-column: 1 / -1;
}

.fitem__label {
  display: block;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-bottom: 2px;
}

.fitem__value {
  font-size: 13px;
  line-height: 1.6;
  word-break: break-word;
}

.fitem__readonly {
  color: var(--el-text-color-placeholder);
}

.batch-tip {
  font-size: 13px;
  line-height: 1.6;
  margin-bottom: 12px;
  color: var(--el-text-color-regular);
}

.batch-hint {
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

/* --- 左侧分类 / 站点栏 --- */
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
  flex: 0 0 356px;
  width: 356px;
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

.sidebar__col--market {
  flex: 0 0 176px;
  width: 176px;
}

/* 站点列内部上下两块：上站点、下类目，各自独立滚动 */
.sidebar__section {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.sidebar__section--market {
  flex: 1 1 58%;
}

.sidebar__section--small {
  flex: 1 1 42%;
  border-top: 1px solid var(--el-border-color-lighter);
}

.sidebar__hint {
  float: right;
  font-size: 11px;
  font-weight: 400;
  color: var(--el-text-color-placeholder);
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
.nav-item--region {
  color: var(--el-text-color-primary);
  font-weight: 600;
}

.nav-item__caret {
  flex: 0 0 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-left: -2px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.nav-item__caret .el-icon {
  transition: transform 0.15s ease;
}

.nav-item__caret .el-icon.is-open {
  transform: rotate(90deg);
}

.nav-item--sub {
  padding-left: 20px;
  font-size: 12px;
}

/* 产品分类：标题栏图片查看按钮 + 分类项 hover 图标 */
.sidebar__title .cat-image-btn {
  height: auto;
  padding: 0;
  font-size: 11px;
  font-weight: 400;
}

.nav-item__image {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 3px;
  color: var(--el-color-primary);
  opacity: 0;
  transition: opacity 0.15s ease;
}

.nav-item:hover .nav-item__image {
  opacity: 1;
}

.nav-item__image:hover {
  background: var(--el-color-primary-light-9);
}

/* 图片附件弹窗 */
.gallery-tip {
  margin-bottom: 12px;
  padding: 8px 10px;
  background: var(--el-fill-color-light);
  border-radius: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.gallery-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  min-height: 60px;
}

.gallery-item {
  position: relative;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  overflow: hidden;
  background: var(--el-fill-color-blank);
}

.gallery-thumb {
  width: 100%;
  height: 130px;
  display: block;
}

.gallery-placeholder {
  width: 100%;
  height: 130px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-placeholder);
  font-size: 12px;
}

.gallery-cover {
  position: absolute;
  top: 6px;
  left: 6px;
  padding: 1px 6px;
  background: var(--el-color-danger);
  color: #fff;
  border-radius: 3px;
  font-size: 10px;
}

.gallery-name {
  padding: 6px 8px;
  font-size: 12px;
  color: var(--el-text-color-regular);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.gallery-empty {
  padding: 40px 0;
  text-align: center;
  color: var(--el-text-color-placeholder);
  font-size: 13px;
}
</style>
