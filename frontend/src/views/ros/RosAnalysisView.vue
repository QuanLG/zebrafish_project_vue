<template>
  <div class="ros-analysis-view">
    <el-button class="back-home-btn" @click="$router.push('/')" type="primary" round size="large">
      <el-icon style="margin-right: 6px;"><ArrowLeft /></el-icon>返回首页
    </el-button>
    <UsageLimit ref="usageLimit" module="ros_iod" />

    <el-card v-if="!rosStore.taskId" class="upload-card">
      <template #header><span>上传数据</span></template>
      <FileUploader
        accept=".zip"
        hint="支持包含荧光视频(.mp4)的ZIP压缩包"
        @file-change="handleFileChange"
      />
      <div style="margin-top: 16px; text-align: center;">
        <el-button type="primary" @click="handleUpload" :loading="rosStore.loading">
          上传文件
        </el-button>
      </div>
    </el-card>

    <el-card v-if="rosStore.folders.length > 0" class="folder-selection-card">
      <template #header><span>选择文件夹</span></template>
      <el-radio-group v-model="rosStore.selectedFolder">
        <div style="display: flex; flex-direction: column; gap: 8px;">
          <el-radio v-for="folder in rosStore.folders" :key="folder" :label="folder">
            {{ folder }}
          </el-radio>
        </div>
      </el-radio-group>
      <div style="margin-top: 16px;">
        <el-button type="primary" @click="handleSelectFolder" :disabled="!rosStore.selectedFolder">
          确认选择
        </el-button>
      </div>
    </el-card>

    <el-card v-if="rosStore.videos.length > 0" class="video-selection-card">
      <template #header><span>选择视频</span></template>
      <el-radio-group v-model="rosStore.selectedVideo">
        <div style="display: flex; flex-direction: column; gap: 8px; max-height: 300px; overflow-y: auto;">
          <el-radio v-for="video in rosStore.videos" :key="video" :label="video">
            {{ video.split('/').pop() }}
          </el-radio>
        </div>
      </el-radio-group>
      <el-form style="margin-top: 16px;">
        <el-form-item label="阈值">
          <el-input-number v-model="rosStore.threshold" :min="0.01" :max="1.0" :step="0.01" />
        </el-form-item>
      </el-form>
      <div style="margin-top: 8px;">
        <el-button type="primary" @click="handleAnalyzeSingle" :loading="rosStore.loading" :disabled="!rosStore.selectedVideo">
          开始分析
        </el-button>
      </div>
    </el-card>

    <el-card v-if="rosStore.analysisResult" class="single-result-card">
      <template #header><span>分析结果</span></template>
      <el-descriptions :column="1" border>
        <el-descriptions-item label="总帧数">
          {{ rosStore.analysisResult.video_info?.total_frames }}
        </el-descriptions-item>
        <el-descriptions-item label="帧率">
          {{ rosStore.analysisResult.video_info?.fps }} fps
        </el-descriptions-item>
        <el-descriptions-item label="时长">
          {{ rosStore.analysisResult.video_info?.duration }} s
        </el-descriptions-item>
        <el-descriptions-item label="分析帧">
          {{ rosStore.analysisResult.analysis_frame }}
        </el-descriptions-item>
        <el-descriptions-item label="阈值">
          {{ rosStore.analysisResult.threshold }}
        </el-descriptions-item>
      </el-descriptions>
      <div style="margin-top: 16px;">
        <ChartViewer :src="rosStore.analysisResult.main_chart" alt="分析图表" />
      </div>
    </el-card>

    <el-card v-if="rosStore.analysisResult" class="batch-analysis-card">
      <template #header><span>批量分析</span></template>
      <el-form label-width="80px">
        <el-form-item label="阈值">
          <el-input-number v-model="rosStore.threshold" :min="0.01" :max="1.0" :step="0.01" />
        </el-form-item>
      </el-form>
      <el-button type="success" @click="handleAnalyzeBatch" :loading="rosStore.loading"
        :disabled="usageLimit && !usageLimit.allowed && !authStore.isAuthenticated">
        开始批量分析
      </el-button>
    </el-card>

    <el-card v-if="rosStore.loading && rosStore.batchProgress > 0" class="batch-progress-card">
      <template #header><span>处理进度</span></template>
      <el-progress :percentage="rosStore.batchProgress" :status="rosStore.batchProgress === 100 ? 'success' : undefined" />
    </el-card>

    <el-card v-if="rosStore.batchResult" class="batch-result-card">
      <template #header><span>批量分析结果</span></template>
      <el-row :gutter="20">
        <el-col :span="8">
          <el-statistic title="总视频数" :value="rosStore.batchResult.total_videos" />
        </el-col>
        <el-col :span="8">
          <el-statistic title="完成文件夹" :value="rosStore.batchResult.completed_folders" />
        </el-col>
        <el-col :span="8">
          <el-statistic title="成功数量" :value="rosStore.batchResult.success_count" />
        </el-col>
      </el-row>
      <div style="margin-top: 16px;">
        <el-button type="primary" @click="handleDownloadResults" :loading="downloading">
          下载结果
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { useRosStore } from '@/stores/ros'
import { useAuthStore } from '@/stores/auth'
import UsageLimit from '@/components/UsageLimit.vue'
import FileUploader from '@/components/FileUploader.vue'
import ChartViewer from '@/components/ChartViewer.vue'

