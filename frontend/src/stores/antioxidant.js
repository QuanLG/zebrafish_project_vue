import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import * as api from '@/api/antioxidant'

export const useAntioxidantStore = defineStore('antioxidant', () => {
  const taskId = ref('')
  const currentStep = ref(1)
  const folders = ref([])
  const groupInfo = ref([])
  const iodResults = ref([])
  const sampleMode = ref('')
  const formValues = reactive({
    exp_id: '',
    exp_client: '',
    exp_project: '',
    sample_name: '',
    sample_id: '',
    sample_status: '',
    sample_num: '',
    sample_date: '',
    test_date: '',
    test_dose: ''
  })
  const editedTypes = ref([])
  const statsResult = ref(null)
  const plotData = ref('')
  const conclusion = ref({ con_txt: '', result_txt: '' })
  const mergedImage = ref('')
  const loading = ref(false)

  async function uploadZip(file) {
    loading.value = true
    try {
      const data = await api.uploadZip(file)
      taskId.value = data.task_id
      folders.value = data.folders
      groupInfo.value = data.group_info
      iodResults.value = data.iod_results
      sampleMode.value = data.sample_mode
      currentStep.value = 2
      return data
    } finally {
      loading.value = false
    }
  }

  async function saveConfig() {
    loading.value = true
    try {
      await api.saveConfig(taskId.value, {
        form_values: { ...formValues },
        edited_df_type: editedTypes.value
      })
      currentStep.value = 3
    } finally {
      loading.value = false
    }
  }

  async function updateFilter(useFlags) {
    return await api.updateFilter(taskId.value, useFlags)
  }

  async function runStatistics(palette = 'default_color') {
    loading.value = true
    try {
      const data = await api.runStatistics(taskId.value, palette)
      statsResult.value = data.stats_df
      plotData.value = data.plot
      conclusion.value = { con_txt: data.con, result_txt: data.result }
      iodResults.value = data.iod_results
      return data
    } finally {
      loading.value = false
    }
  }

  async function saveConclusion() {
    await api.updateConclusion(taskId.value, conclusion.value.con_txt, conclusion.value.result_txt)
    currentStep.value = 4
  }

  async function generateReport() {
    loading.value = true
    try {
      const data = await api.generateReport(taskId.value)
      mergedImage.value = data.merged_image
      return data
    } finally {
      loading.value = false
    }
  }

  async function downloadResults() {
    return await api.downloadResults(taskId.value)
  }

  function reset() {
    taskId.value = ''
    currentStep.value = 1
    folders.value = []
    groupInfo.value = []
    iodResults.value = []
    statsResult.value = null
    plotData.value = ''
    mergedImage.value = ''
  }

  return {
    taskId,
    currentStep,
    folders,
    groupInfo,
    iodResults,
    sampleMode,
    formValues,
    editedTypes,
    statsResult,
    plotData,
    conclusion,
    mergedImage,
    loading,
    uploadZip,
    saveConfig,
    updateFilter,
    runStatistics,
    saveConclusion,
    generateReport,
    downloadResults,
    reset
  }
})
