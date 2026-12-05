<template>
  <div>
    <el-row :gutter="16">
      <el-col :span="6">
        <el-card shadow="never">
          <div class="stat-label">用户总数</div>
          <div class="stat-value">{{ stats.users }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never">
          <div class="stat-label">我的角色</div>
          <div class="stat-value">{{ stats.roles }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never">
          <div class="stat-label">我的权限</div>
          <div class="stat-value">{{ stats.permissions }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never">
          <div class="stat-label">系统状态</div>
          <div class="stat-value stat-value--ok">
            <el-tag type="success" size="small">运行中</el-tag>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never" class="welcome-card">
      <template #header>欢迎</template>
      <p>脚手架已搭建完成，可以在「用户管理」中验证完整的增删改查与权限体系。</p>
      <el-descriptions :column="2" border>
        <el-descriptions-item label="后端">FastAPI + SQLAlchemy 2.0 + MySQL</el-descriptions-item>
        <el-descriptions-item label="前端">Vue 3 + Element Plus + TypeScript</el-descriptions-item>
        <el-descriptions-item label="认证">JWT + bcrypt + RBAC</el-descriptions-item>
        <el-descriptions-item label="部署">nginx + systemd</el-descriptions-item>
      </el-descriptions>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { listUsers } from '@/api/user'
import { useUserStore } from '@/store/user'

const userStore = useUserStore()
const userCount = ref(0)

const stats = computed(() => ({
  users: userCount.value,
  roles: userStore.userInfo?.roles?.length ?? 0,
  permissions:
    userStore.userInfo?.roles?.reduce((sum, role) => sum + (role.permissions?.length ?? 0), 0) ?? 0,
}))

onMounted(async () => {
  if (!userStore.userInfo) await userStore.fetchMe()
  try {
    const users = await listUsers({ limit: 200 })
    userCount.value = users.length
  } catch {
    // 非超级管理员无权访问用户列表，保持 0
  }
})
</script>

<style scoped>
.stat-label {
  font-size: 13px;
  color: #909399;
  margin-bottom: 8px;
}

.stat-value {
  font-size: 26px;
  font-weight: 500;
  color: #303133;
}

.stat-value--ok {
  padding-top: 4px;
}

.welcome-card {
  margin-top: 16px;
}
</style>
