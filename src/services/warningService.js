// 主门户统一预警中心服务
// 汇总科研、教学、研究生三个子系统的预警数据，统一等级（high/medium/low）和处理状态（待处理/已处理）。
// 每个系统独立请求、独立降级：接口不可用只标记来源不可用，不补造业务预警。

import { API_BASE } from '../config/api'
import { normalizeResearchDetailPath } from '../config/modules'
import { describeError, requestJson } from './http'

const SEVERITY_MAP = {
  high: 'high', alert: 'high', medium: 'medium', low: 'low',
  '高': 'high', '中': 'medium', '低': 'low', '提示': 'low'
}

const DONE_STATUS = new Set(['resolved', 'closed', 'false_alarm', '已处理', '已关闭', '误报', '已完成'])

function toSeverity(value) {
  return SEVERITY_MAP[String(value ?? '').trim().toLowerCase()] || SEVERITY_MAP[String(value ?? '').trim()] || 'medium'
}

function toStatus(value, resolvedAt) {
  if (resolvedAt) return '已处理'
  const text = String(value ?? '').trim()
  return DONE_STATUS.has(text.toLowerCase()) || DONE_STATUS.has(text) ? '已处理' : '待处理'
}

function valueToText(value) {
  if (value == null) return '—'
  if (typeof value === 'string' || typeof value === 'number') return String(value)
  try {
    return JSON.stringify(value)
  } catch (e) {
    return '—'
  }
}

/* ---------- 科研系统：标准平台预警接口 ---------- */
async function loadResearchWarnings() {
  const data = await requestJson(`${API_BASE.research}/api/platform/warnings/`)
  const rows = Array.isArray(data?.items) ? data.items : []
  return rows.slice(0, 20).map((row) => {
    const daysLeft = row.days_remaining
    const currentValue = daysLeft == null
      ? '—'
      : (daysLeft < 0 ? `逾期 ${Math.abs(daysLeft)} 天` : `剩余 ${daysLeft} 天`)
    const detailUrl = normalizeResearchDetailPath(row.detail_url)

    return {
      id: row.id || `sub-research-${row.object_id}`,
      category: 'subsystem',
      typeLabel: '科研项目风险预警',
      severity: toSeverity(row.severity),
      object: row.object_name || '未命名项目',
      summary: row.summary || '科研系统按项目实际进度与计划结题日期判定风险。',
      currentValue,
      threshold: '进度低于 50% 或临近 / 超出计划结题日期',
      triggeredAt: data?.check_date ? `${data.check_date}T00:00:00` : new Date().toISOString(),
      source: '科研管理系统（platform/warnings）',
      dataGrade: '实时业务数据',
      ownerRole: '科研项目负责人',
      ruleId: `RSK-${row.object_id}`,
      ruleText: row.title || '科研项目风险预警',
      status: toStatus(row.status),
      isDemo: false,
      explanation: row.summary || '科研系统按项目实际进度与计划结题日期计算的预警。',
      actions: [row.suggestion || '核对项目进度与结题安排。', '在原科研系统中确认并处理该风险。'],
      sourceKey: 'research',
      sourceLabel: '科研管理',
      route: '/research',
      detailUrl
    }
  })
}

/* ---------- 教学系统：AI 学业预警 ---------- */
async function loadTeachingWarnings() {
  const data = await requestJson(`${API_BASE.teaching}/api/ai/warnings/?limit=20`)
  const rows = Array.isArray(data?.results) ? data.results : []
  return rows.slice(0, 20).map((row) => ({
    id: `sub-teaching-${row.id}`,
    category: 'subsystem',
    typeLabel: '教学学业预警',
    severity: toSeverity(row.severity),
    object: row.title || '教学预警事项',
    summary: row.description || '教学系统按学业规则识别的预警事项。',
    currentValue: row.status_label || valueToText(row.status),
    threshold: `按规则 ${row.rule_code || '—'} 判定`,
    triggeredAt: row.created_at || row.updated_at || new Date().toISOString(),
    source: '教学管理系统（ai/warnings）',
    dataGrade: '实时业务数据',
    ownerRole: row.handler || '教学管理员 / 辅导员',
    ruleId: row.rule_code || `TCH-${row.id}`,
    ruleText: row.title || '教学学业风险规则',
    status: toStatus(row.status, row.source_cleared_at),
    isDemo: false,
    explanation: row.description || '该事项由教学系统 AI 预警规则生成。',
    actions: ['进入教学管理系统查看预警详情并处理。', '处理完成后回到门户刷新获取最新状态。'],
    sourceKey: 'teaching',
    sourceLabel: '教学管理',
    route: '/teaching'
  }))
}

/* ---------- 研究生系统：预警实例 ---------- */
async function loadGraduateWarnings() {
  const data = await requestJson(`${API_BASE.graduate}/v1/warning/instances/?page_size=20`)
  const rows = Array.isArray(data?.results) ? data.results : []
  return rows.slice(0, 20).map((row) => ({
    id: `sub-graduate-${row.id}`,
    category: 'subsystem',
    typeLabel: '研究生培养预警',
    severity: toSeverity(row.risk_level),
    object: `${row.student_name || '学生'}${row.student_id ? `（${row.student_id}）` : ''}`,
    summary: `命中规则：${row.rule_name || row.rule_code || '未命名规则'}`,
    currentValue: valueToText(row.indicator_value),
    threshold: valueToText(row.threshold),
    triggeredAt: row.hit_at || row.data_time || new Date().toISOString(),
    source: '研究生管理系统（warning/instances）',
    dataGrade: '实时业务数据',
    ownerRole: '研究生导师 / 辅导员',
    ruleId: row.rule_code || `GRD-${row.id}`,
    ruleText: row.rule_name || '研究生培养风险规则',
    status: toStatus(row.status, row.resolved_at),
    isDemo: false,
    explanation: `学生 ${row.student_name || '—'}（${row.student_id || '—'}）在 ${row.data_time || '—'} 的数据命中规则 ${row.rule_code || '—'}。`,
    actions: ['进入研究生管理系统查看该预警详情并处理。', '处理完成后回到门户刷新获取最新状态。'],
    sourceKey: 'graduate',
    sourceLabel: '研究生管理',
    route: '/graduate'
  }))
}

const SOURCE_DEFS = [
  { key: 'research', label: '科研管理', load: loadResearchWarnings },
  { key: 'teaching', label: '教学管理', load: loadTeachingWarnings },
  { key: 'graduate', label: '研究生管理', load: loadGraduateWarnings }
]

/**
 * 汇总各子系统预警
 * @returns {{items: Array, sources: Array<{key,label,ok,count,error?}>}}
 */
export async function fetchSubsystemWarnings() {
  const settled = await Promise.allSettled(SOURCE_DEFS.map((def) => def.load()))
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
  return { items, sources }
}
