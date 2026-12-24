<template>
  <div class="knowledge-page" :class="'stage-' + stage">
    <div class="screen-glow glow-a"></div>
    <div class="screen-glow glow-b"></div>

    <!-- 顶部大屏标题与核心指标 -->
    <header class="hero-bar">
      <div class="hero-title">
        <div class="eyebrow"><span class="eyebrow-dot"></span>SMART KNOWLEDGE HUB · RAG 智能问答</div>
        <h1>智慧知识中枢<span>AI 问答指挥屏</span></h1>
        <p class="hero-sub">语音提问 · 知识检索 · 证据溯源 · 智能生成 · 语音播报</p>
      </div>
      <div class="hero-metrics">
        <div class="metric">
          <span>知识文档</span>
          <strong>{{ status.doc_count || 0 }}</strong><em>篇</em>
        </div>
        <div class="metric">
          <span>知识分块</span>
          <strong>{{ status.chunk_count || 0 }}</strong><em>块</em>
        </div>
        <div class="metric">
          <span>教师名录</span>
          <strong>{{ status.faculty_count || 0 }}</strong><em>人</em>
        </div>
        <div class="metric">
          <span>学术成果</span>
          <strong>{{ status.achievement?.total || 0 }}</strong><em>条</em>
        </div>
        <div class="service-pill" :class="{ offline }">
          <span class="status-dot"></span>
          <div>
            <strong>{{ offline ? '服务离线' : '服务正常' }}</strong>
            <small>{{ modeText }}</small>
          </div>
          <button class="icon-button" title="刷新服务状态" @click="loadStatus"><RefreshCw :size="15" /></button>
        </div>
      </div>
    </header>

    <div v-if="offline" class="offline-banner" role="status">
      <CircleAlert :size="18" />
      <span>知识库服务未连接。当前不会生成或伪造回答，已发送问题会保留，可在服务恢复后重试。</span>
    </div>

    <div class="screen-grid" :class="{ 'evidence-closed': !evidenceOpen }">
      <!-- 左栏：知识库构成 + RAG 链路 + 会话记录 -->
      <aside class="col left-col">
        <section class="panel overview-panel">
          <header class="panel-head">
            <span class="panel-mark"></span>
            <h2>知识库构成</h2>
            <small>KNOWLEDGE BASE</small>
          </header>
          <div class="donut-wrap">
            <svg class="donut" viewBox="0 0 120 120">
              <circle class="donut-track" cx="60" cy="60" r="46" />
              <circle
                v-for="seg in typeSegments"
                :key="seg.key"
                class="donut-seg"
                cx="60" cy="60" r="46"
                :stroke="seg.color"
                :stroke-dasharray="`${seg.len} ${DONUT_CIRC - seg.len}`"
                :stroke-dashoffset="-seg.offset"
              />
            </svg>
            <div class="donut-center">
              <strong>{{ status.doc_count || 0 }}</strong>
              <span>文档总量</span>
            </div>
          </div>
          <ul class="type-legend">
            <li v-for="item in typeList" :key="item.key">
              <i :style="{ background: item.color }"></i>
              <span>{{ item.label }}</span>
              <b>{{ item.value }}</b>
            </li>
          </ul>
        </section>

        <section class="panel pipeline-panel">
          <header class="panel-head">
            <span class="panel-mark"></span>
            <h2>RAG 处理链路</h2>
            <small>PIPELINE</small>
          </header>
          <ol class="pipeline">
            <li v-for="(step, idx) in pipelineSteps" :key="step.key" :class="stepState(step.key)">
              <span class="pipe-idx">{{ idx + 1 }}</span>
              <div class="pipe-copy">
                <strong>{{ step.label }}</strong>
                <small>{{ step.hint }}</small>
              </div>
              <span class="pipe-state">{{ stateText(stepState(step.key)) }}</span>
            </li>
          </ol>
        </section>

        <section class="panel history-panel">
          <header class="panel-head">
            <span class="panel-mark"></span>
            <h2>会话记录</h2>
            <button class="new-session-mini" @click="createSession"><Plus :size="14" />新建</button>
          </header>
          <div class="session-list">
            <button
              v-for="session in sortedSessions"
              :key="session.id"
              class="session-item"
              :class="{ active: session.id === activeSessionId }"
              @click="selectSession(session.id)"
            >
              <MessageSquare :size="15" />
              <span class="session-copy">
                <strong>{{ session.title }}</strong>
                <small>{{ formatSessionTime(session.updatedAt) }}</small>
              </span>
              <span class="session-actions" @click.stop>
                <button title="重命名会话" @click="beginRename(session)"><Pencil :size="13" /></button>
                <button title="删除会话" @click="removeSession(session.id)"><Trash2 :size="13" /></button>
              </span>
            </button>
            <div v-if="!sessions.length" class="session-empty">暂无历史会话</div>
          </div>
        </section>
      </aside>

      <!-- 中栏：语音交互舱 + 问答主屏 -->
      <main class="col center-col">
        <section
          class="panel stage-panel"
          @dragenter="handleDragEnter"
          @dragover="handleDragOver"
          @dragleave="handleDragLeave"
          @drop="handleDrop"
        >
          <div v-if="dragDepth > 0" class="drop-overlay">
            {{ asking || readingFiles ? '请等待当前处理完成后再拖入' : '松开即可添加图片或文件' }}
          </div>

          <div class="voice-deck">
            <div class="orb" :class="stage">
              <span class="orb-ring ring-1"></span>
              <span class="orb-ring ring-2"></span>
              <span class="orb-ring ring-3"></span>
              <div class="orb-core">
                <component :is="stageIcon" :size="34" />
              </div>
            </div>
            <div class="voice-info">
              <div class="stage-line">
                <span class="stage-chip">{{ stageLabel }}</span>
                <span class="stage-hint">{{ stageHint }}</span>
              </div>
              <div class="wave" :class="{ active: stage === 'listening' || stage === 'speaking' }">
                <span v-for="(h, i) in waveBars" :key="i" :style="{ height: h + '%', animationDelay: (i * 0.045) + 's' }"></span>
              </div>
              <div class="live-line" :class="{ speaking: stage === 'speaking', error: Boolean(voiceNotice) }">{{ liveLine }}</div>
            </div>
            <div class="voice-actions">
              <button
                class="mic-btn"
                :class="{ listening, disabled: !voiceSupported || asking }"
                :disabled="!voiceSupported || asking"
                :title="!voiceSupported ? '当前浏览器不支持语音识别，请使用 Edge 或 Chrome' : (listening ? '点击结束语音输入' : '点击开始语音提问')"
                @click="toggleListen"
              >
                <Square v-if="listening" :size="20" />
                <Mic v-else :size="26" />
              </button>
              <span class="mic-caption">{{ !voiceSupported ? '当前浏览器不支持语音' : (listening ? '正在聆听，点击结束' : (asking ? '思考中…' : '点击说话')) }}</span>
              <button class="tts-toggle" :class="{ on: voiceAutoSpeak }" @click="toggleAutoSpeak" :title="ttsSupported ? '切换回答语音播报' : '当前浏览器不支持语音合成'">
                <Volume2 v-if="voiceAutoSpeak" :size="14" />
                <VolumeX v-else :size="14" />
                语音播报 {{ voiceAutoSpeak ? '开' : '关' }}
              </button>
            </div>
          </div>

          <div class="conversation-toolbar">
            <div class="toolbar-title">
              <strong>{{ activeSession?.title || '新会话' }}</strong>
              <span>本地命中直接回答 · 未命中再由大模型辅助 · 全过程保留证据引用</span>
            </div>
            <button class="evidence-toggle" :class="{ active: evidenceOpen }" @click="evidenceOpen = !evidenceOpen">
              <PanelRight :size="16" />
              本轮证据
              <span>{{ selectedCitations.length }}</span>
            </button>
          </div>

          <div ref="chatRef" class="message-stream">
            <div v-if="!activeMessages.length" class="welcome-state">
              <h2>从学院公开资料中查找答案</h2>
              <p>优先查找官网通知、教师主页、学术成果、制度文件和论文题录；未命中时由大模型辅助并明确标注。支持语音提问与语音播报，也可拖入图片或文件自动发送。</p>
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
                  <button
                    v-if="message.role === 'assistant' && message.text"
                    class="message-tool"
                    title="语音播报这条回答"
                    @click="speakMessage(message)"
                  >
                    <Volume2 :size="13" />
                  </button>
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
                placeholder="输入问题，或点击上方麦克风直接说话…"
                @keydown.enter.exact="handleEnter"
              ></textarea>
              <button class="send-button" title="发送" :disabled="asking || readingFiles || (!question.trim() && !attachments.length)" @click="sendQuestion()">
                <Send :size="18" />
              </button>
            </div>
            <div class="attachment-help">{{ readingFiles ? '正在读取附件…' : '拖入即添加附件 · Enter 发送 · 最多 5 个文件，每个不超过 8 MB' }}</div>
            <div class="composer-note">
              <span>内容按当前账号 {{ uid }} 本地保存</span>
              <span>{{ question.length }}/500</span>
            </div>
          </div>
        </section>
      </main>

      <!-- 右栏：证据链与数据来源 -->
      <aside class="col right-col">
        <section class="panel evidence-panel">
          <header class="panel-head">
            <span class="panel-mark"></span>
            <h2>证据链溯源</h2>
            <small>EVIDENCE</small>
          </header>
          <div class="evidence-stats">
            <div><span>引用条数</span><strong>{{ selectedCitations.length }}</strong></div>
            <div><span>生成模式</span><strong>{{ selectedMessage?.meta?.mode === 'llm' ? '模型辅助' : '检索' }}</strong></div>
            <div><span>工具链</span><strong>{{ selectedMessage?.meta?.tools?.join(' / ') || '—' }}</strong></div>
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
        </section>

        <section class="panel coverage-panel">
          <header class="panel-head">
            <span class="panel-mark"></span>
            <h2>语料来源</h2>
            <small>SOURCES</small>
          </header>
          <div class="coverage-grid">
            <div><span>A 级官网</span><b>{{ status.faculty_count || 0 }} 教师</b></div>
            <div><span>学术成果</span><b>{{ status.achievement?.total || 0 }} 条</b></div>
            <div><span>通知公告</span><b>{{ status.notice_count || 0 }} 条</b></div>
            <div><span>论文题录</span><b>{{ status.corpus?.papers || 0 }} 篇</b></div>
          </div>
          <p class="coverage-note">数据来自学院官网公开采集与本地制度文件，回答均附带可核验引用。</p>
        </section>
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
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import {
  Bot, ChevronRight, CircleAlert, ExternalLink, FileSearch, MessageSquare, Mic, PanelRight,
  Paperclip, Pencil, Plus, RefreshCw, RotateCcw, Search, Send, Sparkles, Square,
  Trash2, User, Volume2, VolumeX, X, Brain
} from '@lucide/vue'
import { useAuthStore } from '../stores/auth'

