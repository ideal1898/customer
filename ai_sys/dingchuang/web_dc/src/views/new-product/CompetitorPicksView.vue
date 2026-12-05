<script setup lang="ts">
// 竞品库：品类ASIN库的勾选名单视图。
// 复用 CompetitorLibraryView 全部交互（侧栏/筛选/详情/规格维护），
// 仅数据源切到 picked=1，操作列以「移出竞品库」替代「分类」。
import CompetitorLibraryView from './CompetitorLibraryView.vue'
</script>

<template>
  <CompetitorLibraryView picks-mode />
</template>
