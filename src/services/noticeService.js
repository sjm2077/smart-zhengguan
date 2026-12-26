// 主门户统一通知中心服务
// 汇总学院官网通知公告、教学系统通知、研究生系统通知，统一为同一结构。
// 每个来源独立请求、独立降级：某个来源不可用时只标记该来源，不影响其它来源。

import { API_BASE } from '../config/api'
import { describeError, requestJson } from './http'

const READ_KEY = (uid) => `zg:notice:read:v1:${uid}`

export function loadReadIds(uid) {
  try {
    const raw = JSON.parse(localStorage.getItem(READ_KEY(uid)) || '[]')
    return new Set(Array.isArray(raw) ? raw : [])
  } catch (e) {
    return new Set()
  }
}

export function saveReadIds(uid, ids) {
  try {
    localStorage.setItem(READ_KEY(uid), JSON.stringify([...ids]))
  } catch (e) {
    // localStorage 不可用时忽略，仅影响已读记忆
  }
}

function plainText(value, max = 60) {
  const text = String(value || '').replace(/\s+/g, ' ').trim()
  return text.length > max ? text.slice(0, max) + '…' : text
}

async function loadPspaNotices(limit) {
  const data = await requestJson(`${API_BASE.research}/api/real/pspa-notices?limit=${limit}`)
  const rows = Array.isArray(data?.data) ? data.data : []
  return rows.map((row) => ({
    id: `pspa-${row.id}`,
    icon: '🏫',
    title: row.title || '学院官网通知',
    description: row.categoryLabel || '学院官网通知公告',
    time: row.date || '',
    sourceKey: 'pspa',
    sourceLabel: '学院官网',
    route: '/research'
  }))
}

async function loadTeachingNotices(limit) {
  const data = await requestJson(`${API_BASE.teaching}/api/notices/?page_size=${limit}&ordering=-created_at`)
  const rows = Array.isArray(data?.results) ? data.results : []
  return rows.map((row) => ({
    id: `teaching-${row.id}`,
    icon: '📚',
    title: row.title || '教学通知',
    description: plainText(row.content) || (row.notice_type ? `${row.notice_type}通知` : '教学管理通知'),
    time: row.created_at || '',
    sourceKey: 'teaching',
    sourceLabel: '教学管理',
    route: '/teaching'
  }))
}

async function loadGraduateNotices(limit) {
  const data = await requestJson(`${API_BASE.graduate}/v1/notifications/`)
  const rows = (Array.isArray(data) ? data : []).slice(0, limit)
  return rows.map((row) => ({
    id: `graduate-${row.id}`,
    icon: '🎓',
    title: row.title || '研究生通知',
    description: plainText(row.content) || '研究生管理通知',
    time: row.time || '',
    sourceKey: 'graduate',
    sourceLabel: '研究生管理',
    route: '/graduate',
    read: !!row.read
  }))
}

const SOURCE_DEFS = [
  { key: 'pspa', label: '学院官网', load: loadPspaNotices },
  { key: 'teaching', label: '教学管理', load: loadTeachingNotices },
  { key: 'graduate', label: '研究生管理', load: loadGraduateNotices }
]

/**
 * 汇总各来源通知
 * @returns {{items: Array, sources: Array<{key,label,ok,count,error?}>}}
 */
export async function fetchNotices({ limit = 8 } = {}) {
  const settled = await Promise.allSettled(SOURCE_DEFS.map((def) => def.load(limit)))
  const items = []
  const sources = settled.map((result, index) => {
    const def = SOURCE_DEFS[index]
    if (result.status === 'fulfilled') {
      const list = Array.isArray(result.value) ? result.value : []
      items.push(...list)
      return { key: def.key, label: def.label, ok: true, count: list.length }
    }
    return { key: def.key, label: def.label, ok: false, count: 0, error: describeError(result.reason) }
  })

  items.sort((a, b) => String(b.time || '').localeCompare(String(a.time || '')))
  return { items: items.slice(0, limit * 2), sources }
}