const KB_BASE = '/kb'
const STORE_VERSION = 1
const DONUT_CIRC = 2 * Math.PI * 46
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

/* ---------- 语音识别 / 语音合成 ---------- */
const speechSupported = typeof window !== 'undefined' && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition)
const voiceSupported = ref(speechSupported)
const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window
const listening = ref(false)
const speaking = ref(false)
const interimText = ref('')
const voiceNotice = ref('')
const voiceAutoSpeak = ref(true)
let recognition = null
let finalTranscript = ''

const quickQuestions = [
  '学院师资和科研规模如何？',
  '学院官网最近公开了哪些学术成果？',
  '博士后招收条件是什么？',
  '研究生奖学金评审有哪些要求？'
]

const TYPE_META = [
  { key: 'notice', label: '通知公告', color: '#22d3ee' },
  { key: 'achievement', label: '学术成果', color: '#4f8cff' },
  { key: 'paper', label: '论文题录', color: '#a78bfa' },
  { key: 'faculty', label: '教师名录', color: '#f59e0b' },
  { key: 'policy', label: '制度文件', color: '#34d399' },
  { key: 'platform', label: '平台资料', color: '#f472b6' },
  { key: 'profile', label: '学院简介', color: '#94a3b8' }
]

const pipelineSteps = computed(() => [
  { key: 'input', label: '语音 / 文本输入', hint: '中文语音识别 · 实时转写' },
  { key: 'retrieve', label: '知识检索', hint: `知识分块 ${status.value.chunk_count || 0} · 检索排序` },
  { key: 'evidence', label: '证据核验', hint: 'A 级官网数据 · 引用溯源' },
  { key: 'generate', label: '智能生成', hint: '本地命中优先 · 大模型辅助' },
  { key: 'speak', label: '语音播报', hint: '中文语音合成 · 同步字幕' }
])

const waveBars = [26, 48, 72, 40, 88, 56, 34, 68, 96, 52, 78, 44, 64, 90, 38, 58, 82, 46, 70, 94, 50, 76, 42, 60, 86, 54, 68, 36]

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

