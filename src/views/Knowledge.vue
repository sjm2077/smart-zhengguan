<template>
  <div class="knowledge-page">
    <header class="knowledge-header">
      <div>
        <div class="eyebrow">学院知识库</div>
        <h1>知识库问答</h1>
      </div>
      <div class="service-summary" :class="{ offline }">
        <span class="status-dot"></span>
        <div>
          <strong>{{ offline ? '服务离线' : '服务正常' }}</strong>
          <span>{{ modeText }} · 索引 {{ indexTime }}</span>
        </div>
        <button class="icon-button" title="刷新服务状态" @click="loadStatus">
          <RefreshCw :size="17" />
        </button>
      </div>
    </header>

    <div v-if="offline" class="offline-banner" role="status">
      <CircleAlert :size="18" />
      <span>知识库服务未连接。当前不会生成或伪造回答，已发送问题会保留，可在服务恢复后重试。</span>
    </div>

    <div class="agent-shell" :class="{ 'evidence-closed': !evidenceOpen }">
      <aside class="session-panel">
        <button class="new-session" @click="createSession">
          <Plus :size="17" />
          新建会话
        </button>

        <div class="session-heading">历史会话</div>
        <div class="session-list">
          <button
            v-for="session in sortedSessions"
            :key="session.id"
            class="session-item"
            :class="{ active: session.id === activeSessionId }"
            @click="selectSession(session.id)"
          >
            <MessageSquare :size="16" />
            <span class="session-copy">
              <strong>{{ session.title }}</strong>
              <small>{{ formatSessionTime(session.updatedAt) }}</small>
            </span>
            <span class="session-actions" @click.stop>
              <button title="重命名会话" @click="beginRename(session)"><Pencil :size="14" /></button>
              <button title="删除会话" @click="removeSession(session.id)"><Trash2 :size="14" /></button>
            </span>
          </button>
          <div v-if="!sessions.length" class="session-empty">暂无历史会话</div>
        </div>

        <div class="session-foot">
          <Database :size="15" />
          <span>{{ status.doc_count || 0 }} 文档 · {{ status.chunk_count || 0 }} 分块</span>
        </div>
      </aside>

      <main class="conversation-panel" @dragenter="handleDragEnter" @dragover="handleDragOver" @dragleave="handleDragLeave" @drop="handleDrop">
        <div v-if="dragDepth > 0" class="drop-overlay">{{ asking || readingFiles ? '请等待当前处理完成后再拖入' : '松开即可添加图片或文件' }}</div>
        <div class="conversation-toolbar">
          <div>
            <strong>{{ activeSession?.title || '新会话' }}</strong>
            <span>本地命中直接回答 · 未命中再由大模型辅助</span>
          </div>
          <button class="evidence-toggle" :class="{ active: evidenceOpen }" @click="evidenceOpen = !evidenceOpen">
            <PanelRight :size="17" />
            本轮证据
            <span>{{ selectedCitations.length }}</span>
          </button>
        </div>

        <div ref="chatRef" class="message-stream">
          <div v-if="!activeMessages.length" class="welcome-state">
            <div class="welcome-mark"><Sparkles :size="28" /></div>
            <h2>从学院公开资料中查找答案</h2>
            <p>优先查找官网通知、教师主页、学术成果、制度文件和论文题录；未命中时由大模型辅助，并明确标注。支持拖入图片或文件自动发送。</p>
            <div class="quick-grid">
              <button v-for="item in quickQuestions" :key="item" @click="sendQuestion(item)">
                <Search :size="15" />
                {{ item }}
              </button>
            </div>
          </div>

          <article v-for="message in activeMessages" :key="message.id" class="message" :class="message.role">
            <div class="message-avatar">
              <User v-if="message.role === 'user'" :size="17" />
              <Bot v-else :size="17" />
            </div>
            <div class="message-content">
              <div class="message-head">
                <strong>{{ message.role === 'user' ? '你' : '知识库智能体' }}</strong>
                <span>{{ formatMessageTime(message.createdAt) }}</span>
                <button v-if="!asking" class="message-delete" title="删除这组问答" @click="deleteMessage(message)"><Trash2 :size="13" /></button>
              </div>
              <div v-if="message.role === 'assistant'" class="answer-format">
                <p v-if="message.sources && message.text" class="answer-summary">{{ message.text }}</p>
                <template v-for="(part, partIndex) in answerParts(message)" :key="partIndex">
                  <p v-if="part.type === 'intro'" class="answer-intro">{{ part.text }}</p>
                  <p v-else-if="part.type === 'plain'" class="answer-plain">{{ part.text }}</p>
                  <section v-else class="answer-source">
                    <header>
                      <span>[{{ part.index }}]</span>
                      <strong>{{ part.title }}</strong>
                      <small v-if="part.meta">{{ part.meta }}</small>
                    </header>
                    <p class="source-body" :class="{ expanded: isSourceExpanded(message.id, partIndex) }">{{ part.body }}</p>
                    <button v-if="part.body.length > 260" class="source-toggle" @click="toggleSource(message.id, partIndex)">
                      {{ isSourceExpanded(message.id, partIndex) ? '收起' : '展开全文' }}
                    </button>
                  </section>
                </template>
              </div>
              <div v-else-if="message.text" class="message-text">{{ message.text }}</div>
              <div v-if="message.attachments?.length" class="message-attachments">
                <span v-for="file in message.attachments" :key="file.id">{{ file.name }}</span>
              </div>

              <div v-if="message.role === 'assistant' && message.status !== 'failed'" class="answer-meta">
                <span>{{ message.meta?.mode === 'llm' ? '模型生成' : '检索摘录' }}</span>
                <span v-if="message.meta?.tools?.length">{{ message.meta.tools.join(' / ') }}</span>
                <button v-if="message.citations?.length" @click="showEvidence(message)">
                  {{ message.citations.length }} 条引用
                  <ChevronRight :size="14" />
                </button>
              </div>

              <div v-if="message.status === 'failed'" class="failed-actions">
                <CircleAlert :size="16" />
                <span>发送失败，问题已保留。</span>
                <button @click="retryMessage(message)"><RotateCcw :size="14" />重新发送</button>
              </div>

              <div v-if="message.citations?.length" class="citation-strip">
                <button
                  v-for="(citation, index) in message.citations"
                  :key="citation.url || citation.title || index"
                  @click="showEvidence(message, index)"
                >
                  [{{ index + 1 }}] {{ citation.title || citation.source }}
                </button>
              </div>
            </div>
          </article>

          <article v-if="asking" class="message assistant">
            <div class="message-avatar"><Bot :size="17" /></div>
            <div class="message-content">
              <div class="message-head"><strong>知识库智能体</strong></div>
              <div class="thinking"><span></span><span></span><span></span>正在检索并核对来源</div>
            </div>
          </article>
        </div>

        <div class="composer-wrap">
          <p v-if="attachmentNotice" class="attachment-notice" role="status">{{ attachmentNotice }}</p>
          <p v-if="storageNotice" class="attachment-notice" role="status">{{ storageNotice }}</p>
          <div v-if="attachments.length" class="attachment-list">
            <div v-for="file in attachments" :key="file.id" class="attachment-chip">
              <span>{{ file.name }}</span><small>{{ formatBytes(file.size) }}</small>
              <button title="移除附件" :disabled="readingFiles" @click="removeAttachment(file.id)"><X :size="13" /></button>
            </div>
          </div>
          <div class="composer">
            <input ref="fileInput" type="file" multiple hidden accept=".txt,.md,.csv,.json,.pdf,.docx,.png,.jpg,.jpeg,.webp" @change="handleFiles" />
            <button class="attach-button" title="添加图片或文件" :disabled="asking || readingFiles" @click="fileInput?.click()"><Paperclip :size="18" /></button>
            <textarea
              ref="questionInput"
              v-model="question"
              rows="1"
              maxlength="500"
              placeholder="输入问题，可拖入图片或文件作为补充"
              @keydown.enter.exact="handleEnter"
            ></textarea>
            <button class="send-button" title="发送" :disabled="asking || readingFiles || (!question.trim() && !attachments.length)" @click="sendQuestion()">
              <Send :size="18" />
            </button>
          </div>
          <div class="attachment-help">{{ readingFiles ? '正在读取附件…' : '拖入即添加附件 · 输入问题后手动发送 · 最多 5 个文件，每个不超过 8 MB' }}</div>
          <div class="composer-note">
            <span>内容按当前账号 {{ uid }} 本地保存</span>
            <span>{{ question.length }}/500</span>
          </div>
        </div>
      </main>

      <aside v-if="evidenceOpen" class="evidence-panel">
        <div class="evidence-head">
          <div>
            <strong>本次回答使用的证据</strong>
            <span>{{ selectedCitations.length }} 条来源</span>
          </div>
          <button class="icon-button" title="收起证据栏" @click="evidenceOpen = false"><X :size="17" /></button>
        </div>

        <div class="source-coverage">
          <span>A 级官网数据</span>
          <p>教师名录 {{ status.faculty_count || 0 }} 人 · 学术成果 {{ status.achievement?.total || 0 }} 条</p>
        </div>

        <div class="evidence-list">
          <article
            v-for="(citation, index) in selectedCitations"
            :key="citation.url || citation.title || index"
            class="evidence-card"
            :class="{ focused: index === focusedCitation }"
          >
            <div class="evidence-number">[{{ index + 1 }}]</div>
            <h3>{{ citation.title || '未命名来源' }}</h3>
            <div class="evidence-meta">
              <span>{{ citation.source || '学院知识库' }}</span>
              <span>{{ citation.date || '发布日期未标注' }}</span>
            </div>
            <p v-if="citation.snippet || citation.text">{{ cleanExcerpt(citation.snippet || citation.text, citation.title) }}</p>
            <a v-if="citation.url" :href="citation.url" target="_blank" rel="noopener">
              查看原文 <ExternalLink :size="14" />
            </a>
            <span v-else class="no-link">该条目无公开原文链接</span>
          </article>
          <div v-if="!selectedCitations.length" class="evidence-empty">
            <FileSearch :size="28" />
            <p>选择一条带引用的回答后，在这里核验证据。</p>
          </div>
        </div>
      </aside>
    </div>

    <div v-if="renamingSession" class="modal-backdrop" @click.self="renamingSession = null">
      <form class="rename-dialog" @submit.prevent="confirmRename">
        <h2>重命名会话</h2>
        <input v-model="renameValue" maxlength="40" autofocus />
        <div>
          <button type="button" @click="renamingSession = null">取消</button>
          <button type="submit" class="primary">保存</button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import {
  Bot, ChevronRight, CircleAlert, Database, ExternalLink, FileSearch, MessageSquare,
  Paperclip, PanelRight, Pencil, Plus, RefreshCw, RotateCcw, Search, Send, Sparkles, Trash2,
  User, X
} from '@lucide/vue'
import { useAuthStore } from '../stores/auth'

