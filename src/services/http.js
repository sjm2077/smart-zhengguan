// 统一的 fetch 封装：带超时与结构化错误，供各子系统聚合服务复用
export async function requestJson(url, { timeout = 6000, method = 'GET', headers = {}, body } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  try {
    const response = await fetch(url, { method, headers, body, signal: controller.signal })
    if (!response.ok) {
      const error = new Error(`HTTP ${response.status}`)
      error.status = response.status
      throw error
    }
    const text = await response.text()
    if (!text) return null
    try {
      return JSON.parse(text)
    } catch (e) {
      const error = new Error('返回内容不是有效 JSON')
      error.code = 'INVALID_JSON'
      throw error
    }
  } finally {
    clearTimeout(timer)
  }
}

export function describeError(error) {
  if (!error) return '未知错误'
  if (error.name === 'AbortError') return '请求超时'
  if (error.status === 401 || error.status === 403) return '接口需要登录认证'
  if (error.status) return `接口返回 HTTP ${error.status}`
  return error.message || '请求失败'
}
