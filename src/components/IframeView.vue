<template>
  <div class="iframe-container">
    <div v-if="loading" class="loading-overlay">
      <div class="loading-spinner">
        <div class="spinner"></div>
        <p>正在加载页面...</p>
      </div>
    </div>

    <div v-if="error" class="error-overlay">
      <div class="error-content">
        <span class="error-icon">⚠️</span>
        <p>页面加载失败</p>
        <button @click="retry" class="retry-btn">重新加载</button>
      </div>
    </div>

    <iframe
      ref="iframeRef"
      :src="iframeSrc"
      :title="title"
      frameborder="0"
      @load="handleLoad"
      @error="handleError"
    ></iframe>
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted, onUnmounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { resolveModuleOrigin, isAllowedOrigin, normalizeResearchDetailPath } from '../config/modules'
import {
  PLATFORM_SOURCE,
  MESSAGE_TYPES,
  createPlatformMessage,
  isSafePortalPath
} from '../config/messages'

const props = defineProps({
  src: {
    type: String,
    required: true
  },
  title: {
    type: String,
    default: '子系统'
  },
  moduleKey: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['notification-count', 'status-update'])

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()
const iframeRef = ref(null)
const loading = ref(true)
const error = ref(false)
// Layout 通过 provide 下发的未读通知数（响应式 ref）
const notificationCount = inject('portalNotificationCount', null)

// iframe 期望的消息源：来自统一模块配置（相对地址如 /research-app/ 按当前门户源解析）
const targetOrigin = computed(() => resolveModuleOrigin(props.src))

// 科研搜索结果 / 预警的详情深链：只允许门户同源且在白名单内的科研页面路径
const openDetailPath = computed(() => (
  props.moduleKey === 'research' ? normalizeResearchDetailPath(route.query.open) : ''
))

const iframeSrc = computed(() => {
  const base = props.src.replace(/\/$/, '')
  return openDetailPath.value ? base + openDetailPath.value : props.src
})

const authPayload = () => ({
  token: authStore.token,
  role: authStore.userInfo?.role,
  roleName: authStore.userInfo?.roleName,
  userId: authStore.userInfo?.id,
  username: authStore.userInfo?.username
})

// 统一发送入口：targetOrigin 必须是有校验的确定源，禁止使用 '*'
const postToChild = (type, payload = {}) => {
  const win = iframeRef.value?.contentWindow
  const origin = targetOrigin.value
  if (!win || !origin) return false
  win.postMessage(createPlatformMessage(type, payload), origin)
  return true
}

const sendAuthMessage = () => {
  if (!authStore.userInfo) return
  postToChild(MESSAGE_TYPES.AUTH, authPayload())
}

const handleLoad = () => {
  loading.value = false
  error.value = false
  sendAuthMessage()
  sendNotificationCount(notificationCount?.value || 0)
}

const handleError = () => {
  loading.value = false
  error.value = true
}

const retry = () => {
  loading.value = true
  error.value = false
  if (iframeRef.value) {
    iframeRef.value.src = iframeSrc.value
  }
}

const handleNavigateRequest = (payload) => {
  const path = payload?.path
  if (!isSafePortalPath(path)) return
  const resolved = router.resolve(path)
  // 只允许门户内已注册路由，避免跳到 NotFound 或外部地址
  const matched = resolved.matched.some((record) => record.name && record.name !== 'NotFound')
  if (matched) router.push(path)
}

const handleMessage = (event) => {
  const win = iframeRef.value?.contentWindow
  // 1) 消息必须来自当前 iframe 窗口本身，防止其他窗口伪造
  if (!win || event.source !== win) return
  // 2) 消息来源必须是当前 iframe 期望的源，且属于统一模块配置允许的源
  const origin = targetOrigin.value
  if (!origin || event.origin !== origin || !isAllowedOrigin(event.origin)) return

  const data = event.data
  if (!data || typeof data !== 'object' || typeof data.type !== 'string') return
  if (data.source && data.source !== PLATFORM_SOURCE && data.source !== props.moduleKey) return

  switch (data.type) {
    case MESSAGE_TYPES.READY:
      sendAuthMessage()
      sendNotificationCount(notificationCount?.value || 0)
      break
    case MESSAGE_TYPES.NAVIGATE_REQUEST:
      handleNavigateRequest(data.payload)
      break
    case MESSAGE_TYPES.NOTIFICATION_COUNT:
      emit('notification-count', Number(data.payload?.count) || 0)
      break
    case MESSAGE_TYPES.STATUS_UPDATE:
      emit('status-update', data.payload || {})
      break
    default:
      break
  }
}

// 提供给主门户其他组件（如通知中心 Header）下发给子系统的能力
const sendNotificationCount = (count) => {
  postToChild(MESSAGE_TYPES.NOTIFICATION_COUNT, { count: Number(count) || 0 })
}

const sendNavigate = (path) => {
  if (!isSafePortalPath(path)) return false
  return postToChild(MESSAGE_TYPES.NAVIGATE, { path })
}

onMounted(() => {
  window.addEventListener('message', handleMessage)
})

onUnmounted(() => {
  window.removeEventListener('message', handleMessage)
})

// 登录态变化时同步给子系统
watch(
  () => [authStore.token, authStore.userInfo],
  () => {
    sendAuthMessage()
  }
)

watch(iframeSrc, () => {
  loading.value = true
  error.value = false
})

// Header 的未读通知数变化时同步给当前子系统页面
if (notificationCount) {
  watch(notificationCount, (count) => {
    sendNotificationCount(count)
  })
}

defineExpose({ sendAuthMessage, sendNotificationCount, sendNavigate })
</script>

<style scoped>
.iframe-container {
  width: 100%;
  height: calc(100vh - 120px);
  position: relative;
  border-radius: 12px;
  overflow: hidden;
  background: rgba(0, 0, 0, 0.3);
}

iframe {
  width: 100%;
  height: 100%;
  border: none;
}

.loading-overlay,
.error-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(10, 31, 68, 0.95);
  z-index: 10;
}

.loading-spinner {
  text-align: center;
}

.spinner {
  width: 50px;
  height: 50px;
  border: 3px solid rgba(0, 212, 255, 0.2);
  border-top-color: #00d4ff;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin: 0 auto 20px;
}

.loading-spinner p {
  color: rgba(255, 255, 255, 0.7);
  font-size: 14px;
}

.error-content {
  text-align: center;
}

.error-icon {
  font-size: 60px;
  display: block;
  margin-bottom: 20px;
}

.error-content p {
  color: rgba(255, 255, 255, 0.8);
  font-size: 16px;
  margin-bottom: 20px;
}

.retry-btn {
  padding: 12px 30px;
  background: linear-gradient(135deg, #00d4ff, #0099cc);
  border: none;
  border-radius: 8px;
  color: #fff;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.3s;
}

.retry-btn:hover {
  box-shadow: 0 0 20px rgba(0, 212, 255, 0.5);
  transform: translateY(-2px);
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
</style>
