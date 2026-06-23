import request from './request'

export function login(username, password) {
  return request({ url: '/users/login/', method: 'post', data: { username, password } })
}

export function register(data) {
  return request({ url: '/users/register/', method: 'post', data })
}

export function logout(refreshToken) {
  return request({ url: '/users/logout/', method: 'post', data: { refresh: refreshToken } })
}

export function refreshAccessToken(refreshToken) {
  return request({ url: '/users/token/refresh/', method: 'post', data: { refresh: refreshToken } })
}

export function getCurrentUser() {
  return request({ url: '/users/me/', method: 'get' })
}

export function updateProfile(data) {
  return request({ url: '/users/me/', method: 'patch', data })
}

export function changePassword(data) {
  return request({ url: '/users/me/password/', method: 'post', data })
}
