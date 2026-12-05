<template>
  <div class="wecom-callback">
    <el-result v-if="status === 'loading'" icon="info" title="正在登录" sub-title="正在通过企业微信完成免登，请稍候…">
      <template #extra><el-icon class="is-loading" :size="28"><Loading /></el-icon></template>
    </el-result>
    <el-result v-else-if="status === 'error'" icon="error" title="免登失败" :sub-title="errorMsg">
      <template #extra>
        <el-button type="primary" @click="goLogin">返回账号登录</el-button>
      </template>
    </el-result>
    <el-result v-else icon="success" title="登录成功" sub-title="即将进入请款申请单…">
      <template #extra><el-button type="primary" @click="goTarget">立即进入</el-button></template>
    </el-result>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Loading } from '@element-plus/icons-vue'
import { getMe } from '@/api/auth'
import { useUserStore } from '@/store/user'

const router = useRouter()
const store = useUserStore()
const status = ref<'loading' | 'success' | 'error'>('loading')
const errorMsg = ref('')
const target = ref('/dashboard')

function parseHash(): { token?: string; redirect?: string } {
  const hash = window.location.hash.replace(/^#/, '')
  const params = new URLSearchParams(hash)
  return { token: params.get('token') || undefined, redirect: params.get('redirect') || undefined }
}

async function finish() {
  const { token, redirect } = parseHash()
  if (!token) {
    status.value = 'error'
    errorMsg.value = '未收到登录凭证，请从企业微信消息中的链接重新打开'
    return
  }
  store.token = token
  localStorage.setItem('access_token', token)
  target.value = redirect && redirect.startsWith('/') && !redirect.startsWith('//') ? redirect : '/dashboard'
  try {
    await store.fetchMe()
    status.value = 'success'
    goTarget()
  } catch {
    status.value = 'error'
    errorMsg.value = '企业微信身份未绑定 ERP 用户，请联系管理员在「设置-企业微信」完成绑定'
    store.logout()
  }
}

function goTarget() {
  router.replace(target.value)
}

function goLogin() {
  router.replace({ name: 'login' })
}

onMounted(finish)
</script>

<style scoped>
.wecom-callback { display: flex; align-items: center; justify-content: center; min-height: 100vh; }
</style>
