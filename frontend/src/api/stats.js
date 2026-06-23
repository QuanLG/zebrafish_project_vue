import request from './request'

export function uploadExcel(file) {
  const formData = new FormData()
  formData.append('excel_file', file)
  return request({ url: '/stats/upload/', method: 'post', data: formData, headers: { 'Content-Type': 'multipart/form-data' } })
}

export function getSampleData(taskId, page = 1, pageSize = 10) {
  return request({ url: '/stats/sample-data/', method: 'post', data: { task_id: taskId, page, page_size: pageSize } })
}

export function getComparisonGroups(taskId, groupColumn) {
  return request({ url: '/stats/comparison-groups/', method: 'post', data: { task_id: taskId, group_column: groupColumn } })
}

export function updateFilter(taskId, useFlags) {
  return request({ url: '/stats/update-filter/', method: 'post', data: { task_id: taskId, use_flags: useFlags } })
}

export function generateChart(taskId, config) {
  return request({ url: '/stats/generate-chart/', method: 'post', data: { task_id: taskId, config } })
}

export function downloadCharts(taskId, config, format, dpi) {
  return request({ url: '/stats/download-charts/', method: 'post', data: { task_id: taskId, config, format, dpi } })
}