const KB_BASE = '/kb'
const STORE_VERSION = 1
const authStore = useAuthStore()
const uid = computed(() => authStore.userInfo?.username || String(authStore.userInfo?.id || 'guest'))
const storageKey = computed(() => `zg:knowledge:sessions:v${STORE_VERSION}:${uid.value}`)

const status = ref({})
const offline = ref(false)
const sessions = ref([])
const activeSessionId = ref('')
const question = ref('')
const attachments = ref([])
const fileInput = ref(null)
const questionInput = ref(null)
const expandedSources = ref({})
const asking = ref(false)
const readingFiles = ref(false)
const dragDepth = ref(0)
const attachmentNotice = ref('')
const storageNotice = ref('')
const chatRef = ref(null)
const evidenceOpen = ref(true)
const evidenceMessageId = ref('')
const focusedCitation = ref(-1)
const renamingSession = ref(null)
const renameValue = ref('')

const quickQuestions = [
  '学院师资和科研规模如何？',
  '学院官网最近公开了哪些学术成果？',
  '博士后招收条件是什么？',
  '研究生奖学金评审有哪些要求？'
]

const activeSession = computed(() => sessions.value.find(item => item.id === activeSessionId.value))
const activeMessages = computed(() => activeSession.value?.messages || [])
const sortedSessions = computed(() => [...sessions.value].sort((a, b) => b.updatedAt - a.updatedAt))
const selectedMessage = computed(() => {
  const explicit = activeMessages.value.find(item => item.id === evidenceMessageId.value)
  if (explicit) return explicit
  return [...activeMessages.value].reverse().find(item => item.citations?.length)
})
const selectedCitations = computed(() => selectedMessage.value?.citations || [])
const modeText = computed(() => {
  if (status.value.llm_mode === 'direct') return '检索优先 · 大模型直连辅助'
  if (status.value.llm_mode === 'proxy') return '检索优先 · 大模型代理辅助'
  return '纯检索模式'
})
const indexTime = computed(() => formatIndexTime(status.value.built_at))

