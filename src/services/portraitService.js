// 主门户教师综合画像服务
// 以教师工号（employee_no）作为跨系统关联唯一依据，不再按姓名自动匹配教师。
// 科研数据来自科研系统标准接口：/api/platform/teachers/ 与 /api/platform/teachers/{employee_no}/summary/

import { API_BASE } from '../config/api'
import { describeError, requestJson } from './http'

let personnelPromise = null

function loadPersonnel() {
  if (!personnelPromise) {
    personnelPromise = requestJson(`${API_BASE.hr}/api/personnel`).then((data) => (Array.isArray(data) ? data : []))
      .catch((error) => {
        personnelPromise = null
        throw error
      })
  }
  return personnelPromise
}

function buildHrSummary(person) {
  if (!person) return null
  return {
    employeeNo: person.id || '',
    name: person.name || '',
    dept: person.partyPosition?.dept || person.dept || '',
    title: person.professionalTitle?.title || '',
    position: person.positionInfo?.title || '',
    positionLevel: person.positionInfo?.level || '',
    retired: !!person.retireInfo?.isRetired,
    raw: person
  }
}

async function lookupHr(employeeNo) {
  const personnel = await loadPersonnel()
  const match = personnel.find((item) => String(item.id || '') === String(employeeNo))
  return buildHrSummary(match) || null
}

function normalizeTeacher(item) {
  return {
    employeeNo: item.employee_no || '',
    name: item.name || '',
    department: item.department || '',
    title: item.title || '',
    projectCount: Number(item.project_count ?? 0),
    ongoingProjects: Number(item.ongoing_projects ?? 0),
    achievementCount: Number(item.achievement_count ?? 0),
    fundTotal: Number(item.fund_total ?? 0),
    totalCitation: Number(item.total_citation ?? 0),
    hIndex: Number(item.h_index ?? 0),
    cooperationCount: Number(item.cooperation_count ?? 0)
  }
}

/**
 * 按姓名检索科研教师候选（仅用于列出候选者，由用户确认工号，不自动匹配）
 */
export async function fetchTeacherCandidates(name) {
  const keyword = String(name || '').trim()
  if (!keyword) return { items: [], ok: true, error: '' }
  try {
    const data = await requestJson(`${API_BASE.research}/api/platform/teachers/?q=${encodeURIComponent(keyword)}`)
    const items = Array.isArray(data?.items) ? data.items : []
    return { items: items.map(normalizeTeacher), ok: true, error: '' }
  } catch (error) {
    return { items: [], ok: false, error: describeError(error) }
  }
}

async function lookupResearchSummary(employeeNo) {
  try {
    const data = await requestJson(`${API_BASE.research}/api/platform/teachers/${encodeURIComponent(employeeNo)}/summary/`)
    return { found: true, teacher: normalizeTeacher(data || {}) }
  } catch (error) {
    // 404=该工号在科研系统无教师记录（未找到，不是零值）；其它错误按来源不可用处理
    if (error.status === 404) return { found: false, teacher: null }
    throw error
  }
}

async function lookupTeaching(employeeNo) {
  if (!employeeNo) return []
  const data = await requestJson(`${API_BASE.teaching}/api/teachers/?search=${encodeURIComponent(employeeNo)}&page_size=5`)
  const rows = Array.isArray(data?.results) ? data.results : []
  return rows.map((row) => ({
    id: row.id,
    teacherNo: row.teacher_no || '',
    name: row.name || '',
    college: row.college_name || '',
    email: row.email || ''
  }))
}

/**
 * 按教师工号获取跨系统画像
 * @param {{ employeeNo: string }} query
 * @returns {{ identity, hr, research, researchFound, teaching, sources }}
 */
export async function fetchTeacherPortrait({ employeeNo = '' } = {}) {
  const no = String(employeeNo || '').trim()
  const identity = { employeeNo: no }
  if (!no) {
    return { identity, hr: null, research: null, researchFound: false, teaching: [], sources: [] }
  }

  const defs = [
    { key: 'hr', label: '人事系统', load: () => lookupHr(no) },
    { key: 'research', label: '科研管理', load: () => lookupResearchSummary(no) },
    { key: 'teaching', label: '教学管理', load: () => lookupTeaching(no) }
  ]
  const settled = await Promise.allSettled(defs.map((def) => def.load()))

  const result = { identity, hr: null, research: null, researchFound: false, teaching: [], sources: [] }
  settled.forEach((item, index) => {
    const def = defs[index]
    if (item.status === 'fulfilled') {
      if (def.key === 'research') {
        const lookup = item.value || {}
        result.research = lookup.teacher || null
        result.researchFound = !!lookup.found
        result.sources.push({ key: 'research', label: def.label, ok: true, count: result.research ? 1 : 0, notFound: !lookup.found })
      } else if (def.key === 'hr') {
        result.hr = item.value ?? null
        result.sources.push({ key: 'hr', label: def.label, ok: true, count: result.hr ? 1 : 0 })
      } else {
        result.teaching = Array.isArray(item.value) ? item.value : []
        result.sources.push({ key: 'teaching', label: def.label, ok: true, count: result.teaching.length })
      }
    } else if (def.key === 'research') {
      result.research = null
      result.researchFound = false
      result.sources.push({ key: 'research', label: def.label, ok: false, count: 0, error: describeError(item.reason) })
    } else if (def.key === 'hr') {
      result.hr = null
      result.sources.push({ key: 'hr', label: def.label, ok: false, count: 0, error: describeError(item.reason) })
    } else {
      result.teaching = []
      result.sources.push({ key: 'teaching', label: def.label, ok: false, count: 0, error: describeError(item.reason) })
    }
  })
  return result
}
