<template>
  <div class="user-manage-page">
    <template v-if="authStore.isAdmin">
      <el-card>
        <template #header><h2>用户管理</h2></template>
        <div class="filter-bar">
          <el-radio-group v-model="statusFilter" @change="loadUsers">
            <el-radio-button value="all">全部</el-radio-button>
            <el-radio-button value="pending">待审核</el-radio-button>
            <el-radio-button value="active">已激活</el-radio-button>
            <el-radio-button value="inactive">未激活</el-radio-button>
            <el-radio-button value="suspended">已停用</el-radio-button>
          </el-radio-group>
        </div>
        <el-table :data="users" v-loading="loading" stripe style="margin-top: 16px;">
          <el-table-column prop="username" label="用户名" min-width="120" />
          <el-table-column prop="email" label="邮箱" min-width="180" />
          <el-table-column prop="real_name" label="姓名" min-width="100" />
          <el-table-column prop="role_display" label="角色" width="100" />
          <el-table-column prop="status_display" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_display }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="date_joined" label="注册时间" min-width="160" />
          <el-table-column label="操作" width="280" fixed="right">
            <template #default="{ row }">
              <el-button v-if="row.status === 'pending'" type="success" size="small" @click="updateStatus(row.id, 'active')">激活</el-button>
              <el-button v-if="row.status === 'active'" type="warning" size="small" @click="updateStatus(row.id, 'suspended')">停用</el-button>
              <el-button v-if="row.status === 'suspended'" type="primary" size="small" @click="updateStatus(row.id, 'active')">启用</el-button>
              <el-button type="info" size="small" @click="openEditDialog(row)">编辑</el-button>
              <el-popconfirm title="确定删除该用户？" @confirm="handleDelete(row.id)">
                <template #reference>
                  <el-button type="danger" size="small">删除</el-button>
                </template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination v-if="total > pageSize" v-model:current-page="currentPage" :page-size="pageSize" :total="total" layout="prev, pager, next, total" @current-change="loadUsers" style="margin-top: 16px; justify-content: center;" />
      </el-card>

      <el-card style="margin-top: 20px;">
        <template #header><h3>登录日志</h3></template>
        <el-table :data="loginLogs" v-loading="logsLoading" stripe>
          <el-table-column prop="username" label="用户名" width="120" />
          <el-table-column prop="ip_address" label="IP地址" width="140" />
          <el-table-column prop="status_display" label="状态" width="80" />
          <el-table-column prop="created_at" label="登录时间" min-width="160" />
        </el-table>
      </el-card>

      <el-dialog v-model="editDialogVisible" title="编辑用户" width="500px">
        <el-form :model="editForm" label-position="top">
          <el-form-item label="邮箱"><el-input v-model="editForm.email" /></el-form-item>
          <el-form-item label="角色">
            <el-select v-model="editForm.role" style="width: 100%">
              <el-option label="系统管理员" value="admin" />
              <el-option label="研究人员" value="researcher" />
              <el-option label="实验操作员" value="operator" />
              <el-option label="只读用户" value="viewer" />
            </el-select>
          </el-form-item>
          <el-form-item label="部门"><el-input v-model="editForm.department" /></el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="editDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="saveEdit">保存</el-button>
        </template>
      </el-dialog>
    </template>

    <template v-else>
      <el-card>
        <template #header><h2>个人信息</h2></template>
        <el-descriptions :column="2" border v-if="authStore.user">
          <el-descriptions-item label="用户名">{{ authStore.user.username }}</el-descriptions-item>
          <el-descriptions-item label="邮箱">{{ authStore.user.email }}</el-descriptions-item>
          <el-descriptions-item label="角色">{{ authStore.user.role_display }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ authStore.user.status_display }}</el-descriptions-item>
          <el-descriptions-item label="手机">{{ authStore.user.phone || '-' }}</el-descriptions-item>
          <el-descriptions-item label="部门">{{ authStore.user.department || '-' }}</el-descriptions-item>
          <el-descriptions-item label="注册时间" :span="2">{{ authStore.user.date_joined }}</el-descriptions-item>
        </el-descriptions>
      </el-card>

      <el-card style="margin-top: 20px;">
        <template #header><h3>修改密码</h3></template>
        <el-form ref="pwdFormRef" :model="pwdForm" :rules="pwdRules" label-position="top" style="max-width: 400px;" @submit.prevent="handleChangePassword">
          <el-form-item label="当前密码" prop="old_password">
            <el-input v-model="pwdForm.old_password" type="password" show-password />
          </el-form-item>
          <el-form-item label="新密码" prop="new_password">
            <el-input v-model="pwdForm.new_password" type="password" show-password />
          </el-form-item>
          <el-form-item label="确认新密码" prop="new_password_confirm">
            <el-input v-model="pwdForm.new_password_confirm" type="password" show-password />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" native-type="submit" :loading="pwdLoading">{{ pwdLoading ? '修改中...' : '修改密码' }}</el-button>
          </el-form-item>
        </el-form>
      </el-card>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { getUsers, updateUser, deleteUser, getLoginLogs } from '@/api/user'
