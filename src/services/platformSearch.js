// 主门户跨系统全局搜索服务
// 汇总科研、人事、教学、研究生四个子系统的业务数据搜索结果，统一转换结构。
// 每个系统独立请求、独立失败：某个系统不可用时只标记该来源不可用，不影响其它系统。

import { API_BASE } from '../config/api'
import { describeError, requestJson } from './http'

const PER_SOURCE_LIMIT = 6

function safeText(value) {
  if (value == null) return ''
  if (typeof value === 'string') return value
  if (typeof value === 'number') return String(value)
  return ''
}

function normalize(text) {
  return String(text || '').trim().toLowerCase()
}

/* ---------- 科研系统：工作台搜索（项目 / 成果 / 教师） ---------- */
async function searchResearch(keyword) {
  const q = encodeURIComponent(keyword)
  const base = `${API_BASE.research}/api`
  const requests = [
    requestJson(`${base}/workbench/search?type=project&keyword=${q}&page_size=4`),
    requestJson(`${base}/workbench/search?type=achievement&keyword=${q}&page_size=4`),
    requestJson(`${base}/workbench/search?type=teacher&keyword=${q}&page_size=4`)
  ]
  const settled = await Promise.allSettled(requests)
  const fulfilled = settled.filter((item) => item.status === 'fulfilled')
  if (!fulfilled.length) throw settled[0].reason

  const items = []
  const [projects, achievements, teachers] = settled

  if (projects.status === 'fulfilled') {
    for (const row of (projects.value?.rows || []).slice(0, 3)) {
      items.push({
        id: `research-project-${row.id}`,
        icon: '🔬',
        system: 'research',
        systemLabel: '科研管理',
        kindLabel: '项目',
        title: safeText(row.project_name) || '未命名项目',
        subtitle: `编号 ${safeText(row.project_no) || '—'} · 负责人 ${safeText(row.leader) || '—'}`,
        route: '/research'
      })
    }
  }
  if (achievements.status === 'fulfilled') {
    for (const row of (achievements.value?.rows || []).slice(0, 3)) {
      items.push({
        id: `research-achievement-${row.id}`,
        icon: '🔬',
        system: 'research',
        systemLabel: '科研管理',
        kindLabel: '成果',
        title: safeText(row.title) || '未命名成果',
        subtitle: `${safeText(row.author) || '—'} · ${safeText(row.achievement_type) || '科研成果'}${row.publish_year ? ` · ${row.publish_year}` : ''}`,
        route: '/research'
      })
    }
  }
  if (teachers.status === 'fulfilled') {
    for (const row of (teachers.value?.rows || []).slice(0, 3)) {
      items.push({
        id: `research-teacher-${row.id}`,
        icon: '🔬',
        system: 'research',
        systemLabel: '科研管理',
        kindLabel: '教师',
        title: safeText(row.real_name) || '未命名教师',
        subtitle: `${safeText(row.dept) || '院系未标注'}${row.title ? ` · ${row.title}` : ''}`,
        route: '/research'
      })
    }
  }
  return items
}

/* ---------- 人事系统：人员数据（前端按姓名 / 工号过滤） ---------- */
let personnelPromise = null
function loadPersonnel() {
  if (!personnelPromise) {
    personnelPromise = requestJson(`${API_BASE.hr}/api/personnel`).then((data) => (Array.isArray(data) ? data : []))
  }
  return personnelPromise
}

async function searchHr(keyword) {
  const kw = normalize(keyword)
  const personnel = await loadPersonnel()
  return personnel
    .filter((person) => {
      const name = normalize(person.name)
      const id = normalize(person.id)
      return (name && name.includes(kw)) || (id && id.includes(kw))
    })
    .slice(0, PER_SOURCE_LIMIT)
    .map((person) => ({
      id: `hr-person-${person.id}`,
      icon: '🏢',
      system: 'hr',
      systemLabel: '人事系统',
      kindLabel: '教师档案',
      title: safeText(person.name) || '未命名人员',
      subtitle: `工号 ${safeText(person.id) || '—'}${person.positionInfo?.title ? ` · ${person.positionInfo.title}` : ''}${person.professionalTitle?.title ? ` · ${person.professionalTitle.title}` : ''}`,
      route: '/hr'
    }))
}

