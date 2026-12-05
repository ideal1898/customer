<template>
  <el-card shadow="never">
    <template #header>个人中心</template>

    <el-descriptions :column="1" border v-if="info">
      <el-descriptions-item label="用户名">{{ info.username }}</el-descriptions-item>
      <el-descriptions-item label="姓名">{{ info.full_name || '—' }}</el-descriptions-item>
      <el-descriptions-item label="邮箱">{{ info.email || '—' }}</el-descriptions-item>
      <el-descriptions-item label="超级管理员">
        <el-tag :type="info.is_superuser ? 'danger' : 'info'" size="small">
          {{ info.is_superuser ? '是' : '否' }}
        </el-tag>
      </el-descriptions-item>
      <el-descriptions-item label="角色">
        <el-tag v-for="role in info.roles" :key="role.id" size="small" class="role-tag">
          {{ role.name }}
        </el-tag>
        <span v-if="!info.roles?.length">—</span>
      </el-descriptions-item>
      <el-descriptions-item label="权限">
        <el-tag
          v-for="perm in permissions"
          :key="perm.code"
          size="small"
          type="info"
          class="role-tag"
        >
          {{ perm.code }}
        </el-tag>
        <span v-if="!permissions.length">—</span>
      </el-descriptions-item>
    </el-descriptions>

    <el-skeleton v-else :rows="5" animated />
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useUserStore } from '@/store/user'

const userStore = useUserStore()
const info = computed(() => userStore.userInfo)

const permissions = computed(() => {
  const map = new Map<string, { code: string }>()
  userStore.userInfo?.roles?.forEach((role) => {
    role.permissions?.forEach((perm) => map.set(perm.code, perm))
  })
  return Array.from(map.values())
})

onMounted(async () => {
  if (!userStore.userInfo) await userStore.fetchMe()
})
</script>

<style scoped>
.role-tag {
  margin-right: 4px;
}
</style>