import { changePassword } from '@/api/auth'

const authStore = useAuthStore()

const users = ref([])
const loading = ref(false)
const statusFilter = ref('all')
const currentPage = ref(1)
const total = ref(0)
const pageSize = 20

const loginLogs = ref([])
const logsLoading = ref(false)

const editDialogVisible = ref(false)
const editingUserId = ref(null)
const editForm = reactive({ email: '', role: '', department: '' })

const pwdFormRef = ref(null)
const pwdLoading = ref(false)
const pwdForm = reactive({ old_password: '', new_password: '', new_password_confirm: '' })

const pwdRules = {
  old_password: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  new_password: [{ required: true, message: '请输入新密码', trigger: 'blur' }, { min: 8, message: '密码至少8位', trigger: 'blur' }],
  new_password_confirm: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    { validator: (rule, value, callback) => { if (value !== pwdForm.new_password) callback(new Error('两次输入不一致')); else callback() }, trigger: 'blur' }
  ]
}

function statusTagType(status) {
  return { active: 'success', pending: 'warning', inactive: 'info', suspended: 'danger' }[status] || 'info'
}

async function loadUsers() {
  loading.value = true
  try {
    const params = { page: currentPage.value }
    if (statusFilter.value !== 'all') params.status = statusFilter.value
    const data = await getUsers(params)
    users.value = data.results
    total.value = data.count
  } catch (e) { ElMessage.error(e.message) } finally { loading.value = false }
}

async function loadLoginLogsData() {
  logsLoading.value = true
  try { const data = await getLoginLogs({ page: 1, page_size: 20 }); loginLogs.value = data.results } catch (e) {} finally { logsLoading.value = false }
}

async function updateStatus(userId, status) {
  try { await updateUser(userId, { status }); ElMessage.success('状态更新成功'); loadUsers() } catch (e) { ElMessage.error(e.message) }
}

function openEditDialog(row) {
  editingUserId.value = row.id
  editForm.email = row.email
  editForm.role = row.role
  editForm.department = row.department || ''
  editDialogVisible.value = true
}

async function saveEdit() {
  try { await updateUser(editingUserId.value, { ...editForm }); ElMessage.success('用户信息更新成功'); editDialogVisible.value = false; loadUsers() } catch (e) { ElMessage.error(e.message) }
}

async function handleDelete(userId) {
  try { await deleteUser(userId); ElMessage.success('用户已删除'); loadUsers() } catch (e) { ElMessage.error(e.message) }
}

async function handleChangePassword() {
  const valid = await pwdFormRef.value.validate().catch(() => false)
  if (!valid) return
  pwdLoading.value = true
  try { await changePassword({ ...pwdForm }); ElMessage.success('密码修改成功，请重新登录'); authStore.logout() } catch (e) { ElMessage.error(e.message) } finally { pwdLoading.value = false }
}

onMounted(() => { if (authStore.isAdmin) { loadUsers(); loadLoginLogsData() } })
</script>

<style scoped>
.user-manage-page { max-width: 1200px; margin: 0 auto; }
.filter-bar { display: flex; gap: 12px; align-items: center; }
</style>
