// 子系统接口基地址（均走主门户 vite 代理，具体代理目标见 vite.config.js / .env.development）
// 如实际端口变化，只改环境变量即可，不改代码。
const env = import.meta.env || {}

export const API_BASE = {
  research: env.VITE_RESEARCH_API_BASE || '/api-research',
  hr: env.VITE_HR_API_BASE || '/api-hr',
  teaching: env.VITE_TEACHING_API_BASE || '/api-teaching',
  graduate: env.VITE_GRADUATE_API_BASE || '/api-grad'
}
