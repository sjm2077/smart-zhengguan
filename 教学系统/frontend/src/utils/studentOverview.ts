interface Student {
  id: number
  grade: string
  major: string
  class_name: string
  is_active?: boolean
}

interface AcademicSummary {
  gpa: number | null
  failedCount: number | null
}

// 缺少个人 GPA 时仍可按已有的不及格课程数预警。
function riskFor(gpa: number | null, failedCount: number | null): 'high' | 'mid' | null {
  if ((gpa !== null && gpa < 2.3) || (failedCount ?? 0) >= 5) return 'high'
  if ((gpa !== null && gpa < 2.75) || (failedCount ?? 0) >= 3) return 'mid'
  return null
}

export function buildOverview<T extends Student>(
  students: readonly T[],
  summaries: ReadonlyMap<number, AcademicSummary>,
  grade: string,
  major: string,
) {
  const enrolled = students.filter(student =>
    student.is_active !== false &&
    (grade === '全部' || student.grade.trim() === grade) &&
    (major === '全部' || student.major.trim() === major),
  )
  const warnings: (AcademicSummary & { student: T; riskLevel: 'high' | 'mid' })[] = []
  const groups = new Map<string, {
    students: number
    gradedCount: number
    gpaSum: number
    excellentCount: number
    warningCount: number
  }>()
  let gpaSum = 0
  let gradedCount = 0

  for (const student of enrolled) {
    const name = [
      student.grade.trim() || '未填年级',
      student.major.trim() || '未填专业',
      student.class_name?.trim() || '未分班',
    ].join(' · ')
    const group = groups.get(name) ?? {
      students: 0, gradedCount: 0, gpaSum: 0, excellentCount: 0, warningCount: 0,
    }
    group.students++
    const summary = summaries.get(student.id)
    const gpa = summary && Number.isFinite(summary.gpa) ? summary.gpa : null
    const failedCount = summary?.failedCount ?? null
    if (gpa !== null) {
      gpaSum += gpa
      gradedCount++
      group.gpaSum += gpa
      group.gradedCount++
      if (gpa >= 3.5) group.excellentCount++
    }
    const riskLevel = riskFor(gpa, failedCount)
    if (riskLevel) {
      warnings.push({ student, riskLevel, gpa, failedCount })
      group.warningCount++
    }
    groups.set(name, group)
  }

  warnings.sort((a, b) => {
    if (a.riskLevel !== b.riskLevel) return a.riskLevel === 'high' ? -1 : 1
    return (a.gpa ?? Infinity) - (b.gpa ?? Infinity) || a.student.id - b.student.id
  })
  const classes = Array.from(groups, ([name, group]) => ({
    name,
    students: group.students,
    gradedCount: group.gradedCount,
    avgGpa: group.gradedCount ? group.gpaSum / group.gradedCount : null,
    excellentRate: group.gradedCount ? group.excellentCount / group.gradedCount * 100 : null,
    warningCount: group.warningCount,
  })).sort((a, b) =>
    (b.avgGpa ?? -1) - (a.avgGpa ?? -1) || a.name.localeCompare(b.name, 'zh-CN', { numeric: true }),
  )

  return {
    students: enrolled,
    averageGpa: gradedCount ? gpaSum / gradedCount : null,
    gradedCount,
    warnings,
    classes,
  }
}
