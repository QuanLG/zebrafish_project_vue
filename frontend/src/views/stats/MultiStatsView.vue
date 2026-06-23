<template>
  <div class="multi-stats-view">
    <el-button class="back-home-btn" @click="$router.push('/')" type="primary" round size="large">
      <el-icon style="margin-right: 6px;"><ArrowLeft /></el-icon>返回首页
    </el-button>
    <UsageLimit ref="usageLimit" module="multi_stats" />

    <el-card v-if="!statsStore.taskId" class="upload-card">
      <template #header><span>上传数据</span></template>
      <el-upload
        drag
        action="#"
        :auto-upload="false"
        :on-change="handleFileChange"
        :limit="1"
        accept=".xlsx,.xls"
      >
        <el-icon class="el-icon--upload"><upload-filled /></el-icon>
        <div class="el-upload__text">
          将文件拖到此处，或<em>点击上传</em>
        </div>
        <template #tip>
          <div class="el-upload__tip">
          仅支持 .xlsx/.xls 文件
          </div>
        </template>
      </el-upload>
      <div style="margin-top: 16px; text-align: center;">
        <el-button type="primary" @click="handleUpload" :loading="statsStore.loading">
          上传文件
        </el-button>
      </div>
    </el-card>

    <el-card v-if="statsStore.taskId" class="sample-edit-card">
      <template #header><span>样本编辑</span></template>
      <el-table :data="sampleData" stripe size="small">
        <el-table-column label="使用" width="60">
          <template #default="scope">
            <el-checkbox v-model="scope.row.use_flag" @change="handleUseFlagChange" />
          </template>
        </el-table-column>
        <el-table-column v-for="col in displayColumns" :key="col" :prop="col" :label="col" />
      </el-table>
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="totalCount"
        layout="prev, pager, next"
        @current-change="loadSampleData"
        style="margin-top: 16px; justify-content: center;"
      />
    </el-card>

    <el-card v-if="statsStore.taskId" class="field-selection-card">
      <template #header><span>字段选择</span></template>
      <el-form label-width="120px">
        <el-form-item label="分组列">
          <el-select v-model="statsStore.groupColumn" placeholder="请选择分组列" @change="handleGroupColumnChange" style="width: 100%;">
            <el-option v-for="col in statsStore.columns" :key="col" :label="col" :value="col" />
          </el-select>
        </el-form-item>
        <el-form-item label="比较组">
          <el-checkbox-group v-model="statsStore.selectedComparisons">
            <div style="display: flex; flex-wrap: wrap; gap: 8px;">
              <el-checkbox v-for="group in statsStore.comparisonGroups" :key="group" :label="group" />
            </div>
            <div style="margin-top: 8px;">
              <el-button link @click="selectAllComparisons">全选</el-button>
              <el-button link @click="clearAllComparisons">清除</el-button>
            </div>
          </el-checkbox-group>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card v-if="statsStore.taskId" class="test-method-card">
      <template #header><span>检验方法</span></template>
      <el-radio-group v-model="statsStore.chartConfig.test_method">
        <el-radio label="T检验 (ttest_ind)">T检验 (ttest_ind)</el-radio>
        <el-radio label="秩和检验 (ranksums)">秩和检验 (ranksums)</el-radio>
      </el-radio-group>
    </el-card>

    <el-card v-if="statsStore.taskId" class="analysis-fields-card">
      <template #header><span>分析字段</span></template>
      <el-checkbox-group v-model="statsStore.selectedFields">
        <div style="display: flex; flex-wrap: wrap; gap: 8px;">
          <el-checkbox v-for="field in statsStore.numericColumns" :key="field" :label="field" />
        </div>
        <div style="margin-top: 8px;">
          <el-button link @click="selectAllFields">全选</el-button>
          <el-button link @click="clearAllFields">清除</el-button>
        </div>
      </el-checkbox-group>
    </el-card>

    <el-card v-if="statsStore.taskId" class="chart-style-card">
      <template #header><span>图表样式</span></template>
      <el-form label-width="120px">
        <el-form-item label="调色板">
          <el-select v-model="statsStore.chartConfig.selected_palette" style="width: 100%;">
            <el-option v-for="palette in PALETTES" :key="palette" :label="palette" :value="palette" />
          </el-select>
        </el-form-item>
        <el-form-item label="图表类型">
          <el-select v-model="statsStore.chartConfig.chart_type" style="width: 100%;">
            <el-option label="柱状图" value="柱状图" />
            <el-option label="折线图" value="折线图" />
            <el-option label="散点图" value="散点图" />
          </el-select>
        </el-form-item>
        <el-form-item label="单图宽度">
          <el-slider v-model="statsStore.chartConfig.fig_width" :min="3" :max="15" :step="0.5" />
        </el-form-item>
        <el-form-item label="单图高度">
          <el-slider v-model="statsStore.chartConfig.fig_height" :min="3" :max="15" :step="0.5" />
        </el-form-item>
        <el-form-item label="组间距">
          <el-slider v-model="statsStore.chartConfig.group_spacing" :min="0.5" :max="2.0" :step="0.1" />
        </el-form-item>
        <el-form-item label="柱子宽度">
          <el-slider v-model="statsStore.chartConfig.bar_width" :min="0.3" :max="1.0" :step="0.05" />
        </el-form-item>
        <el-form-item label="线宽">
          <el-slider v-model="statsStore.chartConfig.line_width" :min="1.0" :max="5.0" :step="0.1" />
        </el-form-item>
        <el-form-item label="透明度">
          <el-slider v-model="statsStore.chartConfig.low_alpha" :min="0" :max="1.0" :step="0.1" />
        </el-form-item>
        <el-form-item label="点大小">
          <el-slider v-model="statsStore.chartConfig.point_size" :min="5" :max="50" :step="5" />
        </el-form-item>
        <el-form-item label="标题">
          <el-switch v-model="statsStore.chartConfig.show_title" />
        </el-form-item>
        <el-form-item label="图例">
          <el-switch v-model="statsStore.chartConfig.show_legend" />
        </el-form-item>
        <el-form-item label="网格">
          <el-switch v-model="statsStore.chartConfig.show_grid" />
        </el-form-item>
      </el-form>
    </el-card>

    <el-card v-if="statsStore.taskId" class="generate-card">
      <el-button type="primary" @click="handleGenerate" :loading="statsStore.loading"
        :disabled="usageLimit && !usageLimit.allowed && !authStore.isAuthenticated">
        生成图表
      </el-button>
    </el-card>

    <el-card v-if="statsStore.fieldCount" class="chart-gallery-card">
      <template #header><span>图表库</span></template>
      <el-tabs v-model="activeTab">
        <el-tab-pane v-for="(chart, field) in statsStore.individualCharts" :key="field" :label="field" :name="field">
          <ChartViewer :src="chart" :alt="field" />
          <StatsTable v-if="statsStore.allStats && statsStore.allStats[field]" :field-stats="statsStore.allStats[field]" />
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <el-card v-if="statsStore.fieldCount" class="download-card">
      <template #header><span>下载</span></template>
      <el-radio-group v-model="downloadFormat">
        <el-radio label="png">PNG</el-radio>
        <el-radio label="pdf">PDF</el-radio>
        <el-radio label="svg">SVG</el-radio>
      </el-radio-group>
      <div style="margin-top: 16px;">
        <el-button type="primary" @click="handleDownload" :loading="downloading">
          下载图表
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled, ArrowLeft } from '@element-plus/icons-vue'
import { useStatsStore } from '@/stores/stats'
import { useAuthStore } from '@/stores/auth'
import UsageLimit from '@/components/UsageLimit.vue'
import ChartViewer from '@/components/ChartViewer.vue'
import StatsTable from '@/components/StatsTable.vue'

