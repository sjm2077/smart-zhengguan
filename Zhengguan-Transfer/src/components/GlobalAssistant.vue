<template>
  <button v-if="!open" class="owl-entry" aria-label="打开研小智" @click="open = true">
    <img :src="owl" alt="" width="43" />
  </button>
  <el-drawer v-model="open" class="owl-panel" :with-header="false" size="min(446px, 100vw)" title="研小智" @opened="input?.focus()">
    <div class="owl">
      <header>
        <img :src="avatar.src" width="56" height="56" :alt="avatar.label" />
        <div><strong>研小智 · AI 助手</strong><small role="status">{{ avatar.label }} · {{ busy || (turns.at(-1)?.preview ? '等待确认' : '校内优先 · 外发前确认') }}</small></div>
        <button :disabled="!!busy" @click="reset">新对话</button>
        <button aria-label="关闭助手" @click="open = false">×</button>
      </header>
      <div ref="scroll" class="dialogue" aria-live="polite">
        <section v-if="drafting && entries.length" class="work-draft">
          <b>校内规则起草 · 未外发</b>
          <div class="draft-roles" aria-label="选择工作单">
            <button v-for="(name,i) in templates" :key="name" :aria-pressed="workRole===i" @click="workRole=i">{{name}}</button>
          </div>
          <p>依据本次简报的汇总数字和未勾选事项生成。请复核后使用。</p>
          <textarea aria-label="工作单草稿" readonly :value="sheet" rows="14"></textarea>
          <button @click="copySheet">复制草稿</button>
          <button @click="drafting=false;open=false;showing=true">返回简报</button>
        </section>
        <div v-if="!turns.length && !drafting" class="welcome">
          <h3>想先了解什么？</h3>
          <button v-if="entries.length" @click="drafting=true">用简报中的 {{entries.length}} 项起草工作单 →</button>
          <p>我可以查在读人数、比较群体统计，或检索校内资料。每次提问独立计算。</p>
          <button v-for="item in examples" :key="item" @click="ask(item)">{{ item }}　↗</button>
        </div>
        <article v-for="(turn, i) in turns" :key="i">
          <div class="question">{{ turn.question }}</div>
          <small>{{ turn.mode === 'local' ? '仅校内' : '端云 Auto' }} · {{ turn.scope }}</small>
          <p v-if="turn.error" role="alert">{{ turn.error }}</p>
          <template v-if="turn.answer">
            <ol class="routing" aria-label="本次处理路径">
              <li v-for="step in routeSteps(turn)" :key="step">{{step}}</li>
            </ol>
            <h4>{{ turn.answer.directAnswer }}</h4>
            <div v-if="turn.chooseRole && entries.length && !drafting && !busy && i===turns.length-1" class="role-choice">
              <strong>用当前简报的 {{entries.length}} 项内容起草</strong>
              <button v-for="(name,j) in templates" :key="name" @click="startDraft(j)">
                <b>{{name}}</b><span>{{['组会与指导','材料与数据','办理与归档'][j]}}　→</span>
              </button>
            </div>
            <AssistantEvidence v-if="turn.evidence" :data="turn.evidence" />
            <button v-if="turn.brief" @click="addBrief(turn.brief)">加入简报</button>
            <small v-else-if="turn.evidence">当前范围或分组人数不满足简报条件，仅在此查看。</small>
            <details v-if="turn.answer.reasoning?.length">
              <summary>查看依据（{{ turn.answer.reasoning.length }}）</summary>
              <p v-for="(line,j) in turn.answer.reasoning" :key="j">{{ line }}</p>
            </details>
            <p v-for="step in turn.answer.actionPlan" :key="step">{{ step }}</p>
            <small>{{ turn.source }} · {{ turn.reason }}</small>
            <small v-if="turn.audit">{{ trace(turn.audit) }} · {{ turn.audit.elapsedMs || '< 1' }} ms</small>
            <small v-if="turn.audit?.cloudAttempted && turn.audit.transportPolicy">传输策略 · {{turn.audit.transportPolicy}}</small>
            <p v-if="turn.fallback">{{ turn.fallback }}</p>
          </template>
          <div v-if="turn.preview && turn.outbound" class="confirm">
            <b>尚未发送 · {{ turn.cloudModel }}</b>
            <div class="payload-counts">
              <span><strong>{{turn.outbound.count}}</strong> 个编号组</span>
              <span><strong>{{turn.outbound.total}}</strong> 人汇总</span>
              <span><strong>{{turn.outbound.labels.length}}</strong> 类指标</span>
            </div>
            <p><strong>拟发云端</strong>　{{turn.outbound.labels.join('、')}}，以及固定分析要求。</p>
            <p><strong>保留校内</strong>　原问题、年级和专业名称。</p>
            <small>确认后再次检查数据和权限，使用 HTTPS 传输（TLS 1.2 及以上）。</small>
            <details><summary>查看拟发送的完整统计数据</summary><pre>{{ JSON.stringify(turn.task.plan.cloudPayload,null,2) }}</pre></details>
            <button :disabled="!!busy" @click="execute(turn,'local')">仅校内解读</button>
            <button class="primary" :disabled="!!busy || mode !== 'auto'" @click="execute(turn,'cloud')">确认发送</button>
          </div>
        </article>
        <small v-if="busy">{{ busy }}…</small>
      </div>
      <form @submit.prevent="ask(draft)">
        <label><input v-model="usePage" type="checkbox" :disabled="!!busy"> {{ reviewing ? '引用简报范围' : '引用年级和专业' }}</label>
        <small>{{ scopeLabel }}</small>
        <textarea ref="input" v-model="draft" rows="3" maxlength="600" aria-label="向研小智提问" placeholder="输入问题，请勿填写个人身份信息" @keydown.enter.exact="sendKey"></textarea>
        <div class="controls">
          <select v-model="mode" aria-label="推理模式" :disabled="!!busy">
            <option value="auto">端云 Auto</option><option value="local">仅校内</option>
          </select>
          <button type="submit" class="primary" :disabled="!!busy || !draft.trim()">发送 ↑</button>
        </div>
      </form>
      <small class="foot">AI 建议仅供参考，请核对业务记录</small>
    </div>
  </el-drawer>
