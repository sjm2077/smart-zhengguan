<template>
  <section class="workspace">
    <header class="row">
      <b>群体统计与解读</b>
      <div>
        <el-button :disabled="busy" :icon="Clock" @click="showHistory = true">任务记录</el-button>
        <el-button :disabled="busy" :icon="Plus" @click="newTask">新建分析</el-button>
      </div>
    </header>

    <el-alert v-if="error" type="error" :title="error" show-icon :closable="false" />
    <el-alert v-if="catalogError || demoError" type="warning" :title="[catalogError,demoError].filter(Boolean).join('；')" :closable="false">
      <el-button link @click="refresh" :disabled="busy">重新连接</el-button>
    </el-alert>

    <main ref="processPanel" :aria-busy="busy">
      <div class="pipeline" aria-label="本次分析路径">
        <div class="node">
          <el-icon><Cpu /></el-icon>
          <div><b>端侧小模型</b><small>{{ plan ? intentLabel : '识别任务 · 本地统计' }}</small></div>
        </div>
        <div class="link" :class="{closed: plan && !canSend && !result?.audit.cloudAttempted}">
          <span><el-icon><Lock /></el-icon>{{ linkLabel }}</span>
        </div>
        <div class="node cloud" :class="{muted: !cloudAvailable && !result?.audit.cloudAttempted}">
          <el-icon><Cloudy /></el-icon>
          <div><b>云端大模型</b><small>{{ cloudLabel }}</small></div>
        </div>
      </div>

      <article v-if="!plan" class="composer">
        <h2>{{ sampleId ? form.title : '想了解哪些学生群体的情况？' }}</h2>
        <p v-if="sampleId" class="sub">虚构样本 · 不读取学生数据库</p>
        <p v-else class="sub">先在校内生成统计，确认后才会向云端发送获准内容。请勿填写个人信息。</p>
        <section class="input-box">
          <textarea v-model="form.question" :disabled="busy" :readonly="!!sampleId" aria-label="分析问题" rows="4" maxlength="1200"
            placeholder="请至少输入 8 个字，例如：比较各专业的培养进展，列出需要导师复核的事项。"></textarea>
          <div class="row">
            <div v-if="!sampleId" class="filters">
              <el-select v-model="form.topic" :disabled="busy" aria-label="分析主题">
                <el-option v-for="t in catalog.topics" :key="t.id" :label="t.label" :value="t.id" />
              </el-select>
              <el-select v-model="form.grade" :disabled="busy" aria-label="年级" placeholder="全部年级" clearable>
                <el-option v-for="v in catalog.grades" :key="v" :label="v" :value="v" />
              </el-select>
              <el-select v-model="form.major" :disabled="busy" aria-label="专业" placeholder="全部专业" clearable filterable>
                <el-option v-for="v in catalog.majors" :key="v" :label="v" :value="v" />
              </el-select>
            </div>
            <el-checkbox v-else v-model="includeIdentifiers" :disabled="busy">加入虚构身份字段</el-checkbox>
            <el-button type="primary" :loading="checking" :disabled="busy || !validDraft || (!sampleId && !!catalogError)" @click="inspect">检查数据 <el-icon><Right /></el-icon></el-button>
          </div>
        </section>
        <div class="row shortcuts">
          <div class="chips"><span>试一试</span>
            <button v-for="item in examples" :key="item.id" :disabled="busy" @click="chooseTemplate(item.id)">{{ item.label }}</button>
          </div>
          <el-dropdown trigger="click" :disabled="busy" @command="chooseTemplate">
            <el-button link type="primary" :disabled="busy">演示隐私保护 <el-icon><ArrowDown /></el-icon></el-button>
            <template #dropdown><el-dropdown-menu>
              <el-dropdown-item v-for="item in demoCatalog.scenarios" :key="item.id" :command="'sample:'+item.id">{{ item.title }}</el-dropdown-item>
            </el-dropdown-menu></template>
          </el-dropdown>
        </div>
        <details v-if="!sampleId" class="rename">
          <summary>自定义任务名称</summary>
          <el-input v-model="form.title" :disabled="busy" maxlength="100" placeholder="留空时按分析范围与主题命名" />
        </details>
      </article>

      <article v-else class="report">
        <div class="row">
          <h2>{{ currentTitle }}</h2>
          <el-button link type="primary" :disabled="busy" @click="editTask">{{ result ? '再次分析' : '修改任务' }}</el-button>
        </div>
        <p class="sub">{{ view.sourceLabel }}<template v-if="!sampleId"> · {{ plan.studentCount }} 人（含 {{ plan.demoRecordCount }} 人演示记录） · {{ plan.snapshot.groups.length }} 组</template></p>
        <p class="question">{{ form.question }}</p>
        <div v-if="!sampleId && plan.edge && !result" class="decision">
          <b>端侧识别 · {{intentLabel}}</b>
          <span>{{plan.edge.routingReason}}</span>
          <details v-if="plan.snapshot.groups.length" class="facts">
            <summary>查看校内统计与分组编号</summary>
            <table v-if="form.topic==='research'">
              <thead><tr><th>组别 · 专业</th><th>快照人数</th><th>人均成果</th><th>实践时长 / 人</th><th>任务完成率</th></tr></thead>
              <tbody><tr v-for="(g,i) in plan.snapshot.groups" :key="i">
                <td>G{{i+1}} · {{form.grade?'':g.grade}}{{g.major}}</td><td>{{g.snapshotCount}}</td>
                <td>{{g.snapshotCount?(g.researchOutputCount/g.snapshotCount).toFixed(2)+' 项':'—'}}</td>
                <td>{{g.snapshotCount?g.practiceHoursAverage+' h':'—'}}</td>
                <td>{{g.snapshotCount?g.researchTaskCompletionRate+'%':'—'}}</td>
              </tr></tbody>
            </table>
            <p v-else>{{groupNames}}</p>
          </details>
        </div>

        <template v-if="!result">
          <div class="boundary" :class="{blocked: !canSend}">
            <b>{{ canSend ? '通过外发检查' : '仅限校内处理' }}</b>
            <p>{{ plan.reason }}</p>
            <p v-if="sampleId && plan.edge?.routingReason">端云 Auto · {{ plan.edge.routingReason }}</p>
            <p v-if="!sampleId && plan.edge && canSend">标准分析要求 · {{ plan.edge.instruction }}</p>
            <p v-if="!cloudAvailable && plan.route !== 'local'">云端未启用或地址不符合 HTTPS 要求，可继续本地分析。</p>
            <p v-if="!plan.edge">旧任务需重新检查后才能使用云端。</p>
          </div>
          <div v-if="sampleId || selected?.status === 'ready'" class="row run">
            <el-radio-group v-model="mode" :disabled="busy" aria-label="执行方式">
              <el-radio-button label="local">本地统计</el-radio-button>
              <el-radio-button label="cloud" :disabled="!canSend">端云协同</el-radio-button>
            </el-radio-group>
            <el-button type="primary" :disabled="busy || (mode === 'cloud' && !canSend)" :loading="executing" @click="execute">
              {{ mode === 'cloud' ? '确认加密发送并分析' : '生成本地结果' }}
            </el-button>
          </div>
          <p v-else>{{ taskStatusLabel(selected?.status) }}
            <el-button link type="primary" :disabled="busy" @click="openTask(selected.id)">刷新记录</el-button>
          </p>
        </template>

        <section v-else class="result" aria-live="polite">
          <div class="row"><h3>{{ executionLabel(result.audit.executionMode) }}</h3>
            <el-button :icon="Download" @click="exportResult">下载结果</el-button>
          </div>
          <el-alert v-if="result.fallbackReason" :title="result.fallbackReason" type="warning" :closable="false" />
          <p class="mapping">
            {{ sampleId ? '虚构样本' : '校内档案统计' }} ·
            {{ result.audit.cloudUsed ? '已采用云端解读' : result.audit.cloudAttempted ? '已尝试云端调用，结果采用本地统计' : '仅在校内处理，未调用云端' }}
          </p>
          <p class="answer">{{ result.answer.directAnswer }}</p>
          <p v-if="!sampleId && !result.audit.cloudUsed" class="mapping">{{ result.audit.generationModel ? result.audit.generationModel + ' · 本地生成建议' : '本地规则统计' }}</p>
          <p v-if="!sampleId && result.audit.cloudUsed" class="mapping">{{ groupNames }}</p>
          <div class="columns">
            <section><h3>数据依据</h3><ul><li v-for="(item,i) in result.answer.reasoning" :key="i">{{ item }}</li></ul></section>
            <section v-if="result.answer.actionPlan?.length"><h3>建议行动</h3><ol><li v-for="(item,i) in result.answer.actionPlan" :key="i">{{ item }}</li></ol></section>
          </div>
          <div class="row meta"><span>{{ date(result.audit.createdAt) }} · {{ result.audit.elapsedMs }} ms</span>
            <el-button link type="primary" @click="selectedAudit=result.audit">查看执行记录</el-button>
          </div>
        </section>

        <details v-if="plan.cloudPayload" :key="currentTitle + mode + !!result" :open="mode === 'cloud' && !result">
          <summary>{{ view.outboundLabel }} · 查看业务数据</summary>
          <el-button link type="primary" @click="copyPayload">复制内容</el-button>
          <pre>{{ json(plan.cloudPayload) }}</pre>
        </details>
        <details>
          <summary>{{ sampleId ? '本地样本与字段处理' : '本地统计与分组对应表' }}</summary>
          <div v-if="sampleId">
            <p v-for="d in plan.decisions" :key="d.field">{{ d.label }} · {{ actionLabel(d.action) }}　{{ d.reason }}</p>
          </div>
          <p v-else>{{ groupNames }}</p>
          <pre>{{ json(view.sourceData) }}</pre>
        </details>
      </article>

      <footer>
        <span>{{ result?.audit?.generationModel || (plan?.edge?.model || catalog.edgeModel || demoCatalog.edgeModel || '等待端侧服务') }}</span>
        <span>非零分组至少 {{ plan?.minimumGroupSize || minimumGroupSize }} 人</span>
        <span>云端传输要求 HTTPS · TLS 1.2+</span>
      </footer>
    </main>

    <el-drawer append-to-body v-model="showHistory" title="任务记录" size="min(520px,96vw)">
      <div class="row"><el-button :disabled="!history.length" @click="exportHistory">导出记录</el-button>
        <el-button :disabled="busy" :loading="loading" @click="refresh">刷新</el-button>
      </div>
      <el-empty v-if="!history.length" description="暂无记录" />
      <button v-for="row in history" :key="row.key" class="record" :disabled="busy" @click="openHistory(row)">
        <b>{{ row.title }}</b> · {{ row.status }}<small>{{ row.source }} · {{ row.scope }}</small><small>{{ date(row.at) }}</small>
      </button>
    </el-drawer>
    <el-dialog append-to-body :model-value="!!selectedAudit" title="执行记录" width="min(640px,94vw)" @close="selectedAudit=null">
      <pre>{{ json(selectedAudit) }}</pre>
    </el-dialog>
  </section>
