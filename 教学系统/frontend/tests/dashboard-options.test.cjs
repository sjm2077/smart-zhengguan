// Run with node --test tests/dashboard-options.test.cjs from frontend/.
const test = require('node:test')
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { resolve } = require('node:path')
const ts = require('typescript')

// Compile the actual service, substituting only the HTTP transport.
const source = readFileSync(resolve(__dirname, '../src/api/dashboard.ts'), 'utf8')
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
})

function dashboard(url, pages) {
  const api = {
    async get(path, { params }) {
      assert.equal(path, url)
      assert.ok(params.page >= 1 && params.page <= pages.length)
      return pages[params.page - 1]
    },
  }
  const service = {}
  require('node:vm').runInNewContext(outputText, {
    exports: service,
    require: (name) => {
      assert.equal(name, './index')
      return { __esModule: true, default: api }
    },
  })
  return service
}

test('保留第二页的当前学期及原始字段', async () => {
  const first = Array.from({ length: 10 }, (_, id) => ({ id, is_current: false }))
  const service = dashboard('/dashboard/semesters/', [
    { count: 12, results: first, next: '/api/dashboard/semesters/?page=2' },
    { count: 12, results: [{ id: 10, is_current: true }, { id: 11 }], next: null },
  ])
  const items = await service.getSemesters()
  assert.equal(items.length, 12)
  assert.equal(items.find(item => item.is_current).id, 10)
})

test('学院接口直接返回数组时也能读取', async () => {
  const service = dashboard('/dashboard/colleges/', [[{ id: 5, name: '测试学院' }]])
  const items = await service.getColleges()
  assert.equal(items[0].name, '测试学院')
})

test('没有学院数据时返回空选项', async () => {
  const service = dashboard('/dashboard/colleges/', [{ count: 0, results: [], next: null }])
  assert.equal((await service.getColleges()).length, 0)
})

test('错误的响应格式不会交给选择框', async () => {
  const service = dashboard('/dashboard/semesters/', [{ count: 1 }])
  await assert.rejects(service.getSemesters(), /基础数据格式异常/)
})
