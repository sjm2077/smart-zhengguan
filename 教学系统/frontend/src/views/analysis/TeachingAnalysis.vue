<template>
  <div class="analysis-hub" id="module-quality-center">
    <header class="hub-topbar">
      <div class="hub-title-area"><h2 class="hub-title">本科教学质量与教研改进中心</h2><p class="hub-subtitle">政治学与公共管理学院 · 评教汇总与持续改进</p></div>
      <div class="hub-actions">
        <select class="filter-select" aria-label="评价学期" v-model="term" :disabled="loading || formOpen" @change="reload"><option value="">当前学期</option><option v-for="s in data?.semesters || []" :key="s.id" :value="String(s.id)">{{ s.name }}</option></select>
        <select class="filter-select" aria-label="本科专业" v-model="major" :disabled="loading || formOpen" @change="reload"><option value="">全部本科专业</option><option v-for="m in majors" :key="m" :value="m">{{ m }}</option></select>
        <select class="filter-select" aria-label="资料来源" v-model="mode" :disabled="loading || formOpen" @change="reload"><option value="recorded">登记资料</option><option value="demo">合成演示</option></select>
        <button class="qa-btn" :disabled="loading || formOpen" @click="reload">刷新</button>
        <button class="qa-btn qa-primary" :disabled="!data?.semester || loading || formOpen" @click="startForm()">评价数据管理</button>
      </div>
    </header>
    <div class="qa-notice" :class="{'qa-demo':mode==='demo'}">{{ mode==='demo' ? '合成演示：仅限原有演示教师的教学班，不代表真实教师或学生评价。' : '登记资料：由教务人员核实本科范围与汇总来源后录入，不自动生成评教结果。' }}<br/>{{ data?.scope || '限定政管学院本科教学。' }} 目前采用试行四级量表，非学院正式评价标准。</div>
    <div v-if="error" class="qa-error" role="alert">{{error}}</div>
    <div v-if="loading" class="qa-notice" role="status">正在读取评教汇总…</div>
    <div class="hub-stats-row-6">
      <div class="hub-stat-card" v-for="stat in kpis" :key="stat.label">
        <div class="hub-stat-icon" :style="{background:stat.bg,color:stat.color}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path :d="stat.icon"/></svg></div>
        <div class="hub-stat-body"><div class="hub-stat-label">{{stat.label}}</div><div class="hub-stat-value"><span class="hub-stat-num">{{stat.value}}</span><span class="hub-stat-unit">{{stat.unit}}</span></div><div class="hub-stat-sub">{{stat.sub}}</div></div>
      </div>
    </div>
    <div class="hub-row-dashboard">
      <section class="hub-panel" id="module-evaluation-progress">
        <div class="hub-panel-header"><span class="hub-panel-title">教学评价回收进度</span><span class="hub-panel-badge">已登记评价计划</span></div>
        <div class="qa-progress"><div class="qa-gauge" ref="gaugeEl" v-show="hasPlan"></div><div v-if="!hasPlan" class="qa-empty qa-progress-empty">尚无评价计划<br/><button class="qa-btn" :disabled="!data?.semester || formOpen || loading" @click="startForm()">登记评价计划</button></div>
          <div class="qa-metrics"><div v-for="m in progressMetrics" :key="m.label"><small>{{m.label}}</small><strong>{{m.value}}</strong></div></div></div>
        <p class="qa-foot">回收率 = 有效评价份数 ÷ 登记应评人数；覆盖指至少取得一份有效评价，不表示评价工作已结束。未建立完整应评名册，不推算全院覆盖率。</p>
      </section>
      <section class="hub-panel task-panel" id="module-quality-memo">
        <div class="hub-panel-header"><span class="hub-panel-title">教研改进备忘</span><span class="hub-panel-badge">{{visibleTasks.length}} 项</span></div>
        <p class="task-note">记录主动开展的课程、教材及教学方法改进。仅保存在当前浏览器，不是正式审批或风险处置台账；请勿录入敏感信息。</p>
        <form class="task-form" @submit.prevent="saveTask">
          <input v-model.trim="taskForm.title" maxlength="80" required placeholder="改进事项（必填）" />
          <div class="task-fields"><select v-model="taskForm.major" required><option value="" disabled>所属专业</option><option value="全院">全院共性事项</option><option v-for="m in majors" :key="m" :value="m">{{m}}</option></select><input v-model.trim="taskForm.owner" maxlength="30" placeholder="责任人或部门" /></div>
          <div class="task-fields"><input type="date" aria-label="计划完成日期" v-model="taskForm.due"/><button class="task-submit" type="submit">{{taskEdit?'保存修改':'＋ 登记事项'}}</button></div>
          <button v-if="taskEdit" class="qa-btn" type="button" @click="resetTask">取消编辑</button>
        </form>
        <div v-if="taskError" class="qa-error">{{taskError}}</div>
        <div class="task-items">
          <div v-if="!visibleTasks.length" class="task-empty">暂无已登记事项。</div>
          <div v-for="t in visibleTasks" :key="t.id" class="task-item"><input type="checkbox" :checked="t.done" @change="toggleTask(t.id)" :aria-label="'完成状态 '+t.title"/><div class="task-content"><b :class="{completed:t.done}">{{t.title}}</b><small>{{t.major}}<template v-if="t.owner"> · {{t.owner}}</template><template v-if="t.due"> · 截止 {{t.due}}</template></small></div><button class="qa-text" @click="editTask(t)">编辑</button><button class="task-remove" @click="removeTask(t.id)" aria-label="删除">×</button></div>
        </div>
        <div class="task-footer">{{visibleTasks.filter(t=>t.done).length}} 项已完成 · {{pendingTasks}} 项待处理 <span>跨学期本机记录</span></div>
      </section>
    </div>
    <div class="hub-row-2col">
      <section class="hub-panel" id="module-major-evaluation"><div class="hub-panel-header"><span class="hub-panel-title">本科专业教学评价对比</span><span class="hub-panel-badge">六维度 · 有效样本</span></div><div ref="radarEl" class="hub-chart-wrap qa-chart" v-show="hasRatings"></div><div v-if="!hasRatings" class="qa-empty">暂无有效评教样本</div><div class="qa-mini-list" v-if="hasRatings"><span v-for="m in data?.major_rows || []" :key="m.major">{{m.major}}：{{m.responses}} 份</span></div><p class="qa-foot">试行维度得分采用100/75/50/25折算；按全部有效评价加权，不作专业排名。</p></section>
      <section class="hub-panel" id="module-satisfaction-analysis"><div class="hub-panel-header"><span class="hub-panel-title">教学满意度分析</span><span class="hub-panel-badge">{{summary?.responses ?? '—'}} 份有效评价</span></div><div ref="satisfactionEl" class="hub-chart-wrap qa-chart" v-show="hasRatings"></div><div v-if="!hasRatings" class="qa-empty">暂无有效满意度资料</div><p class="qa-foot">各维度四级评价分布；总体满意度为总体评价中“非常满意＋满意”的占比，不等于综合得分。</p></section>
    </div>
    <div class="hub-row-2col">
      <section class="hub-panel" id="module-quality-trend"><div class="hub-panel-header"><span class="hub-panel-title">各学期教学评价趋势</span><span class="hub-panel-badge">同一来源 · 同一量表</span></div><div ref="trendEl" class="hub-chart-wrap qa-chart" v-show="historyReady"></div><div v-if="!historyReady" class="qa-empty">至少需要两个学期的有效评价记录</div><p class="qa-foot">仅展示已登记学期，不补齐缺失值或外推预测；跨学期样本构成可能不同。</p></section>
      <section class="hub-panel" id="module-course-evaluation"><div class="hub-panel-header"><span class="hub-panel-title">课程教学评价对照</span><button class="qa-btn" :disabled="!filteredRows.length" @click="exportRows">导出CSV</button></div>
        <div class="qa-table-tools"><input v-model.trim="keyword" placeholder="搜索课程、教学班、专业或教师" aria-label="搜索评价记录"/><button class="qa-btn" :disabled="!data?.semester || loading || formOpen" @click="startForm()">＋ 登记</button></div>
        <div class="qa-table-wrap"><table class="qa-table"><thead><tr><th>课程 / 教学班 / 专业</th><th>任课教师</th><th>有效 / 应评</th><th>综合得分</th><th>满意度</th><th>操作</th></tr></thead><tbody><tr v-for="r in pagedRows" :key="r.id"><td><strong>{{r.course}}</strong><small>{{r.class_name}} · {{r.major}}</small></td><td>{{r.teacher}}</td><td>{{responseCount(r.ratings)}} / {{r.planned}}</td><td>{{fmt(rowScore(r.ratings))}}</td><td>{{fmtPercent(rowSatisfaction(r.ratings))}}</td><td><button class="qa-text" :disabled="formOpen || loading" @click="startForm(r)">编辑</button><button class="qa-text qa-danger" :disabled="formOpen || loading" @click="deleteRow(r)">删除</button></td></tr><tr v-if="!filteredRows.length"><td colspan="6" class="qa-empty">暂无符合条件的评价记录</td></tr></tbody></table></div>
        <div class="qa-pagination"><span>{{filteredRows.length}} 条教学班—专业汇总</span><button class="qa-btn" :disabled="page<=1" @click="page--">上一页</button><span>{{page}} / {{pages}}</span><button class="qa-btn" :disabled="page>=pages" @click="page++">下一页</button></div>
      </section>
    </div>
    <div class="qa-bottom">成绩登记与分析请进入 <router-link to="/grade">成绩管理</router-link>；异常识别、风险处置及智能预测请进入 <router-link to="/ai-warning#ai-risk-zone">智能分析与预警中心</router-link>。</div>
    <div v-if="formOpen" class="qa-modal-backdrop" @click.self="closeForm">
      <section class="qa-modal" role="dialog" aria-modal="true" aria-labelledby="qa-modal-title"><div class="hub-panel-header"><span class="hub-panel-title" id="qa-modal-title">{{editing?'编辑评教汇总':'登记评价计划或汇总'}}</span><button class="qa-btn" :disabled="saving" @click="closeForm">关闭</button></div>
        <p class="task-note">{{mode==='demo'?'合成演示（仅演示教师教学班）':'录入经核实的本科评教汇总资料'}} · {{data?.semester?.name}}。每个教学班—专业一个汇总；未回收时各项填0。七行有效人数必须一致。</p>
        <form class="qa-form" @submit.prevent="saveEvaluation">
          <label>教学班<select v-model.number="form.class_id" required :disabled="!!editing || saving"><option :value="0" disabled>请选择教学班</option><option v-for="c in data?.catalog || []" :key="c.id" :value="c.id">{{c.course}} · {{c.class_name}} · {{c.teacher}}（登记人数 {{c.enrolled}}）</option></select></label>
          <div v-if="!data?.catalog.length && !editing" class="qa-notice">当前来源下无可选教学班。若当前系统仅有演示教学班，请切换“合成演示”；不要将演示资料登记为真实评价。</div>
          <div class="qa-form-grid"><label>所属本科专业<select v-model="form.major" required :disabled="!!editing || saving"><option value="" disabled>请选择专业</option><option v-for="m in majors" :key="m" :value="m">{{m}}</option></select></label><label>应评人数<input type="number" min="1" max="65535" step="1" v-model.number="form.planned" required :disabled="saving"/></label></div>
          <label>汇总来源<input v-model.trim="form.source_note" maxlength="200" :disabled="mode==='demo' || saving" required placeholder="如：教务部门汇总表及日期（不含个人信息）"/></label>
          <div class="qa-form-check"><label><input type="checkbox" v-model="form.undergraduate_confirmed" required :disabled="saving"/> 已核实此评价组为政管学院本科教学，不包含研究生及重复样本。</label></div>
          <div v-if="mode==='demo'" class="qa-form-check"><button type="button" class="qa-btn" :disabled="saving" @click="fillDemo">填入合成样例</button><small>仅演示统计功能，保存仍需确认本科范围。</small></div>
          <div class="qa-table-wrap"><table class="qa-table qa-input-table"><thead><tr><th>评价项目</th><th v-for="l in levels" :key="l">{{l}}</th><th>合计</th></tr></thead><tbody><tr v-for="k in ratingKeys" :key="k"><td>{{ratingLabels[k]}}</td><td v-for="i in 4" :key="i"><input type="number" min="0" max="65535" step="1" required v-model.number="form.ratings[k][i-1]" :disabled="saving" :aria-label="ratingLabels[k]+' '+levels[i-1]"/></td><td>{{sumCounts(form.ratings[k])}}</td></tr></tbody></table></div>
          <p class="qa-foot">综合得分：六个维度的四级人数分别乘以100、75、50、25，再除以六倍有效评价数；总体满意度单独计算。仅接收使用同一口径的汇总。</p>
          <div v-if="formError" class="qa-error" role="alert">{{formError}}</div><div class="qa-form-actions"><button type="button" class="qa-btn" :disabled="saving" @click="closeForm">取消</button><button class="qa-btn qa-primary" type="submit" :disabled="saving || !form.class_id">{{saving?'保存中…':'保存汇总'}}</button></div>
        </form>
      </section>
    </div>
  </div>
