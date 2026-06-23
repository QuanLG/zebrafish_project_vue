import request from './request'

export function checkUsage(module) {
  return request({ url: '/usage/check/', method: 'get', params: { module } })
}

export function recordUsage(module) {
  return request({ url: '/usage/record/', method: 'post', data: { module } })
}
