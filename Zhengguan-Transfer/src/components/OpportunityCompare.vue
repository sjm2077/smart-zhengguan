<script setup>
import { computed, ref, watch } from 'vue'
import {useRoute} from 'vue-router'
import {jobsBrief,changedOpportunities} from '../utils/brief'
import {addBrief,entries} from '../services/briefStore'
import {ElMessage} from 'element-plus'
import {getOpportunity} from '../services/employmentService'
import {readOpportunities} from '../utils/employmentRead'
import {opportunitySchedule, formatEmploymentDeadline, formatEmploymentTime, safeEmploymentUrl} from '../utils/employmentHub'
const props=defineProps({items:{type:Array,required:true}})
const emit=defineEmits(['remove','clear'])
const busy=ref(false), visible=ref(false), rows=ref([])
const failedIds=ref([])
const compareKey=ref('')
const activeIds=ref([])
let readVersion=0
const days=computed(()=>opportunitySchedule(rows.value))
const brief=computed(()=>jobsBrief(rows.value))
const saved=computed(()=>entries.value.find(entry=>entry.key===compareKey.value))
const changes=computed(()=>changedOpportunities(saved.value,brief.value))
const pending=computed(()=>rows.value.filter(item=>item.reviewState!=='已核对').length)
const route=useRoute()
watch(()=>route.query,q=>{
  const value=q.compare
  if(typeof value==='string' && /^[1-9]\d{0,12}(,[1-9]\d{0,12}){1,2}$/.test(value)){
    const ids=value.split(',').map(Number)
    if(new Set(ids).size===ids.length) open(ids)
  }
},{immediate:true})
async function open(restored){
  const version=++readVersion
  busy.value=true
  const ids=restored || props.items.map(item=>item.id)
  activeIds.value=[...ids]
  compareKey.value='jobs/'+ids.join(',')
  try{
    const previousWarning=saved.value?.reviewWarning || ''
    const result=await readOpportunities(ids,getOpportunity)
    if(version!==readVersion) return
    rows.value=result.rows
    failedIds.value=result.failed
    // Keep the original snapshot until the user explicitly accepts the update.
    if(saved.value && changes.value.length)
      saved.value.reviewWarning='回查发现公告变化，暂不转发。请核对原文并更新简报。'
    else if(previousWarning.startsWith('公告暂时无法读取')) saved.value.reviewWarning=''
    if(result.failed.length && saved.value)
      saved.value.reviewWarning='公告暂时无法读取（编号 '+result.failed.join('、')+'），请复核后再办理或转发。'
    visible.value=true
  }catch{
    if(version!==readVersion) return
    ElMessage.error('部分机会暂时无法读取，请刷新或移除后重试')
  }finally{if(version===readVersion) busy.value=false}
}
const fields=[
  ['类别与地区',i=>[i.category,i.employerType,i.metadata?.locationText||i.province||'地区待核实'].filter(v=>v&&v!=='不适用').join(' · ')],
  ['报名开始',i=>formatEmploymentTime(i.registrationStart,true)],
  ['报名截止',formatEmploymentDeadline],
  ['考试时间',i=>formatEmploymentTime(i.examAt,true)],
  ['专业关联',i=>[i.matchKind,i.relatedMajors?.join('、'),i.matchReasons?.join('；')].filter(Boolean).join(' · ')],
  ['资格要求',i=>i.requirements],
  ['信息来源',i=>[i.sourceName,i.reviewState].filter(Boolean).join(' · ')]
]
</script>
<template>
  <aside v-if="items.length" class="pick-bar">
    <b>机会对比 {{items.length}} / 3</b>
    <button v-for="(item,index) in items" :key="item.id" type="button" :title="item.title" :aria-label="'移除 '+item.title" @click="emit('remove',item)">
      <span>{{'ABC'[index]}} · {{item.title}}</span> ×
    </button>
    <el-button type="primary" :loading="busy" :disabled="items.length<2" @click="open()">{{items.length<2?'再选一项':'开始对比'}}</el-button>
    <el-button text @click="emit('clear')">清空</el-button>
  </aside>
  <el-drawer v-model="visible" title="就业机会对比" append-to-body size="min(1100px, 100vw)" destroy-on-close>
    <section class="decision">
      <el-alert v-if="failedIds.length" type="warning" :closable="false" show-icon>
        <template #title>部分公告暂时无法从系统读取，可能已撤下或当前服务不可用。</template>
        <template #default><p>失败编号：{{failedIds.join('、')}}。其余公告可继续核查；本次不允许据此更新或转发不完整的简报。请稍后重试或移除失效项目。</p><el-button size="small" :loading="busy" :disabled="busy" @click="open([...activeIds])">重试读取</el-button></template>
      </el-alert>
      <div class="review-summary">
        <span v-if="failedIds.length">有效读取 {{rows.length}} / {{failedIds.length+rows.length}} 项</span>
        <span v-else-if="pending">{{pending}} 项待核对 · 仅供内部核查</span>
        <span v-else>所选公告均已核对</span>
        <el-button type="primary" plain :disabled="!brief || failedIds.length>0" @click="addBrief(brief)">{{changes.length?'更新简报并重置勾选':'加入简报'}}</el-button>
      </div>
      <aside v-if="changes.length" class="revision-alert" role="status">
        <strong>与简报保存时相比</strong>
        <span v-for="change in changes" :key="change">{{change}}</span>
        <p>请先核对原文。更新后保留复查日期，清除本条简报各岗位的勾选。</p>
      </aside>
      <h3>关键日程 <small>北京时间 · 仅列已知日期</small></h3>
      <div v-for="day in days" :key="day.day" class="day">
        <b>{{day.day}}</b>
        <span v-for="e in day.entries" :key="e.slot+e.field">{{e.slot}} · {{e.label}} {{e.time}}</span>
        <strong v-for="warning in day.warnings" :key="warning">{{warning}}</strong>
      </div>
      <p v-if="!days.length">暂无明确日期，无法判断日程冲突。请核对原文和附件。</p>
      <p v-else>缺少日期的节点不参与提醒。专业关联仅供检索，报考资格以公告及附件为准。</p>
      <div class="matrix" tabindex="0" aria-label="机会对比表，可横向滚动">
        <table><thead><tr><th scope="col">公告 / 岗位</th>
          <th v-for="(item,index) in rows" :key="item.id" scope="col">
            <b>{{'ABC'[index]}}</b> {{item.title}}
            <div>{{item.employer || '单位待核实'}} · {{item.status || '状态待核实'}}</div>
            <a v-if="safeEmploymentUrl(item.url)" :href="safeEmploymentUrl(item.url)" target="_blank" rel="noopener noreferrer">核对原文 ↗</a>
          </th>
        </tr></thead>
        <tbody><tr v-for="[label,read] in fields" :key="label">
          <th scope="row">{{label}}</th><td v-for="item in rows" :key="item.id">
            <details v-if="label==='资格要求' && item.requirements?.length>120">
              <summary>展开或收起资格全文</summary>{{item.requirements}}
            </details>
            <template v-else>{{read(item)||'待核实，请查看原文'}}</template>
          </td>
        </tr></tbody></table>
      </div>
      <div class="mobile-opportunities" aria-label="机会逐项对比">
        <article v-for="(item,index) in rows" :key="item.id" class="mobile-opportunity">
          <header>
            <span class="mobile-label">{{'ABC'[index]}}</span>
            <div class="mobile-heading">
              <strong>{{item.title}}</strong>
              <small>{{item.employer || '单位待核实'}} · {{item.status || '状态待核实'}}</small>
            </div>
            <a v-if="safeEmploymentUrl(item.url)" :href="safeEmploymentUrl(item.url)" target="_blank" rel="noopener noreferrer">核对原文 ↗</a>
          </header>
          <dl>
            <div v-for="[label,read] in fields" :key="label">
              <dt>{{label}}</dt>
              <dd>
                <details v-if="label==='资格要求' && item.requirements?.length>120">
                  <summary>展开或收起资格全文</summary>{{item.requirements}}
                </details>
                <template v-else>{{read(item)||'待核实，请查看原文'}}</template>
              </dd>
            </div>
          </dl>
        </article>
      </div>
    </section>
  </el-drawer>