function makeId(prefix) {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

function makeSession() {
  const now = Date.now()
  return { id: makeId('session'), title: '新会话', createdAt: now, updatedAt: now, messages: [] }
}

function saveSessions() {
  try {
    // 大附件仅在当前页面内存保留，避免 base64 挤满 localStorage 而阻断发送。
    localStorage.setItem(storageKey.value, JSON.stringify({
      activeSessionId: activeSessionId.value,
      sessions: sessions.value
    }, (key, value) => key === 'attachments' && Array.isArray(value)
      ? value.map(({ data, ...file }) => file) : value))
    storageNotice.value = ''
  } catch {
    storageNotice.value = '浏览器存储空间不足或不可用，当前仍可发送；本次会话暂未保存。'
  }
}

function restoreSessions() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey.value) || 'null')
    sessions.value = Array.isArray(saved?.sessions) ? saved.sessions : []
    activeSessionId.value = sessions.value.some(item => item.id === saved?.activeSessionId)
      ? saved.activeSessionId
      : sessions.value[0]?.id || ''
  } catch {
    sessions.value = []
    activeSessionId.value = ''
  }
  if (!sessions.value.length) createSession()
}

function createSession() {
  const session = makeSession()
  sessions.value.push(session)
  activeSessionId.value = session.id
  evidenceMessageId.value = ''
  question.value = ''
  saveSessions()
}

function selectSession(id) {
  activeSessionId.value = id
  evidenceMessageId.value = ''
  focusedCitation.value = -1
  saveSessions()
  scrollChat()
}

function removeSession(id) {
  const session = sessions.value.find(item => item.id === id)
  if (!session || !window.confirm(`删除会话“${session.title}”？此操作仅删除当前账号的本地记录。`)) return
  sessions.value = sessions.value.filter(item => item.id !== id)
  if (!sessions.value.length) {
    createSession()
    return
  }
  if (activeSessionId.value === id) activeSessionId.value = sortedSessions.value[0].id
  saveSessions()
}

function beginRename(session) {
  renamingSession.value = session
  renameValue.value = session.title
}

function confirmRename() {
  const value = renameValue.value.trim()
  if (!value || !renamingSession.value) return
  renamingSession.value.title = value
  renamingSession.value.updatedAt = Date.now()
  renamingSession.value = null
  saveSessions()
}

async function getJSON(url, options) {
  const response = await fetch(url, options)
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return response.json()
}

async function loadStatus() {
  try {
    status.value = await getJSON(`${KB_BASE}/stats`)
    offline.value = false
  } catch {
    offline.value = true
  }
}

async function sendQuestion(preset = null) {
  // 预置问题传入文本；点击发送或回车时读取当前输入框内容。
  const typedText = (preset === null ? question.value : preset).trim()
  const fallbackText = attachments.value.length ? '请结合附件内容回答。' : ''
  if ((!typedText && !fallbackText) || asking.value || readingFiles.value) return
  if (!activeSession.value) createSession()

  const session = activeSession.value
  const messageAttachments = attachments.value.map(({ data, ...file }) => ({ ...file, data }))
  const userMessage = { id: makeId('message'), role: 'user', text: typedText, attachments: messageAttachments, createdAt: Date.now(), status: 'sending' }
  session.messages.push(userMessage)
  if (session.messages.length === 1) session.title = (typedText || messageAttachments[0]?.name || '附件问答').slice(0, 24)
  session.updatedAt = Date.now()
  question.value = ''
  attachments.value = []
  saveSessions()
  scrollChat()
  await requestAnswer(session, userMessage)
}

