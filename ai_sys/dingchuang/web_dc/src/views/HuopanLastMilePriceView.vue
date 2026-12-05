<template>
  <el-card shadow="never">
    <template #header>
      <div class="card-header">
        <span class="card-header__title">货盘尾程价格表</span>
        <el-tag type="info" size="small" effect="plain">需求待补充</el-tag>
      </div>
    </template>
    <el-empty description="页面已创建，具体功能需求待补充" />
  </el-card>
</template>

<script setup lang="ts">
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.card-header__title {
  font-size: 16px;
  font-weight: 600;
}
</style>