const typeList = computed(() => TYPE_META.map(item => ({
  ...item,
  value: Number(status.value.by_type?.[item.key] || 0)
})).filter(item => item.value > 0))
const typeTotal = computed(() => typeList.value.reduce((sum, item) => sum + item.value, 0) || 1)
const typeSegments = computed(() => {
  let offset = 0
  return typeList.value.map(item => {
    const len = (item.value / typeTotal.value) * DONUT_CIRC
    const segment = { key: item.key, color: item.color, len, offset }
    offset += len
    return segment
  })
})

const stage = computed(() => {
  if (listening.value) return 'listening'
  if (asking.value) return 'thinking'
  if (speaking.value) return 'speaking'
  return 'idle'
})
const stageIcon = computed(() => {
  if (stage.value === 'listening') return Mic
  if (stage.value === 'thinking') return Brain
  if (stage.value === 'speaking') return Volume2
  return Sparkles
})
const stageLabel = computed(() => ({ idle: '待命', listening: '正在聆听', thinking: 'RAG 检索生成中', speaking: '正在播报' }[stage.value]))
const stageHint = computed(() => ({
  idle: '语音 / 文字双通道待命',
  listening: '实时语音识别中',
  thinking: '检索知识库并核验来源',
  speaking: 'TTS 语音合成输出'
}[stage.value]))
const liveLine = computed(() => {
  if (listening.value) return interimText.value || '请说出您的问题，说完后自动提问…'
  if (asking.value) return '正在检索学院知识库并生成回答…'
  if (speaking.value) return '正在朗读回答，点击“语音播报”可关闭或再次点击消息播报按钮重播'
  if (voiceNotice.value) return voiceNotice.value
  return '点击麦克风说话，或直接输入问题；回答将同时以文字与语音输出。'
})

function stepState(key) {
  const hasAnswer = activeMessages.value.some(item => item.role === 'assistant' && item.status === 'sent')
  if (key === 'input') return listening.value ? 'active' : (asking.value || hasAnswer ? 'done' : 'pending')
  if (key === 'speak') {
    if (speaking.value) return 'active'
    return (hasAnswer && voiceAutoSpeak.value && !asking.value) ? 'done' : 'pending'
  }
  if (asking.value) return (key === 'retrieve' || key === 'generate') ? 'active' : (hasAnswer ? 'done' : 'pending')
  return hasAnswer ? 'done' : 'pending'
}
function stateText(value) {
  return value === 'active' ? '进行中' : value === 'done' ? '已完成' : '待命'
}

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
  let assistantMessage = null
  try {
    const data = await getJSON(`${KB_BASE}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: userMessage.text || '请结合附件内容回答。', uid: uid.value, attachments: userMessage.attachments || [] })
    })
    userMessage.status = 'sent'
    assistantMessage = {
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
  if (assistantMessage && voiceAutoSpeak.value) speakText(assistantMessage.text)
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

/* ---------- 语音识别 ---------- */
function toggleListen() {
  if (!voiceSupported.value || asking.value) return
  if (listening.value) {
    try { recognition?.stop() } catch { /* ignore */ }
    return
  }
  stopSpeaking()
  startListening()
}

function startListening() {
  if (!voiceSupported.value) {
    voiceNotice.value = '当前浏览器不支持语音识别，请使用 Edge 或 Chrome 浏览器。'
    return
  }
  try {
    const RecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!recognition) {
      recognition = new RecognitionCtor()
      recognition.lang = 'zh-CN'
      recognition.continuous = false
      recognition.interimResults = true
      recognition.maxAlternatives = 1
      recognition.onstart = () => {
        listening.value = true
        voiceNotice.value = ''
        interimText.value = ''
        finalTranscript = ''
      }
      recognition.onresult = (event) => {
        let interim = ''
        let final = ''
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const result = event.results[i]
          const transcript = (result[0]?.transcript || '').trim()
          if (result.isFinal) final += transcript
          else interim += transcript
        }
        if (final) finalTranscript = final.trim()
        interimText.value = (final || interim).trim()
      }
      recognition.onerror = (event) => {
        const map = {
          'not-allowed': '麦克风权限被拒绝，请在浏览器地址栏允许麦克风权限后重试。',
          'service-not-allowed': '浏览器未授权语音识别服务，请检查系统与浏览器麦克风设置。',
          'no-speech': '没有听到语音，请靠近麦克风再试一次。',
          'audio-capture': '未检测到麦克风设备，请检查麦克风连接。',
          'network': '语音识别服务不可用（需联网），请检查网络后重试。',
          'aborted': ''
        }
        const message = map[event.error] ?? `语音识别出错：${event.error}`
        if (message) voiceNotice.value = message
      }
      recognition.onend = () => {
        listening.value = false
        const text = (finalTranscript || interimText.value).trim()
        interimText.value = ''
        finalTranscript = ''
        if (text) {
          voiceNotice.value = ''
          if (!asking.value) sendQuestion(text)
        }
      }
    }
    recognition.start()
  } catch {
    listening.value = false
    voiceNotice.value = '无法启动语音识别，请确认已允许麦克风权限。'
  }
}

/* ---------- 语音合成 ---------- */
function toggleAutoSpeak() {
  if (!ttsSupported) {
    voiceNotice.value = '当前浏览器不支持语音合成。'
    return
  }
  voiceAutoSpeak.value = !voiceAutoSpeak.value
  if (!voiceAutoSpeak.value) stopSpeaking()
}

function cleanForSpeech(text) {
  let value = String(text || '')
    .replace(/\[(\d+)\]/g, '')
    .replace(/【[^】]*】/g, '')
    .replace(/[#*_`>]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
  if (value.length > 600) value = value.slice(0, 600) + '，更多内容请查看屏幕。'
  return value
}

function pickChineseVoice() {
  if (!ttsSupported) return null
  const voices = window.speechSynthesis.getVoices() || []
  return voices.find(voice => /^zh[-_]CN/i.test(voice.lang)) ||
    voices.find(voice => /^zh/i.test(voice.lang)) ||
    voices.find(voice => /Chinese|中文|普通话/i.test(voice.name)) || null
}

function stopSpeaking() {
  if (!ttsSupported) return
  try { window.speechSynthesis.cancel() } catch { /* ignore */ }
  speaking.value = false
}

function speakText(text) {
  if (!ttsSupported) return
  const content = cleanForSpeech(text)
  if (!content) return
  stopSpeaking()
  try {
    const utterance = new SpeechSynthesisUtterance(content)
    utterance.lang = 'zh-CN'
    utterance.rate = 1.05
    utterance.pitch = 1
    const voice = pickChineseVoice()
    if (voice) utterance.voice = voice
    utterance.onstart = () => { speaking.value = true }
    utterance.onend = () => { speaking.value = false }
    utterance.onerror = () => { speaking.value = false }
    window.speechSynthesis.speak(utterance)
  } catch {
    speaking.value = false
  }
}