async function requestAnswer(session, userMessage) {
  asking.value = true
  userMessage.status = 'sending'
  saveSessions()
  try {
    const data = await getJSON(`${KB_BASE}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: userMessage.text || '请结合附件内容回答。', uid: uid.value, attachments: userMessage.attachments || [] })
    })
    userMessage.status = 'sent'
    const assistantMessage = {
      id: makeId('message'),
      role: 'assistant',
      text: data.answer || '知识库未返回可用答案。',
      createdAt: Date.now(),
      status: 'sent',
      meta: { mode: data.mode, tools: data.tools_used || [] },
      citations: data.citations || [],
      sources: data.mode === 'llm' ? (data.sources || '') : ''
    }
    session.messages.push(assistantMessage)
    evidenceMessageId.value = assistantMessage.id
    focusedCitation.value = -1
    offline.value = false
  } catch {
    userMessage.status = 'failed'
    offline.value = true
  } finally {
    session.updatedAt = Date.now()
    asking.value = false
    saveSessions()
    scrollChat()
  }
}

async function retryMessage(message) {
  if (asking.value || readingFiles.value || message.role !== 'user') return
  if (message.attachments?.some(file => !file.data)) {
    attachmentNotice.value = '刷新后附件内容不会保留，请重新选择或拖入原文件发送。'
    return
  }
  await requestAnswer(activeSession.value, message)
}

function showEvidence(message, index = -1) {
  evidenceMessageId.value = message.id
  focusedCitation.value = index
  evidenceOpen.value = true
}

async function handleFiles(event) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  await addFiles(files)
}

async function addFiles(files) {
  if (asking.value || readingFiles.value) {
    attachmentNotice.value = '当前正在处理，请完成后再添加附件。'
    return 0
  }
  readingFiles.value = true
  attachmentNotice.value = ''
  const errors = []
  let added = 0
  const imageTypes = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp' }
  try {
    for (const file of files) {
      const ext = file.name.split('.').pop().toLowerCase()
      if (!['txt', 'md', 'csv', 'json', 'pdf', 'docx', ...Object.keys(imageTypes)].includes(ext)) {
        errors.push(`${file.name}：不支持此文件类型`)
        continue
      }
      if (attachments.value.length >= 5 || file.size > 8 * 1024 * 1024) {
        errors.push(`${file.name}：最多 5 个附件，单个不超过 8 MB`)
        continue
      }
      try {
        let data = await readFile(file)
        if (imageTypes[ext]) data = data.replace(/^data:[^;,]*/, `data:${imageTypes[ext]}`)
        attachments.value.push({ id: makeId('file'), name: file.name, type: imageTypes[ext] || file.type || 'application/octet-stream', size: file.size, data })
        added += 1
      } catch {
        errors.push(`${file.name}：读取失败，请重新选择`)
      }
    }
  } finally {
    readingFiles.value = false
    attachmentNotice.value = errors.join('；')
  }
  return added
}

function isFileDrag(event) {
  return Array.from(event.dataTransfer?.types || []).includes('Files')
}

function handleDragEnter(event) {
  if (!isFileDrag(event)) return
  event.preventDefault()
  dragDepth.value += 1
}

function handleDragOver(event) {
  if (!isFileDrag(event)) return
  event.preventDefault()
  event.dataTransfer.dropEffect = asking.value || readingFiles.value ? 'none' : 'copy'
}

function handleDragLeave(event) {
  if (!isFileDrag(event)) return
  dragDepth.value = Math.max(0, dragDepth.value - 1)
}

async function handleDrop(event) {
  dragDepth.value = 0
  const files = Array.from(event.dataTransfer?.files || [])
  if (!isFileDrag(event) && !files.length) return
  event.preventDefault()
  // 拖入只添加附件，必须由用户输入问题后手动发送。
  if (await addFiles(files)) {
    attachmentNotice.value = '附件已添加，请输入问题后发送。'
    questionInput.value?.focus()
  }
}

function handleEnter(event) {
  if (event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  sendQuestion()
}

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result || ''))
    reader.onerror = reject
    reader.readAsDataURL(file)
  })
}

function removeAttachment(id) {
  attachments.value = attachments.value.filter(file => file.id !== id)
}

function normalizeExcerpt(value) {
  return String(value || '')
    .replace(/\s+/g, ' ')
    .replace(/\s*([一二三四五六七八九十]+、)/g, '\n$1')
    .replace(/\s*(\d{1,2})[.、](?=\s*[\u4e00-\u9fa5])/g, '\n$1. ')
    .replace(/\s*\n\s*/g, '\n')
    .trim()
}

function cleanExcerpt(value, title) {
  let text = normalizeExcerpt(value)
  if (title && text.startsWith(title)) text = text.slice(title.length).trim()
  return text
    .replace(/发布日期[:：]\s*\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?\s*/g, '')
    .replace(/(作者|来源|点击)[:：]\s*\S*\s*/g, '')
    .replace(/\s{2,}/g, ' ')
    .trim()
}

function parseAnswer(text) {
  const raw = String(text || '').trim()
  const marker = raw.indexOf('【')
  const intro = (marker > 0 ? raw.slice(0, marker) : '').trim()
  const body = marker > 0 ? raw.slice(marker) : raw
  const pattern = /\[(\d+)\]\s*《([^》]+)》\s*(?:（([^）]*)）)?/g
  const matches = [...body.matchAll(pattern)]
  const parts = []
  if (intro) parts.push({ type: 'intro', text: intro })
  if (!matches.length) {
    parts.push({ type: 'plain', text: normalizeExcerpt(body) })
    return parts
  }
  matches.forEach((match, index) => {
    const start = match.index + match[0].length
    const end = index + 1 < matches.length ? matches[index + 1].index : body.length
    parts.push({
      type: 'result',
      index: match[1],
      title: match[2],
      meta: (match[3] || '').trim(),
      body: cleanExcerpt(body.slice(start, end), match[2])
    })
  })
  return parts
}

function answerParts(message) {
  if (message.sources) return parseAnswer(message.sources).filter(part => part.type === 'result')
  return parseAnswer(message.text)
}

function isSourceExpanded(messageId, index) {
  return Boolean(expandedSources.value[`${messageId}:${index}`])
}

function toggleSource(messageId, index) {
  const key = `${messageId}:${index}`
  expandedSources.value = { ...expandedSources.value, [key]: !expandedSources.value[key] }
}

function deleteMessage(message) {
  if (asking.value) return
  const session = activeSession.value
  if (!session) return
  const index = session.messages.findIndex(item => item.id === message.id)
  if (index < 0) return
  const start = message.role === 'assistant' && session.messages[index - 1]?.role === 'user' ? index - 1 : index
  const paired = session.messages[start]?.role === 'user' && session.messages[start + 1]?.role === 'assistant'
  session.messages.splice(start, paired ? 2 : 1)
  if (!session.messages.length) session.title = '新会话'
  session.updatedAt = Date.now()
  saveSessions()
}

function formatBytes(value) {
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / 1024 / 1024).toFixed(1)} MB`
}

function scrollChat() {
  nextTick(() => {
    if (chatRef.value) chatRef.value.scrollTop = chatRef.value.scrollHeight
  })
}

function formatIndexTime(value) {
  if (!value) return '时间未知'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? String(value).slice(0, 16) : date.toLocaleString('zh-CN', { hour12: false })
}

function formatSessionTime(value) {
  const date = new Date(value)
  const today = new Date()
  if (date.toDateString() === today.toDateString()) return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })
  return date.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' })
}

