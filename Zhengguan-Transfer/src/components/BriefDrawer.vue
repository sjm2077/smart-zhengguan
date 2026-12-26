<script setup>
import {onBeforeUnmount,onMounted,computed,nextTick,ref} from 'vue'
import {useRouter} from 'vue-router'
const router=useRouter()
function revisit(to){
  showing.value=false
  router.push({...to,query:{...to.query,review:Date.now()}})
}
import {entries,showing,move,clearBrief,drafting,workRole as role} from '../services/briefStore'
const reset=e=>{if(!e.key || ['refresh-token','account-user'].includes(e.key)) clearBrief()}
onMounted(()=>window.addEventListener('storage',reset))
onBeforeUnmount(()=>{window.removeEventListener('storage',reset);clearBrief()})
import {ElMessage} from 'element-plus'
import {tasksFor,templates,taskSheet,reviewCalendar,workProgress,reportSourceLink} from '../utils/workSheet'
const appOrigin=window.location.origin
const progress=computed(()=>workProgress(entries.value,role.value))
const generatedAt=ref('')
const reportTime=computed(()=>generatedAt.value || new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'medium',timeStyle:'short'}).format(new Date()))

function saveCalendar(){
  const data=reviewCalendar(entries.value,role.value)
  if(!data) return ElMessage.info('请先为尚未完成的事项安排复查日期')
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([data],{type:'text/calendar;charset=utf-8'}))
  a.download='演示材料-复查日程-'+templates[role.value]+'.ics'
  a.click()
  ElMessage.info('仅导出已排期的未完事项。演示日程请导入测试日历，已导入的旧事项需在日历中核对。')
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function save(){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([taskSheet(entries.value,role.value)],{type:'text/csv;charset=utf-8'}))
  a.download='演示材料-'+templates[role.value]+'.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
async function printReport(){
  generatedAt.value=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'medium',timeStyle:'short'}).format(new Date())
  await nextTick()
  window.print()
}
</script>
<template>
  <button v-if="entries.length" class="brief-entry" @click="showing=true">简报 {{entries.length}}</button>
  <el-drawer v-model="showing" append-to-body title="本次简报" size="min(580px,100vw)" destroy-on-close>
    <div class="brief">
      <div class="roles"><button v-for="(name,index) in templates" :key="name" :aria-pressed="role===index" @click="role=index">{{name}}</button></div>
      <section class="work-progress" aria-live="polite">
        <div><strong>已勾选 {{progress.done}} / {{progress.total}}</strong><span>{{progress.undated?'待安排复查 '+progress.undated+' 项':progress.done===progress.total?'全部勾选，待复核':'未完事项均已排期'}}</span></div>
        <progress :max="progress.total || 1" :value="progress.done"></progress>
        <small>各岗位独立记录进度和复查日期</small>
      </section>
      <button class="write" @click="showing=false;drafting=true">研小智起草{{templates[role]}} →</button><p>演示简报 · 仅在当前标签页保留，刷新或退出即清空。返回来源时重新读取最新数据。</p>
      <article v-for="(entry,i) in entries" :key="entry.key">
        <small>{{String(i+1).padStart(2,'0')}}　{{entry.source}}</small>
        <h3>{{entry.title}}</h3>
        <p v-for="line in entry.lines" :key="line">{{line}}</p>
        <strong v-if="entry.reviewWarning" class="review-warning">{{entry.reviewWarning}}</strong>
        <small>{{entry.note}}</small>
        <div class="actions">
          <label v-for="(task,j) in tasksFor(entry,role)" :key="task">
            <input type="checkbox" v-model="entry.done[role+'-'+j]"> {{task}}
          </label>
          <label>计划复查 <input type="date" v-model="entry.dates[role]"></label>
        </div>
        <nav>
          <button @click="revisit(entry.to)">{{entry.key.startsWith('sample/')?'相关业务页 ↗':'返回来源 ↗'}}</button>
          <button :disabled="i===0" @click="move(i,-1)">上移</button>
          <button :disabled="i===entries.length-1" @click="move(i,1)">下移</button>
          <button @click="entries.length===1?clearBrief():entries.splice(i,1)">移除</button>
        </nav>
      </article>
    </div>
    <template #footer><div class="export-actions"><el-button @click="saveCalendar">复查日历 ICS</el-button><el-button @click="save">导出待办表 CSV</el-button><el-button type="primary" @click="printReport">打印 / 保存 PDF</el-button></div></template>
  </el-drawer>
  <Teleport to="body">
    <section v-if="showing" class="brief brief-print">
      <header class="report-header">
        <div><p>智慧政管 · 研究生事务协同</p><h1>事务简报</h1><strong>{{templates[role]}}</strong></div>
        <span class="report-demo">模拟数据 · 演示材料</span>
      </header>
      <dl class="report-meta">
        <div><dt>生成时间</dt><dd>{{reportTime}}</dd></div>
        <div><dt>办理岗位</dt><dd>{{templates[role]}}</dd></div>
        <div><dt>汇总事项</dt><dd>{{entries.length}} 项</dd></div>
      </dl>
      <p class="report-guidance">内容由系统汇总或本地规则生成，供内部复核。正式办理前请返回业务来源核验，简报不代表审批或对外通知。</p>
      <article v-for="(entry,index) in entries" :key="entry.key" class="report-item">
        <div class="report-item-title"><span>{{String(index+1).padStart(2,'0')}}</span><div><small>{{entry.source}}</small><h2>{{entry.title}}</h2></div></div>
        <div class="report-data"><p v-for="line in entry.lines" :key="line">{{line}}</p>
          <strong v-if="entry.reviewWarning" class="review-warning">{{entry.reviewWarning}}</strong>
          <small>{{entry.note}}</small></div>
        <a v-if="reportSourceLink(entry.to,appOrigin)" class="report-source-link" :href="reportSourceLink(entry.to,appOrigin)">打开系统来源复核 ↗</a>
        <div class="report-followup"><strong>办理与复查</strong><p>计划复查　{{entry.dates[role]||'待安排'}}</p>
          <p v-for="(task,j) in tasksFor(entry,role)" :key="task"><b>{{entry.done[role+'-'+j]?'已勾选':'待处理'}}</b> · {{task}}</p>
        </div>
      </article>
      <footer class="report-footer">智慧政管 · {{templates[role]}} · 本报告仅包含当前标签页选定的汇总事项。来源日期及口径以原业务记录为准。</footer>
    </section>
  </Teleport>
