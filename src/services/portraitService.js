// 主门户教师综合画像服务
// 以教师工号（或姓名）为查询条件，聚合人事基本档案、科研项目成果、教学授课信息。
// 各来源独立请求、独立降级；某个系统没有数据时返回空，不使用模拟数据。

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

async function lookupHr(employeeNo, name) {
  const personnel = await loadPersonnel()
  const byNo = employeeNo && personnel.find((item) => String(item.id || '') === String(employeeNo))
  if (byNo) return buildHrSummary(byNo)
  const byName = name && personnel.find((item) => String(item.name || '') === String(name))
  return buildHrSummary(byName) || null
}

async function lookupResearch(name) {
  if (!name) return []
  const data = await requestJson(`${API_BASE.research}/api/workbench/search?type=teacher&keyword=${encodeURIComponent(name)}&page_size=5`)
  const rows = Array.isArray(data?.rows) ? data.rows : []
  return rows
    .filter((row) => !name || String(row.real_name || '') === String(name))
    .map((row) => ({
      teacherId: row.id,
      name: row.real_name,
      dept: row.dept || '',
      title: row.title || '',
      projectCount: row.project_count ?? 0,
      achievementCount: row.achievement_count ?? 0
    }))
}

async function lookupTeaching(employeeNo, name) {
  const keyword = employeeNo || name
  if (!keyword) return []
  const data = await requestJson(`${API_BASE.teaching}/api/teachers/?search=${encodeURIComponent(keyword)}&page_size=5`)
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
 * 获取教师综合画像
 * @param {{ employeeNo?: string, name?: string }} query
 * @returns {{ identity, hr, research, teaching, sources }}
 */
export async function fetchTeacherPortrait({ employeeNo = '', name = '' } = {}) {
  const identity = { employeeNo: String(employeeNo || '').trim(), name: String(name || '').trim() }
  if (!identity.employeeNo && !identity.name) {
    return { identity, hr: null, research: [], teaching: [], sources: [] }
  }

  const defs = [
    { key: 'hr', label: '人事系统', load: () => lookupHr(identity.employeeNo, identity.name) },
    { key: 'research', label: '科研管理', load: () => lookupResearch(identity.name) },
    { key: 'teaching', label: '教学管理', load: () => lookupTeaching(identity.employeeNo, identity.name) }
  ]
  const settled = await Promise.allSettled(defs.map((def) => def.load()))

  const result = { identity, hr: null, research: [], teaching: [], sources: [] }
  settled.forEach((item, index) => {
    const def = defs[index]
    if (item.status === 'fulfilled') {
      result[def.key] = item.value ?? (def.key === 'hr' ? null : [])
      const count = def.key === 'hr' ? (result.hr ? 1 : 0) : (Array.isArray(result[def.key]) ? result[def.key].length : 0)
      result.sources.push({ key: def.key, label: def.label, ok: true, count })
    } else {
      result[def.key] = def.key === 'hr' ? null : []
      result.sources.push({ key: def.key, label: def.label, ok: false, count: 0, error: describeError(item.reason) })
    }
  })
  return result
}
