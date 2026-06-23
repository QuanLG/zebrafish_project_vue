<template>
  <div class="home-page">
    <div class="hero-section">
      <h1>🧬 斑马鱼分析系统</h1>
      <p>Zebrafish Analysis Platform — 实验数据综合分析平台</p>
    </div>
    <el-row :gutter="24" class="tool-cards">
      <el-col :xs="24" :sm="12" :md="8" v-for="tool in tools" :key="tool.path">
        <el-card class="tool-card" shadow="hover" @click="$router.push(tool.path)">
          <div class="tool-icon">{{ tool.icon }}</div>
          <h3>{{ tool.title }}</h3>
          <p>{{ tool.desc }}</p>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
const tools = [
  { icon: '📊', title: '多指标统计作图', desc: '上传 Excel 数据，自动进行统计检验并生成可视化图表', path: '/stats' },
  { icon: '⚡', title: 'ROS IOD 分析', desc: '上传荧光视频 ZIP，自动计算 IOD 值并生成分析结果', path: '/ros' },
  { icon: '🧪', title: '抗氧化报告', desc: '从 ROS 视频处理结果生成专业抗氧化实验报告', path: '/antioxidant' }
]
</script>

<style scoped>
.home-page { max-width: 1000px; margin: 0 auto; }
.hero-section { text-align: center; padding: 48px 0 36px; }
.hero-section h1 { font-size: 36px; color: #667eea; margin-bottom: 8px; }
.hero-section p { color: #999; font-size: 16px; }
.tool-cards { margin-top: 24px; }
.tool-card { cursor: pointer; text-align: center; transition: transform 0.2s, box-shadow 0.2s; min-height: 200px; display: flex; flex-direction: column; justify-content: center; align-items: center; }
.tool-card:hover { transform: translateY(-4px); }
.tool-icon { font-size: 48px; margin-bottom: 12px; }
.tool-card h3 { color: #333; margin-bottom: 8px; }
.tool-card p { color: #999; font-size: 14px; }
</style>
