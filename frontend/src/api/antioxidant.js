import request from './request'

export function uploadZip(file) {
  const formData = new FormData()
  formData.append('zip_file', file)
  return request({
    url: '/antioxidant/upload/',
    method: 'post',
    data: formData,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

export function saveConfig(taskId, data) {
  return request({
    url: '/antioxidant/config/',
    method: 'post',
    data: { task_id: taskId, ...data }
  })
}

export function updateFilter(taskId, useFlags) {
  return request({
    url: '/antioxidant/update-filter/',
    method: 'post',
    data: { task_id: taskId, use_flags: useFlags }
  })
}

export function runStatistics(taskId, palette) {
  return request({
    url: '/antioxidant/statistics/',
    method: 'post',
    data: { task_id: taskId, palette }
  })
}

export function updateConclusion(taskId, conTxt, resultTxt) {
  return request({
    url: '/antioxidant/conclusion/',
    method: 'post',
    data: { task_id: taskId, con_txt: conTxt, result_txt: resultTxt }
  })
}

export function generateReport(taskId) {
  return request({
    url: '/antioxidant/generate/',
    method: 'post',
    data: { task_id: taskId }
  })
}

export function downloadResults(taskId) {
  return request({
    url: '/antioxidant/download/',
    method: 'post',
    data: { task_id: taskId }
  })
}