const statsStore = useStatsStore()
const authStore = useAuthStore()

const PALETTES = ['default_color','gray_black','Set1','Set2','Set3','deep','muted','pastel','bright','colorblind','tab10','Paired','husl','Spectral','coolwarm','RdBu','viridis','plasma']

const currentFile = ref(null)
const sampleData = ref([])
const currentPage = ref(1)
const pageSize = ref(10)
const totalCount = ref(0)
const displayColumns = ref([])
const activeTab = ref('')
const downloadFormat = ref('png')
const downloading = ref(false)
const usageLimit = ref(null)

async function handleFileChange(file) {
  currentFile.value = file.raw
}

async function handleUpload() {
  if (!currentFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  try {
    await statsStore.uploadExcel(currentFile.value)
    ElMessage.success('上传成功')
    await loadSampleData(1)
  } catch (e) {
    ElMessage.error(e.message || '上传失败')
  }
}

async function loadSampleData(page) {
  currentPage.value = page
  try {
    const data = await statsStore.fetchSampleData(page, pageSize.value)
    const startIdx = (data.current_page - 1) * data.page_size
    sampleData.value = data.data.map((row, i) => ({ ...row, _idx: startIdx + i, use_flag: data.use_flags[i] === 1 }))
    totalCount.value = data.total_items
    if (data.data.length > 0) {
      displayColumns.value = Object.keys(data.data[0]).filter(k => k !== 'use_flag' && k !== 'index' && k !== 'id' && k !== '_idx')
    }
  } catch (e) {
    ElMessage.error(e.message || '加载样本数据失败')
  }
}

async function handleUseFlagChange() {
  const useFlags = {}
  sampleData.value.forEach(row => {
    useFlags[row._idx] = row.use_flag
  })
  try {
    await statsStore.updateFilter(useFlags)
  } catch (e) {
    ElMessage.error(e.message || '更新筛选失败')
  }
}

async function handleGroupColumnChange(col) {
  try {
    await statsStore.fetchComparisonGroups(col)
  } catch (e) {
    ElMessage.error(e.message || '获取比较组失败')
  }
}

function selectAllComparisons() {
  statsStore.selectedComparisons = [...statsStore.comparisonGroups]
}

function clearAllComparisons() {
  statsStore.selectedComparisons = []
}

function selectAllFields() {
  statsStore.selectedFields = [...statsStore.numericColumns]
}

function clearAllFields() {
  statsStore.selectedFields = []
}

async function handleGenerate() {
  if (!statsStore.groupColumn) {
    ElMessage.warning('请选择分组列')
    return
  }
  if (statsStore.selectedComparisons.length === 0) {
    ElMessage.warning('请选择比较组')
    return
  }
  if (statsStore.selectedFields.length === 0) {
    ElMessage.warning('请选择分析字段')
    return
  }
  try {
    await statsStore.generateChart()
    if (statsStore.selectedFields.length > 0) {
      activeTab.value = statsStore.selectedFields[0]
    }
    ElMessage.success('生成成功')
  } catch (e) {
    ElMessage.error(e.message || '生成失败')
  }
}

async function handleDownload() {
  downloading.value = true
  try {
    const data = await statsStore.downloadChartZip(downloadFormat.value)
    const binaryString = atob(data.data)
    const bytes = new Uint8Array(binaryString.length)
    for (let i = 0; i < binaryString.length; i++) {
      bytes[i] = binaryString.charCodeAt(i)
    }
    const blob = new Blob([bytes], { type: 'application/zip' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `charts_${Date.now()}.zip`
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
.multi-stats-view {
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
.sample-edit-card,
.field-selection-card,
.test-method-card,
.analysis-fields-card,
.chart-style-card,
.generate-card,
.chart-gallery-card,
.download-card {
  margin-bottom: 20px;
}
</style>
