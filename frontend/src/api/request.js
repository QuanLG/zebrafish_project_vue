import axios from 'axios'
import { getAccessToken, getRefreshToken, setTokens, clearTokens, clearUserInfo } from '@/utils/auth'

const service = axios.create({
  baseURL: '/api',
  timeout: 300000
})

// 不需要携带 token 的公开接口
const PUBLIC_URLS = ['/users/login/', '/users/register/', '/users/token/refresh/']

// 自定义错误类，携带后端返回的字段级错误信息
class ApiError extends Error {
  constructor(message, errors) {
    super(message)
    this.errors = errors
  }
}

let isRefreshing = false
let failedQueue = []
let refreshEpoch = 0

// 监听登出事件（来自 auth store 或本拦截器），递增 epoch 使飞行中的刷新失效
window.addEventListener('auth:force-logout', () => {
  refreshEpoch++
})

function processQueue(error, token = null) {
  failedQueue.forEach(({ resolve, reject }) => {
    if (error) { reject(error) } else { resolve(token) }
  })
  failedQueue = []
}

service.interceptors.request.use(
  config => {
    // 公开接口不附加 token，避免切换用户时携带残留旧 token 导致 403
    if (PUBLIC_URLS.some(url => config.url.endsWith(url))) {
      return config
    }
    const token = getAccessToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  error => Promise.reject(error)
)

service.interceptors.response.use(
  response => {
    const res = response.data
    if (res.code === 200 || res.code === 201) {
      return res.data
    }
    if (res.code === undefined && res.data && res.data.results !== undefined) {
      return res.data
    }
    return Promise.reject(new ApiError(res.message || '请求失败', res.errors))
  },
  async error => {
    const originalRequest = error.config

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject })
        }).then(token => {
          originalRequest.headers.Authorization = `Bearer ${token}`
          return service(originalRequest)
        })
      }

      originalRequest._retry = true
      isRefreshing = true
      const currentEpoch = refreshEpoch

      const refreshToken = getRefreshToken()
      if (!refreshToken) {
        clearTokens()
        clearUserInfo()
        window.dispatchEvent(new CustomEvent('auth:force-logout'))
        isRefreshing = false
        return Promise.reject(error)
      }

      try {
        const response = await axios.post('/api/users/token/refresh/', {
          refresh: refreshToken
        })
        // epoch 已变化 → 期间发生过登出，丢弃本次刷新的 token
        if (refreshEpoch !== currentEpoch) {
          processQueue(new Error('SESSION_EXPIRED'), null)
          return Promise.reject(new Error('SESSION_EXPIRED'))
        }
        const newAccess = response.data.data?.access || response.data.access
        setTokens(newAccess, refreshToken)
        processQueue(null, newAccess)
        originalRequest.headers.Authorization = `Bearer ${newAccess}`
        return service(originalRequest)
      } catch (refreshError) {
        processQueue(refreshError, null)
        clearTokens()
        clearUserInfo()
        window.dispatchEvent(new CustomEvent('auth:force-logout'))
        return Promise.reject(refreshError)
      } finally {
        isRefreshing = false
      }
    }

    const message = error.response?.data?.message || error.message || '网络错误'
    const errors = error.response?.data?.errors
    return Promise.reject(new ApiError(message, errors))
  }
)

export default service