</template>
<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import * as echarts from 'echarts'
import api from '@/api/index'
// TEACHING_EVALUATION_V1
const majors = ['行政管理','政治学与行政学','国际政治','科学社会主义','行政管理+电子科学与技术双学位','国际政治＋英语双学位']
const ratingKeys = ['overall','content','method','organization','assessment','guidance','resources'] as const
type RatingKey = typeof ratingKeys[number]
type Ratings = Record<RatingKey, number[]>
const ratingLabels: Record<RatingKey,string> = {overall:'总体满意度',content:'教学内容',method:'教学方法',organization:'课堂组织',assessment:'考核合理性',guidance:'课后指导',resources:'教学资源'}
const levels = ['非常满意','满意','一般','不满意']
const weights = [100,75,50,25]
type Mode = 'recorded' | 'demo'
type Summary = {planned:number;responses:number;groups:number;classes:number;courses:number;covered_classes:number;covered_courses:number;class_coverage:number|null;course_coverage:number|null;response_rate:number|null;score:number|null;satisfaction:number|null;dimensions:{key:string;label:string;counts:number[];score:number|null;rates:(number|null)[]}[]}
type Row = {id:number;class_id:number;course_id:number;course:string;class_name:string;teacher:string;semester_id:number;major:string;planned:number;ratings:Ratings;source_kind:Mode;source_note:string;updated_at:string}
type Catalog = {id:number;course:string;class_name:string;teacher:string;enrolled:number}
type Data = {semester:{id:number;name:string}|null;semesters:{id:number;name:string}[];scope:string;source_kind:Mode;catalog:Catalog[];summary:Summary;major_rows:(Summary & {major:string})[];history:(Summary & {semester:string})[];records:Row[]}
const route = useRoute()
const term=ref(''), major=ref(''), mode=ref<Mode>('recorded'), data=ref<Data|null>(null), loading=ref(false), error=ref('')
const keyword=ref(''), page=ref(1)
const summary=computed(()=>data.value?.summary)
const hasPlan=computed(()=>!!summary.value?.planned)
const hasRatings=computed(()=>!!summary.value?.responses)
const historyReady=computed(()=>(data.value?.history.filter(t=>t.responses>0).length||0)>=2)
const fmt=(n:number|null|undefined)=>n==null?'—':String(n)
const fmtPercent=(n:number|null|undefined)=>n==null?'—':`${n}%`
const icons=['M9 11l3 3L22 4 M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11','M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8z','M4 19.5A2.5 2.5 0 0 1 6.5 17H20 M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z']
const kpis=computed(()=>{const s=summary.value;return [
  ['综合评教得分',fmt(s?.score),'分','六维度试行折算'],['学生满意度',fmt(s?.satisfaction),'%','总体满意及以上'],['课程覆盖率',fmt(s?.course_coverage),'%','有反馈课程 / 登记课程'],['有效评教份数',fmt(s?.responses),'份','评价组内有效汇总'],['教学班覆盖率',fmt(s?.class_coverage),'%','有反馈班 / 登记班'],['待完成改进事项',String(pendingTasks.value),'项','本机跨学期备忘']
].map((v,i)=>({label:v[0],value:v[1],unit:v[2],sub:v[3],icon:icons[i%3],color:'#24468E',bg:'#EFF6FF'}))})
const progressMetrics=computed(()=>{const s=summary.value;return [{label:'应评人次',value:fmt(s?.planned)},{label:'有效回收份数',value:fmt(s?.responses)},{label:'已登记教学班',value:fmt(s?.classes)},{label:'暂无反馈的教学班',value:s?String(s.classes-s.covered_classes):'—'}]})
function errorText(e:unknown){const d=(e as {response?:{data?:unknown}})?.response?.data;if(Array.isArray(d)&&d.every(x=>typeof x==='string'))return d.join('；');if(d&&typeof d==='object'&&'detail' in d&&typeof d.detail==='string')return d.detail;return '操作失败，请检查后端接口及输入。'}
let requestId=0
async function reload(){const id=++requestId;loading.value=true;error.value='';data.value=null;page.value=1;try{const result=await api.get('/analysis/evaluation/',{params:{semester_id:term.value||undefined,major:major.value||undefined,source_kind:mode.value}}) as unknown as Data;if(id!==requestId)return;data.value=result}catch(e){if(id===requestId)error.value=errorText(e)}finally{if(id===requestId)loading.value=false}}
const filteredRows=computed(()=> (data.value?.records||[]).filter(r=>[r.course,r.class_name,r.major,r.teacher].some(x=>x.toLowerCase().includes(keyword.value.toLowerCase()))))
const pages=computed(()=>Math.max(1,Math.ceil(filteredRows.value.length/6)))
const pagedRows=computed(()=>filteredRows.value.slice((page.value-1)*6,page.value*6))
watch(keyword,()=>{page.value=1})
watch(pages,n=>{page.value=Math.min(page.value,n)})
function sumCounts(a:number[]){return a.reduce((s,n)=>s+Number(n||0),0)}
function responseCount(r:Ratings){return sumCounts(r.overall)}
function rowScore(r:Ratings){const n=responseCount(r);if(!n)return null;return Math.round(ratingKeys.slice(1).reduce((s,k)=>s+r[k].reduce((a,b,i)=>a+b*(weights[i]??0),0),0)/(n*6)*100)/100}
function rowSatisfaction(r:Ratings){const n=responseCount(r);return n?Math.round(((r.overall[0]??0)+(r.overall[1]??0))*10000/n)/100:null}
function emptyRatings():Ratings{return Object.fromEntries(ratingKeys.map(k=>[k,[0,0,0,0]])) as Ratings}
const formOpen=ref(false), editing=ref<number|null>(null), saving=ref(false), formError=ref('')
const form=ref({class_id:0,major:'',planned:1,ratings:emptyRatings(),source_note:'',undergraduate_confirmed:false})
function startForm(r?:Row){if(!data.value?.semester)return;editing.value=r?.id??null;form.value=r?{class_id:r.class_id,major:r.major,planned:r.planned,ratings:JSON.parse(JSON.stringify(r.ratings)) as Ratings,source_note:r.source_note,undergraduate_confirmed:false}:{class_id:0,major:major.value,planned:1,ratings:emptyRatings(),source_note:mode.value==='demo'?'合成演示数据（非真实评教）':'',undergraduate_confirmed:false};formError.value='';formOpen.value=true}
function closeForm(){if(!saving.value)formOpen.value=false}
function fillDemo(){if(mode.value!=='demo')return;const c=data.value?.catalog.find(x=>x.id===form.value.class_id);if(!c){formError.value='请先选择演示教学班。';return}const available=c.enrolled?c.enrolled-(data.value?.records||[]).filter(r=>r.class_id===c.id&&r.id!==editing.value).reduce((s,r)=>s+r.planned,0):20;if(available<=0){formError.value='登记人数已用完，请调整原有计划。';return}const planned=Math.min(20,available);const n=Math.max(1,Math.floor(planned*.8));form.value.planned=planned;for(const [i,k] of ratingKeys.entries()){const a=Math.floor(n*(.42+(i%3)*.06)),b=Math.floor(n*.30),d=Math.floor(n*.05);form.value.ratings[k]=[a,b,n-a-b-d,d]}formError.value=''}
async function saveEvaluation(){if(saving.value)return;formError.value='';const f=form.value;const n=responseCount(f.ratings);if(!Number.isInteger(f.planned)||f.planned<1||n>f.planned||!f.undergraduate_confirmed||ratingKeys.some(k=>f.ratings[k].some(v=>!Number.isInteger(v)||v<0)||sumCounts(f.ratings[k])!==n)){formError.value='请确认本科范围，并核对七项人数均为非负整数、合计一致且不超过应评人数。';return}saving.value=true;try{const payload={...f,source_kind:mode.value};if(editing.value)await api.patch(`/analysis/evaluation/${editing.value}/`,payload);else await api.post('/analysis/evaluation/',payload);formOpen.value=false;await reload()}catch(e){formError.value=errorText(e)}finally{saving.value=false}}
async function deleteRow(r:Row){if(!window.confirm(`确定删除“${r.course} · ${r.major}”的评教汇总？`))return;try{await api.delete(`/analysis/evaluation/${r.id}/`);await reload()}catch(e){error.value=errorText(e)}}
function csvCell(v:unknown){let s=String(v??'');if(/^[\s]*[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'}
function exportRows(){const header=['学期','来源','课程','教学班','本科专业','教师','应评人数','有效评价','综合评教得分（试行）','总体满意度%','资料来源',...ratingKeys.flatMap(k=>levels.map(l=>ratingLabels[k]+'_'+l))];const rows=filteredRows.value.map(r=>[data.value?.semester?.name,mode.value==='demo'?'合成演示':'登记资料',r.course,r.class_name,r.major,r.teacher,r.planned,responseCount(r.ratings),rowScore(r.ratings),rowSatisfaction(r.ratings),r.source_note,...ratingKeys.flatMap(k=>r.ratings[k])]);const url=URL.createObjectURL(new Blob(['\ufeff'+[header,...rows].map(r=>r.map(csvCell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='本科教学评价汇总.csv';a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000)}
// Keep the previous browser memo format; never write it on initial load.
type Task={id:string;title:string;major:string;owner:string;due:string;done:boolean}
const keyTasks='sdu-teaching-quality-local-tasks-v1',tasks=ref<Task[]>([]),taskForm=ref({title:'',major:'',owner:'',due:''}),taskEdit=ref(''),taskError=ref('')
const visibleTasks=computed(()=>tasks.value.filter(t=>!major.value||t.major===major.value||t.major==='全院'))
const pendingTasks=computed(()=>visibleTasks.value.filter(t=>!t.done).length)
function persistTasks(next:Task[]){try{localStorage.setItem(keyTasks,JSON.stringify(next));tasks.value=next;taskError.value='';return true}catch{taskError.value='本机存储失败，未保存此次修改。';return false}}
function resetTask(){taskEdit.value='';taskForm.value={title:'',major:major.value,owner:'',due:''}}
function saveTask(){if(!taskForm.value.title||(!majors.includes(taskForm.value.major)&&taskForm.value.major!=='全院'))return;const id=taskEdit.value;const previous=tasks.value.find(t=>t.id===id);const t={...taskForm.value,id:id||Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,7),done:previous?.done??false};if(persistTasks(id?tasks.value.map(x=>x.id===id?t:x):[t,...tasks.value]))resetTask()}
function editTask(t:Task){taskEdit.value=t.id;taskForm.value={title:t.title,major:t.major,owner:t.owner,due:t.due}}
function toggleTask(id:string){persistTasks(tasks.value.map(t=>t.id===id?{...t,done:!t.done}:t))}
function removeTask(id:string){if(window.confirm('删除这条本机教研备忘？')&&persistTasks(tasks.value.filter(t=>t.id!==id))&&taskEdit.value===id)resetTask()}
const gaugeEl=ref<HTMLElement|null>(null),radarEl=ref<HTMLElement|null>(null),satisfactionEl=ref<HTMLElement|null>(null),trendEl=ref<HTMLElement|null>(null)
const charts=new Map<HTMLElement,echarts.ECharts>()
function paint(el:HTMLElement|null,option:echarts.EChartsOption,show:boolean){if(!el)return;if(!show){charts.get(el)?.dispose();charts.delete(el);return}let chart=charts.get(el);if(!chart){chart=echarts.init(el);charts.set(el,chart)}chart.resize();chart.setOption(option,true)}
async function redraw(){await nextTick();const s=summary.value;const ds=s?.dimensions||[];const colors=['#1E3A8A','#3B82F6','#7EAAF5','#D5E2F6'];paint(gaugeEl.value,{series:[{type:'gauge',min:0,max:100,startAngle:210,endAngle:-30,axisLine:{lineStyle:{width:16,color:[[1,'#E2EAF7']]}},progress:{show:true,width:16,itemStyle:{color:'#315DA5'}},axisLabel:{show:false},axisTick:{show:false},splitLine:{show:false},pointer:{show:false},detail:{formatter:'{value}%',fontSize:25,offsetCenter:[0,'5%']},title:{offsetCenter:[0,'42%'],fontSize:12},data:[{value:s?.response_rate??0,name:'有效回收率'}]}]},hasPlan.value);
  const mr=(data.value?.major_rows||[]).filter(m=>m.responses>0);paint(radarEl.value,{color:['#183B78','#087F82','#B65B19','#7956A9'],tooltip:{renderMode:'richText'},legend:{bottom:0,textStyle:{fontSize:10}},radar:{indicator:ds.map(d=>({name:d.label,max:100})),radius:'58%',center:['50%','43%']},series:[{type:'radar',data:mr.map(m=>({name:m.major,value:m.dimensions.map(d=>d.score??0)}))}]},hasRatings.value);
  paint(satisfactionEl.value,{color:colors,tooltip:{trigger:'axis',renderMode:'richText'},legend:{bottom:0,textStyle:{fontSize:10}},grid:{top:15,left:35,right:15,bottom:55,containLabel:true},xAxis:{type:'category',data:ds.map(d=>d.label),axisLabel:{interval:0,rotate:20,fontSize:10}},yAxis:{type:'value',max:100,axisLabel:{formatter:'{value}%'}},series:levels.map((l,i)=>({name:l,type:'bar' as const,stack:'total',data:ds.map(d=>d.rates[i]??null)}))},hasRatings.value);
  const history=data.value?.history||[];paint(trendEl.value,{color:['#1E3A8A','#60A5FA'],tooltip:{trigger:'axis',renderMode:'richText'},legend:{bottom:0,textStyle:{fontSize:10}},grid:{left:35,right:15,bottom:65,top:15,containLabel:true},xAxis:{type:'category',data:history.map(h=>h.semester),axisLabel:{rotate:20,fontSize:10}},yAxis:{type:'value',min:0,max:100},series:[{name:'综合得分',type:'line',connectNulls:false,data:history.map(h=>h.score)},{name:'总体满意度%',type:'line',lineStyle:{type:'dashed'},symbol:'diamond',symbolSize:8,connectNulls:false,data:history.map(h=>h.satisfaction)}]},historyReady.value)}
function resize(){charts.forEach(c=>c.resize())}
function scrollTarget(){if(route.path!=='/analysis')return;const id=route.hash.slice(1);if(['module-quality-center','module-evaluation-progress','module-quality-memo','module-major-evaluation','module-satisfaction-analysis','module-quality-trend','module-course-evaluation'].includes(id))void nextTick(()=>document.getElementById(id)?.scrollIntoView({behavior:'smooth',block:'start'}))}
watch(data,()=>{void redraw()},{flush:'post'});watch(()=>route.hash,scrollTarget,{flush:'post'})
onMounted(async()=>{try{const raw=JSON.parse(localStorage.getItem(keyTasks)||'[]');if(Array.isArray(raw))tasks.value=raw.filter((t):t is Task=>!!t&&typeof t.id==='string'&&typeof t.title==='string'&&typeof t.major==='string'&&typeof t.owner==='string'&&typeof t.due==='string'&&typeof t.done==='boolean')}catch{taskError.value='无法读取原有本机备忘。'}window.addEventListener('resize',resize);await reload();scrollTarget()})
onUnmounted(()=>{requestId++;window.removeEventListener('resize',resize);charts.forEach(c=>c.dispose());charts.clear()})
</script>

<style scoped>

/* ============================================================
   ANALYSIS HUB — 教学决策与数据洞察平台
   设计方向：数据驾驶舱 / 大屏风格 / 智能决策
   主色调：蓝系 (#1E3A8A → #93C5FD) + 紫/绿/橙辅助
   ============================================================ */

.analysis-hub { display: flex; flex-direction: column; gap: 20px; }

/* Topbar */
.hub-topbar { display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 16px; }
.hub-title-area { flex: 1; min-width: 260px; }
.hub-title { font-size: 22px; font-weight: 700; color: var(--text-title); display: flex; align-items: center; gap: 10px; margin: 0; }
.hub-title-icon { width: 22px; height: 22px; color: var(--color-primary); flex-shrink: 0; }
.hub-subtitle { font-size: 13px; color: var(--text-muted); margin-top: 4px; }
.hub-actions { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }

/* Period Tabs */
.period-tabs { display: flex; gap: 4px; background: #F3F4F6; border-radius: 8px; padding: 3px; }
.period-tab { border: none; background: transparent; padding: 6px 14px; font-size: 12px; font-weight: 500; color: #6B7280; border-radius: 6px; cursor: pointer; transition: all 0.2s; }
.period-tab.active { background: #FFF; color: #1E3A8A; box-shadow: 0 1px 3px rgba(0,0,0,0.08); font-weight: 600; }
.filter-select { height: 36px; border: 1px solid #E5E7EB; border-radius: 8px; padding: 0 12px; font-size: 13px; color: #374151; background: #FFF; outline: none; cursor: pointer; }

/* Stat Cards Row */
.hub-stats-row-6 { display: grid; grid-template-columns: repeat(6, 1fr); gap: 14px; }
.hub-stat-card { background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 12px; padding: 18px 20px; display: flex; align-items: center; gap: 14px; transition: all 0.25s; cursor: default; }
.hub-stat-card:hover { box-shadow: 0 4px 20px rgba(0,0,0,0.08); transform: translateY(-2px); }
.hub-stat-icon { width: 42px; height: 42px; border-radius: 10px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.hub-stat-icon svg { width: 18px; height: 18px; }
.hub-stat-body { flex: 1; min-width: 0; }
.hub-stat-label { font-size: 11px; color: var(--text-muted); font-weight: 500; }
.hub-stat-value { display: flex; align-items: baseline; gap: 3px; margin-top: 2px; }
.hub-stat-num { font-size: 26px; font-weight: 700; color: var(--text-title); line-height: 1.1; }
.hub-stat-unit { font-size: 12px; color: var(--text-muted); font-weight: 500; }
.hub-stat-sub { font-size: 10px; color: var(--text-muted); margin-top: 2px; display: flex; align-items: center; gap: 4px; }
.hub-stat-trend { display: inline-flex; align-items: center; gap: 2px; font-weight: 600; font-size: 10px; }
.hub-stat-trend.trend-up { color: #2563EB; }
.hub-stat-trend.trend-down { color: #059669; }
.trend-arrow { width: 10px; height: 10px; }

/* Row Layouts */
.hub-row-2col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.hub-row-dashboard { display: grid; grid-template-columns: 1.2fr 0.8fr; gap: 16px; }

/* Panel */
.hub-panel { background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 12px; padding: 20px 22px; display: flex; flex-direction: column; }
.hub-panel-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; flex-shrink: 0; }
.hub-panel-title { font-size: 15px; font-weight: 600; color: var(--text-title); display: flex; align-items: center; gap: 8px; }
.panel-title-icon { width: 16px; height: 16px; color: var(--color-primary); flex-shrink: 0; }
.hub-panel-badge { font-size: 11px; background: #EFF6FF; color: var(--color-primary); padding: 3px 10px; border-radius: 6px; font-weight: 500; white-space: nowrap; }
.hub-chart-wrap { flex: 1; min-height: 280px; width: 100%; }

.task-panel{background:#fff}
.task-note{padding:9px 11px;background:#f5f8ff;border-radius:8px;color:#6b7d99;line-height:1.6;font-size:11px;margin:8px 0 12px}
.task-form{display:flex;flex-direction:column;gap:8px}
.task-form input,.task-form select{min-width:0;width:100%;box-sizing:border-box;background:#fff;border:1px solid #e0e7f3;border-radius:7px;color:#264166;font-size:12px;padding:9px}
.task-fields{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.task-submit{background:#21438e;border:0;border-radius:7px;color:#fff;font-size:12px;cursor:pointer}
.task-items{min-height:100px;max-height:270px;overflow:auto;display:flex;flex-direction:column;gap:7px;margin-top:13px}
.task-item{display:flex;align-items:center;gap:9px;padding:10px;background:#f9fbfe;border:1px solid #edf1f8;border-radius:8px}
.task-item input{accent-color:#2563eb}
.task-content{flex:1;min-width:0;display:flex;flex-direction:column;gap:5px}
.task-content b{font-size:12px;color:#1b365b;overflow-wrap:anywhere}
.task-content b.completed{text-decoration:line-through;color:#8091aa}
.task-content small{font-size:10px;color:#8a9bb6}
.task-state{font-size:10px;white-space:nowrap;background:#eef4ff;color:#4774b5;padding:4px 6px;border-radius:5px}
.task-remove{font-size:18px;color:#9ba9c0;border:0;cursor:pointer;background:none}
.task-empty{text-align:center;padding:30px 8px;color:#97a6bc;font-size:12px}
.task-footer{display:flex;gap:7px;border-top:1px solid #edf1f8;margin-top:10px;padding-top:10px;color:#6b7d9d;font-size:11px}
.task-footer span{margin-left:auto}
/* Responsive */
@media (max-width: 1600px) {
  .hub-stats-row-6 { grid-template-columns: repeat(3, 1fr); }
  .hub-row-dashboard { grid-template-columns: 1fr; }
  .cockpit-grid { flex-direction: column; }
  .cockpit-gauge-area { min-height: 220px; }
}
@media (max-width: 1200px) { .hub-row-2col { grid-template-columns: 1fr; } }
@media (max-width: 768px) {
  .hub-stats-row-6 { grid-template-columns: repeat(2, 1fr); }
  .hub-stat-num { font-size: 20px; }
  .hub-stat-card { padding: 14px 16px; }
  .cockpit-grid { flex-direction: column; }
}

/* Evaluation-only additions; reuse original dashboard cards, panels and task layout. */
.qa-btn{border:1px solid #dfe7f2;background:white;color:#315a93;border-radius:7px;padding:8px 12px;font:inherit;font-size:12px;cursor:pointer;white-space:nowrap}.qa-btn:disabled,.qa-text:disabled{opacity:.5;cursor:not-allowed}.qa-primary{background:#24468e;color:white;border-color:#24468e}.qa-btn:not(:disabled):hover{filter:brightness(.96)}.qa-notice{background:#f3f7fe;color:#516989;border:1px solid #e2eaf6;border-radius:8px;padding:12px 15px;font-size:12px;line-height:1.7}.qa-demo{background:#fff8e8;border-color:#f1dfb5;color:#836329}.qa-error{padding:10px;background:#fef2f2;color:#a43535;border-radius:6px;font-size:12px}.qa-progress{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,.8fr);gap:16px;align-items:center;flex:1}.qa-gauge{height:250px;min-width:0}.qa-metrics{display:flex;flex-direction:column;gap:8px}.qa-metrics>div{background:#f6f8fc;padding:12px;border-radius:7px;display:flex;flex-direction:column;gap:5px}.qa-metrics small,.qa-foot{color:#8796ad;font-size:11px;line-height:1.7}.qa-metrics strong{color:#25468c;font-size:20px}.qa-empty{min-height:190px;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:12px;text-align:center;color:#8899ae;font-size:12px}.qa-chart{min-height:290px;height:290px;flex:none}.qa-mini-list{display:flex;flex-wrap:wrap;gap:8px;font-size:11px;color:#657994}.qa-foot{margin:10px 0 0}.qa-table-tools,.qa-pagination,.qa-form-actions,.qa-form-check{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin:8px 0}.qa-table-tools input{flex:1;min-width:100px}.qa-table-tools input,.qa-form input:not([type=checkbox]),.qa-form select{border:1px solid #dfe7f2;background:white;padding:8px;border-radius:6px;font:inherit;font-size:12px;color:#344967;box-sizing:border-box}.qa-table-wrap{overflow-x:auto;max-width:100%}.qa-table{width:100%;border-collapse:collapse;font-size:12px;text-align:left;color:#344967}.qa-table th{background:#f4f7fb;font-size:11px;color:#62758f;padding:10px 8px;white-space:nowrap}.qa-table td{border-bottom:1px solid #edf1f6;padding:10px 8px;white-space:nowrap}.qa-table td:first-child{white-space:normal;min-width:120px}.qa-table small{display:block;font-size:10px;color:#8796ad;margin-top:3px}.qa-table td.qa-empty{display:table-cell;height:100px;text-align:center}.qa-text{border:none;background:none;color:#315da5;font-size:11px;cursor:pointer;padding:4px}.qa-danger{color:#a43535}.qa-pagination{font-size:11px;color:#72829b;justify-content:flex-end}.qa-pagination>span:first-child{margin-right:auto}.qa-bottom{font-size:12px;color:#73839b;line-height:1.7}.qa-bottom a{color:#315da5}.qa-modal-backdrop{position:fixed;inset:0;background:#13244480;z-index:2000;display:flex;align-items:center;justify-content:center;padding:20px;box-sizing:border-box}.qa-modal{background:white;border-radius:12px;padding:22px;max-height:90vh;overflow:auto;width:min(820px,100%);box-sizing:border-box}.qa-form{display:flex;flex-direction:column;gap:12px}.qa-form label{display:flex;flex-direction:column;gap:5px;font-size:12px;color:#435a7a}.qa-form-grid{display:grid;grid-template-columns:2fr 1fr;gap:12px}.qa-form-check label{display:flex;flex-direction:row;align-items:center}.qa-form-check small{font-size:11px;color:#8796ad}.qa-input-table input{width:70px;max-width:100%}.qa-input-table td:first-child{min-width:80px}.qa-form-actions{justify-content:flex-end}.hub-panel{min-width:0}.hub-panel-header{gap:8px;flex-wrap:wrap}.hub-stat-num{font-variant-numeric:tabular-nums}.hub-stat-sub{line-height:1.35}.hub-stat-card{min-width:0}.analysis-hub section[id]{scroll-margin-top:16px}@media(max-width:768px){.qa-progress,.qa-form-grid{grid-template-columns:1fr}.qa-modal-backdrop{padding:8px}.qa-modal{padding:14px}.qa-input-table input{width:55px}}

</style>
