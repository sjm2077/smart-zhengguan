// Run with node --test tests/student-overview.test.cjs from frontend/.
const test = require('node:test')
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { resolve } = require('node:path')
const { runInNewContext } = require('node:vm')
const ts = require('typescript')

const source = readFileSync(resolve(__dirname, '../src/utils/studentOverview.ts'), 'utf8')
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
})
const helper = {}
runInNewContext(outputText, { exports: helper })
const { buildOverview } = helper
const student = (id, fields = {}) => ({ id, grade: '2025级', major: '行政管理', class_name: '一班', ...fields })

test('仅按在籍档案汇总，年级、专业共同筛选并支持新增学生', () => {
  const students = [student(1), student(2, { is_active: false }), student(3, { grade: '2024级' }), student(4, { major: '国际政治' })]
  const data = new Map([[2, { gpa: 1, failedCount: 5 }]])
  const all = buildOverview(students, data, '全部', '全部')
  assert.equal(all.students.length, 3)
  assert.equal(all.warnings.length, 0)
  students.push(student(5, { is_active: true }))
  const filtered = buildOverview(students, data, '2025级', '行政管理')
  assert.deepEqual(filtered.students.map(row => row.id), [1, 5])
  assert.equal(filtered.classes.length, 1)
})

test('个人 GPA 为零也计入均值，未提供成绩的学生不进入 GPA 和优秀率分母', () => {
  const data = new Map([[1, { gpa: 3.5, failedCount: 0 }], [2, { gpa: 0, failedCount: 1 }]])
  const result = buildOverview([student(1), student(2), student(3)], data, '全部', '全部')
  assert.equal(result.averageGpa, 1.75)
  assert.equal(result.gradedCount, 2)
  const group = result.classes[0]
  assert.equal(group.students, 3)
  assert.equal(group.gradedCount, 2)
  assert.equal(group.avgGpa, 1.75)
  assert.equal(group.excellentRate, 50)
  assert.equal(group.warningCount, 1)
})

test('同名班级区分年级和专业，未分班学生单列，无 GPA 的班级排在最后', () => {
  const students = [student(1), student(2, { grade: '2024级' }), student(3, { major: '国际政治' }), student(4, { class_name: ' ' })]
  const data = new Map([[1, { gpa: 3, failedCount: 0 }], [2, { gpa: 3.7, failedCount: 0 }]])
  const result = buildOverview(students, data, '全部', '全部')
  assert.equal(result.classes.length, 4)
  assert.equal(result.classes[0].name, '2024级 · 行政管理 · 一班')
  assert.equal(result.classes[1].name, '2025级 · 行政管理 · 一班')
  assert.ok(result.classes.some(row => row.name.endsWith('未分班')))
  assert.equal(result.classes.at(-1).avgGpa, null)
  assert.equal(result.classes.at(-1).excellentRate, null)
})

test('预警按 GPA 或未通过门数判级，高风险优先，保留全部名单', () => {
  const sample = [[2.3, 0], [2.75, 2], [2.29, 0], [3.5, 5], [null, 3], [null, null], [3.7, 4]]
  const data = new Map(sample.map(([gpa, failedCount], i) => [i, { gpa, failedCount }]))
  const result = buildOverview(sample.map((_, i) => student(i)), data, '全部', '全部')
  assert.deepEqual(Array.from(result.warnings, w => [w.student.id, w.riskLevel]),
    [[2, 'high'], [3, 'high'], [0, 'mid'], [6, 'mid'], [4, 'mid']])
  const many = Array.from({ length: 12 }, (_, i) => student(i))
  const allRisk = new Map(many.map(row => [row.id, { gpa: 2.4, failedCount: 0 }]))
  assert.equal(buildOverview(many, allRisk, '全部', '全部').warnings.length, 12)
})

test('没有 GPA 或筛选无匹配档案时保留空值', () => {
  const data = new Map([[1, { gpa: null, failedCount: null }]])
  for (const grade of ['2025级', '2026级']) {
    const result = buildOverview([student(1)], data, grade, '全部')
    assert.equal(result.averageGpa, null)
    assert.equal(result.gradedCount, 0)
    assert.equal(result.warnings.length, 0)
    assert.equal(result.students.length, grade === '2025级' ? 1 : 0)
  }
})
