import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { login as apiLogin, register as apiRegister, logout as apiLogout, getCurrentUser } from '@/api/auth'
import { setTokens, clearTokens, getAccessToken, getRefreshToken, setUserInfo, clearUserInfo, getUserInfo } from '@/utils/auth'
import router from '@/router'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(getAccessToken() || '')
  const refreshToken = ref(getRefreshToken() || '')
  const user = ref(getUserInfo())

  const isAuthenticated = computed(() => !!token.value)
  const isAdmin = computed(() => user.value?.role === 'admin')

  function init() {
    const savedToken = getAccessToken()
    const savedUser = getUserInfo()
    if (savedToken) {
      token.value = savedToken
      refreshToken.value = getRefreshToken() || ''
    }
    if (savedUser) {
      user.value = savedUser
    }
  }

  async function login(username, password) {
    const data = await apiLogin(username, password)
    token.value = data.tokens.access
    refreshToken.value = data.tokens.refresh
    user.value = data.user
    setTokens(data.tokens.access, data.tokens.refresh)
    setUserInfo(data.user)
    return data
  }

  async function register(formData) {
    return await apiRegister(formData)
  }

  async function logout() {
    try {
      await apiLogout(refreshToken.value)
    } catch (e) {
      // ignore
    }
    token.value = ''
    refreshToken.value = ''
    user.value = null
    clearTokens()
    clearUserInfo()
    // 通知 request.js 终止飞行中的 token 刷新
    window.dispatchEvent(new CustomEvent('auth:force-logout'))
    router.push('/login')
  }

  // 监听来自 request.js 的强制登出通知（token 刷新失败）
  window.addEventListener('auth:force-logout', () => {
    token.value = ''
    refreshToken.value = ''
    user.value = null
  })

  async function fetchUser() {
    try {
      const data = await getCurrentUser()
      user.value = data
      setUserInfo(data)
    } catch {
      logout()
    }
  }

  return { token, refreshToken, user, isAuthenticated, isAdmin, init, login, register, logout, fetchUser }
})
