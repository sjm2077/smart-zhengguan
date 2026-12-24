// Run with node --test tests/student-pagination.test.cjs from frontend/.
const test = require('node:test')
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { resolve } = require('node:path')
const { runInNewContext } = require('node:vm')
const ts = require('typescript')

const source = readFileSync(resolve(__dirname, '../src/utils/fetchAllPages.ts'), 'utf8')
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
})
const helper = {}
runInNewContext(outputText, { exports: helper })
const { fetchAllPages } = helper

for (const size of [100, 10]) {
  test(`每页实际返回 ${size} 条时完整读取全部 10170 条成绩`, async () => {
    const input = Array.from({ length: 10170 }, (_, index) => ({ id: index + 1 }))
    let requests = 0
    const rows = await fetchAllPages(async ({ page, page_size }) => {
      assert.equal(page, ++requests)
      assert.equal(page_size, 100)
      const results = input.slice((page - 1) * size, page * size)
      return { count: input.length, results, next: page * size < input.length ? '?page=' + (page + 1) : null }
    })
    assert.equal(requests, Math.ceil(input.length / size))
    assert.deepEqual(Array.from(rows), input)
  })
}

test('兼容没有 next 字段的分页响应和正常空表', async () => {
  const rows = await fetchAllPages(async ({ page }) => ({ count: 2, results: [{ id: page }] }))
  assert.deepEqual(Array.from(rows, row => row.id), [1, 2])
  const empty = await fetchAllPages(async () => ({ count: 0, results: [], next: null }))
  assert.equal(empty.length, 0)
})

const first = { count: 2, results: [{ id: 1 }], next: '?page=2' }
for (const [name, second, message] of [
  ['空页', { count: 2, results: [], next: '?page=3' }, /未能读取全部/],
  ['提前结束', { count: 2, results: [], next: null }, /分页信息/],
  ['重复记录', { count: 2, results: [{ id: 1 }] }, /重复/],
  ['缺少编号', { count: 2, results: [{}] }, /编号/],
  ['总数变化', { count: 3, results: [{ id: 2 }] }, /总数/],
  ['超出总数', { count: 2, results: [{ id: 2 }, { id: 3 }] }, /总数/],
  ['多余下一页', { count: 2, results: [{ id: 2 }], next: '?page=3' }, /分页信息/],
  ['缺少总数', { results: [{ id: 2 }] }, /格式/],
  ['缺少结果', { count: 2 }, /格式/],
]) {
  test(`遇到${name}时拒绝使用残缺数据`, async () => {
    await assert.rejects(fetchAllPages(async ({ page }) => {
      assert.ok(page <= 2)
      return page === 1 ? first : second
    }), message)
  })
}

test('网络中断时不会返回已取到的部分成绩', async () => {
  await assert.rejects(fetchAllPages(async ({ page }) => {
    if (page === 1) return first
    throw new Error('连接中断')
  }), /连接中断/)
})
