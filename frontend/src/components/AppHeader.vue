<template>
  <el-header class="app-header">
    <div class="header-left">
      <h1 class="header-title" @click="$router.push('/')">🧬 斑马鱼分析系统</h1>
      <span class="header-subtitle">Zebrafish Analysis Platform</span>
    </div>
    <div class="header-right">
      <template v-if="authStore.isAuthenticated">
        <span class="welcome-text">欢迎, {{ authStore.user?.username || '用户' }}</span>
        <el-button v-if="authStore.isAdmin" text @click="$router.push('/users')">
          用户管理
        </el-button>
        <el-button type="danger" text @click="authStore.logout()">
          退出
        </el-button>
      </template>
      <template v-else>
        <el-button text @click="$router.push('/login')">登录</el-button>
      </template>
    </div>
  </el-header>
</template>

<script setup>
import { useAuthStore } from '@/stores/auth'
const authStore = useAuthStore()
</script>

<style scoped>
.app-header {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 40px;
  height: 64px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
}
.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.header-title {
  font-size: 22px;
  margin: 0;
  cursor: pointer;
  user-select: none;
}
.header-subtitle {
  font-size: 13px;
  opacity: 0.85;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}
.welcome-text {
  color: rgba(255, 255, 255, 0.9);
  font-size: 14px;
}
.header-right .el-button {
  color: rgba(255, 255, 255, 0.9);
}
.header-right .el-button:hover {
  color: white;
  background: rgba(255, 255, 255, 0.15);
}
</style>