</template>
<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowDown, Clock, Cloudy, Cpu, Download, Lock, Plus, Right } from '@element-plus/icons-vue'
import { getCollaborationTasks, createCollaborationTask, getCollaborationTask, runCollaborationTask, getPrivacyScenarios, inspectPrivacyTask, executePrivacyTask } from '../../services/privacyService'
import { collaborationPresentation, combinedHistory, emptyTask, executionLabel, inputSignature, taskDraft, taskStatusLabel } from '../../utils/collaborationWorkspace'

const props = defineProps({ grade: String, major: String })
const catalog = ref({ grades: [], majors: [], topics: [], tasks: [], cloudAvailable: false })
const demoCatalog = ref({ scenarios: [], auditEntries: [], cloudAvailable: false })
const loading = ref(false), checking = ref(false), executing = ref(false), error = ref(''), catalogError = ref(''), demoError = ref('')
const form = ref(emptyTask()), sampleId = ref(''), includeIdentifiers = ref(true), mode = ref('local')
const processPanel = ref(null)
const selected = ref(null), demoPlan = ref(null), demoResult = ref(null), selectedAudit = ref(null), checkedSignature = ref('')
let requestVersion = 0, refreshVersion = 0, disposed = false
const busy = computed(() => loading.value || checking.value || executing.value)
const signature = computed(() => inputSignature(form.value, sampleId.value, includeIdentifiers.value))
const isCurrent = computed(() => Boolean(checkedSignature.value && signature.value === checkedSignature.value))
const plan = computed(() => isCurrent.value ? sampleId.value ? demoPlan.value : selected.value?.plan : null)
const result = computed(() => { const value = sampleId.value ? demoResult.value : selected.value?.result; return plan.value && value?.answer ? value : null })
const cloudAvailable = computed(() => Boolean((sampleId.value ? demoCatalog.value : catalog.value).cloudAvailable))
const minimumGroupSize = computed(() => (sampleId.value ? demoCatalog.value : catalog.value).minimumGroupSize || 5)
const validDraft = computed(() => sampleId.value ? Boolean(demoCatalog.value.scenarios.find(item => item.id === sampleId.value)) : Boolean(form.value.question.trim().length >= 8))
const currentTitle = computed(() => sampleId.value ? form.value.title : selected.value?.title || form.value.title)
const view = computed(() => collaborationPresentation({ kind: sampleId.value ? 'sample' : 'database', plan: plan.value, result: result.value, mode: mode.value, checking: checking.value, executing: executing.value || (isCurrent.value && selected.value?.status === 'running') }))
const history = computed(() => combinedHistory(catalog.value.tasks, demoCatalog.value.auditEntries, demoCatalog.value.scenarios))
const examples = [
  { id: 'workshops', label: '工作坊安排', title: '科研与实践工作坊安排', grade: '2024级', major: '', topic: 'research', question: '2024级下月只能办两场工作坊。结合各专业人均科研成果、科研任务完成率和实践时长，如何安排主题和优先邀请对象？请说明取舍和复核办法。' },
  { id: 'count', label: '校内快查', title: '年级在读人数', grade: '2024级', major: '', topic: 'training', question: '2024级共有多少名在读学生？' },
  { id: 'training', label: '培养进展', title: '2025级培养进展分析', grade: '2025级', major: '', topic: 'training', question: '分析2025级各专业的课程、学分和培养进展，按“数据依据、建议行动、下一步安排”给出三条建议。缺少阶段标准时请说明，不推断整体滞后。' },
  { id: 'employment', label: '毕业去向', title: '2023级毕业去向分析', grade: '2023级', major: '', topic: 'employment', question: '分析2023级毕业生的就业、考公及未知去向分布，将仍在读的博士单列，给出面向学院就业指导工作的三条具体建议。' },
  { id: 'research', label: '跨年级科研', title: '同专业跨年级科研与实践比较', grade: '', major: '国际关系', topic: 'research', question: '比较国际关系专业不同年级的科研与实践记录，考虑在读年限与毕业阶段，说明差异及下一步培养建议。' },
]
const sampleQuestions = { individual: '分析固定虚构样本中的课程和逾期事项，演示个体画像为何留在本地处理。', policy: '硕士开题前通常需要核对哪些培养事项？使用固定公开问题与演示参考材料，观察身份信息如何被移除。', cohort: '培养事项存在逾期时，如何先核对补交记录，再分批提醒，避免误催？', small: '检查固定3人样本的统计请求，演示小群体人数不足时如何关闭外发通道。' }
const json = value => JSON.stringify(value, null, 2)
const date = value => value ? new Date(value).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false }) : '—'
const actionLabel = action => ({ local: '保留本地', remove: '移除', generalize: '泛化问题', keep: '允许外发' }[action] || action)

