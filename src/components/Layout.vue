<template>
  <div class="layout">
    <div class="main-container">
      <Header @refresh="handleRefresh" @notification-count="handleNotificationCount" />
      <main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" :key="route.path" />
          </transition>
        </router-view>
      </main>
      <footer class="bottom-nav-container">
        <nav class="bottom-nav">
          <button 
            v-for="nav in navItems" 
            :key="nav.path"
            class="nav-item"
            :class="{ active: currentPath === nav.path, 'system-entry': nav.kind === 'system' }"
            @click="navigateTo(nav.path)"
          >
            <span class="nav-icon"><component :is="nav.icon" :size="21" /></span>
            <span class="nav-label">{{ nav.label }}</span>
          </button>
        </nav>
      </footer>
      <AIAssistant :real-data="aiData" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, provide } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import Header from './Header.vue'
import AIAssistant from './AIAssistant.vue'
import {
  BookOpen, BotMessageSquare, Building2, Cloud, GraduationCap, HeartHandshake,
  House, Microscope, ShieldAlert, UserRoundSearch
} from '@lucide/vue'
import { useAuthStore } from '../stores/auth'
import { useDashboardStore } from '../stores/dashboard'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const dashboardStore = useDashboardStore()

// 通知未读数：Header 上报 → Layout 通过 provide 下发给 IframeView → 子系统页面
const notificationCount = ref(0)
const handleNotificationCount = (count) => {
  notificationCount.value = Number(count) || 0
}
provide('portalNotificationCount', notificationCount)

const aiData = computed(() => ({
  students: dashboardStore.students,
  undergrad: dashboardStore.undergrad,
  master: dashboardStore.master,
  doctor: dashboardStore.doctor,
  staff: dashboardStore.staff,
  funding: dashboardStore.funding,
  projects: dashboardStore.projects,
  budget: dashboardStore.budget,
  maleRatio: dashboardStore.maleRatio,
  femaleRatio: dashboardStore.femaleRatio
}))

const currentPath = computed(() => route.path)

const allNavItems = [
  { path: '/dashboard', label: '综合概览', icon: House, roles: ['dean', 'admin', 'jw', 'ky', 'rs', 'yjs', 'student'] },
  { path: '/knowledge', label: '知识库问答', icon: BotMessageSquare, roles: ['dean', 'admin', 'jw', 'ky', 'rs', 'yjs', 'student'] },
  { path: '/warning', label: '智能预警', icon: ShieldAlert, roles: ['dean', 'admin'] },
  { path: '/portrait', label: '师生画像', icon: UserRoundSearch, roles: ['dean', 'admin', 'jw', 'ky', 'rs', 'yjs', 'student'] },
  { path: '/wordcloud', label: '词云分析', icon: Cloud, roles: ['dean', 'admin', 'ky'] },
  { path: '/treehole', label: '校园树洞', icon: HeartHandshake, roles: ['dean', 'admin', 'jw', 'ky', 'rs', 'yjs', 'student'] },
  { path: '/teaching', label: '教学管理', icon: BookOpen, kind: 'system', roles: ['dean', 'admin', 'jw'] },
  { path: '/research', label: '科研管理', icon: Microscope, kind: 'system', roles: ['dean', 'admin', 'ky'] },
  { path: '/hr', label: '人事系统', icon: Building2, kind: 'system', roles: ['dean', 'admin', 'rs'] },
  { path: '/graduate', label: '研究生管理', icon: GraduationCap, kind: 'system', roles: ['dean', 'admin', 'yjs'] }
]

const navItems = computed(() => {
  const role = authStore.currentRole
  return allNavItems.filter(item => item.roles.includes(role))
})

const navigateTo = (path) => {
  router.push(path)
}

const handleRefresh = () => {
  window.location.reload()
}
</script>

<style scoped>
.layout {
  width: 100vw;
  height: 100vh;
  display: flex;
  overflow: hidden;
  background: #0a1f44;
}

.main-container {
  width: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.main-content {
  flex: 1;
  overflow: auto;
  /* 底部预留固定导航栏（70px）+ 间隙，避免页面内容被导航栏遮挡 */
  padding: 16px 16px 90px;
  background: linear-gradient(135deg, #0a1f44 0%, #0d2a4d 50%, #050d1f 100%);
}

.bottom-nav-container {
  flex-shrink: 0;
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  height: 70px;
  background: linear-gradient(180deg, rgba(10, 31, 68, 0.98) 0%, rgba(0, 20, 40, 0.95) 100%);
  border-top: 1px solid rgba(0, 212, 255, 0.25);
  backdrop-filter: blur(15px);
  z-index: 100;
  display: flex;
  align-items: center;
}

.bottom-nav-container::after {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, rgba(0, 212, 255, 0.5), transparent);
}

.bottom-nav {
  display: flex;
  justify-content: center;
  gap: 8px;
  padding: 0 20px;
  width: 100%;
  overflow-x: auto;
}

.nav-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 8px 14px;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.3s ease;
  color: rgba(255, 255, 255, 0.65);
  min-width: 78px;
  position: relative;
}

.nav-item::before {
  content: '';
  position: absolute;
  top: -1px;
  left: 20%;
  right: 20%;
  height: 2px;
  background: transparent;
  border-radius: 1px;
  transition: all 0.3s ease;
}

.nav-item:hover {
  background: rgba(0, 212, 255, 0.08);
  border-color: rgba(0, 212, 255, 0.25);
  color: rgba(255, 255, 255, 0.9);
}

.nav-item.active {
  background: rgba(0, 212, 255, 0.12);
  border-color: rgba(0, 212, 255, 0.4);
  color: #00d4ff;
  box-shadow: 0 0 25px rgba(0, 212, 255, 0.15);
}

.nav-item.active::before {
  background: linear-gradient(90deg, transparent, #00d4ff, transparent);
}

.nav-icon {
  height: 22px;
  display: grid;
  place-items: center;
  transition: transform 0.3s ease;
}

.nav-item:hover .nav-icon {
  transform: scale(1.1);
}

.nav-item.active .nav-icon {
  transform: scale(1.15);
  filter: drop-shadow(0 0 8px rgba(0, 212, 255, 0.8));
}

.nav-label {
  font-size: 12px;
  font-weight: 500;
  letter-spacing: 0;
  white-space: nowrap;
}

.nav-item:not(.system-entry) + .nav-item.system-entry {
  margin-left: 10px;
}

.nav-item.system-entry::after {
  content: '';
  position: absolute;
  left: -6px;
  top: 9px;
  bottom: 9px;
  width: 1px;
  background: rgba(255, 255, 255, 0.08);
}

.nav-item.system-entry + .nav-item.system-entry::after {
  display: none;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

@media (max-width: 1024px) {
  .bottom-nav {
    gap: 20px;
  }
  
  .nav-item {
    padding: 8px 15px;
    min-width: 60px;
  }
  
  .nav-icon {
    font-size: 20px;
  }
  
  .nav-label {
    font-size: 11px;
  }
}
</style>
