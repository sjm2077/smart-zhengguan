import { getAccessToken, clearSession } from '../services/apiClient'
import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/home' },
  { path: '/home', component: () => import('../views/Home.vue'), meta: { requiresAuth: true } },
  { path: '/admission', component: () => import('../views/Admission.vue'), meta: { requiresAuth: true } },
  { path: '/academic-status', component: () => import('../views/AcademicStatus.vue'), meta: { requiresAuth: true } },
  { path: '/academic-change', component: () => import('../views/AcademicChange.vue'), meta: { requiresAuth: true } },
  { path: '/training', component: () => import('../views/Training.vue'), meta: { requiresAuth: true } },
  { path: '/training-course', component: () => import('../views/TrainingCourse.vue'), meta: { requiresAuth: true } },
  { path: '/degree', component: () => import('../views/Degree.vue'), meta: { requiresAuth: true } },
  { path: '/degree-defense', component: () => import('../views/DegreeDefense.vue'), meta: { requiresAuth: true } },
  { path: '/intelligent-prediction', component: () => import('../views/IntelligentPrediction.vue'), meta: { requiresAuth: true } },
  { path: '/privacy-collaboration', redirect: { path: '/intelligent-prediction', hash: '#group-analysis' } },
  { path: '/scholarship', component: () => import('../views/Scholarship.vue'), meta: { requiresAuth: true } },
  { path: '/employment', component: () => import('../views/Employment.vue'), meta: { requiresAuth: true } },
  { path: '/employment-opportunities', component: () => import('../views/EmploymentHub.vue'), meta: { requiresAuth: true } },
  { path: '/query-results', component: () => import('../views/QueryResults.vue'), meta: { requiresAuth: true } },
  { path: '/search', component: () => import('../views/SearchResults.vue'), meta: { requiresAuth: true } },
  { path: '/data-management', component: () => import('../views/DataManagement.vue'), meta: { requiresAuth: true } },
  { path: '/system', component: () => import('../views/SystemSettings.vue'), meta: { requiresAuth: true } },
  { path: '/personal', component: () => import('../views/PersonalCenter.vue'), meta: { requiresAuth: true } },
  { path: '/change-pwd', component: () => import('../views/ChangePassword.vue'), meta: { requiresAuth: true } },
  { path: '/login', component: () => import('../views/Login.vue'), meta: { public: true, hideLayout: true } },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

router.beforeEach((to) => {
  const token = getAccessToken()
  if (!token) clearSession()

  if (to.path === '/login' && token) {
    return '/home'
  }

  if (to.meta?.requiresAuth && !token) {
    return {
      path: '/login',
      query: { redirect: to.fullPath },
    }
  }

  return true
})

export default router
