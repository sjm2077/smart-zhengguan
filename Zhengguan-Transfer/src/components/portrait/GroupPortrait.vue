<script setup>
import {computed,ref} from 'vue'
import {buildProfiles} from '../../utils/groupPortrait'
const props=defineProps({rows:Array,ids:Array,details:Boolean})
const emit=defineEmits(['select','pick'])
const training=ref(false)
const report=computed(()=>buildProfiles(props.rows))
const groups=computed(()=>report.value.groups)
const pair=computed(()=>props.ids.map(id=>groups.value.find(g=>g.row.id===id)))
const mixed=computed(()=>new Set(props.rows.map(r=>r.grade)).size>1)
const cols=computed(()=>{
  const keys=training.value?[6,3,7,4]:[0,1,2,report.value.columns[5].n===props.rows.length?5:3]
  return keys.map(i=>report.value.columns[i])
})
const val=(m,j)=>pair.value[j].values[m.index]
const diff=m=>val(m,0)==null||val(m,1)==null?null:val(m,0)-val(m,1)
const x=(m,j)=>m.position(val(m,j))
function heat(m,g){
  const v=g.values[m.index]
  return v==null?{}:{backgroundColor:'rgba(196,86,106,'+(m.low===m.high?0.06:0.05+m.position(v)*0.0045)+')'}
}
function interpret({primary:m,second}){
  if(!m)return '同级有效数据不足或数值相同，暂不区分画像。'
  const delta=m.value-m.median
  return m.label+(delta===0?'与同级中位数相同':('比同级中位数'+(delta>0?'高 ':'低 ')+m.format(Math.abs(delta),true)))+'。'+
    (second?second.label+'为 '+second.format(second.value)+'。':'')
}
</script>
<template>
  <div class="portraits">
    <div class="cards">
      <article v-for="({row,profile:p},j) in pair" :key="j" class="identity" :class="{sideB:j}">
        <div class="flex">
          <i>{{j?'B':'A'}}</i>
          <select :value="row.id" :aria-label="j?'群体 B':'群体 A'" @change="emit('select',ids.map((v,k)=>k===j?rows[$event.target.selectedIndex].id:v))">
            <option v-for="r in rows" :key="r.id" :value="r.id" :disabled="r.id===ids[1-j]">{{r.grade}} · {{r.major}}</option>
          </select>
          <span>{{row.totalStudents}} 人</span>
        </div>
        <h3>{{p.title}}</h3>
        <p v-if="p.primary">{{p.primary.label}} <b>{{p.primary.format(p.primary.value)}}</b>　同级中位数 {{p.primary.format(p.primary.median)}}</p>
        <p v-else>有效快照 {{row.snapshotCount??0}} 人　培养计划 {{row.trainingCoverageCount??0}} 人</p>
        <router-link :to="{path:'/query-results',query:{grade:row.grade,major:row.major}}">探索本组记录 →</router-link>
        <svg viewBox="0 0 150 110" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linejoin="round" stroke-linecap="round"><circle cx="83" cy="52" r="46" stroke-dasharray="2 5"/><circle cx="87" cy="49" r="37" fill="currentColor" opacity=".09"/><g v-if="[2,5].includes(p.primary?.index) || p.primary?.index===1"><circle cx="98" cy="31" r="13"/><path d="M5 84L42 44L62 65L88 42L137 86M26 87L72 24L116 86M57 45L68 41L75 48L82 39M10 91H140M35 97H109M70 88Q103 76 80 70Q66 66 77 59"/></g><g v-else><path d="M17 38Q46 31 74 51Q100 31 131 38V83Q103 75 74 93Q42 76 17 83ZM74 51V93M10 44V90Q44 84 74 96Q110 84 138 90V44M25 49Q44 47 63 59M25 57Q44 55 63 67M25 65Q44 63 63 75M85 74Q106 62 122 65M83 65Q87 30 123 10Q125 44 92 60ZM81 72L113 26"/></g></svg>
      </article>
      <button class="swap" type="button" aria-label="互换基准组" @click="emit('select',[ids[1],ids[0]])">⇄</button>
    </div>
    <div :class="{split:!details}">
      <div class="box">
        <div class="flex">
          <h4>{{details?'各组指标热力图':'群体指标对照'}}</h4>
          <small v-if="details">列内低　<span class="key"></span>　高</small>
          <div class="modes"><button v-for="(name,i) in ['群体特征','培养进展']" :key="name" type="button" :aria-pressed="training===!!i" @click="training=!!i">{{name}}</button></div>
        </div>
        <div v-if="details" class="scroll">
          <table>
            <thead><tr><th>{{mixed?'年级 · ':''}}专业</th><th>人数</th><th>群体画像</th><th v-for="m in cols" :key="m.index">{{m.label}}</th></tr></thead>
            <tbody><tr v-for="g in groups" :key="g.row.id" :class="{base:g===pair[0],chosen:g===pair[1]}" @click="g!==pair[0]&&emit('pick',g.row.id)">
              <td><button type="button" :disabled="g===pair[0]"><i v-if="pair.includes(g)">{{g===pair[0]?'A':'B'}}</i>{{mixed?g.row.grade+' · ':''}}{{g.row.major}}</button></td>
              <td>{{g.row.totalStudents}}</td><td>{{g.profile.title}}</td>
              <td v-for="m in cols" :key="m.index" :style="heat(m,g)">{{m.format(g.values[m.index])}}</td>
            </tr></tbody>
          </table>
        </div>
        <div v-else class="scroll">
          <div class="grid labels"><span>对照指标</span><b>A 组</b><span>{{mixed?'查询范围': '同级'}} {{rows.length}} 组的分布</span><b>B 组</b><span>差值（A − B）</span></div>
          <div v-for="m in cols" :key="m.index" class="grid">
            <span>{{m.label}}</span><b>{{m.format(val(m,0))}}</b>
            <div v-if="m.n" class="scale">
              <span v-if="diff(m)!=null" class="bridge" :style="{left:Math.min(x(m,0),x(m,1))+'%',width:Math.abs(x(m,0)-x(m,1))+'%'}"></span>
              <span v-for="(v,i) in m.values" :key="i" class="dot" :style="{left:m.position(v)+'%'}"></span>
              <template v-for="j in [0,1]" :key="j"><span v-if="val(m,j)!=null" class="dot big" :class="{sideB:j}" :style="{left:x(m,j)+'%',top:diff(m)===0?(j?10:-6)+'px':'2px'}"></span></template>
              <small>{{m.low.toFixed(m.digits)}}</small><small>{{m.high.toFixed(m.digits)}}</small>
            </div><span v-else>暂无观测</span>
            <b>{{m.format(val(m,1))}}</b><span>{{diff(m)==null?'不可比':(diff(m)>0?'+':'')+m.format(diff(m),true)}}</span>
          </div>
        </div>
        <small>{{details?'选择专业可切换 B 组并返回对照。热力图按列独立着色。':'各行按当前范围绘制，灰点代表其他组，同值重叠。'}}“—” 表示缺少观测。</small>
      </div>
      <div v-if="!details" class="box reading">
        <div class="flex"><h4>群体画像解读</h4><small>同级有效组 · 从高到低</small></div>
        <div v-for="({profile:p},j) in pair" :key="j" class="insight" :class="{sideB:j}">
          <div class="flex"><i>{{j?'B':'A'}}</i><strong>{{p.title}}</strong><b v-if="p.primary">{{p.primary.tied?'并列':''}}第 {{p.primary.rank}} 位（共 {{p.primary.n}} 组）</b></div>
          <div v-if="p.primary" class="marks"><span v-for="n in p.primary.n" :key="n" :class="{hit:n===p.primary.rank}"></span></div>
          <p>{{interpret(p)}}</p>
        </div>
        <div class="summary"><strong>两组差异</strong>
          <div class="flex" v-for="m in cols.slice(0,2)" :key="m.index">{{m.label}}<b :class="{sideB:diff(m)<0}">{{diff(m)==null?'不可比':!diff(m)?'两组持平':(diff(m)>0?'A':'B')+' 组高 '+m.format(Math.abs(diff(m)),true)}}</b></div>
        </div>
      </div>
    </div>
    <details><summary>画像依据与数据覆盖　·　群体统计仅描述当前表现</summary>
      <p>在本次查询的同年级专业中，对科研成果、实践时长、项目参与、课程均分、科研任务完成率按专业均值排序。至少三组有效且有差异时，优先展示排名最高的前两位特征，同名次按上述顺序。没有单项进入前两位时合并两项描述。全组毕业时优先展示签约占比居前两位的特征。不同培养阶段不宜直接比较。</p>
      <p>人均指标按最新有效快照计算，培养进度取最新培养计划。签约占比按全体毕业组已落实且签约人数计算。画像不用于个体评价。</p>
      <p v-for="{row} in pair" :key="row.id">{{row.grade}} · {{row.major}}　快照 {{row.snapshotCount}} / {{row.totalStudents}} 人　培养计划 {{row.trainingCoverageCount}} / {{row.totalStudents}} 人</p>
    </details>
  </div>
