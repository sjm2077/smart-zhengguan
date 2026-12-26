<script setup>
import { ref, computed, watch } from 'vue'
import {useRoute} from 'vue-router'
import CohortSwarm from './CohortSwarm.vue'
import GroupPortrait from './GroupPortrait.vue'
const view = ref('双群体对照')
import {pairBrief,changedPair} from '../../utils/brief'
import {addBrief,entries} from '../../services/briefStore'
const route=useRoute()
import { metrics, observe, difference, exploreGroups } from '../../utils/cohortPair'
const props = defineProps({rows:{type:Array,required:true}})
const ids = ref([])
const metric = ref(metrics[0])
watch(()=>props.rows, rows=>{
  const has = id=>rows.some(r=>r.id===id)
  const a = has(ids.value[0]) ? ids.value[0] : rows[0]?.id
  const b = has(ids.value[1]) && ids.value[1]!==a ? ids.value[1] : rows.find(r=>r.id!==a)?.id
  ids.value=[a,b]
},{immediate:true})
watch([()=>props.rows,()=>route.query],([rows,q])=>{
  const m=metrics.find(m=>m.key===q.metric)
  if(m && q.groupA!==q.groupB && [q.groupA,q.groupB].every(id=>rows.some(r=>r.id===id))){
    ids.value=[q.groupA,q.groupB]
    metric.value=m
    view.value='单项分析'
  }
},{immediate:true})
const sides = computed(()=>ids.value.map(id=>props.rows.find(r=>r.id===id)).filter(Boolean)
  .map(row=>({...observe(row,metric.value),row})))
const missingOnly=ref(false)
watch([metric,()=>ids.value[0]],()=>{missingOnly.value=false})
const groups=computed(()=>exploreGroups(props.rows,sides.value[0].row,metric.value,missingOnly.value))
const gap = computed(()=>difference(sides.value[0]?.value,sides.value[1]?.value,metric.value.unit))
const brief=computed(()=>pairBrief(sides.value.map(s=>s.row),metric.value.key))
const savedBrief=computed(()=>entries.value.find(item=>item.key===brief.value?.key))
const changes=computed(()=>changedPair(savedBrief.value,brief.value))
</script>