</template>

<script setup>
import AssistantEvidence from './AssistantEvidence.vue'
import {assistantBrief,routeSteps,validScope,topics,previewSummary} from '../utils/assistantReport'
import {entries,showing,drafting,workRole,addBrief} from '../services/briefStore'
import {workDraft,templates,draftCommand} from '../utils/workSheet'
import {ElMessage} from 'element-plus'
const sheet=computed(()=>workDraft(entries.value,workRole.value))
async function copySheet(){
  try{await navigator.clipboard.writeText(sheet.value);ElMessage.success('已复制内部讨论稿')}
  catch{ElMessage.warning('请在草稿框内全选复制')}
}
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import owl from './assistant-owl.svg'
import hello from './owl/hello.svg'
import thinking from './owl/thinking.svg'
import done from './owl/done.svg'
import { askAssistant, runCollaborationTask } from '../services/privacyService'
import { pageScope } from '../services/assistantScope'

const route = useRoute()
const mode = ref(sessionStorage.getItem('assistant-local') === 'yes' ? 'local' : 'auto'), usePage = ref(true), turns = ref([]), draft = ref('')
const open = ref(false), busy = ref(''), scroll = ref(null), input = ref(null)
const completed = ref(false)
const avatar = computed(() => {
  if (busy.value) return { src: thinking, label: '正在思考' }
  if (completed.value) return { src: done, label: '已完成' }
  return { src: hello, label: '你好' }
})
watch(drafting,v=>{if(v){open.value=true;nextTick(()=>{if(scroll.value)scroll.value.scrollTop=0})}},{immediate:true})
watch(open,v=>{if(!v)drafting.value=false;else completed.value=false})
let disposed = false
onBeforeUnmount(() => { disposed = true })
const topic = computed(() => route.path.startsWith('/employment') ? 'employment'
  : route.path.startsWith('/training') ? 'training' : 'comparison')
const examples = computed(() => [topic.value === 'employment' ? '跟踪范围落实率怎么算？'
  : topic.value === 'training' ? '在读学生的逾期比例是多少？' : '在读学生中，硕士占多少？',
  topic.value === 'employment' ? '去向未知算未就业吗？' : '跟踪范围落实率怎么算？',
  topic.value === 'training' ? '培养进度偏慢吗？' : '在读学生的逾期比例是多少？', '比较各年级的科研成果'])
