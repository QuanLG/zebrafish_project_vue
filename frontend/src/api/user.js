import request from './request'

export function getUsers(params) {
  return request({ url: '/users/', method: 'get', params })
}

export function getUserDetail(id) {
  return request({ url: `/users/${id}/`, method: 'get' })
}

export function updateUser(id, data) {
  return request({ url: `/users/${id}/`, method: 'patch', data })
}

export function deleteUser(id) {
  return request({ url: `/users/${id}/`, method: 'delete' })
}

export function batchUpdateStatus(userIds, status) {
  return request({ url: '/users/batch-status/', method: 'post', data: { user_ids: userIds, status } })
}

export function getLoginLogs(params) {
  return request({ url: '/users/login-logs/', method: 'get', params })
}

export function getOperationLogs(params) {
  return request({ url: '/users/operation-logs/', method: 'get', params })
}

export function getProfileChangeLogs(params) {
  return request({ url: '/users/profile-change-logs/', method: 'get', params })
}