function speakMessage(message) {
  if (!ttsSupported) {
    voiceNotice.value = '当前浏览器不支持语音合成。'
    return
  }
  speakText(message?.text || '')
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
  if (window.speechSynthesis) {
    // 触发一次 voices 预加载
    window.speechSynthesis.getVoices()
  }
})
onUnmounted(() => {
  try { recognition?.abort?.() } catch { /* ignore */ }
  if (window.speechSynthesis) {
    try { window.speechSynthesis.cancel() } catch { /* ignore */ }
  }
})
</script>

<style scoped>
.knowledge-page {
  position: relative;
  height: calc(100vh - 206px);
  min-height: 640px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  overflow: hidden;
  color: #eaf6ff;
}
.screen-glow { position: absolute; pointer-events: none; border-radius: 50%; filter: blur(90px); opacity: .45; z-index: 0; }
.glow-a { width: 420px; height: 420px; top: -180px; left: 18%; background: rgba(0, 178, 255, .26); }
.glow-b { width: 460px; height: 460px; right: -140px; bottom: -200px; background: rgba(92, 82, 255, .22); }

.hero-bar { position: relative; z-index: 1; display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; flex-wrap: wrap; }
.hero-title .eyebrow { display: flex; align-items: center; gap: 8px; color: #57d9f7; font-size: 11px; letter-spacing: .14em; margin-bottom: 5px; }
.eyebrow-dot { width: 7px; height: 7px; border-radius: 50%; background: #34d399; box-shadow: 0 0 10px rgba(52, 211, 153, .9); }
.hero-title h1 { margin: 0; font-size: 25px; font-weight: 700; letter-spacing: .02em; background: linear-gradient(90deg, #dff7ff 0%, #6fe3ff 55%, #9ac8ff 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
.hero-title h1 span { margin-left: 12px; font-size: 14px; font-weight: 500; letter-spacing: .18em; color: rgba(151, 228, 255, .72); -webkit-text-fill-color: rgba(151, 228, 255, .72); }
.hero-sub { margin: 5px 0 0; font-size: 11.5px; color: rgba(203, 235, 255, .55); letter-spacing: .1em; }
.hero-metrics { display: flex; align-items: stretch; gap: 9px; flex-wrap: wrap; }
.metric { min-width: 90px; padding: 8px 12px; border: 1px solid rgba(0, 212, 255, .16); border-radius: 8px; background: linear-gradient(160deg, rgba(11, 52, 96, .5), rgba(5, 24, 50, .55)); display: flex; flex-direction: column; justify-content: center; }
.metric span { font-size: 10px; color: rgba(196, 228, 255, .5); letter-spacing: .06em; }
.metric strong { font-size: 21px; line-height: 1.15; font-family: "DIN Alternate", "Segoe UI", sans-serif; color: #6fe3ff; text-shadow: 0 0 18px rgba(68, 210, 255, .45); }
.metric em { font-size: 10px; font-style: normal; color: rgba(196, 228, 255, .5); margin-left: 3px; }
.service-pill { display: flex; align-items: center; gap: 9px; padding: 8px 10px 8px 12px; border: 1px solid rgba(52, 211, 153, .28); border-radius: 8px; background: rgba(9, 52, 73, .6); }
.service-pill.offline { border-color: rgba(255, 112, 112, .38); background: rgba(80, 24, 34, .45); }
.status-dot { width: 8px; height: 8px; border-radius: 50%; background: #34d399; box-shadow: 0 0 10px rgba(52, 211, 153, .85); flex: 0 0 auto; }
.service-pill.offline .status-dot { background: #ff7070; box-shadow: 0 0 10px rgba(255, 112, 112, .7); }
.service-pill > div { display: flex; flex-direction: column; gap: 2px; }
.service-pill strong { font-size: 12px; }
.service-pill small { font-size: 10px; color: rgba(214, 240, 255, .55); }
.icon-button { width: 28px; height: 28px; display: inline-grid; place-items: center; border: 0; border-radius: 6px; color: #bcefff; background: transparent; cursor: pointer; }
.icon-button:hover { background: rgba(255, 255, 255, .08); }
.offline-banner { position: relative; z-index: 1; display: flex; align-items: center; gap: 9px; padding: 8px 12px; color: #ffd1d1; border: 1px solid rgba(255, 112, 112, .3); border-radius: 6px; background: rgba(112, 28, 39, .35); font-size: 12.5px; }

.screen-grid { position: relative; z-index: 1; flex: 1; min-height: 0; display: grid; grid-template-columns: 268px minmax(0, 1fr) 318px; gap: 12px; }
.screen-grid.evidence-closed { grid-template-columns: 268px minmax(0, 1fr); }
.evidence-closed .right-col { display: none; }
.col { min-width: 0; min-height: 0; display: flex; flex-direction: column; gap: 12px; }

.panel { position: relative; border: 1px solid rgba(0, 204, 255, .2); border-radius: 10px; background: linear-gradient(160deg, rgba(8, 38, 72, .72), rgba(3, 16, 34, .86)); box-shadow: inset 0 0 26px rgba(0, 170, 255, .05), 0 10px 28px rgba(0, 0, 0, .25); overflow: hidden; }
.panel::before, .panel::after { content: ''; position: absolute; width: 14px; height: 14px; pointer-events: none; border-color: rgba(96, 228, 255, .65); border-style: solid; }
.panel::before { top: -1px; left: -1px; border-width: 1px 0 0 1px; border-top-left-radius: 10px; }
.panel::after { bottom: -1px; right: -1px; border-width: 0 1px 1px 0; border-bottom-right-radius: 10px; }
.panel-head { display: flex; align-items: center; gap: 7px; padding: 10px 13px 8px; }
.panel-mark { width: 3px; height: 13px; border-radius: 2px; background: linear-gradient(180deg, #6fe3ff, #1c7fff); box-shadow: 0 0 8px rgba(111, 227, 255, .7); }
.panel-head h2 { margin: 0; font-size: 13.5px; font-weight: 650; letter-spacing: .02em; }
.panel-head small { margin-left: auto; font-size: 9px; letter-spacing: .16em; color: rgba(163, 216, 245, .36); }
.new-session-mini { display: flex; align-items: center; gap: 4px; padding: 4px 8px; border: 1px solid rgba(96, 220, 255, .3); border-radius: 5px; color: #cfefff; background: rgba(16, 94, 133, .25); font-size: 11px; cursor: pointer; }
.new-session-mini:hover { background: rgba(20, 120, 165, .4); }

/* 左侧 */
.overview-panel { flex: 0 0 auto; }
.donut-wrap { position: relative; height: 136px; margin: 2px 12px 4px; display: grid; place-items: center; }
.donut { width: 136px; height: 136px; transform: rotate(-90deg); }
.donut-track { fill: none; stroke: rgba(111, 195, 235, .12); stroke-width: 10; }
.donut-seg { fill: none; stroke-width: 10; stroke-linecap: butt; transition: stroke-dasharray .5s ease; filter: drop-shadow(0 0 4px rgba(80, 210, 255, .25)); }
.donut-center { position: absolute; display: flex; flex-direction: column; align-items: center; }
.donut-center strong { font-size: 24px; line-height: 1.1; color: #dff8ff; font-family: "DIN Alternate", "Segoe UI", sans-serif; text-shadow: 0 0 18px rgba(80, 210, 255, .5); }
.donut-center span { font-size: 10px; color: rgba(192, 226, 250, .5); margin-top: 3px; }
.type-legend { list-style: none; margin: 0; padding: 0 14px 12px; display: grid; grid-template-columns: 1fr 1fr; gap: 6px 10px; }
.type-legend li { display: flex; align-items: center; gap: 6px; font-size: 10.5px; color: rgba(214, 240, 255, .66); }
.type-legend i { width: 7px; height: 7px; border-radius: 2px; flex: 0 0 auto; }
.type-legend b { margin-left: auto; color: #d7f4ff; font-weight: 600; }

.pipeline-panel { flex: 0 0 auto; }
.pipeline { list-style: none; margin: 0; padding: 0 12px 10px; display: flex; flex-direction: column; gap: 5px; }
.pipeline li { position: relative; display: flex; align-items: center; gap: 8px; padding: 7px 9px; border: 1px solid rgba(93, 185, 225, .12); border-radius: 6px; background: rgba(8, 34, 62, .42); }
.pipeline li.active { border-color: rgba(111, 227, 255, .6); background: rgba(19, 82, 118, .42); box-shadow: 0 0 14px rgba(60, 200, 255, .18); }
.pipeline li.done { border-color: rgba(52, 211, 153, .28); }
.pipe-idx { width: 18px; height: 18px; flex: 0 0 auto; display: grid; place-items: center; border-radius: 50%; border: 1px solid rgba(111, 227, 255, .3); color: #8fe4ff; font-size: 9.5px; }
.pipeline li.done .pipe-idx { border-color: rgba(52, 211, 153, .45); color: #7ff0c8; background: rgba(26, 110, 86, .3); }
.pipeline li.active .pipe-idx { border-color: #8fe4ff; background: rgba(34, 128, 168, .55); color: #fff; }
.pipe-copy { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 1px; }
.pipe-copy strong { font-size: 11.5px; font-weight: 600; }
.pipe-copy small { font-size: 9.5px; color: rgba(190, 225, 250, .45); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pipe-state { flex: 0 0 auto; font-size: 9.5px; color: rgba(190, 225, 250, .4); }
.pipeline li.active .pipe-state { color: #8fe4ff; }
.pipeline li.done .pipe-state { color: #7ff0c8; }

.history-panel { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.session-list { flex: 1; min-height: 0; overflow-y: auto; padding: 0 10px 10px; display: flex; flex-direction: column; gap: 4px; }
.session-item { position: relative; width: 100%; min-height: 44px; display: flex; align-items: center; gap: 8px; padding: 7px 8px; border: 1px solid transparent; border-radius: 6px; color: rgba(225, 242, 255, .7); text-align: left; background: transparent; cursor: pointer; }
.session-item:hover, .session-item.active { color: #fff; background: rgba(34, 118, 158, .22); border-color: rgba(85, 205, 245, .22); }
.session-item > svg { flex: 0 0 auto; color: #6fd5f0; }
.session-copy { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 2px; }
.session-copy strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 11.5px; font-weight: 550; }
.session-copy small { color: rgba(220, 240, 255, .36); font-size: 9.5px; }
.session-actions { display: none; align-items: center; }
.session-item:hover .session-actions, .session-item.active .session-actions { display: flex; }
.session-actions button { width: 22px; height: 22px; display: grid; place-items: center; padding: 0; border: 0; border-radius: 4px; color: rgba(225, 242, 255, .58); background: transparent; cursor: pointer; }
.session-actions button:hover { color: #fff; background: rgba(255, 255, 255, .1); }
.session-empty { padding: 22px 8px; text-align: center; color: rgba(215, 238, 255, .35); font-size: 11px; }

/* 中栏 */
.stage-panel { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.drop-overlay { position: absolute; inset: 0; z-index: 25; display: grid; place-items: center; pointer-events: none; border: 2px dashed #68d8f1; border-radius: 10px; background: rgba(5, 28, 48, .92); color: #c6f5ff; font-size: 17px; }
.voice-deck { position: relative; flex: 0 0 auto; display: flex; align-items: center; gap: 18px; padding: 14px 20px 12px; border-bottom: 1px solid rgba(81, 184, 220, .14); background: radial-gradient(ellipse at 12% 50%, rgba(0, 170, 255, .16), transparent 58%); }
.orb { position: relative; width: 104px; height: 104px; flex: 0 0 auto; display: grid; place-items: center; }
.orb-ring { position: absolute; border-radius: 50%; border: 1px solid rgba(83, 212, 255, .28); }
.ring-1 { inset: 0; border-style: dashed; animation: orbSpin 14s linear infinite; }
.ring-2 { inset: 9px; border-color: rgba(83, 212, 255, .2); animation: orbSpin 9s linear infinite reverse; }
.ring-3 { inset: 18px; border-color: rgba(83, 212, 255, .32); }
.orb-core { width: 60px; height: 60px; display: grid; place-items: center; border-radius: 50%; color: #d9fbff; background: radial-gradient(circle at 32% 28%, #2aa9e8, #0d5fa7 55%, #062a55 100%); box-shadow: 0 0 26px rgba(64, 196, 255, .5), inset 0 0 16px rgba(180, 240, 255, .35); animation: orbBreath 3.2s ease-in-out infinite; }
.orb.listening .ring-1, .orb.listening .ring-2 { border-color: rgba(52, 211, 153, .6); animation-duration: 4s; }
.orb.listening .orb-core { background: radial-gradient(circle at 32% 28%, #34d399, #0d8a70 55%, #063d33 100%); box-shadow: 0 0 34px rgba(52, 211, 153, .65), inset 0 0 16px rgba(200, 255, 238, .35); animation-duration: 1.2s; }
.orb.thinking .ring-1, .orb.thinking .ring-2 { border-color: rgba(167, 139, 250, .6); animation-duration: 2.2s; }
.orb.thinking .orb-core { background: radial-gradient(circle at 32% 28%, #a78bfa, #5b45c9 55%, #241a5c 100%); box-shadow: 0 0 30px rgba(140, 110, 255, .6), inset 0 0 16px rgba(230, 220, 255, .35); }
.orb.speaking .ring-1, .orb.speaking .ring-2 { border-color: rgba(56, 189, 248, .6); animation-duration: 5s; }
.orb.speaking .orb-core { background: radial-gradient(circle at 32% 28%, #38bdf8, #1d6fb8 55%, #0a305e 100%); box-shadow: 0 0 34px rgba(56, 189, 248, .7), inset 0 0 16px rgba(220, 245, 255, .4); animation-duration: 1.6s; }
@keyframes orbSpin { to { transform: rotate(360deg); } }
@keyframes orbBreath { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.05); } }
.voice-info { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 6px; }
.stage-line { display: flex; align-items: center; gap: 9px; }
.stage-chip { padding: 2px 9px; border-radius: 10px; border: 1px solid rgba(111, 227, 255, .38); color: #a5edff; background: rgba(22, 104, 136, .34); font-size: 10.5px; letter-spacing: .04em; }
.stage-hint { font-size: 10.5px; color: rgba(198, 230, 252, .48); }
.wave { height: 32px; display: flex; align-items: center; gap: 3px; }
.wave span { flex: 1; max-width: 5px; height: 20%; border-radius: 2px; background: linear-gradient(180deg, rgba(111, 227, 255, .55), rgba(35, 124, 255, .28)); opacity: .45; transition: opacity .3s; }
.wave.active span { opacity: 1; background: linear-gradient(180deg, #7df1ff, #2f8cff); animation: wavePulse .9s ease-in-out infinite alternate; }
@keyframes wavePulse { from { transform: scaleY(.28); } to { transform: scaleY(1); } }
.live-line { min-height: 18px; font-size: 12px; line-height: 1.5; color: rgba(214, 241, 255, .78); overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.live-line.speaking { color: #8fe8ff; }
.live-line.error { color: #ffb3b3; }
.voice-actions { flex: 0 0 auto; display: flex; flex-direction: column; align-items: center; gap: 6px; }
.mic-btn { width: 58px; height: 58px; display: grid; place-items: center; border-radius: 50%; border: 1px solid rgba(120, 235, 255, .7); color: #05202d; background: radial-gradient(circle at 35% 30%, #b9f4ff, #4bcbef 55%, #1a8dc0); box-shadow: 0 0 22px rgba(64, 196, 255, .5); cursor: pointer; transition: transform .15s, box-shadow .2s; }
.mic-btn:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 0 30px rgba(64, 196, 255, .7); }
.mic-btn.listening { border-color: #7dffd6; background: radial-gradient(circle at 35% 30%, #c8ffe9, #35d4a8 55%, #0d866c); box-shadow: 0 0 28px rgba(52, 211, 153, .65); animation: micPulse 1.4s ease-in-out infinite; }
.mic-btn.disabled, .mic-btn:disabled { opacity: .45; cursor: not-allowed; box-shadow: none; }
@keyframes micPulse { 0%, 100% { box-shadow: 0 0 0 0 rgba(52, 211, 153, .45), 0 0 24px rgba(52, 211, 153, .55); } 50% { box-shadow: 0 0 0 10px rgba(52, 211, 153, 0), 0 0 30px rgba(52, 211, 153, .7); } }
.mic-caption { font-size: 10px; color: rgba(200, 232, 255, .52); white-space: nowrap; }
.tts-toggle { display: flex; align-items: center; gap: 4px; padding: 4px 8px; border: 1px solid rgba(111, 195, 230, .22); border-radius: 12px; color: rgba(207, 234, 255, .55); background: rgba(8, 36, 62, .5); font-size: 10px; cursor: pointer; white-space: nowrap; }
.tts-toggle.on { color: #8fe8ff; border-color: rgba(111, 227, 255, .45); background: rgba(20, 96, 128, .35); }

.conversation-toolbar { flex: 0 0 auto; min-height: 46px; display: flex; align-items: center; justify-content: space-between; gap: 14px; padding: 6px 18px; border-bottom: 1px solid rgba(81, 184, 220, .12); }
.toolbar-title { min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.toolbar-title strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13px; }
.toolbar-title span { color: rgba(206, 235, 253, .42); font-size: 10.5px; }
.evidence-toggle { display: flex; align-items: center; gap: 6px; padding: 6px 9px; border: 1px solid rgba(81, 184, 220, .22); border-radius: 6px; color: rgba(226, 243, 255, .72); background: rgba(255, 255, 255, .03); cursor: pointer; font-size: 11.5px; }
.evidence-toggle.active { color: #6cddf6; border-color: rgba(108, 221, 246, .45); }
.evidence-toggle span { min-width: 18px; height: 18px; display: grid; place-items: center; border-radius: 9px; color: #041822; background: #68d8f1; font-size: 10px; }

.message-stream { flex: 1; min-height: 0; overflow-y: auto; padding: 16px 22px 10px; }
.welcome-state { max-width: 620px; margin: 14px auto 0; text-align: center; }
.welcome-state h2 { margin: 0 0 7px; font-size: 18px; letter-spacing: .02em; color: #e6f8ff; }
.welcome-state p { max-width: 560px; margin: 0 auto; color: rgba(214, 238, 255, .54); font-size: 12px; line-height: 1.7; }
.quick-grid { margin-top: 18px; display: grid; grid-template-columns: 1fr 1fr; gap: 8px; text-align: left; }
.quick-grid button { min-height: 40px; display: flex; align-items: center; gap: 8px; padding: 8px 11px; border: 1px solid rgba(81, 184, 220, .2); border-radius: 7px; color: rgba(224, 241, 255, .76); background: rgba(255, 255, 255, .028); cursor: pointer; font-size: 12px; }
.quick-grid button:hover { color: #fff; border-color: rgba(104, 216, 241, .48); background: rgba(31, 117, 143, .18); }
.quick-grid svg { flex: 0 0 auto; color: #68d8f1; }

.message { display: flex; gap: 10px; margin-bottom: 18px; }
.message.user { flex-direction: row-reverse; }
.message-avatar { width: 28px; height: 28px; flex: 0 0 auto; display: grid; place-items: center; border: 1px solid rgba(81, 184, 220, .28); border-radius: 7px; color: #78dff6; background: rgba(22, 81, 105, .28); }
.message.user .message-avatar { color: #a5d4ff; background: rgba(42, 85, 143, .28); }
.message-content { min-width: 0; flex: 1; max-width: 92%; }
.message.user .message-content { flex: 0 1 auto; max-width: 78%; display: flex; flex-direction: column; align-items: flex-end; }
.message-head { height: 24px; display: flex; align-items: center; gap: 7px; }
.message.user .message-head { flex-direction: row-reverse; }
.message-head strong { font-size: 11.5px; color: rgba(225, 243, 255, .8); }
.message-head span { color: rgba(214, 238, 255, .34); font-size: 10px; }
.message-tool, .message-delete { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; border: 1px solid transparent; border-radius: 4px; color: rgba(214, 238, 255, .4); background: transparent; cursor: pointer; opacity: 0; transition: all .15s; }
.message-tool { margin-left: auto; }
.message-delete { }
.message:hover .message-tool, .message:hover .message-delete { opacity: 1; }
.message-tool:hover { color: #8fe8ff; border-color: rgba(111, 227, 255, .35); background: rgba(22, 104, 136, .25); }
.message-delete:hover { color: #ff9b9b; border-color: rgba(255, 123, 123, .32); background: rgba(120, 32, 32, .2); }

.message.assistant .message-content { padding: 10px 14px; border: 1px solid rgba(81, 184, 220, .16); border-radius: 9px; background: linear-gradient(150deg, rgba(10, 45, 78, .48), rgba(5, 22, 44, .42)); }
.message.user .message-text { padding: 9px 13px; border-radius: 9px 3px 9px 9px; border: 1px solid rgba(92, 170, 255, .3); color: #f3faff; background: linear-gradient(135deg, rgba(38, 108, 190, .5), rgba(23, 70, 140, .38)); font-size: 13px; line-height: 1.65; white-space: pre-wrap; overflow-wrap: anywhere; }
.answer-format { display: flex; flex-direction: column; gap: 8px; color: rgba(239, 249, 255, .88); font-size: 13px; line-height: 1.74; }
.answer-summary { white-space: pre-wrap; overflow-wrap: anywhere; color: rgba(243, 251, 255, .95); font-size: 13.5px; line-height: 1.78; }
.answer-intro { padding-left: 8px; border-left: 2px solid rgba(104, 216, 241, .45); color: rgba(201, 235, 245, .62); font-size: 11.5px; line-height: 1.6; }
.answer-plain { white-space: pre-wrap; overflow-wrap: anywhere; }
.answer-source { padding: 8px 11px; border: 1px solid rgba(81, 184, 220, .16); border-radius: 6px; background: rgba(7, 34, 58, .4); }
.answer-source header { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; margin-bottom: 5px; }
.answer-source header span { color: #68d8f1; font-size: 11.5px; font-weight: 700; }
.answer-source header strong { color: #edf9ff; font-size: 13px; font-weight: 600; }
.answer-source header small { color: rgba(201, 235, 245, .48); font-size: 10.5px; }
.source-body { display: -webkit-box; overflow: hidden; color: rgba(239, 249, 255, .78); font-size: 12.5px; line-height: 1.72; white-space: pre-wrap; overflow-wrap: anywhere; -webkit-box-orient: vertical; -webkit-line-clamp: 4; }
.source-body.expanded { display: block; overflow: visible; -webkit-line-clamp: unset; }
.source-toggle { margin-top: 5px; padding: 0; border: 0; color: #8ee9ff; background: transparent; font-size: 10.5px; font-weight: 600; cursor: pointer; }
.source-toggle:hover { color: #c4f6ff; }
.message-attachments { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
.message-attachments span { padding: 3px 7px; border: 1px solid rgba(104, 216, 241, .2); border-radius: 4px; color: rgba(201, 235, 245, .65); background: rgba(14, 58, 76, .22); font-size: 10px; }
.answer-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-top: 9px; }
.answer-meta > span { padding: 2px 7px; border-radius: 4px; color: rgba(210, 235, 255, .56); background: rgba(255, 255, 255, .05); font-size: 10px; }
.answer-meta button { display: flex; align-items: center; gap: 3px; padding: 2px 5px; border: 0; color: #68d8f1; background: transparent; cursor: pointer; font-size: 10.5px; }
.citation-strip { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }
.citation-strip button { max-width: 230px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 4px 7px; border: 1px solid rgba(81, 184, 220, .16); border-radius: 4px; color: rgba(201, 235, 245, .7); background: rgba(14, 58, 76, .22); font-size: 10px; cursor: pointer; }
.citation-strip button:hover { color: #fff; border-color: rgba(104, 216, 241, .38); }
.failed-actions { display: flex; align-items: center; gap: 7px; margin-top: 7px; color: #ffaaaa; font-size: 11px; }
.failed-actions button { display: flex; align-items: center; gap: 4px; padding: 4px 7px; border: 1px solid rgba(255, 127, 127, .28); border-radius: 4px; color: #ffd0d0; background: rgba(130, 36, 45, .2); cursor: pointer; }
.thinking { display: flex; align-items: center; gap: 5px; height: 32px; color: rgba(220, 242, 255, .55); font-size: 12px; }
.thinking span { width: 5px; height: 5px; border-radius: 50%; background: #68d8f1; animation: pulse 1.1s infinite; }
.thinking span:nth-child(2) { animation-delay: .15s; }
.thinking span:nth-child(3) { animation-delay: .3s; margin-right: 4px; }
@keyframes pulse { 0%, 70%, 100% { opacity: .25; transform: translateY(0); } 35% { opacity: 1; transform: translateY(-3px); } }

.composer-wrap { flex: 0 0 auto; padding: 8px 20px 10px; border-top: 1px solid rgba(81, 184, 220, .14); background: rgba(4, 20, 40, .45); }
.attachment-notice { max-width: 100%; margin: 0 0 6px; color: #ffd49b; font-size: 11px; }
.attachment-list { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 6px; }
.attachment-chip { display: flex; align-items: center; gap: 6px; max-width: 240px; padding: 4px 7px 4px 9px; border: 1px solid rgba(104, 216, 241, .25); border-radius: 5px; color: rgba(232, 246, 255, .82); background: rgba(22, 81, 105, .2); font-size: 10.5px; }
.attachment-chip span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.attachment-chip small { color: rgba(232, 246, 255, .42); white-space: nowrap; }
.attachment-chip button, .attach-button { display: grid; place-items: center; border: 0; color: rgba(232, 246, 255, .62); background: transparent; cursor: pointer; }
.attachment-chip button { width: 18px; height: 18px; padding: 0; }
.attachment-chip button:hover, .attach-button:hover:not(:disabled) { color: #fff; }
.composer { min-height: 44px; display: flex; align-items: flex-end; gap: 8px; padding: 5px 6px 5px 8px; border: 1px solid rgba(104, 216, 241, .3); border-radius: 8px; background: rgba(4, 17, 34, .72); }
.composer:focus-within { border-color: rgba(104, 216, 241, .72); box-shadow: 0 0 0 3px rgba(104, 216, 241, .07); }
.composer textarea { flex: 1; max-height: 104px; resize: none; padding: 7px 0; border: 0; outline: 0; color: #eefaff; background: transparent; font: inherit; font-size: 13px; line-height: 1.4; }
.composer textarea::placeholder { color: rgba(214, 238, 255, .34); }
.attach-button { width: 32px; height: 32px; flex: 0 0 auto; color: #68d8f1; }
.attach-button:disabled { opacity: .4; cursor: not-allowed; }
.send-button { width: 32px; height: 32px; display: grid; place-items: center; border: 0; border-radius: 6px; color: #04161f; background: #68d8f1; cursor: pointer; }
.send-button:disabled { color: rgba(232, 246, 255, .3); background: rgba(255, 255, 255, .07); cursor: not-allowed; }
.attachment-help { margin-top: 5px; color: rgba(206, 235, 253, .42); font-size: 10px; }
.composer-note { display: flex; justify-content: space-between; margin-top: 3px; color: rgba(206, 235, 253, .3); font-size: 9.5px; }

/* 右侧 */
.evidence-panel { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.evidence-stats { display: grid; grid-template-columns: 1fr 1fr 1.4fr; gap: 6px; padding: 0 12px 10px; }
.evidence-stats > div { padding: 7px 8px; border: 1px solid rgba(81, 184, 220, .14); border-radius: 6px; background: rgba(8, 34, 60, .42); display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.evidence-stats span { font-size: 9.5px; color: rgba(196, 228, 252, .48); }
.evidence-stats strong { font-size: 12px; color: #d8f5ff; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.evidence-list { flex: 1; min-height: 0; overflow-y: auto; padding: 0 12px 12px; }
.evidence-card { position: relative; padding: 10px 11px; margin-bottom: 8px; border: 1px solid rgba(81, 184, 220, .16); border-radius: 7px; background: rgba(255, 255, 255, .025); }
.evidence-card.focused { border-color: rgba(104, 216, 241, .65); background: rgba(34, 119, 144, .14); box-shadow: 0 0 14px rgba(60, 200, 255, .12); }
.evidence-number { color: #68d8f1; font-size: 10.5px; }
.evidence-card h3 { margin: 6px 0; color: rgba(242, 250, 255, .9); font-size: 12px; line-height: 1.5; letter-spacing: 0; }
.evidence-meta { display: flex; justify-content: space-between; gap: 8px; color: rgba(212, 238, 255, .38); font-size: 9.5px; }
.evidence-card p { margin: 8px 0; color: rgba(226, 243, 255, .7); font-size: 11px; line-height: 1.68; white-space: pre-wrap; overflow-wrap: anywhere; }
.evidence-card a { display: inline-flex; align-items: center; gap: 4px; margin-top: 8px; color: #68d8f1; text-decoration: none; font-size: 10px; }
.no-link { display: block; margin-top: 8px; color: rgba(212, 238, 255, .3); font-size: 9.5px; }
.evidence-empty { padding: 45px 15px; color: rgba(212, 238, 255, .32); text-align: center; }
.evidence-empty p { font-size: 11px; line-height: 1.6; }
.coverage-panel { flex: 0 0 auto; }
.coverage-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; padding: 0 12px; }
.coverage-grid > div { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; padding: 6px 8px; border: 1px solid rgba(70, 210, 171, .16); border-radius: 6px; background: rgba(27, 102, 87, .12); }
.coverage-grid span { font-size: 10px; color: rgba(180, 235, 218, .6); }
.coverage-grid b { font-size: 11px; color: #9eeed2; }
.coverage-note { margin: 8px 12px 11px; color: rgba(196, 228, 252, .4); font-size: 10px; line-height: 1.55; }

.modal-backdrop { position: fixed; inset: 0; z-index: 500; display: grid; place-items: center; background: rgba(1, 8, 18, .7); }
.rename-dialog { width: min(360px, calc(100vw - 32px)); padding: 20px; border: 1px solid rgba(104, 216, 241, .3); border-radius: 8px; background: #0b2745; box-shadow: 0 20px 70px rgba(0, 0, 0, .45); }
.rename-dialog h2 { margin: 0 0 14px; font-size: 16px; }
.rename-dialog input { width: 100%; box-sizing: border-box; padding: 10px; border: 1px solid rgba(104, 216, 241, .35); border-radius: 5px; outline: 0; color: #fff; background: rgba(0, 0, 0, .25); }
.rename-dialog > div { display: flex; justify-content: flex-end; gap: 8px; margin-top: 14px; }
.rename-dialog button { padding: 7px 13px; border: 1px solid rgba(255, 255, 255, .14); border-radius: 5px; color: rgba(255, 255, 255, .75); background: transparent; cursor: pointer; }
.rename-dialog button.primary { border-color: #68d8f1; color: #03151d; background: #68d8f1; }

/* 滚动条 */
.message-stream::-webkit-scrollbar, .session-list::-webkit-scrollbar, .evidence-list::-webkit-scrollbar { width: 5px; }
.message-stream::-webkit-scrollbar-thumb, .session-list::-webkit-scrollbar-thumb, .evidence-list::-webkit-scrollbar-thumb { background: rgba(96, 205, 240, .25); border-radius: 3px; }

@media (max-width: 1320px) {
  .screen-grid { grid-template-columns: 236px minmax(0, 1fr) 280px; }
  .screen-grid.evidence-closed { grid-template-columns: 236px minmax(0, 1fr); }
  .metric { min-width: 78px; padding: 7px 9px; }
  .metric strong { font-size: 18px; }
}
@media (max-width: 1080px) {
  .knowledge-page { height: auto; min-height: 0; overflow: visible; }
  .screen-grid, .screen-grid.evidence-closed { grid-template-columns: 1fr; }
  .left-col { order: 2; }
  .right-col { order: 3; }
  .evidence-panel { max-height: 420px; }
  .hero-bar { align-items: flex-start; }
}
@media (max-width: 720px) {
  .voice-deck { flex-wrap: wrap; padding: 12px 14px; }
  .voice-actions { flex-direction: row; width: 100%; justify-content: flex-start; }
  .message-stream { padding: 14px 12px; }
  .composer-wrap { padding: 8px 12px 10px; }
  .quick-grid { grid-template-columns: 1fr; }
}
</style>