<template>
  <section v-if="sides.length===2" class="pair" aria-label="双群体对照">
    <header class="pair-heading">
      <strong>年级专业画像</strong>
      <nav aria-label="画像视图">
        <button type="button" v-for="v in ['双群体对照','各专业明细','单项分析']" :key="v" :aria-pressed="view===v" @click="view=v">{{v}}</button>
      </nav>
      <span class="scope-pill">{{ new Set(rows.map(r=>r.grade)).size===1?sides[0].row.grade+' · 同年级对照':'跨年级 · 注意培养阶段差异' }}</span>
    </header>
    <GroupPortrait v-if="view!=='单项分析'" :rows="rows" :ids="ids" :details="view==='各专业明细'"
      @select="ids=$event" @pick="ids[1]=$event;view='双群体对照'"/>
    <div v-show="view==='单项分析'">
    <nav class="choices" aria-label="选择对照指标">
      <button v-for="m in metrics" :key="m.key" type="button" :aria-pressed="metric.key===m.key" @click="metric=m"><span>{{m.label}}</span><i v-if="metric.key===m.key"></i></button>
    </nav>
    <CohortSwarm v-if="rows.length>2 && view==='单项分析'" :rows="rows" :metric="metric" :ids="ids" @pick="ids[1]=$event"/>
    <div class="compare">
      <article v-for="({row,value,detail},i) in sides" :key="i" :class="['cohort-card',i?'cohort-b':'cohort-a']">
        <div class="cohort-top"><span class="group-token">{{i?'B':'A'}}</span><span class="group-caption">{{i?'对照组':'基准组'}}</span><strong>{{row.major}}</strong></div>
        <select v-model="ids[i]" :aria-label="i?'群体 B':'群体 A'">
          <option v-for="r in rows" :key="r.id" :value="r.id" :disabled="r.id===ids[1-i]">{{r.grade}} · {{r.major}}（{{r.totalStudents}}人）</option>
        </select>
        <strong class="metric-value">{{value==null?'暂无观测':value.toFixed(1)+metric.unit}}</strong>
        <span class="cohort-detail">{{detail}}</span>
        <router-link class="inspect" :to="{path:'/query-results',query:{grade:row.grade,major:row.major}}">探索本组记录 <span>→</span></router-link>
      </article>
      <div class="gap" aria-live="polite"><span class="gap-kicker">{{metric.label}} · A 对 B</span><strong>{{gap}}</strong><button type="button" @click="ids.reverse()"><span>⇄</span> 互换基准组</button></div>
    </div>
    <footer class="pair-footer"><p>{{metric.note}}</p><button class="brief-action" type="button" :disabled="!brief" @click="addBrief(brief)">{{changes.length?'更新简报并重置勾选':'加入简报'}}</button>
      <small v-if="!brief">缺少可比值或非零分组少于 5 人，仅在本页查看。</small>
      <aside v-if="changes.length" class="pair-change" role="status">
        <b>画像汇总已变化</b><span v-for="change in changes" :key="change">{{change}}</span>
        <span>请复核来源记录，再更新简报。</span>
      </aside>
    </footer>
    <section v-if="rows.length>2" class="explore" aria-label="群体差异探索">
      <header>
        <strong>与 A 组相差多少？</strong>
        <span>固定 A，点选一行切换 B · {{metric.label}}（{{metric.unit==='分'?'分':'百分点'}}）· 按差值幅度排序</span>
        <label v-if="metric.coverage"><input type="checkbox" v-model="missingOnly">只看缺测或不可比</label>
      </header>
      <div class="axis"><span>年级 · 专业及观测覆盖</span><span class="delta-legend"><i class="legend-low"></i>低于 A<i class="legend-high"></i>高于 A</span><span>差值</span></div>
      <div class="lines">
        <button v-for="g in groups" :key="g.row.id" class="line" type="button" :aria-pressed="g.row.id===ids[1]" @click="ids[1]=g.row.id">
          <span>{{g.row.grade}} · {{g.row.major}}<small>{{g.detail}}</small></span>
          <span class="rail"><i :style="{width:g.width+'%',left:(g.delta<0?50-g.width:50)+'%',background:g.delta<0?'#be832d':'#356ac6'}"></i></span>
          <b>{{g.delta==null?'不可比':(g.delta>0?'+':'')+g.delta.toFixed(1)}}</b>
        </button>
        <p v-if="!groups.length">其余组均有完整观测，可取消勾选查看全部。</p>
      </div>
    </section>
    </div>
  </section>
</template>

