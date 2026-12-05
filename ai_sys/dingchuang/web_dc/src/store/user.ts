import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getMe, login as loginApi } from '@/api/auth'
import type { UserInfo } from '@/api/auth'

export const useUserStore = defineStore('user', () => {
  const token = ref<string>(localStorage.getItem('access_token') || '')
  const userInfo = ref<UserInfo | null>(null)

  const isLoggedIn = () => !!token.value

  async function login(username: string, password: string) {
    const result = await loginApi({ username, password })
    token.value = result.access_token
    localStorage.setItem('access_token', result.access_token)
    await fetchMe()
  }

  async function fetchMe() {
    if (!token.value) return
    userInfo.value = await getMe()
    localStorage.setItem('user_info', JSON.stringify(userInfo.value))
  }

  function logout() {
    token.value = ''
    userInfo.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('user_info')
  }

  return { token, userInfo, isLoggedIn, login, fetchMe, logout }
})