const reviewing=ref(false)
const scope = computed(() => {
  const data = !usePage.value ? {} : !reviewing.value && pageScope.value.path === route.path ? pageScope.value : route.query
  return { grade: typeof data.grade === 'string' ? data.grade : '', major: typeof data.major === 'string' ? data.major : '' }
})
const scopeLabel = computed(() => (scope.value.grade || '全部年级') + ' · ' + (scope.value.major || '全部专业'))
function clearPreview() {
  for (const t of turns.value) {
    if(t.preview) { t.cancelled=true; t.reason='请重新提问以生成新预览' }
    t.preview = false; delete t.task
  }
}
let previewEpoch=0
watch([mode,scopeLabel,open],()=>{previewEpoch++;clearPreview()},{flush:'sync'})
watch(mode, value => sessionStorage.setItem('assistant-local', value === 'local' ? 'yes' : 'no'))
function reset() { completed.value=false; drafting.value=false; turns.value = []; draft.value = ''; input.value?.focus() }
function sendKey(e) {
  if (e.isComposing) return
  e.preventDefault()
  ask(draft.value)
}
function bottom() { nextTick(() => { if (scroll.value) scroll.value.scrollTop = scroll.value.scrollHeight }) }
function trace(a) {
  if (a.cloudUsed) return '云端辅助 · ' + a.cloudModel
  if (a.cloudAttempted) return '已请求云端 · 采用校内统计'
  return a.generationModel || '校内处理 · 未外发'
}
async function execute(turn, executionMode) {
  if (disposed || !turn.task || turn.executing || (executionMode === 'cloud' &&
    (!open.value || !turn.preview || !turn.outbound || mode.value !== 'auto' || turn.epoch!==previewEpoch))) return
  completed.value = false
  busy.value = executionMode === 'cloud' ? '正在请求云端' : '正在生成校内结果'
  turn.preview = false
  turn.executing=executionMode
  try {
    const { result } = await runCollaborationTask(turn.task.id, { executionMode, payloadDigest: turn.task.plan.payloadDigest })
    Object.assign(turn, { answer: result.answer, audit: result.audit, fallback: result.fallbackReason })
    completed.value = !!turn.answer
  } catch (e) {
    turn.error = e.message + '。请到端云协同的任务记录核对状态。'
  } finally { delete turn.task; delete turn.executing; busy.value = ''; bottom() }
}
function startDraft(role){
  if(!entries.value.length || busy.value) return
  workRole.value=role
  drafting.value=true
  completed.value=true
  nextTick(()=>{if(scroll.value)scroll.value.scrollTop=0})
}
async function ask(text) {
  const question = text.trim()
  if (!question || busy.value) return
  completed.value=false
  drafting.value=false
  clearPreview()
  draft.value = ''
  const command=draftCommand(question)
  if(command!==null){
    if(command!=='clarify' && entries.value.length){
      startDraft(command)
      return
    }
    const message=entries.value.length
      ? '请选择一种工作单。我只起草内部草稿，不会代发或改动业务记录。'
      : '本次简报还没有内容。请先从首页模拟事项、画像或就业对比中加入内容。我只起草内部草稿，不会代发。'
    turns.value.push({question,scope:'本次简报',chooseRole:command==='clarify',mode:'local',source:'校内规则',reason:'未外发',answer:{directAnswer:message}})
    completed.value=true
    bottom()
    return
  }
  turns.value.push({ question, scope: scopeLabel.value, mode: mode.value, epoch:previewEpoch })
  const turn = turns.value.at(-1)
  busy.value = '校内检查中'
  bottom()
  try {
    const reply = await askAssistant({ question, topic: topic.value, mode: mode.value, ...scope.value })
    if (disposed) return
    const plan=reply.task?.plan
    const summary=reply.evidence?.summary
    if(summary && validScope(summary)) turn.scope=(summary.grade||'全部年级')+' · '+(summary.major||'全部专业')
    Object.assign(turn,reply,{routed:!!plan,brief:assistantBrief(reply.evidence),
      reason: !plan ? '本地依据' : plan.route==='local' ? plan.reason :
        plan.edge?.recommendedMode!=='cloud' ? '端侧建议校内处理' :
        !reply.cloudAvailable ? '云端未启用，保留校内结果' : '校内统计已完成'})
    if(reply.preview){
      turn.outbound=previewSummary(plan)
      if(!turn.outbound || turn.epoch!==previewEpoch || !open.value || turn.mode!=='auto'){
        clearPreview()
        turn.reason='预览已失效，请重新提问'
      }
    } else if(reply.task) await execute(turn,'local')
    else completed.value=!!turn.answer
  } catch (e) { turn.error = e.message }
  finally { busy.value = ''; bottom() }
}
function reviewSummary(){
  const {recheck:kind,grade,major,review}=route.query
  if(route.path!=='/home'||!review||!validScope({kind,grade,major})) return
  open.value=true
  reviewing.value=true
  draft.value=topics[kind][1]
}
reviewSummary()
</script>