<style scoped>
.inspect{display:block;margin-top:10px;color:var(--ink);text-decoration:underline;text-underline-offset:3px}
.pair{--pair-ink:#19385e;--pair-muted:#73839a;background:linear-gradient(145deg,#fff 0%,#fbfcff 100%);border:1px solid #dce5f0;border-radius:18px;padding:24px;margin:16px 0;color:#52657e;font-size:13px;box-shadow:0 10px 30px #173b6810}
.pair-heading{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap}
.pair-heading>div{display:grid;gap:4px}.eyebrow{font-size:10px;letter-spacing:.12em;color:#8190a5}.pair-heading strong{font-size:21px;color:var(--pair-ink);letter-spacing:-.02em}.scope-pill{padding:6px 10px;background:#f1f5fa;border:1px solid #e2e9f2;border-radius:999px;color:#5e7189;font-size:12px}
.choices{display:flex;gap:7px;overflow:auto;margin:18px 0 20px;padding:0 0 5px;scrollbar-width:thin}
.choices button{position:relative;flex:none;font:inherit;color:#657891;background:#fff;border:1px solid #e2e8f0;border-radius:9px;padding:8px 12px;cursor:pointer;transition:background .16s,border-color .16s,color .16s}
.choices button:hover{border-color:#a9bdd7;color:#315f96}.choices button[aria-pressed=true]{color:#fff;background:#234f86;border-color:#234f86;box-shadow:0 3px 8px #234f8626}
button,select{font:inherit;color:inherit;cursor:pointer}button:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid #f1b84e;outline-offset:2px}
.compare{display:grid;grid-template-columns:minmax(0,1fr) 178px minmax(0,1fr);align-items:stretch;gap:14px}
.cohort-card{--cohort-color:#3569a8;--cohort-wash:#f2f6fc;min-width:0;padding:18px 19px;border:1px solid #e0e8f2;border-radius:14px;background:var(--cohort-wash)}
.cohort-b{--cohort-color:#a47732;--cohort-wash:#fbf7ef}
.cohort-top{display:flex;align-items:center;gap:8px;margin-bottom:12px}.group-token{display:grid;place-items:center;width:27px;height:27px;border-radius:8px;background:var(--cohort-color);color:white;font-weight:700;font-size:12px}.group-caption{font-size:11px;color:#7b8aa0;letter-spacing:.04em}
.cohort-card select{width:100%;min-width:0;padding:10px 32px 10px 11px;border-radius:8px;border:1px solid #d9e2ee;background:#fff;color:#314a69;box-shadow:0 1px 2px #1b35540a}
.metric-value{display:block;color:var(--cohort-color);font-size:30px;line-height:1.2;letter-spacing:-.035em;margin-top:17px;font-variant-numeric:tabular-nums}
.track{height:7px;border-radius:9px;background:#213d5c12;overflow:hidden;margin:12px 0 9px}.track div{height:100%;background:var(--cohort-color);border-radius:inherit;transition:width .25s ease}
.cohort-detail{display:block;color:#62768f;font-size:12px;line-height:1.6;font-variant-numeric:tabular-nums}.inspect{display:inline-flex;align-items:center;gap:7px;margin-top:13px;color:var(--cohort-color);font-size:12px;text-decoration:none}.inspect span{font-size:16px;transition:transform .16s}.inspect:hover span{transform:translateX(3px)}
.gap{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;grid-row:1;grid-column:2;padding:12px 4px}.gap-kicker{color:#8491a4;font-size:11px}.gap strong{display:block;color:var(--pair-ink);margin:8px 0 14px;font-size:17px;line-height:1.45;font-weight:650}.gap button{padding:7px 10px;border:1px solid #dfe6ef;border-radius:8px;background:#fff;color:#526a86;font-size:11px;white-space:nowrap}.gap button:hover{border-color:#a8bed8;color:#315f96}.gap button span{font-size:15px;vertical-align:-1px}
.pair-footer{display:flex;align-items:center;gap:10px 16px;flex-wrap:wrap;margin-top:14px;line-height:1.6}.pair-footer>p{flex:1 1 340px;margin:0;font-size:12px;color:#718198}.pair-footer button:disabled{cursor:default;opacity:.55}.brief-action{flex:none;padding:8px 13px!important;border:1px solid #d2deec!important;border-radius:8px!important;background:#fff!important;color:#315c91!important;font-size:12px!important}.brief-action:hover{background:#f4f8fd!important;border-color:#a5bbd4!important}.pair-footer small{display:block;width:100%;color:#84521a}
.pair-change{display:flex;align-items:center;gap:6px 12px;flex-wrap:wrap;margin-top:10px;padding:10px 12px;border:1px solid #efd6ab;border-radius:10px;background:#fffbf1;color:#784f12}
@media(max-width:900px){.compare{grid-template-columns:minmax(0,1fr) 140px minmax(0,1fr);gap:9px}.cohort-card{padding:15px 13px}.gap strong{font-size:15px}}
@media(max-width:640px){.pair{padding:16px 14px;border-radius:14px;margin:12px 0}.pair-heading{align-items:flex-start}.pair-heading strong{font-size:19px}.scope-pill{font-size:11px}.choices{margin:14px -2px 16px;gap:6px}.choices button{padding:8px 10px;font-size:12px}.compare{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px}.cohort-card{padding:12px 10px;border-radius:12px}.cohort-top{margin-bottom:9px;gap:6px}.group-token{width:23px;height:23px;border-radius:7px}.group-caption{font-size:10px}.cohort-card select{font-size:11px;padding:9px 22px 9px 8px}.metric-value{font-size:24px;margin-top:14px}.track{height:6px;margin:9px 0 7px}.cohort-detail{font-size:10px;line-height:1.45;min-height:29px}.inspect{font-size:11px;margin-top:10px;gap:3px}.gap{grid-column:1/-1;grid-row:2;padding:10px 6px;border:1px solid #e4eaf2;border-radius:10px;background:#fafbfd}.gap-kicker{font-size:10px}.gap strong{font-size:14px;margin:4px 0 8px}.gap button{padding:6px 9px}.pair-footer{margin-top:11px;gap:8px}.pair-footer>p{flex-basis:100%;font-size:11px}.brief-action{padding:7px 10px!important}}
.explore{border-top:1px solid #e4eaf2;margin-top:17px;padding-top:16px}
.explore header{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;align-items:center;margin-bottom:9px}
.explore header strong{font-size:16px;color:#203c60}
.explore header>span{grid-column:1;color:#79879a;font-size:11px}
.explore label{display:flex;align-items:center;gap:6px;grid-column:2;grid-row:1/3;cursor:pointer;font-size:11px;color:#66768d;white-space:nowrap}
.explore label input{accent-color:#315f96;vertical-align:-2px}
.lines{max-height:246px;overflow:auto;scrollbar-gutter:stable}
.axis,.line{display:grid;grid-template-columns:38% 1fr 68px;gap:12px;align-items:center;text-align:left;width:100%;padding:8px 12px}
.axis{color:#61738b;font-size:12px}
.axis .delta-legend{display:flex;justify-content:center;align-items:center;gap:6px}.delta-legend i{width:9px;height:9px;border-radius:3px}.delta-legend .legend-low{background:#a47732}.delta-legend .legend-high{background:#3569a8;margin-left:6px}
.axis span:last-child,.line b{text-align:right}
.line{border-color:transparent;border-bottom:1px solid #edf1f5;background:#fff;border-radius:0;transition:background .14s,border-color .14s}
.line:hover{background:#f6f9fd}
.line[aria-pressed=true]{color:#1e478c;background:#eff5ff;border-color:#a3bfea;box-shadow:inset 4px 0 #315fbd}
.line small{display:block;font-size:12px;margin-top:4px;color:#556b88}
.rail{position:relative;background:#e8eef6;height:10px;border-radius:6px}
.rail:after{content:'';position:absolute;left:50%;top:-6px;height:22px;width:1px;background:#7389aa}
.rail i{position:absolute;height:100%;border-radius:4px}
@media(max-width:640px){.explore header{grid-template-columns:minmax(0,1fr);gap:4px}.explore header>span,.explore label{grid-column:1;grid-row:auto}.explore label{white-space:normal}.axis,.line{grid-template-columns:minmax(0,1fr) 50px;gap:6px;padding:9px 5px}.axis .delta-legend{display:none}.rail{grid-row:2;grid-column:1/-1}}
.compare{margin-top:14px}
.cohort-top strong{color:var(--pair-ink);font-size:15px}
.metric-value{margin:10px 0 5px}
@media(max-width:850px){.compare{grid-template-columns:1fr}.gap{grid-column:1;grid-row:2}.cohort-top{flex-wrap:wrap}.cohort-detail,.cohort-card select{font-size:12px}}
.pair{background:#fcf9f9;box-shadow:none;border-color:#e7dfe0;padding:18px;container-type:inline-size}
.pair-heading{align-items:center;margin-bottom:15px}
.pair-heading nav{display:flex;gap:18px;flex-wrap:wrap}
.pair-heading nav button{background:none;border:0;border-bottom:3px solid transparent;padding:8px 0;color:#546881;font-size:15px}
.pair-heading nav button[aria-pressed=true]{color:#234879;border-color:#234879;font-weight:700}
.pair-heading .scope-pill{margin-left:auto}
</style>