const rosStore = useRosStore()
const authStore = useAuthStore()

const currentFile = ref(null)
const downloading = ref(false)
const usageLimit = ref(null)

function handleFileChange(file) {
  currentFile.value = file
}

async function handleUpload() {
  if (!currentFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  try {
    await rosStore.uploadZip(currentFile.value)
    ElMessage.success('上传成功')
  } catch (e) {
    ElMessage.error(e.message || '上传失败')
  }
}

async function handleSelectFolder() {
  if (!rosStore.selectedFolder) {
    ElMessage.warning('请先选择文件夹')
    return
  }
  try {
    await rosStore.selectFolder(rosStore.selectedFolder)
    ElMessage.success('文件夹已选择')
  } catch (e) {
    ElMessage.error(e.message || '选择文件夹失败')
  }
}

async function handleAnalyzeSingle() {
  if (!rosStore.selectedVideo) {
    ElMessage.warning('请先选择视频')
    return
  }
  try {
    await rosStore.analyzeSingle()
    ElMessage.success('分析成功')
  } catch (e) {
    ElMessage.error(e.message || '分析失败')
  }
}

async function handleAnalyzeBatch() {
  try {
    await rosStore.analyzeBatch()
    ElMessage.success('批量分析完成')
  } catch (e) {
    ElMessage.error(e.message || '批量分析失败')
  }
}

async function handleDownloadResults() {
  downloading.value = true
  try {
    const data = await rosStore.downloadResults()
    const binaryString = atob(data.data)
    const bytes = new Uint8Array(binaryString.length)
    for (let i = 0; i < binaryString.length; i++) {
      bytes[i] = binaryString.charCodeAt(i)
    }
    const blob = new Blob([bytes], { type: 'application/zip' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = data.filename || `ros_iod_results_${Date.now()}.zip`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    ElMessage.success('下载成功')
  } catch (e) {
    ElMessage.error(e.message || '下载失败')
  } finally {
    downloading.value = false
  }
}
</script>

<style scoped>
.ros-analysis-view {
  padding: 20px;
  position: relative;
}

.back-home-btn {
  position: fixed;
  right: 32px;
  top: 50%;
  transform: translateY(-50%);
  z-index: 1000;
  font-size: 16px;
  box-shadow: 0 4px 16px rgba(102, 126, 234, 0.35);
}

.upload-card,
.folder-selection-card,
.video-selection-card,
.single-result-card,
.batch-analysis-card,
.batch-progress-card,
.batch-result-card {
  margin-bottom: 20px;
}
</style>
