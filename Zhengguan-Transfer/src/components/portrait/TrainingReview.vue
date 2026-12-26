<script setup>
import {computed,ref} from 'vue'
import {cohortLens} from '../../utils/cohortLens'
const props=defineProps({rows:Array})
const mode=ref(0)
const states=[['pending','待审核'],['rejected','未通过'],['draft','草稿'],['in_progress','进行中'],['approved','已通过'],['completed','已完成'],['missing','无计划记录']]
const valid=r=>r.planStatuses && states.every(([key])=>{
  const n=r.planStatuses[key]??0
  return Number.isSafeInteger(n) && n>=0
}) && states.reduce((n,[key])=>n+(r.planStatuses[key]||0),0)===r.totalStudents
const selectedStatus=ref('')
const hasDemo=computed(()=>props.rows.some(row=>row.demoProfileCount>0))
const complete=computed(()=>props.rows.every(valid))
const priority=computed(()=>states.filter(([key])=>['pending','rejected','missing'].includes(key))
  .map(([key,label])=>({key,label,count:props.rows.reduce((n,r)=>n+(r.planStatuses?.[key]||0),0)})))
const visibleRows=computed(()=>!selectedStatus.value || !complete.value ? props.rows :
  props.rows.filter(r=>r.planStatuses[selectedStatus.value]>0))
const palette=['#204b9b','#13827f','#8166b0','#5187c6','#9d6333','#395e75']
const stages=computed(()=>[...new Set(props.rows.flatMap(r=>(r.trainingStages||[]).map(s=>s.name)))])
const data=computed(()=>props.rows.map(r=>({r,groups:cohortLens(r)})))
const color=p=>p.missing?'#c7882a':palette[stages.value.indexOf(p.label)%palette.length]
const target=r=>({path:'/query-results',query:{grade:r.grade,major:r.major}})
</script>
<template>
  <section class="review" aria-label="培养工作概览">
    <header><h3>培养工作概览 <small v-if="hasDemo" class="demo">含演示档案</small></h3>
      <button v-for="(label,i) in ['阶段分布','记录缺口','计划审核']" :key="label" :aria-pressed="mode===i" @click="mode=i">{{label}}</button>
    </header>
    <template v-if="mode===2">
      <p>每人取系统最近更新的一份培养计划。待审核人数用于安排核查工作，不能据此判定逾期或指定审核人。</p>
      <div v-if="complete" class="filters" role="group" aria-label="按培养计划状态筛选专业组">
        <button :aria-pressed="!selectedStatus" @click="selectedStatus=''">全部专业组</button>
        <button v-for="item in priority" :key="item.key" :aria-pressed="selectedStatus===item.key"
          @click="selectedStatus=item.key">{{item.label}} {{item.count}} 人</button>
        <span role="status">显示 {{visibleRows.length}} / {{rows.length}} 组 · 点击组名查看全组</span>
      </div>
      <p v-if="!visibleRows.length">当前范围内没有符合该状态的专业组。</p>
      <div v-else class="status-table">
        <table>
          <thead><tr><th scope="col">年级 · 专业</th><th v-for="[key,label] in states" :key="key" scope="col">{{label}}</th></tr></thead>
          <tbody><tr v-for="r in visibleRows" :key="r.id">
            <th scope="row"><router-link :to="target(r)">{{r.grade}} · {{r.major}}</router-link></th>
            <template v-if="valid(r)">
              <td v-for="[key] in states" :key="key" :class="{attention:r.planStatuses[key] && ['pending','rejected','missing'].includes(key)}">{{r.planStatuses[key]||0}}</td>
            </template>
            <td v-else colspan="7">统计范围待核实</td>
          </tr></tbody>
        </table>
      </div>
    </template>
    <template v-else>
    <p>{{mode?'色块显示未见记录的人数。学位记录可能尚未到办理阶段，先核对适用范围。':'每条代表一组学生，带宽按组内人数占比绘制。点击组名查看当前阶段和记录覆盖。'}}</p>
    <div v-if="!mode" class="keys">
      <span v-for="(s,i) in stages" :key="s"><i :style="{background:palette[i%palette.length]}"></i>{{s}}</span>
      <span><i style="background:#c7882a"></i>阶段未记录</span>
    </div>
    <div v-else class="cells"><span>年级 · 专业</span><b>培养阶段</b><b>学业快照</b><b>学位记录</b></div>
    <div class="plot">
      <router-link v-for="{r,groups} in data" :key="r.id" :class="mode?'cells':'strip'" :to="target(r)">
        <span>{{r.grade}} · {{r.major}} <small>{{r.totalStudents}} 人</small></span>
        <template v-if="mode">
          <b v-for="g in groups" :key="g.label" :class="{missing:g.missing>0}" :title="g.note">{{g.missing==null?'待核实':g.missing+' 人'}}</b>
        </template>
        <div v-else class="ribbon">
          <span v-for="p in groups[0].parts" :key="p.label" :style="{width:p.width+'%',background:color(p)}" :title="p.label+' '+p.count+' 人'">{{p.width>=22?p.count+' 人':''}}</span>
          <small v-if="!groups[0].parts.length">阶段待核实</small>
        </div>
      </router-link>
    </div>
    </template>
  </section>
</template>
<style scoped>
.demo{display:inline-block;font-size:12px;font-weight:500;background:#fff4df;color:#805317;border-radius:6px;padding:3px 7px}
.filters{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:12px 0;background:#f4f8fe;padding:10px;border-radius:10px}
.filters span{margin-left:auto;color:#476384;font-size:12px}
.status-table{overflow:auto;max-height:340px}
table{border-spacing:3px;width:100%;min-width:760px;font-size:13px}
th,td{padding:9px;text-align:center;background:#f1f6fc;border-radius:5px}
th:first-child{text-align:left;position:sticky;left:0;max-width:230px;background:#edf3fc}
thead th{position:sticky;top:0;background:#214783;color:white}
thead th:first-child{background:#214783;z-index:1}
td.attention{background:#ffebc9;color:#80470c;font-weight:700}
th a{color:#234e90}
.review{border:1px solid #dbe5f3;background:white;border-radius:16px;margin:16px 0;padding:18px;color:#214169;font-size:13px}
header,.keys,.ribbon{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
h3{font-size:18px;margin-right:auto}
button{background:white;border:1px solid #cbdbef;border-radius:8px;padding:7px 12px;color:#265193;cursor:pointer}
button[aria-pressed=true]{background:#2458a9;color:white}
p{color:#536a86;margin:12px 0;line-height:1.65}
i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:4px}
.plot{max-height:276px;overflow:auto}
.strip,.cells{display:grid;grid-template-columns:32% 1fr;align-items:center;gap:6px;padding:6px 3px;color:inherit;text-decoration:none;border-bottom:1px solid #edf1f6}
.cells{grid-template-columns:32% repeat(3,1fr)}
a:hover{background:#edf5ff}
b{text-align:center;padding:6px 0;border-radius:5px;background:#edf5ff}
.missing{background:#ffe9be;color:#784408}
.ribbon{flex-wrap:nowrap;gap:0;border-radius:6px;overflow:hidden}
.ribbon span{text-align:center;color:white;line-height:24px;height:24px;overflow:hidden}
@media(max-width:680px){.review{padding:10px}.strip,.cells{grid-template-columns:repeat(3,1fr)}.strip>*,.cells>span{grid-column:1/-1}h3{width:100%}}
</style>