/* ---------- 教学系统：教师 / 学生 / 课程搜索（DRF search 过滤） ---------- */
async function searchTeaching(keyword) {
  const q = encodeURIComponent(keyword)
  const base = `${API_BASE.teaching}/api`
  const settled = await Promise.allSettled([
    requestJson(`${base}/teachers/?search=${q}&page_size=3`),
    requestJson(`${base}/students/?search=${q}&page_size=3`),
    requestJson(`${base}/courses/?search=${q}&page_size=3`)
  ])
  const fulfilled = settled.filter((item) => item.status === 'fulfilled')
  if (!fulfilled.length) throw settled[0].reason

  const items = []
  const [teachers, students, courses] = settled
  if (teachers.status === 'fulfilled') {
    for (const row of (teachers.value?.results || []).slice(0, 3)) {
      items.push({
        id: `teaching-teacher-${row.id}`,
        icon: '📚',
        system: 'teaching',
        systemLabel: '教学管理',
        kindLabel: '教师',
        title: safeText(row.name) || '未命名教师',
        subtitle: `工号 ${safeText(row.teacher_no) || '—'}${row.college_name ? ` · ${row.college_name}` : ''}`,
        route: '/teaching'
      })
    }
  }
  if (students.status === 'fulfilled') {
    for (const row of (students.value?.results || []).slice(0, 3)) {
      items.push({
        id: `teaching-student-${row.id}`,
        icon: '📚',
        system: 'teaching',
        systemLabel: '教学管理',
        kindLabel: '学生',
        title: safeText(row.name) || '未命名学生',
        subtitle: `学号 ${safeText(row.student_no) || '—'}${row.class_name ? ` · ${row.class_name}` : ''}`,
        route: '/teaching'
      })
    }
  }
  if (courses.status === 'fulfilled') {
    for (const row of (courses.value?.results || []).slice(0, 3)) {
      items.push({
        id: `teaching-course-${row.id}`,
        icon: '📚',
        system: 'teaching',
        systemLabel: '教学管理',
        kindLabel: '课程',
        title: safeText(row.name) || '未命名课程',
        subtitle: `课程编号 ${safeText(row.code) || '—'}${row.college_name ? ` · ${row.college_name}` : ''}`,
        route: '/teaching'
      })
    }
  }
  return items
}

/* ---------- 研究生系统：统一搜索 ---------- */
async function searchGraduate(keyword) {
  const q = encodeURIComponent(keyword)
  const data = await requestJson(`${API_BASE.graduate}/v1/search/?q=${q}`)
  const rows = Array.isArray(data?.flatResults) ? data.flatResults : []
  const kindLabel = { module: '模块', notice: '通知', record: '记录', analysis: '分析' }
  return rows
    .filter((row) => row.kind !== 'module')
    .slice(0, PER_SOURCE_LIMIT)
    .map((row, index) => ({
      id: `graduate-${row.kind || 'item'}-${row.id ?? index}`,
      icon: '🎓',
      system: 'graduate',
      systemLabel: '研究生管理',
      kindLabel: kindLabel[row.kind] || '记录',
      title: safeText(row.title) || '未命名记录',
      subtitle: [safeText(row.moduleName), safeText(row.summary)].filter(Boolean).join(' · ') || '研究生业务数据',
      route: '/graduate'
    }))
}

const SOURCE_DEFS = [
  { key: 'research', label: '科研管理', search: searchResearch },
  { key: 'hr', label: '人事系统', search: searchHr },
  { key: 'teaching', label: '教学管理', search: searchTeaching },
  { key: 'graduate', label: '研究生管理', search: searchGraduate }
]

/**
 * 跨系统搜索入口
 * @returns {{keyword: string, items: Array, sources: Array<{key,label,ok,count,error?}>}}
 */
export async function searchAll(keyword) {
  const q = String(keyword || '').trim()
  if (!q) return { keyword: '', items: [], sources: [] }

  const settled = await Promise.allSettled(SOURCE_DEFS.map((def) => def.search(q)))
  const items = []
  const sources = settled.map((result, index) => {
    const def = SOURCE_DEFS[index]
    if (result.status === 'fulfilled') {
      const list = Array.isArray(result.value) ? result.value : []
      items.push(...list.slice(0, PER_SOURCE_LIMIT))
      return { key: def.key, label: def.label, ok: true, count: list.length }
    }
    return { key: def.key, label: def.label, ok: false, count: 0, error: describeError(result.reason) }
  })

  return { keyword: q, items: items.slice(0, PER_SOURCE_LIMIT * SOURCE_DEFS.length), sources }
}
