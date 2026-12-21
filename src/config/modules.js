// 四个业务子系统的统一访问配置
// 访问地址优先读取 .env.development / .env.production 中的 VITE_* 变量，
// 未配置时回退到下方默认值。禁止在路由或组件中再硬编码子系统地址。

const readEnv = (key, fallback) => {
  const env = import.meta.env || {}
  const value = env[key]
  return typeof value === 'string' && value.trim() ? value.trim() : fallback
}

export const MODULES = {
  teaching: {
    key: 'teaching',
    routeName: 'Teaching',
    routePath: '/teaching',
    title: '教学管理',
    icon: '📚',
    url: readEnv('VITE_TEACHING_URL', 'http://127.0.0.1:5174/'),
    roles: ['dean', 'admin', 'jw']
  },
  research: {
    key: 'research',
    routeName: 'Research',
    routePath: '/research',
    title: '科研管理',
    icon: '🔬',
    url: readEnv('VITE_RESEARCH_URL', '/research-app/'),
    roles: ['dean', 'admin', 'ky']
  },
  hr: {
    key: 'hr',
    routeName: 'HR',
    routePath: '/hr',
    title: '人事系统',
    icon: '🏢',
    url: readEnv('VITE_HR_URL', 'http://127.0.0.1:3002/'),
    roles: ['dean', 'admin', 'rs']
  },
  graduate: {
    key: 'graduate',
    routeName: 'Graduate',
    routePath: '/graduate',
    title: '研究生管理',
    icon: '🎓',
    url: readEnv('VITE_GRADUATE_URL', 'http://127.0.0.1:3003/'),
    roles: ['dean', 'admin', 'yjs']
  }
}

export const MODULE_LIST = Object.values(MODULES)

export function getModule(key) {
  return MODULES[key] || null
}

const getBaseOrigin = (baseOrigin) =>
  baseOrigin || (typeof window !== 'undefined' ? window.location.origin : '')

// 解析访问地址对应的源（origin）；相对地址如 /research-app/ 走同源代理，取当前门户源
export function resolveModuleOrigin(url, baseOrigin) {
  try {
    return new URL(url, getBaseOrigin(baseOrigin)).origin
  } catch (e) {
    return ''
  }
}

export function getModuleOrigin(key, baseOrigin) {
  const mod = getModule(key)
  return mod ? resolveModuleOrigin(mod.url, baseOrigin) : ''
}

// 允许的 iframe 消息来源：当前门户自身 + 四个子系统的源
export function getAllowedOrigins(baseOrigin) {
  const base = getBaseOrigin(baseOrigin)
  const origins = new Set(base ? [base] : [])
  MODULE_LIST.forEach((mod) => {
    const origin = resolveModuleOrigin(mod.url, base)
    if (origin) origins.add(origin)
  })
  return Array.from(origins)
}

export function isAllowedOrigin(origin, baseOrigin) {
  return !!origin && getAllowedOrigins(baseOrigin).includes(origin)
}

// 科研系统详情页路径白名单：搜索结果 / 预警 / 画像只允许进入这些同源页面
const RESEARCH_DETAIL_PREFIXES = [
  '/project-detail/', '/project/', '/achievement-detail/', '/achievement/',
  '/analysis/', '/fund/', '/research-query/'
]

export function normalizeResearchDetailPath(value) {
  if (typeof value !== 'string') return ''
  const raw = value.trim()
  if (!raw || !raw.startsWith('/') || raw.startsWith('//')) return ''
  const base = typeof window !== 'undefined' ? window.location.origin : 'http://localhost'
  try {
    const url = new URL(raw, base)
    if (url.origin !== base) return ''
    if (!RESEARCH_DETAIL_PREFIXES.some((prefix) => url.pathname.startsWith(prefix))) return ''
    return url.pathname + url.search + url.hash
  } catch (e) {
    return ''
  }
}
