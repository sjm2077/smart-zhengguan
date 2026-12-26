<script setup>
import {computed,ref} from 'vue'
import {sampleItems} from '../utils/sampleItems'
import {entries,workRole,addBrief,showing} from '../services/briefStore'
const visible=ref(false)
const role=ref(0)
const today=ref(new Date())
const list=computed(()=>sampleItems(role.value,today.value))
const chosen=item=>entries.value.some(e=>e.key===item.key)
const count=computed(()=>list.value.filter(chosen).length)
function toggle(item){
  if(chosen(item)) entries.value=entries.value.filter(e=>e.key!==item.key)
  else addBrief(item)
}
function proceed(){
  workRole.value=role.value
  visible.value=false
  showing.value=true
}
</script>
<template>
  <button type="button" class="sample-launch" @click="today=new Date();visible=true">模拟事项 ↗</button>
  <el-dialog v-model="visible" append-to-body width="min(680px,94vw)" title="模拟事项" class="sample-modal" destroy-on-close>
    <section class="samples">
      <p>选择事项加入简报，再由研小智整理工作单。演练不改变业务数据。</p>
      <div class="tabs"><button v-for="(label,i) in ['导师跟进','教务核查','行政交接']" :key="label" :aria-pressed="role===i" @click="role=i">{{label}}</button></div>
      <button v-for="(item,i) in list" :key="item.key" class="case" :aria-pressed="chosen(item)" @click="toggle(item)">
        <span class="date"><b>{{item.due.slice(5).replace('-',' / ')}}</b>{{['今天','明天','三天后'][i]}}</span>
        <span class="copy"><strong>{{item.title.slice(5)}}</strong><span>{{item.lines[0]}}</span><small>{{item.actions[role]}}</small></span>
        <span class="check">{{chosen(item)?'✓ 已选':'＋ 选择'}}</span>
      </button>
      <footer><span>本组已选 {{count}} / 3</span><button class="next" :disabled="!count" @click="proceed">查看简报（{{entries.length}}）→</button></footer>
    </section>
  </el-dialog>
</template>
<style scoped>
button{font:inherit;cursor:pointer;border:0;color:#254976;background:none}
.sample-launch{font-size:12px;color:#2456af;background:#ecf3ff;padding:5px 8px;border-radius:6px;margin-left:auto;margin-right:8px;white-space:nowrap}
.samples{color:#526987;font-size:14px;line-height:1.65;padding:0 8px}
.tabs{display:flex;padding:4px;border-radius:11px;background:#eff4fb;margin:16px 0}
.tabs button{flex:1;padding:7px 0;font-weight:600;border-radius:8px}
.tabs button[aria-pressed=true]{background:white;color:#154caf;box-shadow:0 2px 7px #24487818}
.case{display:grid;align-items:center;width:100%;grid-template-columns:88px 1fr auto;gap:16px;padding:17px 14px;text-align:left;border:1px solid #dce6f1;border-radius:13px;margin:10px 0}
.case:hover,.case[aria-pressed=true]{background:#f6faff;border-color:#6593dd}
.date,.copy{display:grid;gap:3px}
.date{text-align:center;color:#4666a0;font-size:12px;background:#edf4ff;border-radius:10px;padding:10px 4px}
.case:nth-of-type(1) .date{background:#fff4de;color:#8c570d}
.date b,.copy strong{font-size:16px}
.copy strong{color:#15365e}
.copy span{color:#536882;font-size:13px}
.copy small{color:#14726b}
.check{font-size:13px;color:#2357af}
footer{display:flex;align-items:center;justify-content:space-between;margin-top:18px}
.next{background:#1a4b99;color:white;padding:9px 14px;border-radius:8px}
.next:disabled{opacity:.5;cursor:default}
@media(max-width:560px){.samples{padding:0;font-size:13px}.case{grid-template-columns:62px 1fr;gap:8px;padding:10px}.date b{font-size:13px}.check{grid-column:2}.copy strong{font-size:15px}}
</style>
