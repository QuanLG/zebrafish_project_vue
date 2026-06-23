<template>
  <el-steps :active="currentStep - 1" finish-status="success" align-center style="margin-bottom: 24px;">
    <el-step v-for="step in steps" :key="step.num" :title="step.title" :description="step.desc" />
  </el-steps>
</template>

<script setup>
defineProps({
  currentStep: {
    type: Number,
    required: true
  }
})

const steps = [
  { num: 1, title: '上传数据', desc: '上传ROS分析结果ZIP' },
  { num: 2, title: '配置信息', desc: '填写报告基本信息' },
  { num: 3, title: '统计分析', desc: '运行统计并编辑结论' },
  { num: 4, title: '生成报告', desc: '合并图片生成Word报告' }
]
</script>
