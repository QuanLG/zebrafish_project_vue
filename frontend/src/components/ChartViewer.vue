<template>
  <div class="chart-viewer">
    <img v-if="src" :src="`data:image/png;base64,${src}`" :alt="alt" style="max-width: 100%;" />
    <el-empty v-else description="暂无图表" />
  </div>
</template>
<script setup>
defineProps({ src: { type: String, default: '' }, alt: { type: String, default: '图表' } })
</script>
<style scoped>
.chart-viewer { background: #fafafa; border-radius: 8px; padding: 16px; text-align: center; overflow-x: auto; }
</style>
