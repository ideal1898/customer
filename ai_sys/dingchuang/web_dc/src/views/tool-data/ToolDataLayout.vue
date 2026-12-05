<template>
  <div class="tool-data">
    <aside class="td-nav">
      <div class="td-nav__title">工具数据导入</div>
      <el-menu :default-active="route.path" :default-openeds="openedGroups" router class="td-menu">
        <el-sub-menu v-for="group in NAV_GROUPS" :key="group.key" :index="group.key">
          <template #title>
            <el-icon><component :is="group.icon" /></el-icon>
            <span>{{ group.title }}</span>
          </template>
          <el-menu-item v-for="item in group.items" :key="item.path" :index="item.path">
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.title }}</span>
          </el-menu-item>
        </el-sub-menu>
      </el-menu>
    </aside>

    <section class="td-body">
      <router-view />
    </section>
  </div>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router'

interface NavItem {
  path: string
  title: string
  icon: string
}

interface NavGroup {
  key: string
  title: string
  icon: string
  items: NavItem[]
}

// 新增工具只往这里加分组/条目，页面布局不用动
const NAV_GROUPS: NavGroup[] = [
  {
    key: 'sellersprite',
    title: '卖家精灵',
    icon: 'DataLine',
    items: [
      { path: '/tool-data/sellersprite/products', title: '商品查询', icon: 'Search' },
      { path: '/tool-data/sellersprite/reviews', title: '评论查询', icon: 'ChatDotSquare' },
    ],
  },
  {
    key: 'manual',
    title: '人工采集',
    icon: 'Upload',
    items: [
      { path: '/tool-data/manual/asin-collect', title: 'ASIN采集', icon: 'Document' },
    ],
  },
  {
    key: 'huopan',
    title: '货盘',
    icon: 'Box',
    items: [
      { path: '/tool-data/huopan/data-import', title: '货盘数据导入', icon: 'UploadFilled' },
      { path: '/tool-data/huopan/keyword-import', title: '货盘关键词导入', icon: 'Collection' },
    ],
  },
  {
    key: 'other',
    title: '其他',
    icon: 'Collection',
    items: [
      { path: '/tool-data/amazon-categories', title: '亚马逊类目', icon: 'Collection' },
    ],
  },
]

const openedGroups = NAV_GROUPS.map((group) => group.key)
const route = useRoute()
</script>

<style scoped>
.tool-data {
  display: flex;
  height: 100%;
  gap: 12px;
}

.td-nav {
  width: 196px;
  flex-shrink: 0;
  background: #fff;
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
  overflow: hidden auto;
}

.td-nav__title {
  height: 46px;
  display: flex;
  align-items: center;
  padding: 0 16px;
  font-size: 14px;
  font-weight: 500;
  color: var(--el-text-color-primary);
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.td-menu {
  border-right: none;
}

.td-menu :deep(.el-sub-menu__title) {
  height: 42px;
  line-height: 42px;
}

.td-menu :deep(.el-menu-item) {
  height: 38px;
  line-height: 38px;
  min-width: 0;
}

.td-body {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}
</style>