function clearSelection() { requestVersion += 1; selected.value = null; demoPlan.value = null; demoResult.value = null; checkedSignature.value = ''; error.value = ''; mode.value = 'local' }
function newTask() { if (busy.value) return; clearSelection(); sampleId.value = ''; form.value = scopeDraft() }
function chooseTemplate(id) {
  if (busy.value) return
  if (id.startsWith('sample:')) {
    const sample = demoCatalog.value.scenarios.find(item => item.id === id.slice(7))
    if (!sample) return
    clearSelection(); sampleId.value = sample.id; includeIdentifiers.value = true
    form.value = { ...emptyTask(), title: sample.title, question: sampleQuestions[sample.id] || sample.description }
  } else {
    const example = examples.find(item => item.id === id)
    if (!example) return
    clearSelection(); sampleId.value = ''; form.value = taskDraft(example)
    if (!catalog.value.grades.includes(form.value.grade)) form.value.grade = ''
    if (!catalog.value.majors.includes(form.value.major)) form.value.major = ''
  }
}
async function refresh() {
  const version = ++refreshVersion; loading.value = true
  try {
    const responses = await Promise.allSettled([getCollaborationTasks(), getPrivacyScenarios()])
    if (disposed || version !== refreshVersion) return
    if (responses[0].status === 'fulfilled') { catalog.value = responses[0].value; catalogError.value = '' }
    else catalogError.value = '数据库任务：' + responses[0].reason.message
    if (responses[1].status === 'fulfilled') { demoCatalog.value = responses[1].value; demoError.value = '' }
    else demoError.value = '机制示例：' + responses[1].reason.message
  } finally { if (!disposed && version === refreshVersion) loading.value = false }
}
function selectTask(task) {
  sampleId.value = ''; selected.value = task; demoPlan.value = null; demoResult.value = null
  form.value = taskDraft(task); checkedSignature.value = inputSignature(form.value)
  mode.value = task.result?.audit?.cloudUsed ? 'cloud' : task.result?.answer ? 'local' : recommendedMode(task.plan)
}
async function inspect() {
  if (busy.value || !validDraft.value || isCurrent.value) return
  const version = ++requestVersion, submitted = signature.value, scenario = sampleId.value
  checking.value = true; error.value = ''
  try {
    if (scenario) {
      const checked = await inspectPrivacyTask({ scenario, includeIdentifiers: includeIdentifiers.value })
      if (disposed || version !== requestVersion || signature.value !== submitted) return
      selected.value = null; demoPlan.value = checked; demoResult.value = null; checkedSignature.value = submitted; mode.value = recommendedMode(checked); await showProcess()
    } else {
      const task = await createCollaborationTask(preparedDraft())
      if (disposed || version !== requestVersion || signature.value !== submitted) return
      selectTask(task)
      if (task.plan.route === 'local' && task.plan.edge?.complex === false) {
        checking.value = false
        await execute()
      } else {
        await refresh()
      }
      await showProcess()
    }
  } catch (cause) { if (!disposed && version === requestVersion) error.value = cause.message || '检查失败，请重试' }
  finally { if (!disposed && version === requestVersion) checking.value = false }
}
async function showProcess() { await nextTick(); if (!disposed) processPanel.value?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }
async function openTask(id) {
  if (busy.value) return
  const version = ++requestVersion; loading.value = true; error.value = ''
  try { const task = await getCollaborationTask(id); if (!disposed && version === requestVersion) { selectTask(task); await showProcess() } }
  catch (cause) { if (!disposed && version === requestVersion) error.value = cause.message }
  finally { if (!disposed && version === requestVersion) loading.value = false }
}
async function execute() {
  if (busy.value || !plan.value || result.value || (mode.value === 'cloud' && !canSend.value)) return
  const version = ++requestVersion, scenario = sampleId.value, task = selected.value
  executing.value = true; error.value = ''
  try {
    const completed = scenario ? await executePrivacyTask({ scenario, includeIdentifiers: includeIdentifiers.value, executionMode: mode.value }) : await runCollaborationTask(task.id, { executionMode: mode.value, payloadDigest: task.plan.payloadDigest })
    if (disposed || version !== requestVersion) return
    if (scenario) { demoPlan.value = completed.plan; demoResult.value = completed; demoCatalog.value.auditEntries = [completed.audit, ...demoCatalog.value.auditEntries.filter(item => item.requestId !== completed.audit.requestId)].slice(0, 20) }
    else { selected.value = completed; await refresh() }
  } catch (cause) {
    if (disposed || version !== requestVersion) return
    // A timed-out request may still have saved its result. Read it; never repeat execution automatically.
    if (!scenario) { try { const recovered = await getCollaborationTask(task.id); if (!disposed && version === requestVersion) { selected.value = recovered; await refresh() } } catch {} }
    if (!disposed && version === requestVersion && !result.value) error.value = cause.message + (scenario ? '' : '；可刷新任务记录查看进展。')
  } finally { if (!disposed && version === requestVersion) executing.value = false }
}
function copyTask() { if (busy.value || !selected.value) return; const draft = taskDraft(selected.value); newTask(); form.value = draft }
function openHistory(row) { if (busy.value) return; showHistory.value = false; if (row.kind === 'database') openTask(row.id); else selectedAudit.value = row.audit }
async function copyPayload() { try { await navigator.clipboard.writeText(json(plan.value.cloudPayload)); ElMessage.success('已复制获准外发内容') } catch { ElMessage.info('请在内容框中选中文字复制') } }
function download(content, name, type = 'text/plain;charset=utf-8') { const url = URL.createObjectURL(new Blob([content], { type })); const anchor = document.createElement('a'); anchor.href = url; anchor.download = name; document.body.appendChild(anchor); anchor.click(); anchor.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000) }
function exportResult() { const value = result.value; if (!value) return; download([currentTitle.value, '来源：' + view.value.sourceLabel, form.value.question, groupNames.value, value.answer.directAnswer, '分析依据', ...value.answer.reasoning, '建议行动', ...value.answer.actionPlan, '执行方式：' + executionLabel(value.audit.executionMode), value.fallbackReason || '', '执行记录', json(value.audit)].join('\n\n'), '协同任务结果-' + (selected.value?.id || sampleId.value) + '.txt') }
function exportHistory() { download(json({ exportedAt: new Date().toISOString(), tasks: catalog.value.tasks, sampleAudits: demoCatalog.value.auditEntries }), '端云协同执行记录.json', 'application/json;charset=utf-8') }
const showHistory = ref(false)
const canSend = computed(() => !!plan.value?.edge && plan.value.route === 'cloud_eligible' && cloudAvailable.value)
const intentLabel = computed(() => ({summary:'统计概览', compare:'分组对比', advice:'行动建议'}[plan.value?.edge?.intent] || '历史任务'))
const linkLabel = computed(() => {
  const audit = result.value?.audit
  if (audit) return audit.cloudAttempted ? (audit.transportPolicy || '历史调用') : '未外发'
  if (executing.value && mode.value === 'cloud') return '正在请求'
  if (!plan.value) return '隐私检查'
  return canSend.value ? (mode.value === 'cloud' ? '待确认发送' : '本地处理') : '不外发'
})
const cloudLabel = computed(() => {
  const audit = result.value?.audit
  if (audit) return audit.cloudUsed ? (audit.cloudModel || '已采用云端结果') : audit.cloudAttempted ? '已回退本地' : '未调用'
  if (loading.value) return '读取配置中'
  if (plan.value && !canSend.value) return '本次不参与'
  return cloudAvailable.value ? (sampleId.value ? demoCatalog.value : catalog.value).cloudModel || '已配置' : '未启用'
})
const groupNames = computed(() => (plan.value?.snapshot?.groups || []).map((r, i) => 'G' + (i + 1) + ' · ' + r.grade + ' ' + r.major).join('　'))
function editTask() {
  if (!sampleId.value) return copyTask()
  clearSelection()
}
function recommendedMode(checked) {
  return cloudAvailable.value && checked.route === 'cloud_eligible' && checked.edge?.recommendedMode === 'cloud' ? 'cloud' : 'local'
}
function preparedDraft() {
  const draft = taskDraft(form.value)
  draft.major ||= ''
  draft.grade ||= ''
  const topic = catalog.value.topics.find(t => t.id === draft.topic)?.label || '群体分析'
  draft.title = draft.title.trim() || [draft.grade, draft.major, topic].filter(Boolean).join(' · ').slice(0, 100)
  return draft
}

