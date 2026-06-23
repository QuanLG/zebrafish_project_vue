<template>
  <el-container class="main-layout">
    <AppHeader />
    <el-main class="main-content">
      <router-view />
    </el-main>
    <el-footer class="app-footer">
      <p>斑马鱼分析系统 &copy; 2026</p>
    </el-footer>
  </el-container>
</template>

<script setup>
import AppHeader from '@/components/AppHeader.vue'
</script>

<style scoped>
.main-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.main-content {
  max-width: 1400px;
  width: 100%;
  margin: 24px auto;
  padding: 0 20px;
  flex: 1;
}
.app-footer {
  text-align: center;
  color: #999;
  font-size: 12px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
