import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const src = fileURLToPath(new URL('../src/', import.meta.url))
const read = name => readFileSync(resolve(src, name), 'utf8')

test('登录页与业务页使用的 Element Plus 标签均在对应阶段注册', () => {
  const login = read('main.js')
  const business = login + read('businessControls.js')
  for (const file of readdirSync(src, { recursive: true }).filter(path => path.endsWith('.vue'))) {
    const code = read(file)
    const available = file.endsWith('Login.vue') ? login : business
    for (const [, tag] of code.matchAll(/<(el-[a-z-]+)\b/g)) {
      const name = tag.split('-').map(part => part[0].toUpperCase() + part.slice(1)).join('')
      assert.ok(new RegExp('\\b' + name + '\\b').test(available + code), file + ' ' + tag)
    }
  }
})
