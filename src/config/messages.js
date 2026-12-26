// 主门户 <-> 子系统 iframe 的统一消息协议
// 所有消息统一结构：{ source, type, payload, timestamp }
// 收发双方都必须校验 event.origin 与 event.source，禁止使用 '*' 通配来源。

export const PLATFORM_SOURCE = 'smart-zhengguan-portal'

export const MESSAGE_TYPES = {
  // 门户 -> 子系统
  AUTH: 'auth', // 登录上下文：{ token, role, roleName, userId, username }
  NAVIGATE: 'navigate', // 门户要求子系统切换页面：{ path }
  NOTIFICATION_COUNT: 'notification-count', // 门户下发的未读通知数：{ count }
  // 子系统 -> 门户
  READY: 'ready', // 子系统已加载完成，请求门户下发登录上下文
  NAVIGATE_REQUEST: 'navigate-request', // 子系统请求门户导航到门户内页面：{ path }
  STATUS_UPDATE: 'status-update' // 子系统上报状态：{ moduleKey, unreadCount, ... }
}

export function createPlatformMessage(type, payload = {}) {
  return {
    source: PLATFORM_SOURCE,
    type,
    payload,
    timestamp: Date.now()
  }
}

// 仅接受门户内合法站内路径，避免被注入外链或协议跳转
export function isSafePortalPath(path) {
  return typeof path === 'string' && /^\/(?!\/)/.test(path)
}
