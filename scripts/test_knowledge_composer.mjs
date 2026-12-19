// Run the actual component handlers with browser I/O stubs; no network or model calls.
import { readFileSync } from 'node:fs'
import vm from 'node:vm'
import test from 'node:test'
import assert from 'node:assert/strict'
import { computed, nextTick, ref, watch } from 'vue'

const source = readFileSync(new URL('../src/views/Knowledge.vue', import.meta.url), 'utf8')
  .split('<script setup>')[1].split('</script>')[0]
  .replace(/import[\s\S]*?from ['"][^'"]+['"]\r?\n/g, '')

function setup({ storageFails = false } = {}) {
  const requests = []
  const saved = new Map()
  const context = vm.createContext({
    computed, nextTick, ref, watch, onMounted() {},
    useAuthStore: () => ({ userInfo: { username: 'test' } }),
    localStorage: {
      setItem(key, value) {
        if (storageFails) throw new Error('QuotaExceededError')
        saved.set(key, value)
      },
      getItem: key => saved.get(key),
    },
    FileReader: class {
      readAsDataURL(file) {
        setImmediate(() => {
          if (file.fail) return this.onerror(new Error('Read failed'))
          this.result = `data:${file.type || 'application/octet-stream'};base64,${Buffer.from('test').toString('base64')}`
          this.onload()
        })
      }
    },
    fetch: async (url, options) => {
      requests.push(JSON.parse(options.body))
      return { ok: true, json: async () => ({ answer: '回复', mode: 'retrieval', citations: [] }) }
    },
  })
  vm.runInContext(source + `\n globalThis.api = {
    createSession, handleDrop, handleFiles, sendQuestion, handleEnter, retryMessage,
    question, attachments, asking, readingFiles, attachmentNotice, storageNotice, activeMessages
  }`, context)
  context.api.createSession()
  return { ...context.api, requests, saved }
}

const file = (name = 'test.txt', size = 10) => ({ name, size, type: 'text/plain' })
const drop = files => ({ dataTransfer: { files, types: ['Files'] }, preventDefault() {} })

test('dropping multiple files sends once with current question and infers image MIME', async () => {
  const app = setup()
  app.question.value = '解释附件'
  await app.handleDrop(drop([file(), { ...file('photo.png'), type: '' }]))
  assert.equal(app.requests.length, 1)
  assert.equal(app.requests[0].question, '解释附件')
  assert.equal(app.requests[0].attachments.length, 2)
  assert.equal(app.requests[0].attachments[1].type, 'image/png')
  assert.match(app.requests[0].attachments[1].data, /^data:image\/png;base64,/)
  assert.equal(app.attachments.value.length, 0)
  assert.equal(app.activeMessages.value.length, 2)
  assert.ok(![...app.saved.values()][0].includes('base64'))
})

test('paperclip only stages files until manual send', async () => {
  const app = setup()
  await app.handleFiles({ target: { files: [file()], value: 'test.txt' } })
  assert.equal(app.requests.length, 0)
  assert.equal(app.attachments.value.length, 1)
  await app.sendQuestion()
  assert.equal(app.requests.length, 1)
})

test('file read and in-flight request prevent duplicate submission', async () => {
  const app = setup()
  app.question.value = '问题'
  const pending = app.handleDrop(drop([file()]))
  assert.equal(app.readingFiles.value, true)
  await app.sendQuestion()
  await app.handleDrop(drop([file('second.txt')]))
  await pending
  assert.equal(app.requests.length, 1)
  assert.equal(app.requests[0].attachments.length, 1)
  app.asking.value = true
  await app.handleDrop(drop([file('third.txt')]))
  assert.equal(app.requests.length, 1)
})

test('invalid and unreadable files show errors without sending an empty request', async () => {
  const app = setup()
  await app.handleDrop(drop([file('huge.txt', 9 * 1024 * 1024), file('bad.exe'), { ...file(), fail: true }]))
  assert.equal(app.requests.length, 0)
  assert.match(app.attachmentNotice.value, /8 MB/)
  assert.match(app.attachmentNotice.value, /不支持/)
  assert.match(app.attachmentNotice.value, /读取失败/)
  assert.equal(app.readingFiles.value, false)
})

test('maximum attachment count is enforced and accepted files still send', async () => {
  const app = setup()
  await app.handleDrop(drop(Array.from({ length: 6 }, (_, i) => file(`${i}.txt`))))
  assert.equal(app.requests.length, 1)
  assert.equal(app.requests[0].attachments.length, 5)
  assert.match(app.attachmentNotice.value, /最多 5/)
})

test('storage quota failure does not prevent attachment submission', async () => {
  const app = setup({ storageFails: true })
  await app.handleDrop(drop([file()]))
  assert.equal(app.requests.length, 1)
  assert.equal(app.asking.value, false)
  assert.match(app.storageNotice.value, /暂未保存/)
})

test('IME Enter and link drops keep their default behavior', async () => {
  const app = setup()
  app.question.value = '正在输入'
  const unexpected = () => assert.fail('Should not cancel default behavior')
  app.handleEnter({ isComposing: true, preventDefault: unexpected })
  await app.handleDrop({ dataTransfer: { types: ['text/uri-list'], files: [] }, preventDefault: unexpected })
  assert.equal(app.requests.length, 0)
})

test('retry after reload requests the missing file instead of silently dropping it', async () => {
  const app = setup()
  await app.retryMessage({ role: 'user', attachments: [{ name: 'test.txt' }] })
  assert.equal(app.requests.length, 0)
  assert.match(app.attachmentNotice.value, /重新选择/)
})