function scopeDraft() {
  const draft = emptyTask()
  if (catalog.value.grades.includes(props.grade)) draft.grade = props.grade
  if (catalog.value.majors.includes(props.major)) draft.major = props.major
  return draft
}
onMounted(async () => {
  await refresh()
  if (!disposed && !form.value.question && !plan.value) form.value = scopeDraft()
})
onBeforeUnmount(() => { disposed = true; requestVersion += 1; refreshVersion += 1 })
</script>

<style scoped>
.decision {padding:12px 14px;background:#f2f6fc;border-radius:10px;margin-bottom:12px;color:#204570}
.decision>span {display:block}
.decision .facts {padding:7px 0 0;margin-top:7px;overflow:auto}
.facts table {font-size:12px;border-collapse:collapse;width:100%;background:white}
.facts th,.facts td {padding:5px 4px;border-bottom:1px solid #e3eaf4;text-align:center;white-space:nowrap}
.facts td:first-child {text-align:left;white-space:normal;min-width:90px}
.columns>section:only-child {grid-column:1/-1}
.workspace {
  --ink:#142f50; --quiet:#586e85; --line:#dbe5ee; --teal:#086a68;
  --el-color-primary:#125f80; --el-color-primary-light-3:#23799b;
  max-width:1120px; margin:auto; padding:8px clamp(0px,2vw,32px) 32px;
  color:var(--ink); font-size:14px; line-height:1.7; overflow-wrap:anywhere;
}
.row, .chips, .filters, footer, .pipeline, .node {display:flex; align-items:center; gap:12px; flex-wrap:wrap}
.row {justify-content:space-between}
header {padding-bottom:17px; border-bottom:1px solid var(--line)}
h1,h2,h3,b {font-weight:600}
h1 {font-size:22px}
h2 {font-size:clamp(20px,2vw,26px); line-height:1.45}
h3 {font-size:16px}
main {max-width:880px; margin:clamp(20px,5vh,64px) auto 0; scroll-margin:18px}
.pipeline {justify-content:center; flex-wrap:nowrap; gap:clamp(12px,3vw,36px); margin-bottom:34px}
.node {flex-wrap:nowrap; font-size:16px}
.node>.el-icon {font-size:24px; width:46px; height:46px; flex-shrink:0; color:var(--teal); background:#e6f5f1; border-radius:14px}
.cloud>.el-icon {background:#eaf1fb; color:#22599b}
.muted>.el-icon {color:#61758b; background:#f1f4f7}
small,.sub,.shortcuts,.meta,footer,.rename,.mapping {display:block; color:var(--quiet); font-size:13px}
.link {display:grid; place-items:center; flex:0 1 230px; position:relative; white-space:nowrap}
.link:before {content:''; height:1px; width:100%; background:#94bcbf; position:absolute}
.link span {position:relative; display:flex; align-items:center; gap:4px; color:var(--teal); background:white; padding:0 10px; font-size:12px}
.closed span {color:#925613}
.sub {margin:8px 0 20px}
.input-box {padding:18px; border:1px solid #b8cddd; border-radius:16px; box-shadow:0 10px 32px #1238570b,0 2px 6px #12385708}
.input-box:focus-within {border-color:#1d7493}
textarea {width:100%; background:transparent; border:none; font:inherit; font-size:16px; line-height:1.85; resize:vertical; min-height:115px; color:var(--ink); outline:none}
textarea::placeholder {color:#77899a}
.filters {gap:8px; flex:1}
.filters .el-select {flex:1 1 118px; max-width:170px}
.filters .el-select:last-child {max-width:220px}
.el-button--primary:not(.is-link) {height:38px; border-radius:8px; padding:0 20px}
.el-button .el-icon {margin-left:6px}
.shortcuts,.meta,footer {display:flex}
.shortcuts {margin:20px 0 10px}
.chips {gap:8px}
button {font:inherit; cursor:pointer}
.chips button {border:1px solid var(--line); background:#f7fafc; color:#314d69; border-radius:20px; padding:4px 14px}
.chips button:hover,.record:hover {background:#ebf5f7; color:var(--teal)}
button:disabled {cursor:default}
.mapping {margin-bottom:14px}
.question {margin:-8px 0 20px; color:#455c73}
.boundary,.answer {background:#eff8f6; padding:16px 20px; border-radius:10px; color:#185e5b}
.blocked {background:#fff7eb; color:#865211}
.boundary p {margin-top:3px}
.run,.result {margin:20px 0}
.answer {font-size:16px; margin:14px 0; white-space:pre-line}
.columns {display:grid; grid-template-columns:1fr 1fr; gap:30px; margin:18px 0}
ol,ul {padding-left:20px; color:#354d66}
li {margin:7px 0}
li::marker {color:var(--teal)}
details {border-top:1px solid var(--line); padding:12px 0}
details.rename {border:none}
summary {cursor:pointer; font-size:13px; color:#42627c}
details[open] summary {margin-bottom:10px}
pre {white-space:pre-wrap; word-break:break-word; margin-top:8px; padding:15px; border-radius:8px; background:#f3f7fa; color:#31465e; font:13px/1.65 Consolas,monospace; max-height:280px; overflow:auto}
footer {border-top:1px solid var(--line); padding-top:16px; margin-top:24px; font-size:12px; gap:6px 24px}
.record {display:block; width:100%; text-align:left; border:none; border-bottom:1px solid var(--line); background:white; color:var(--ink); padding:16px 6px; line-height:1.9}
.el-alert {margin:10px 0}
@media(max-width:760px) {
  .workspace {padding:0}
  .columns {grid-template-columns:1fr; gap:12px}
  .pipeline {justify-content:space-between; gap:5px}
  .node {font-size:14px; display:block}
  .node>.el-icon {display:none}
  .node small {font-size:11px; max-width:106px; overflow-wrap:anywhere}
  .link {flex:1}
  .link span {white-space:normal; padding:0 3px; text-align:center}
  .filters {flex-basis:100%}
  .filters .el-select {max-width:none; flex-basis:100px}
  .input-box {padding:12px}
  .input-box .el-button--primary {margin-left:auto}
}

.workspace {padding:0 6px 6px; font-size:13px}
header {padding:0 0 8px; border:0}
header .el-button {height:27px; font-size:12px; padding:0 8px}
main {margin:4px auto 0}
.pipeline {margin-bottom:12px; background:#f5f9fc; padding:10px; border-radius:10px; gap:10px}
.node {font-size:13px; gap:8px}
.node>.el-icon {width:32px; height:32px; font-size:18px; border-radius:8px}
.link span {background:#f5f9fc}
h2 {font-size:17px}
.sub, small, footer {font-size:12px}
.sub {margin:4px 0 10px}
.input-box {padding:10px; box-shadow:none; border-radius:10px}
textarea {font-size:14px; min-height:60px; max-height:100px}
.shortcuts {margin-top:10px}
footer {margin-top:8px; padding-top:8px}
@container(max-width:620px) {
  .node>.el-icon {display:none}
  .link {flex:1}
  .filters {flex-basis:100%}
  .filters .el-select {flex:1 1 90px}
  .pipeline {justify-content:space-between}
  .node small {max-width:100px}
  .columns {grid-template-columns:1fr; gap:10px}
}
</style>

