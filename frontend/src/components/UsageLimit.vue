<template>
  <div v-if="message">
    <el-alert :title="message" :type="alertType" show-icon :closable="false" style="margin-bottom: 16px;">
      <template v-if="!allowed && !isAuthenticated">
        <router-link to="/login" style="color: #667eea; font-weight: bold;">点击登录</router-link> 后可不限次数使用
      </template>
    </el-alert>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { checkUsage } from '@/api/usage'
import { useAuthStore } from '@/stores/auth'

const props = defineProps({ module: { type: String, required: true } })
const authStore = useAuthStore()
const allowed = ref(true)
const remaining = ref(-1)
const message = ref('')
const isAuthenticated = computed(() => authStore.isAuthenticated)
const alertType = computed(() => {
  if (isAuthenticated.value) return 'success'
  if (!allowed.value) return 'warning'
  return 'info'
})

onMounted(async () => {
  try { const data = await checkUsage(props.module); allowed.value = data.allowed; remaining.value = data.remaining; message.value = data.message } catch {}
})

defineExpose({ allowed })
</script>
