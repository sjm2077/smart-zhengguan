<script setup>
import {computed,ref,watch} from 'vue'
import {cohortLens} from '../../utils/cohortLens'
import {REAL_MAJORS} from '../../utils/graduateCatalog'
import {useRoute} from 'vue-router'
import {coverageBrief,changedCoverage} from '../../utils/brief'
import {addBrief,entries} from '../../services/briefStore'
const route=useRoute()
const props=defineProps({row:{type:Object,required:true}})
const series=computed(()=>cohortLens(props.row))
const active=ref(0)
const selected=ref(0)
const view=computed(()=>series.value[active.value])
const focus=computed(()=>view.value.parts[selected.value])
const brief=computed(()=>coverageBrief(props.row,active.value))
const saved=computed(()=>entries.value.find(item=>item.key===brief.value?.key))
const changes=computed(()=>changedCoverage(saved.value,brief.value))
watch([()=>props.row.id,()=>route.query],()=>{
  const key=route.query.coverage
  active.value=['0','1','2'].includes(key)?Number(key):0
  selected.value=0
},{immediate:true})
const color=(p,i)=>p.missing?'#b47b28':['#315fbd','#20877f','#7287c9','#9066aa','#427e9c'][i%5]
</script>
<template>
  <section class="lens" aria-label="群体记录探索">
    <header><strong>群体记录探索</strong><span>{{row.grade}} · {{row.major}} · {{row.totalStudents}} 人</span>
      <router-link v-if="REAL_MAJORS.includes(row.major)" :to="{path:'/employment-opportunities',query:{major:row.major}}">查看本专业就业机会 ↗</router-link>
    </header>
    <div class="sources">
      <button type="button" v-for="(s,i) in series" :key="s.label" :aria-pressed="active===i" @click="active=i;selected=0">
        {{s.label}} <b>{{s.percent==null?'待核实':s.percent+'%'}}</b>
        <small>{{s.missing==null?'暂无可比记录':'覆盖 '+s.count+' 人 · 缺 '+s.missing+' 人'}}</small>
      </button>
    </div>
    <div v-if="focus" class="band" aria-hidden="true">
      <span v-for="(p,i) in view.parts" :key="i" :style="{width:p.width+'%',background:color(p,i),opacity:i===selected?1:.42}"></span>
    </div>
    <div class="legend">
      <button v-for="(p,i) in view.parts" type="button" :key="i" :aria-pressed="i===selected" @click="selected=i">
        <i :style="{background:color(p,i)}"></i>{{p.label}} · {{p.count}} 人
      </button>
    </div>
    <div class="explain" aria-live="polite">
      <strong v-if="focus">{{focus.label}} {{focus.count}} / {{row.totalStudents}} 人（{{focus.width.toFixed(1)}}%）</strong>
      {{focus?.missing ? view.action : view.note}}
    </div>
    <div class="work">
      <span v-if="brief">只带入本组覆盖人数与核查口径，可在简报中分配复查日期。</span>
      <span v-else>统计范围不完整或非零分组少于 5 人，仅在本页查看。</span>
      <button type="button" :disabled="!brief" @click="addBrief(brief)">{{changes.length?'更新核查简报并重置勾选':'加入核查简报'}}</button>
    </div>
    <aside v-if="changes.length" class="coverage-change" role="status">
      <b>核查范围已变化</b>
      <span v-for="message in changes" :key="message">{{message}}</span>
      <span>请复核来源记录。更新保留复查日期，重置本条旧勾选。</span>
    </aside>
  </section>
</template>
<style scoped>
.lens{padding:20px;margin:16px 0;background:white;border:1px solid #dbe5f3;border-radius:16px;color:#526884;font-size:14px}
header,.legend,.band{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header strong{font-size:18px;color:#18385f}
a{margin-left:auto;color:#2858ad;text-decoration:none}
.sources{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0}
button{cursor:pointer;font:inherit;color:inherit;background:white;border-radius:10px;border:1px solid #deE7f3;padding:12px 16px;text-align:left}
button:hover,button[aria-pressed=true]{color:#204e99;background:#f0f6ff;border-color:#92b4e4}
b{float:right;font-size:19px}
small{display:block;margin-top:7px;font-size:13px}
.band{border-radius:8px;overflow:hidden;flex-wrap:nowrap;gap:0}
.band span{height:22px}
.legend{margin:12px 0}
.legend button{padding:6px 10px;font-size:13px}
i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}
.explain{background:#f5f8fc;padding:12px;border-radius:10px;line-height:1.7}
.explain strong{color:#193e75;margin-right:10px}
.work{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:14px;font-size:13px}
.work button{background:#244e97;color:white;padding:9px 14px}
.work button:disabled{background:#667893;cursor:default}
.coverage-change{display:flex;align-items:center;gap:6px 12px;flex-wrap:wrap;margin-top:10px;padding:10px 12px;border:1px solid #efd6ab;border-radius:10px;background:#fffbf1;color:#784f12;font-size:13px}
@media(max-width:860px){.sources{grid-template-columns:1fr}.lens{padding:12px}a{margin-left:0}}
</style>
