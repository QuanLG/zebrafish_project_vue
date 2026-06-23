import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/auth/LoginView.vue'),
    meta: { guest: true }
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/auth/RegisterView.vue'),
    meta: { guest: true }
  },
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    children: [
      {
        path: '',
        name: 'Home',
        component: () => import('@/views/home/HomeView.vue')
      },
      {
        path: 'ros',
        name: 'RosAnalysis',
        component: () => import('@/views/ros/RosAnalysisView.vue')
      },
      {
        path: 'stats',
        name: 'MultiStats',
        component: () => import('@/views/stats/MultiStatsView.vue')
      },
      {
        path: 'antioxidant',
        name: 'Antioxidant',
        component: () => import('@/views/antioxidant/AntioxidantView.vue')
      },
      {
        path: 'users',
        name: 'UserManage',
        component: () => import('@/views/user/UserManageView.vue'),
        meta: { roles: ['admin'] }
      }
    ]
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/'
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  const authStore = useAuthStore()
  authStore.init()

  const isLoggedIn = authStore.isAuthenticated

  if (to.meta.requiresAuth && !isLoggedIn) {
    return next({ name: 'Login', query: { redirect: to.fullPath } })
  }

  if (to.meta.guest && isLoggedIn) {
    return next({ name: 'Home' })
  }

  if (to.meta.roles) {
    const userRole = authStore.user?.role
    if (!to.meta.roles.includes(userRole)) {
      return next({ name: 'Home' })
    }
  }

  next()
})

export default router
