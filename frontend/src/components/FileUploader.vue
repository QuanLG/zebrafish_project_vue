<template>
  <el-upload
    drag
    :auto-upload="false"
    :on-change="handleChange"
    :accept="accept"
    :limit="1"
    class="file-uploader"
  >
    <div class="upload-content">
      <div class="upload-icon">📦</div>
      <div class="upload-text">点击或拖拽上传文件</div>
      <div class="upload-hint">{{ hint }}</div>
    </div>
  </el-upload>
</template>

<script setup>
const props = defineProps({
  accept: {
    type: String,
    default: '.zip'
  },
  hint: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['file-change'])

function handleChange(file) {
  emit('file-change', file.raw)
}
</script>

<style scoped>
.file-uploader {
  width: 100%;
}

.upload-content {
  padding: 20px;
  text-align: center;
}

.upload-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.upload-text {
  font-size: 16px;
  color: #606266;
  margin-bottom: 8px;
}

.upload-hint {
  font-size: 13px;
  color: #909399;
}
</style>
