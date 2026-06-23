import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import * as api from '@/api/stats'

export const useStatsStore = defineStore('stats', () => {
  const taskId = ref('')
  const dfData = ref(null)
  const columns = ref([])
  const numericColumns = ref([])
  const groupColumn = ref('')
  const comparisonGroups = ref([])
  const uniqueGroups = ref([])
  const selectedFields = ref([])
  const selectedComparisons = ref([])
  const allStats = ref(null)
  const mainChart = ref('')
  const individualCharts = ref({})
  const fieldCount = ref(0)
  const loading = ref(false)

  const chartConfig = reactive({
    test_method: 'T检验 (ttest_ind)',
    chart_type: '柱状图',
    selected_palette: 'default_color',
    fig_width: 5, fig_height: 4, group_spacing: 1.0,
    bar_width: 0.6, line_width: 2.5, low_alpha: 0.4,
    point_size: 10, show_title: true, show_legend: true, show_grid: true
  })

  async function uploadExcel(file) {
    loading.value = true
    try { const data = await api.uploadExcel(file); taskId.value = data.task_id; columns.value = data.columns; numericColumns.value = data.numeric_columns; dfData.value = data; return data } finally { loading.value = false }
  }

  async function fetchSampleData(page = 1, pageSize = 10) { return await api.getSampleData(taskId.value, page, pageSize) }

  async function updateFilter(useFlags) { return await api.updateFilter(taskId.value, useFlags) }

  async function fetchComparisonGroups(col) {
    groupColumn.value = col
    const data = await api.getComparisonGroups(taskId.value, col)
    uniqueGroups.value = data.unique_groups
    comparisonGroups.value = data.comparison_groups
    return data
  }

  async function generateChart() {
    loading.value = true
    try {
      const data = await api.generateChart(taskId.value, {
        group_column: groupColumn.value,
        selected_fields: selectedFields.value,
        selected_comparison_groups: selectedComparisons.value,
        ...chartConfig
      })
      mainChart.value = data.main_chart; individualCharts.value = data.individual_charts
      allStats.value = data.all_stats; fieldCount.value = data.field_count
      return data
    } finally { loading.value = false }
  }

  async function downloadChartZip(format = 'png', dpi = 300) {
    return await api.downloadCharts(taskId.value, {
      group_column: groupColumn.value, selected_fields: selectedFields.value,
      selected_comparison_groups: selectedComparisons.value, ...chartConfig
    }, format, dpi)
  }

  function reset() {
    taskId.value = ''; dfData.value = null; columns.value = []; numericColumns.value = []
    comparisonGroups.value = []; selectedFields.value = []; selectedComparisons.value = []
    allStats.value = null; mainChart.value = ''; individualCharts.value = {}
  }

  return { taskId, dfData, columns, numericColumns, groupColumn, comparisonGroups, uniqueGroups,
    selectedFields, selectedComparisons, allStats, mainChart, individualCharts, fieldCount, loading, chartConfig,
    uploadExcel, fetchSampleData, updateFilter, fetchComparisonGroups, generateChart, downloadChartZip, reset }
})
