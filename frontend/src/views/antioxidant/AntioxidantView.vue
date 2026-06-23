<template>
  <div class="antioxidant-view">
    <el-button class="back-home-btn" @click="$router.push('/')" type="primary" round size="large">
      <el-icon style="margin-right: 6px;"><ArrowLeft /></el-icon>返回首页
    </el-button>
    <StepWizard :current-step="antioxidantStore.currentStep" />
    <UsageLimit ref="usageLimit" module="antioxidant_report" />

    <!-- Step 1: Upload -->
    <el-card v-if="antioxidantStore.currentStep === 1" class="step-card">
      <template #header><span>步骤 1: 上传数据</span></template>
      <FileUploader
        accept=".zip"
        hint="支持包含iod_results.xlsx的ROS分析结果ZIP压缩包"
        @file-change="handleFileChange"
      />
      <div v-if="currentFile" style="margin-top: 16px; padding: 12px; background: #f0f9ff; border-radius: 8px;">
        <div style="font-weight: 600; margin-bottom: 8px;">已选择文件: {{ currentFile.name }}</div>
      </div>
      <div style="margin-top: 16px; text-align: center;">
        <el-button type="primary" @click="handleUpload" :loading="antioxidantStore.loading" :disabled="!currentFile">
          上传并解析
        </el-button>
      </div>

      <div v-if="antioxidantStore.groupInfo.length > 0" style="margin-top: 24px;">
        <h4 style="margin-bottom: 12px;">检测到的分组:</h4>
        <el-tag v-for="group in antioxidantStore.groupInfo" :key="group.文件夹名" style="margin-right: 8px; margin-bottom: 8px;">
          {{ group.分组名 }} ({{ group.组别 }})
        </el-tag>
      </div>
    </el-card>

    <!-- Step 2: Configuration -->
    <el-card v-if="antioxidantStore.currentStep === 2" class="step-card">
      <template #header><span>步骤 2: 配置报告信息</span></template>

      <el-form ref="configFormRef" :model="antioxidantStore.formValues" :rules="configRules" label-width="120px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="实验编号" prop="exp_id" required>
              <el-input v-model="antioxidantStore.formValues.exp_id" placeholder="请输入实验编号（必填）" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="客户名称" prop="exp_client" required>
              <el-input v-model="antioxidantStore.formValues.exp_client" placeholder="请输入客户名称（必填）" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="项目名称" prop="exp_project" required>
              <el-input v-model="antioxidantStore.formValues.exp_project" placeholder="请输入项目名称（必填）" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="样品名称" prop="sample_name" required>
              <el-input v-model="antioxidantStore.formValues.sample_name" placeholder="请输入样品名称（必填）" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="样品编号">
              <el-input v-model="antioxidantStore.formValues.sample_id" placeholder="请输入样品编号" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="样品状态">
              <el-input v-model="antioxidantStore.formValues.sample_status" placeholder="请输入样品状态" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="样品数量">
              <el-input v-model="antioxidantStore.formValues.sample_num" placeholder="请输入样品数量" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="样品日期">
              <el-date-picker v-model="sampleDate" type="date" placeholder="请选择样品日期" style="width: 100%;" @change="updateDate('sample_date', $event)" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="检测日期">
              <el-date-picker v-model="testDate" type="date" placeholder="请选择检测日期" style="width: 100%;" @change="updateDate('test_date', $event)" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="检测剂量">
              <el-input v-model="antioxidantStore.formValues.test_dose" placeholder="请输入检测剂量" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <div style="margin-top: 24px;">
        <h4 style="margin-bottom: 12px;">分组类型编辑:</h4>
        <el-table :data="antioxidantStore.groupInfo" style="width: 100%" border>
          <el-table-column prop="文件夹名" label="文件夹名" width="200" />
          <el-table-column prop="分组名" label="分组名" width="200">
            <template #default="{ row }">
              <el-input v-model="row.分组名" size="small" />
            </template>
          </el-table-column>
          <el-table-column prop="组别" label="组别">
            <template #default="{ row }">
              <el-select v-model="row.组别" size="small" style="width: 100%;">
                <el-option label="正常对照组" value="正常对照组" />
                <el-option label="模型对照组" value="模型对照组" />
                <el-option label="溶剂对照组" value="溶剂对照组" />
                <el-option label="阳性对照组" value="阳性对照组" />
                <el-option label="实验组" value="实验组" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column prop="样品类型" label="样品类型">
            <template #default="{ row }">
              <el-input v-model="row.样品类型" size="small" />
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div style="margin-top: 16px; display: flex; gap: 12px;">
        <el-button @click="goBack(1)">返回上一步</el-button>
        <el-button type="primary" @click="handleSaveConfig" :loading="antioxidantStore.loading">
          保存并下一步
        </el-button>
      </div>
    </el-card>

    <!-- Step 3: Statistics -->
    <el-card v-if="antioxidantStore.currentStep === 3" class="step-card">
      <template #header><span>步骤 3: 统计分析</span></template>

      <div style="margin-bottom: 20px;">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
          <h4 style="margin: 0;">数据筛选:</h4>
          <div style="display: flex; gap: 8px;">
            <el-button link @click="selectAllRows">全选</el-button>
            <el-button link @click="clearAllRows">清除</el-button>
          </div>
        </div>
        <el-table :data="antioxidantStore.iodResults" style="width: 100%" border max-height="300">
          <el-table-column label="使用" width="60">
            <template #default="{ row, $index }">
              <el-checkbox :model-value="row.use" @change="(val) => handleUseFlagChange($index, val)" />
            </template>
          </el-table-column>
          <el-table-column prop="分组" label="分组" width="150" />
          <el-table-column prop="IOD值" label="IOD值" width="150">
            <template #default="{ row }">{{ row.IOD值?.toFixed(4) }}</template>
          </el-table-column>
          <el-table-column prop="file" label="文件" />
        </el-table>
      </div>

      <el-form label-width="120px" style="margin-bottom: 20px;">
        <el-form-item label="配色方案">
          <el-select v-model="selectedPalette" style="width: 200px;">
            <el-option label="默认配色" value="default_color" />
            <el-option label="Set1" value="Set1" />
            <el-option label="Set2" value="Set2" />
            <el-option label="Tab10" value="tab10" />
            <el-option label="Paired" value="Paired" />
            <el-option label="HUSL" value="husl" />
          </el-select>
        </el-form-item>
      </el-form>

      <div style="margin-bottom: 20px;">
        <el-button type="primary" @click="handleRunStatistics" :loading="antioxidantStore.loading"
          :disabled="usageLimit && !usageLimit.allowed && !authStore.isAuthenticated">
          运行统计分析
        </el-button>
      </div>

      <div v-if="antioxidantStore.plotData" style="margin-bottom: 20px;">
        <h4 style="margin-bottom: 12px;">统计图表:</h4>
        <ChartViewer :src="antioxidantStore.plotData" alt="统计图表" />
      </div>

      <div v-if="antioxidantStore.statsResult" style="margin-bottom: 20px;">
        <h4 style="margin-bottom: 12px;">统计结果:</h4>
        <el-table :data="antioxidantStore.statsResult" stripe border>
          <el-table-column prop="组别" label="组别" width="150" />
          <el-table-column prop="分组名" label="分组名" width="200" />
          <el-table-column prop="斑马鱼体内ROS含量(%)" label="ROS含量(%)" width="200" />
          <el-table-column prop="P值" label="P值" />
        </el-table>
      </div>

      <div v-if="antioxidantStore.conclusion.con_txt" style="margin-top: 24px;">
        <h4 style="margin-bottom: 12px;">结论编辑:</h4>
        <el-form label-width="120px">
          <el-form-item label="结果描述">
            <el-input v-model="antioxidantStore.conclusion.result_txt" type="textarea" :rows="4" />
          </el-form-item>
          <el-form-item label="结论">
            <el-input v-model="antioxidantStore.conclusion.con_txt" type="textarea" :rows="4" />
          </el-form-item>
        </el-form>
      </div>

      <div style="margin-top: 16px; display: flex; gap: 12px;">
        <el-button @click="goBack(2)">返回上一步</el-button>
        <el-button type="primary" @click="handleSaveConclusion" :disabled="!antioxidantStore.conclusion.con_txt">
          保存结论并下一步
        </el-button>
      </div>
    </el-card>

    <!-- Step 4: Generate Report -->
    <el-card v-if="antioxidantStore.currentStep === 4" class="step-card">
      <template #header><span>步骤 4: 生成报告</span></template>

      <div style="margin-bottom: 20px;">
        <el-button type="primary" @click="handleGenerateReport" :loading="antioxidantStore.loading"
          :disabled="usageLimit && !usageLimit.allowed && !authStore.isAuthenticated">
          生成报告
        </el-button>
      </div>

      <div v-if="antioxidantStore.mergedImage" style="margin-bottom: 20px;">
        <h4 style="margin-bottom: 12px;">合并图片:</h4>
        <ChartViewer :src="antioxidantStore.mergedImage" alt="合并图片" />
      </div>

      <el-result v-if="antioxidantStore.mergedImage" icon="success" title="报告生成成功">
        <template #sub-title>Word报告已生成，点击下方按钮下载结果</template>
        <template #extra>
          <el-button type="primary" @click="handleDownload" :loading="downloading">
            下载报告
          </el-button>
        </template>
      </el-result>

      <div style="margin-top: 16px; display: flex; gap: 12px;">
        <el-button @click="goBack(3)">返回上一步</el-button>
        <el-button @click="handleReset">重新开始</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { useAntioxidantStore } from '@/stores/antioxidant'