</template>
<style scoped>
.pick-bar,.day{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.pick-bar{padding:12px;border-radius:12px;background:#edf4ff;margin:12px 0;color:#174493;font-size:14px}
.pick-bar button:not(.el-button){display:flex;gap:6px;max-width:155px;background:white;color:inherit;border:1px solid #cddfff;border-radius:6px;cursor:pointer;padding:7px}
.pick-bar span{overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.decision{font-size:14px;color:#203957;line-height:1.65}
h3{margin:0 0 12px}
small,p,th div{color:#52677e;font-size:13px;font-weight:400}
.day{border-left:3px solid #3c69bc;padding:6px 12px;background:#f4f8ff}
.day span{background:white;padding:3px 8px;border-radius:6px}
.day strong{color:#915510}
.matrix{overflow:auto;max-height:65vh;border:1px solid #dae4f2;border-radius:12px}
.mobile-opportunities{display:none}
.revision-alert{display:flex;gap:8px 14px;align-items:center;flex-wrap:wrap;padding:12px 16px;margin-bottom:16px;border:1px solid #efd6ab;border-radius:12px;background:#fffbf1;color:#784f12}
.revision-alert span{background:#ffedc8;border-radius:6px;padding:2px 8px}
.revision-alert p{width:100%;margin:0;color:inherit}
.review-summary{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:14px;color:#415b77;font-size:13px}
summary{cursor:pointer;color:#2457ae;font-weight:600}
details[open]{white-space:pre-wrap}
details[open] summary{margin-bottom:8px}
table{border-spacing:0;width:100%;table-layout:fixed}
td,th{text-align:left;padding:12px;vertical-align:top;border-bottom:1px solid #e7edf6;overflow-wrap:anywhere}
th{background:#f4f8ff}
th:first-child{width:100px;position:sticky;left:0}
thead th{background:#eaf2ff}
thead b{background:#315fbd;color:white;padding:2px 6px;border-radius:5px}
thead th:nth-child(3) b{background:#93600f}
thead th:nth-child(4) b{background:#17726d}
a{color:#2457ae}
@media(max-width:800px){
  .matrix{display:none}
  .mobile-opportunities{display:grid;gap:12px}
  .mobile-opportunity{border:1px solid #dae4f2;border-radius:12px;background:#fff;overflow:hidden}
  .mobile-opportunity>header{display:flex;align-items:flex-start;gap:9px;padding:12px;background:#eaf2ff}
  .mobile-label{flex:0 0 25px;height:25px;border-radius:7px;background:#315fbd;color:white;text-align:center;line-height:25px;font-weight:700}
  .mobile-opportunity:nth-child(2) .mobile-label{background:#93600f}
  .mobile-opportunity:nth-child(3) .mobile-label{background:#17726d}
  .mobile-heading{flex:1;min-width:0;display:grid;gap:3px}
  .mobile-heading strong{overflow-wrap:anywhere;line-height:1.45}
  .mobile-heading small{font-size:12px}
  .mobile-opportunity header>a{white-space:nowrap;font-size:12px}
  .mobile-opportunity dl{margin:0;padding:0 12px}
  .mobile-opportunity dl>div{display:grid;grid-template-columns:74px minmax(0,1fr);gap:10px;padding:10px 0;border-top:1px solid #edf1f6}
  .mobile-opportunity dt{font-weight:600;color:#415b77}
  .mobile-opportunity dd{margin:0;overflow-wrap:anywhere}
}
</style>