function formatMessageTime(value) {
  return new Date(value).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })
}

watch(uid, restoreSessions)
onMounted(() => {
  restoreSessions()
  loadStatus()
  scrollChat()
})
</script>

<style scoped>
.conversation-panel { position: relative; }
.drop-overlay { position: absolute; inset: 0; z-index: 25; display: grid; place-items: center; pointer-events: none; border: 2px dashed #68d8f1; border-radius: 8px; background: rgba(5, 28, 48, .92); color: #c6f5ff; font-size: 18px; }
.attachment-notice { max-width: 820px; margin: 0 auto 8px; color: #ffd49b; font-size: 12px; }
.attachment-help { max-width: 820px; margin: 7px auto 0; color: rgba(232,246,255,.5); font-size: 11px; }
.knowledge-page { min-height: 100%; color: #eaf6ff; display: flex; flex-direction: column; gap: 12px; }
.knowledge-header { display: flex; align-items: center; justify-content: space-between; gap: 20px; }
.eyebrow { color: #57d9f7; font-size: 12px; margin-bottom: 4px; }
h1 { margin: 0; font-size: 24px; font-weight: 650; letter-spacing: 0; }
.service-summary { min-width: 270px; display: flex; align-items: center; gap: 10px; padding: 9px 10px 9px 12px; border: 1px solid rgba(70, 210, 171, .25); border-radius: 7px; background: rgba(12, 48, 64, .65); }
.service-summary.offline { border-color: rgba(255, 112, 112, .35); background: rgba(80, 24, 32, .45); }
.status-dot { width: 8px; height: 8px; border-radius: 50%; background: #46d2ab; box-shadow: 0 0 9px rgba(70, 210, 171, .8); }
.offline .status-dot { background: #ff7070; box-shadow: 0 0 9px rgba(255, 112, 112, .7); }
.service-summary div { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.service-summary strong { font-size: 13px; }
.service-summary span { color: rgba(235, 247, 255, .58); font-size: 11px; }
.icon-button { width: 32px; height: 32px; display: inline-grid; place-items: center; border: 0; border-radius: 6px; color: #bcefff; background: transparent; cursor: pointer; }
.icon-button:hover { background: rgba(255,255,255,.08); }
.offline-banner { display: flex; align-items: center; gap: 9px; padding: 9px 12px; color: #ffd1d1; border: 1px solid rgba(255, 112, 112, .3); border-radius: 6px; background: rgba(112, 28, 39, .35); font-size: 13px; }
.agent-shell { flex: 1; min-height: 610px; display: grid; grid-template-columns: 230px minmax(430px, 1fr) 310px; overflow: hidden; border: 1px solid rgba(81, 184, 220, .22); border-radius: 8px; background: rgba(5, 18, 38, .72); box-shadow: 0 18px 55px rgba(0,0,0,.22); }
.agent-shell.evidence-closed { grid-template-columns: 230px minmax(430px, 1fr); }
.session-panel, .evidence-panel { min-width: 0; background: rgba(5, 19, 37, .78); }
.session-panel { display: flex; flex-direction: column; padding: 12px; border-right: 1px solid rgba(81, 184, 220, .16); }
.new-session { height: 40px; display: flex; align-items: center; justify-content: center; gap: 8px; border: 1px solid rgba(73, 204, 237, .4); border-radius: 6px; color: #dff8ff; background: rgba(17, 103, 130, .28); cursor: pointer; }
.new-session:hover { background: rgba(17, 121, 151, .4); }
.session-heading { margin: 18px 7px 8px; color: rgba(235, 247, 255, .45); font-size: 11px; }
.session-list { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
.session-item { position: relative; width: 100%; min-height: 56px; display: flex; align-items: center; gap: 9px; padding: 8px; border: 1px solid transparent; border-radius: 6px; color: rgba(232, 246, 255, .72); text-align: left; background: transparent; cursor: pointer; }
.session-item:hover, .session-item.active { color: #fff; background: rgba(50, 142, 173, .16); border-color: rgba(73, 204, 237, .18); }
.session-item > svg { flex: 0 0 auto; color: #75cde5; }
.session-copy { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 4px; }
.session-copy strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; font-weight: 550; }
.session-copy small { color: rgba(232, 246, 255, .36); font-size: 10px; }
.session-actions { display: none; align-items: center; }
.session-item:hover .session-actions, .session-item.active .session-actions { display: flex; }
.session-actions button { width: 25px; height: 25px; display: grid; place-items: center; padding: 0; border: 0; border-radius: 4px; color: rgba(232,246,255,.6); background: transparent; cursor: pointer; }
.session-actions button:hover { color: #fff; background: rgba(255,255,255,.09); }
.session-empty { padding: 30px 10px; text-align: center; color: rgba(232,246,255,.35); font-size: 12px; }
.session-foot { display: flex; align-items: center; gap: 7px; padding: 11px 7px 2px; border-top: 1px solid rgba(81,184,220,.12); color: rgba(232,246,255,.42); font-size: 11px; }
.conversation-panel { min-width: 0; display: flex; flex-direction: column; background: linear-gradient(180deg, rgba(10, 33, 61, .45), rgba(7, 23, 45, .52)); }
.conversation-toolbar { min-height: 58px; display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 8px 16px; border-bottom: 1px solid rgba(81,184,220,.14); }
.conversation-toolbar > div { min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.conversation-toolbar strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; }
.conversation-toolbar span { color: rgba(232,246,255,.42); font-size: 11px; }
.evidence-toggle { display: flex; align-items: center; gap: 6px; padding: 7px 9px; border: 1px solid rgba(81,184,220,.2); border-radius: 6px; color: rgba(232,246,255,.7); background: rgba(255,255,255,.03); cursor: pointer; }
.evidence-toggle.active { color: #6cddf6; border-color: rgba(108,221,246,.42); }
.evidence-toggle span { min-width: 18px; height: 18px; display: grid; place-items: center; border-radius: 9px; color: #041822; background: #68d8f1; font-size: 10px; }
.message-stream { flex: 1; min-height: 0; overflow-y: auto; padding: 24px clamp(18px, 5vw, 70px); }
.welcome-state { max-width: 680px; margin: 60px auto 0; text-align: center; }
.welcome-mark { width: 54px; height: 54px; display: grid; place-items: center; margin: 0 auto 17px; border: 1px solid rgba(104,216,241,.35); border-radius: 8px; color: #68d8f1; background: rgba(25,111,137,.2); }
.welcome-state h2 { margin: 0 0 9px; font-size: 21px; letter-spacing: 0; }
.welcome-state p { max-width: 570px; margin: 0 auto; color: rgba(232,246,255,.55); font-size: 13px; line-height: 1.7; }
.quick-grid { margin-top: 26px; display: grid; grid-template-columns: 1fr 1fr; gap: 8px; text-align: left; }
.quick-grid button { min-height: 44px; display: flex; align-items: center; gap: 9px; padding: 9px 11px; border: 1px solid rgba(81,184,220,.18); border-radius: 6px; color: rgba(232,246,255,.72); background: rgba(255,255,255,.025); cursor: pointer; }
.quick-grid button:hover { color: #fff; border-color: rgba(104,216,241,.42); background: rgba(31,117,143,.14); }
.quick-grid svg { flex: 0 0 auto; color: #68d8f1; }
.message { max-width: 820px; display: flex; gap: 11px; margin: 0 auto 25px; }
.message-avatar { width: 30px; height: 30px; flex: 0 0 auto; display: grid; place-items: center; border: 1px solid rgba(81,184,220,.25); border-radius: 6px; color: #78dff6; background: rgba(22,81,105,.26); }
.message.user .message-avatar { color: #a5d4ff; background: rgba(42,85,143,.25); }
.message-content { min-width: 0; flex: 1; }
.message-head { height: 30px; display: flex; align-items: center; gap: 8px; }
.message-head strong { font-size: 13px; }
.message-head span { color: rgba(232,246,255,.35); font-size: 10px; }
.message-delete { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; margin-left: auto; border: 1px solid transparent; border-radius: 4px; color: rgba(232,246,255,.28); background: transparent; cursor: pointer; opacity: 0; transition: all .15s; }
.message:hover .message-delete { opacity: 1; }
.message-delete:hover { color: #ff9b9b; border-color: rgba(255,123,123,.32); background: rgba(120,32,32,.2); }
.answer-format { display: flex; flex-direction: column; gap: 10px; color: rgba(239,249,255,.86); font-size: 14px; line-height: 1.78; }
.answer-summary { white-space: pre-wrap; overflow-wrap: anywhere; color: rgba(243,251,255,.94); font-size: 14px; line-height: 1.82; }
.answer-intro { padding-left: 9px; border-left: 2px solid rgba(104,216,241,.42); color: rgba(201,235,245,.58); font-size: 12px; line-height: 1.6; }
.answer-plain { white-space: pre-wrap; overflow-wrap: anywhere; }
.answer-source { padding: 10px 12px; border: 1px solid rgba(81,184,220,.16); border-radius: 6px; background: rgba(9,38,62,.32); }
.answer-source header { display: flex; flex-wrap: wrap; align-items: baseline; gap: 7px; margin-bottom: 6px; }
.answer-source header span { color: #68d8f1; font-size: 12px; font-weight: 700; }
.answer-source header strong { color: #edf9ff; font-size: 13.5px; font-weight: 600; }
.answer-source header small { color: rgba(201,235,245,.48); font-size: 11px; }
.source-body { display: -webkit-box; overflow: hidden; color: rgba(239,249,255,.78); font-size: 13px; line-height: 1.76; white-space: pre-wrap; overflow-wrap: anywhere; -webkit-box-orient: vertical; -webkit-line-clamp: 4; }
.source-body.expanded { display: block; overflow: visible; -webkit-line-clamp: unset; }
.source-toggle { margin-top: 7px; padding: 0; border: 0; color: #8ee9ff; background: transparent; font-size: 11px; font-weight: 600; cursor: pointer; }
.source-toggle:hover { color: #c4f6ff; }
.message-text { color: rgba(239,249,255,.86); font-size: 14px; line-height: 1.78; white-space: pre-wrap; overflow-wrap: anywhere; }
.message-attachments { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 7px; }
.message-attachments span { padding: 4px 7px; border: 1px solid rgba(104,216,241,.2); border-radius: 4px; color: rgba(201,235,245,.65); background: rgba(14,58,76,.22); font-size: 10px; }
.message.user .message-text { display: inline-block; padding: 10px 12px; border-radius: 6px; color: #fff; background: rgba(44,106,151,.35); }
.answer-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; margin-top: 11px; }
.answer-meta > span { padding: 3px 7px; border-radius: 4px; color: rgba(232,246,255,.55); background: rgba(255,255,255,.045); font-size: 10px; }
.answer-meta button { display: flex; align-items: center; gap: 3px; padding: 3px 5px; border: 0; color: #68d8f1; background: transparent; cursor: pointer; font-size: 11px; }
.citation-strip { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 9px; }
.citation-strip button { max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 5px 7px; border: 1px solid rgba(81,184,220,.16); border-radius: 4px; color: rgba(201,235,245,.7); background: rgba(14,58,76,.22); font-size: 10px; cursor: pointer; }
.citation-strip button:hover { color: #fff; border-color: rgba(104,216,241,.38); }
.failed-actions { display: flex; align-items: center; gap: 7px; margin-top: 7px; color: #ffaaaa; font-size: 11px; }
.failed-actions button { display: flex; align-items: center; gap: 4px; padding: 4px 7px; border: 1px solid rgba(255,127,127,.28); border-radius: 4px; color: #ffd0d0; background: rgba(130,36,45,.2); cursor: pointer; }
.thinking { display: flex; align-items: center; gap: 5px; height: 34px; color: rgba(232,246,255,.5); font-size: 12px; }
.thinking span { width: 5px; height: 5px; border-radius: 50%; background: #68d8f1; animation: pulse 1.1s infinite; }
.thinking span:nth-child(2) { animation-delay: .15s; }
.thinking span:nth-child(3) { animation-delay: .3s; margin-right: 4px; }
@keyframes pulse { 0%, 70%, 100% { opacity: .25; transform: translateY(0); } 35% { opacity: 1; transform: translateY(-3px); } }
.composer-wrap { padding: 10px clamp(18px, 5vw, 70px) 14px; border-top: 1px solid rgba(81,184,220,.12); }
.attachment-list { max-width: 820px; display: flex; flex-wrap: wrap; gap: 6px; margin: 0 auto 7px; }
.attachment-chip { display: flex; align-items: center; gap: 6px; max-width: 250px; padding: 5px 7px 5px 9px; border: 1px solid rgba(104,216,241,.25); border-radius: 5px; color: rgba(232,246,255,.82); background: rgba(22,81,105,.2); font-size: 11px; }
.attachment-chip span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.attachment-chip small { color: rgba(232,246,255,.42); white-space: nowrap; }
.attachment-chip button, .attach-button { display: grid; place-items: center; border: 0; color: rgba(232,246,255,.62); background: transparent; cursor: pointer; }
.attachment-chip button { width: 20px; height: 20px; padding: 0; }
.attachment-chip button:hover, .attach-button:hover:not(:disabled) { color: #fff; }
.composer { max-width: 820px; min-height: 48px; display: flex; align-items: flex-end; gap: 8px; margin: 0 auto; padding: 7px 7px 7px 9px; border: 1px solid rgba(104,216,241,.3); border-radius: 7px; background: rgba(4,17,34,.7); }
.composer:focus-within { border-color: rgba(104,216,241,.7); box-shadow: 0 0 0 3px rgba(104,216,241,.07); }
.composer textarea { flex: 1; max-height: 120px; resize: none; padding: 7px 0; border: 0; outline: 0; color: #eefaff; background: transparent; font: inherit; line-height: 1.4; }
.composer textarea::placeholder { color: rgba(232,246,255,.35); }
.attach-button { width: 34px; height: 34px; flex: 0 0 auto; color: #68d8f1; }
.attach-button:disabled { opacity: .4; cursor: not-allowed; }
.send-button { width: 34px; height: 34px; display: grid; place-items: center; border: 0; border-radius: 6px; color: #04161f; background: #68d8f1; cursor: pointer; }
.send-button:disabled { color: rgba(232,246,255,.3); background: rgba(255,255,255,.07); cursor: not-allowed; }
.composer-note { max-width: 820px; display: flex; justify-content: space-between; margin: 6px auto 0; color: rgba(232,246,255,.3); font-size: 10px; }
.evidence-panel { display: flex; flex-direction: column; border-left: 1px solid rgba(81,184,220,.16); }
.evidence-head { min-height: 58px; display: flex; align-items: center; justify-content: space-between; padding: 8px 10px 8px 14px; border-bottom: 1px solid rgba(81,184,220,.14); }
.evidence-head > div { display: flex; flex-direction: column; gap: 3px; }
.evidence-head strong { font-size: 13px; }
.evidence-head span { color: rgba(232,246,255,.4); font-size: 10px; }
.source-coverage { margin: 12px; padding: 10px; border: 1px solid rgba(70,210,171,.2); border-radius: 6px; background: rgba(27,102,87,.12); }
.source-coverage span { color: #72dcb9; font-size: 11px; font-weight: 600; }
.source-coverage p { margin: 5px 0 0; color: rgba(232,246,255,.5); font-size: 10px; line-height: 1.5; }
.evidence-list { flex: 1; min-height: 0; overflow-y: auto; padding: 0 12px 12px; }
.evidence-card { position: relative; padding: 12px; margin-bottom: 8px; border: 1px solid rgba(81,184,220,.15); border-radius: 6px; background: rgba(255,255,255,.025); }
.evidence-card.focused { border-color: rgba(104,216,241,.65); background: rgba(34,119,144,.12); }
.evidence-number { color: #68d8f1; font-size: 11px; }
.evidence-card h3 { margin: 7px 0; color: rgba(242,250,255,.88); font-size: 12px; line-height: 1.5; letter-spacing: 0; }
.evidence-meta { display: flex; justify-content: space-between; gap: 8px; color: rgba(232,246,255,.38); font-size: 9px; }
.evidence-card p { margin: 9px 0; color: rgba(232,246,255,.7); font-size: 11.5px; line-height: 1.7; white-space: pre-wrap; overflow-wrap: anywhere; }
.evidence-card a { display: inline-flex; align-items: center; gap: 4px; margin-top: 9px; color: #68d8f1; text-decoration: none; font-size: 10px; }
.no-link { display: block; margin-top: 9px; color: rgba(232,246,255,.3); font-size: 9px; }
.evidence-empty { padding: 55px 15px; color: rgba(232,246,255,.32); text-align: center; }
.evidence-empty p { font-size: 11px; line-height: 1.6; }
.modal-backdrop { position: fixed; inset: 0; z-index: 500; display: grid; place-items: center; background: rgba(1,8,18,.7); }
.rename-dialog { width: min(360px, calc(100vw - 32px)); padding: 20px; border: 1px solid rgba(104,216,241,.3); border-radius: 8px; background: #0b2745; box-shadow: 0 20px 70px rgba(0,0,0,.45); }
.rename-dialog h2 { margin: 0 0 14px; font-size: 16px; }
.rename-dialog input { width: 100%; box-sizing: border-box; padding: 10px; border: 1px solid rgba(104,216,241,.35); border-radius: 5px; outline: 0; color: #fff; background: rgba(0,0,0,.25); }
.rename-dialog > div { display: flex; justify-content: flex-end; gap: 8px; margin-top: 14px; }
.rename-dialog button { padding: 7px 13px; border: 1px solid rgba(255,255,255,.14); border-radius: 5px; color: rgba(255,255,255,.75); background: transparent; cursor: pointer; }
.rename-dialog button.primary { border-color: #68d8f1; color: #03151d; background: #68d8f1; }
@media (max-width: 1120px) {
  .agent-shell { grid-template-columns: 200px minmax(400px, 1fr); }
  .evidence-panel { position: absolute; z-index: 20; right: 16px; top: 118px; bottom: 90px; width: min(330px, calc(100vw - 40px)); border: 1px solid rgba(81,184,220,.25); box-shadow: -15px 0 40px rgba(0,0,0,.35); }
}
@media (max-width: 720px) {
  .knowledge-header { align-items: flex-start; }
  .service-summary { min-width: 0; }
  .service-summary div { display: none; }
  .agent-shell, .agent-shell.evidence-closed { min-height: 670px; grid-template-columns: 1fr; }
  .session-panel { display: none; }
  .message-stream { padding: 18px 14px; }
  .composer-wrap { padding: 9px 12px 12px; }
  .quick-grid { grid-template-columns: 1fr; }
  .evidence-toggle { font-size: 0; }
  .evidence-toggle span { font-size: 10px; }
}
</style>