</template>
<style scoped>
.portraits{--a:#a23d52;--b:#305385;--accent:var(--a);color:#243959;font:14px "Microsoft YaHei",sans-serif}
.sideB,.chosen{--accent:var(--b)}
button,select,summary{cursor:pointer;border:0;background:none;color:inherit;font:inherit}
h3,h4,p{margin:0}
h4{font-size:17px}
small,summary{color:#637184;font-size:12px;line-height:1.6}
.flex{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.cards,.split{display:grid;gap:16px;position:relative;margin-bottom:14px;grid-template-columns:repeat(2,minmax(0,1fr))}
.identity{position:relative;border-radius:14px;padding:16px 22px;color:var(--accent);background:linear-gradient(110deg,#fff6f5,#f7d9d9);border:1px solid #f4d9da}
.identity.sideB{background:linear-gradient(110deg,#f4f7ff,#dbe5f6);border-color:#d9e4f4}
.identity h3{font:bold 29px "Noto Serif SC",SimSun,serif;letter-spacing:2px;margin:8px 0 4px}
.identity select{font-size:16px;font-weight:600;field-sizing:content;max-width:calc(100% - 105px);min-width:0}
.identity p{line-height:1.8;color:#414c5a;padding-right:90px}
.identity b{font:bold 18px Arial;color:var(--accent)}
.identity svg{width:107px;position:absolute;bottom:12px;right:12px;opacity:.6;pointer-events:none}
.identity a{display:inline-block;margin-top:5px;font-size:12px;color:inherit;text-decoration:none}
.identity a:hover{text-decoration:underline}
i{display:inline-grid;place-items:center;background:var(--accent);color:white;width:22px;height:22px;border-radius:5px;font:bold 13px Arial}
.swap{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);background:white;border-radius:50%;border:1px solid #e2dde1;width:38px;height:38px;font-size:21px}
.split{grid-template-columns:minmax(0,2.12fr) minmax(306px,1fr)}
.box{min-width:0;background:white;border:1px solid #e6e0df;border-radius:13px;padding:18px}
.box>small{display:block;margin-top:14px}
.modes{margin-left:auto;background:#f9f5f4;border-radius:7px;padding:3px}
.modes button{padding:6px 11px;font-size:13px}
.modes button[aria-pressed=true]{background:white;border-radius:6px;box-shadow:0 1px 5px #53243518;color:var(--a);font-weight:600}
.scroll{overflow:auto;max-height:505px}
.grid{display:grid;grid-template-columns:110px 96px minmax(145px,1fr) 96px 119px;min-width:566px;min-height:71px;align-items:center;text-align:center;border-bottom:1px solid #eeeae8;font-size:13px}
.grid>:first-child{text-align:left}
.grid b{color:var(--a);font-size:17px;font-variant-numeric:tabular-nums}
.grid b:nth-child(4){color:var(--b)}
.labels{min-height:45px;color:#657389}
.labels b{font-size:13px}
.scale{height:4px;background:#ebe9e7;position:relative;margin:0 16px}
.scale small{position:absolute;left:-12px;top:16px;font:12px Arial}
.scale small:last-child{left:auto;right:-12px}
.bridge{position:absolute;height:4px;background:#a7b0b6}
.dot{position:absolute;top:2px;transform:translate(-50%,-50%);width:10px;height:10px;background:#c2c0bd;border-radius:50%;border:1px solid white}
.big{width:16px;height:16px;border:2px solid white;background:var(--accent)}
.reading{display:flex;flex-direction:column;gap:12px;justify-content:space-between}
.reading .flex{justify-content:space-between;gap:6px}
.insight{color:var(--accent);line-height:1.65}
.insight strong{margin-right:auto;font-size:16px}
.insight i{background:#f7d9d9;color:inherit}
.sideB i{background:#dbe5f6;color:inherit}
.identity.sideB i{background:var(--b);color:white}
.insight p{color:#40536a}
.insight+.insight{padding-top:12px;border-top:1px solid #ece9e7}
.marks{display:flex;gap:4px;margin:10px 0 8px}
.marks span{flex:1;height:7px;border-radius:2px;background:#eee}
.marks .hit{background:var(--accent)}
.summary{background:#fbf7f7;border-radius:9px;padding:12px;display:grid;gap:7px;font-size:13px}
.summary b{color:var(--accent);font-size:15px}
.key{display:inline-block;width:94px;height:9px;background:linear-gradient(90deg,#fff5f5,#d78998)}
table{width:100%;border-collapse:separate;border-spacing:5px;margin-top:12px;white-space:nowrap}
th,td{text-align:center;padding:10px 8px;border-radius:5px}
th{font-weight:400;color:#657389;font-size:13px}
td:first-child,th:first-child{text-align:left}
td i{margin-right:8px}
td:nth-child(3){color:#92374d;background:#fbf1f1}
td:nth-child(n+4){font-weight:600}
.base td:nth-child(n+4),.chosen td:nth-child(n+4){box-shadow:inset 0 0 0 1.5px var(--accent)}
tbody tr:not(.base){cursor:pointer}
tbody tr:not(.base):hover{background:#eff4fc}
td button:disabled{cursor:default}
details p{margin:6px 0;line-height:1.7}
@container(max-width:1020px){.split{grid-template-columns:1fr}.identity svg{display:none}.identity p{padding:0}.reading{display:grid;grid-template-columns:1fr 1fr}.reading>.flex,.summary{grid-column:1/-1}.insight+.insight{border:none;padding:0}}
@container(max-width:660px){.cards,.reading{grid-template-columns:1fr}.cards{gap:28px}.box{padding:12px}.identity{padding:16px}.identity select{font-size:14px}.reading{display:flex}.modes{margin-left:0}.flex{gap:6px}}
</style>