<style scoped>
.role-choice{display:grid;gap:8px;background:#f1f6ff;border-radius:14px;padding:13px;margin:12px 0}
.owl .role-choice button{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:4px;padding:10px 12px}
.role-choice span{color:#4f6688;font-size:12px}
.draft-roles{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}
.owl .draft-roles button{padding:5px 8px;font-size:13px}
.owl .draft-roles button[aria-pressed=true]{background:#164994;color:white}
.work-draft textarea{padding:10px;background:#f3f7fd;border-radius:10px;margin-bottom:10px}.routing{display:flex;gap:5px;align-items:center;flex-wrap:wrap;list-style:none;font-size:12px;color:#29579a;background:#eef5ff;border-radius:10px;padding:9px;margin-top:9px}
.routing li+li:before{content:'›';margin-right:5px;color:#7592bb}
.routing li:last-child{font-weight:600;color:#186558}
.owl-entry{position:fixed;z-index:1100;right:20px;bottom:20px;display:flex;align-items:center;justify-content:center;box-sizing:border-box;width:56px;height:56px;background:#0c2961;color:white;box-shadow:0 5px 18px #102c5b33;border:2px solid white;border-radius:50%;padding:0;cursor:pointer;font-family:inherit;font-size:15px;font-weight:600}
:global(.owl-panel .el-drawer__body){padding:0;overflow:hidden}
.owl{height:100%;display:flex;flex-direction:column;color:#16325c;font-size:14px;line-height:1.7}
header,.controls{display:flex;align-items:center;gap:10px}
header{padding:16px 20px;background:linear-gradient(115deg,#e9f2ff,white);border-bottom:1px solid #dfe9f7}
header div{flex:1;font-size:17px}
small{display:block;color:#58708d;font-size:12px}
.dialogue{flex:1;min-height:0;overflow:auto;padding:22px;overflow-wrap:anywhere}
.welcome{padding:16px 0}
.welcome button{display:block;margin-top:10px;text-align:left}
.owl button,select{border:1px solid #cad9ef;background:white;border-radius:7px;font:inherit;color:#17488c;padding:5px 11px;cursor:pointer}
.owl button:hover{background:#ecf4ff;color:#11397d}
.owl .primary{background:#123879;color:white}
.owl button:disabled{opacity:.5;cursor:default}
h3{font-size:20px}h4{font-size:16px;white-space:pre-line;margin:12px 0}
p,details{margin:9px 0}
summary{cursor:pointer;color:#1a539c}
article{margin-bottom:22px}
.question{background:#164994;color:white;border-radius:14px 14px 2px 14px;max-width:90%;width:fit-content;padding:10px 15px;margin:0 0 15px auto}
.confirm{margin-top:16px;background:#f1f6fd;border-radius:10px;padding:14px}
.payload-counts{display:flex;justify-content:space-around;background:white;border:1px solid #dfe9f7;border-radius:10px;margin:10px 0;padding:10px 4px;color:#526a87;font-size:12px;text-align:center}
.payload-counts strong{display:block;color:#194581;font-size:19px;line-height:1.25}
.confirm p{font-size:13px}
.confirm p strong{color:#20529b}
.confirm button{margin-right:8px}
pre{font:12px/1.5 monospace;white-space:pre-wrap;max-height:168px;overflow:auto;background:white;padding:8px}
form{margin:8px 20px;border:1px solid #abc5e5;border-radius:13px;padding:13px}
form small{display:inline;margin-left:6px}
textarea{display:block;resize:none;width:100%;font:inherit;outline:none;border:0;padding:10px 0;color:inherit}
form:focus-within{border-color:#3066af}
.controls{justify-content:space-between}
.foot{text-align:center;padding:5px 0 16px}
</style>