import { useAuthStore } from '@/stores/auth'
import StepWizard from '@/components/StepWizard.vue'
import UsageLimit from '@/components/UsageLimit.vue'
import FileUploader from '@/components/FileUploader.vue'
import ChartViewer from '@/components/ChartViewer.vue'

const antioxidantStore = useAntioxidantStore()
const authStore = useAuthStore()

const currentFile = ref(null)
const configFormRef = ref(null)
const selectedPalette = ref('default_color')
const sampleDate = ref(null)
const testDate = ref(null)
const downloading = ref(false)
const usageLimit = ref(null)

const configRules = {
  exp_id: [{ required: true, message: '请输入实验编号', trigger: 'blur' }],
  exp_client: [{ required: true, message: '请输入客户名称', trigger: 'blur' }],
  exp_project: [{ required: true, message: '请输入项目名称', trigger: 'blur' }],
  sample_name: [{ required: true, message: '请输入样品名称', trigger: 'blur' }]
}

function handleFileChange(file) {
  currentFile.value = file
}

async function handleUpload() {
  if (!currentFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  try {
    await antioxidantStore.uploadZip(currentFile.value)
    ElMessage.success('上传成功')
  } catch (e) {
    ElMessage.error(e.message || '上传失败')
  }
}

function updateDate(field, date) {
  if (date) {
    antioxidantStore.formValues[field] = new Date(date).toLocaleDateString('zh-CN')
  }
}

async function handleSaveConfig() {
  const valid = await configFormRef.value.validate().catch(() => false)
  if (!valid) return
  antioxidantStore.editedTypes = antioxidantStore.groupInfo
  try {
    await antioxidantStore.saveConfig()
    ElMessage.success('配置保存成功')
  } catch (e) {
    ElMessage.error(e.message || '保存失败')
  }
}

async function handleUseFlagChange(index, val) {
  antioxidantStore.iodResults[index].use = val
  const useFlags = {}
  antioxidantStore.iodResults.forEach((row, i) => {
    useFlags[i] = row.use !== false
  })
  try {
    await antioxidantStore.updateFilter(useFlags)
  } catch (e) {
    antioxidantStore.iodResults[index].use = !val // 回滚
    ElMessage.error(e.message || '更新筛选失败')
  }
}

async function selectAllRows() {
  antioxidantStore.iodResults.forEach(row => { row.use = true })
  const useFlags = {}
  antioxidantStore.iodResults.forEach((row, i) => { useFlags[i] = true })
  try {
    await antioxidantStore.updateFilter(useFlags)
  } catch (e) {
    ElMessage.error(e.message || '更新筛选失败')
  }
}

async function clearAllRows() {
  antioxidantStore.iodResults.forEach(row => { row.use = false })
  const useFlags = {}
  antioxidantStore.iodResults.forEach((row, i) => { useFlags[i] = false })
  try {
    await antioxidantStore.updateFilter(useFlags)
  } catch (e) {
    ElMessage.error(e.message || '更新筛选失败')
  }
}

async function handleRunStatistics() {
  try {
    await antioxidantStore.runStatistics(selectedPalette.value)
    ElMessage.success('统计分析完成')
  } catch (e) {
    ElMessage.error(e.message || '统计分析失败')
  }
}

async function handleSaveConclusion() {
  try {
    await antioxidantStore.saveConclusion()
    ElMessage.success('结论保存成功')
  } catch (e) {
    ElMessage.error(e.message || '保存失败')
  }
}

async function handleGenerateReport() {
  try {
    await antioxidantStore.generateReport()
    ElMessage.success('报告生成成功')
  } catch (e) {
    ElMessage.error(e.message || '生成报告失败')
  }
}

async function handleDownload() {
  downloading.value = true
  try {
    const data = await antioxidantStore.downloadResults()
    const binaryString = atob(data.data)
    const bytes = new Uint8Array(binaryString.length)
    for (let i = 0; i < binaryString.length; i++) {
      bytes[i] = binaryString.charCodeAt(i)
    }
    const blob = new Blob([bytes], { type: 'application/zip' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = data.filename || `antioxidant_results_${Date.now()}.zip`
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

function goBack(step) {
  antioxidantStore.currentStep = step
}

function handleReset() {
  antioxidantStore.reset()
  currentFile.value = null
  selectedRows.value = []
}
</script>

<style scoped>
.antioxidant-view {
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

.step-card {
  margin-bottom: 20px;
}
</style>
