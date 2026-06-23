import { defineStore } from 'pinia'
import { ref } from 'vue'
import * as api from '@/api/ros'

export const useRosStore = defineStore('ros', () => {
    const taskId = ref('')
    const folders = ref([])
    const selectedFolder = ref('')
    const videos = ref([])
    const selectedVideo = ref('')
    const threshold = ref(0.07)
    const analysisResult = ref(null)
    const batchResult = ref(null)
    const loading = ref(false)
    const batchProgress = ref(0)

    async function uploadZip(file) {
        loading.value = true
        try {
            const data = await api.uploadZip(file)
            taskId.value = data.task_id
            folders.value = data.folders
            return data
        } finally {
            loading.value = false
        }
    }

    async function selectFolder(folder) {
        selectedFolder.value = folder
        const data = await api.selectFolder(taskId.value, [folder])
        videos.value = data.all_videos || []
        return data
    }

    async function analyzeSingle() {
        loading.value = true
        try {
            const data = await api.analyzeSingle(taskId.value, selectedVideo.value, threshold.value)
            analysisResult.value = data
            return data
        } finally {
            loading.value = false
        }
    }

    async function analyzeBatch() {
        loading.value = true
        batchProgress.value = 10
        try {
            const data = await api.analyzeBatch(taskId.value, threshold.value)
            batchProgress.value = 100
            batchResult.value = data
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
        folders.value = []
        selectedFolder.value = ''
        videos.value = []
        selectedVideo.value = ''
        analysisResult.value = null
        batchResult.value = null
        batchProgress.value = 0
    }

    return {
        taskId,
        folders,
        selectedFolder,
        videos,
        selectedVideo,
        threshold,
        analysisResult,
        batchResult,
        loading,
        batchProgress,
        uploadZip,
        selectFolder,
        analyzeSingle,
        analyzeBatch,
        downloadResults,
        reset
    }
})