</template>
<style scoped>
.work-progress{background:#eef5ff;border-radius:12px;padding:12px 16px;margin-bottom:10px}
.work-progress div{display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap}
.work-progress progress{display:block;width:100%;height:9px;accent-color:#2167be;margin:6px 0}
.work-progress span{color:#77520d;font-size:13px}
.actions input[type=date]{background:white;border:1px solid #c5d6ee;border-radius:6px;padding:5px;max-width:100%}
.export-actions{display:flex;justify-content:flex-end;flex-wrap:wrap;gap:6px}
.export-actions .el-button{margin:0;padding:8px}
.brief .write{margin:4px 0 12px;color:white;background:#184587}.roles{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}
.roles button[aria-pressed=true]{background:#184587;color:white}
.actions{padding:12px;background:#f3f7fc;border-radius:9px;margin:10px 0}
.actions label{display:block;cursor:pointer;margin:4px 0}
.actions input{accent-color:#2359ac;color:#204479}
.brief-entry,.brief button{border:1px solid #c8dbfa;background:#eff5ff;color:#234e94;border-radius:8px;padding:7px;white-space:nowrap;cursor:pointer}
.brief{color:#213c64;font-size:14px;line-height:1.8}
.brief article{padding:16px;border:1px solid #d6e4f3;border-radius:12px;margin:14px 0;break-inside:avoid}
.review-warning{display:block;color:#85450c;background:#fff6e5;border-left:3px solid #c97b21;padding:6px 10px;margin:6px 0;font-size:13px}
.brief small{color:#576e8c;font-size:13px}
.brief h3{margin:5px 0}
.brief nav{margin-top:12px;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.brief nav button:first-child{margin-right:auto;color:#2359ac}
.brief button:disabled{opacity:.45;cursor:default}
.brief-print{display:none}
@media print{
 :global(body:has(> .brief-print) > :not(.brief-print)){display:none!important}
 :global(body:has(> .brief-print)){overflow:visible!important;height:auto!important}
 .brief-print{display:block!important;padding:0;color:#243b5a;font:12px/1.65 "Microsoft YaHei",Arial,sans-serif}
 .report-header{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:0 0 16px;border-bottom:3px solid #214f91}
 .report-header p{margin:0;color:#536b8b;font-size:12px;letter-spacing:.08em}
 .report-header h1{margin:3px 0;font-size:25px;line-height:1.3;color:#173a6d}
 .report-header strong{font-size:14px;color:#536b8b}
 .report-demo{padding:5px 10px;border:1px solid #dbad62;border-radius:999px;color:#805819;background:#fff8e9;font-weight:700;white-space:nowrap}
 .report-meta{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0}
 .report-meta div{padding:9px 12px;background:#f2f6fc;border-radius:8px}
 .report-meta dt{font-size:10px;color:#657991}
 .report-meta dd{margin:2px 0 0;color:#1e3d68;font-weight:700}
 .report-guidance{padding:9px 12px;border-left:3px solid #c18a31;background:#fff9ed;color:#72521b}
 .report-item{padding:14px 0!important;border:0!important;border-bottom:1px solid #dbe4f0!important;border-radius:0!important;margin:12px 0!important}
 .report-item-title{display:flex;gap:10px;align-items:flex-start}
 .report-item-title>span{display:grid;place-items:center;width:26px;height:26px;background:#eaf1fb;border-radius:7px;color:#244e88;font-weight:700}
 .report-item-title small{font-size:10px;color:#657991}
 .report-item h2{margin:2px 0 7px;font-size:16px;color:#1d3c69}
 .report-data{padding:5px 0 7px 36px}
 .report-data p,.report-followup p{margin:3px 0}
 .report-data>small{color:#5a6f88}
 .report-source-link{display:inline-block;margin:0 0 8px 36px;color:#24589a;text-decoration:underline;text-underline-offset:2px;font-size:10px}
 .report-followup{margin-left:36px;padding:8px 11px;background:#f7f9fc;border-radius:7px}
 .report-followup>strong{color:#315681}
 .report-followup b{font-size:10px;color:#315681}
 .report-footer{margin-top:18px;padding-top:9px;border-top:1px solid #dbe4f0;font-size:10px;color:#657991}
 .report-item,.report-meta,.report-guidance{break-inside:avoid}
 .brief-print{page:graduateBrief}
 @page graduateBrief{
  size:A4;margin:17mm 18mm 18mm;
  @bottom-left{content:"智慧政管 · 事务简报　/　模拟数据，仅供内部复核";font:10px "Microsoft YaHei",sans-serif;color:#536b8b}
  @bottom-right{content:"第 " counter(page) " 页 / 共 " counter(pages) " 页";font:10px "Microsoft YaHei",sans-serif;color:#315681}
 }
}
</style>




