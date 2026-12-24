<script setup>
import {computed,ref,onMounted,onUnmounted,watch} from 'vue'
import {swarmLayout} from '../../utils/swarmLayout'
const props=defineProps(['rows','metric','ids'])
defineEmits(['pick'])
const plot=ref(),width=ref(300),peek=ref(null)
let resize
onMounted(()=>{
  resize=new ResizeObserver(([e])=>width.value=e.contentRect.width)
  resize.observe(plot.value)
})
onUnmounted(()=>resize?.disconnect())
watch(()=>[props.metric,...props.ids],()=>peek.value=null)
const layout=computed(()=>swarmLayout(props.rows,props.metric,width.value))
const active=computed(()=>layout.value.points.find(p=>p.row.id===(peek.value??props.ids[1])))
const tag=id=>id===props.ids[0]?'A':id===props.ids[1]?'B':''
</script>
<template>
  <section class="swarm" aria-label="群体分布蜂群图">
    <div class="canvas" ref="plot">
      <div class="caption"><strong>{{metric.label}}分布</strong><span>有数据 {{layout.points.length}} / {{rows.length}} 组 · 专业组中位数 {{layout.median==null?'暂无':layout.median.toFixed(Number.isInteger(layout.median*10)?1:2)+metric.unit}}</span></div>
      <div v-if="layout.points.length" class="field" :style="{height:layout.height+'px'}">
        <div v-for="(t,i) in layout.ticks" :key="i" class="tick" :style="{left:20+i*(width-40)/4+'px'}"><span>{{t.toFixed(1)}}</span></div>
        <div class="median-mark" :style="{left:layout.medianX+'px'}" aria-hidden="true"></div>
        <button v-for="p in layout.points" :key="p.row.id" type="button" class="dot" :class="[tag(p.row.id),{lit:active===p}]"
          :style="{left:p.x+'px',top:p.y+'px'}" :aria-label="p.row.grade+p.row.major+' '+p.value+metric.unit+(tag(p.row.id)==='A'?' 基准组':' 设为对照组')"
          @mouseenter="peek=p.row.id" @mouseleave="peek=null" @focus="peek=p.row.id" @blur="peek=null"
          @click="tag(p.row.id)!=='A' && $emit('pick',p.row.id)">{{tag(p.row.id)}}</button>
      </div>
      <p v-else>当前范围无可比数据，请切换指标。</p>
      <div class="hint">横轴为{{metric.label}}（{{metric.unit}}），随数据范围缩放。上下错开仅为避免重叠；中位数按专业组计算，不按人数加权。</div>
    </div>
    <aside>
      <span>{{peek?'正在查看':'对照组 B'}} · {{active?.row.grade || ''}}</span>
      <strong>{{active?.row.major || '暂无观测'}}</strong>
      <div v-if="active" class="reading">{{active.value.toFixed(1)}}<small>{{metric.unit}}</small></div>
      <span>{{active?.detail}}</span>
      <p>每个点代表一个年级专业组。点选圆点切换 B，A 保持固定。</p>
    </aside>
  </section>
</template>
<style scoped>
.swarm{display:grid;grid-template-columns:minmax(0,1fr) 252px;background:linear-gradient(115deg,#f3f8ff,#eff9f9);border-radius:14px;margin-top:18px;overflow:hidden}
.canvas{min-width:0;margin:20px 24px}
.caption{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;color:#516982;font-size:12px}
.caption strong{color:#19385e;font-size:16px}
.field{position:relative;margin:14px 0 32px;border-bottom:1px solid #b9cfdf}
.tick{position:absolute;height:100%;border-left:1px dashed #c3d6e5}
.tick span{position:absolute;top:calc(100% + 6px);transform:translateX(-50%);font:12px Arial;color:#486582}
.median-mark{position:absolute;z-index:0;top:0;bottom:0;border-left:2px dashed #5689a2;opacity:.68;pointer-events:none}
.dot{position:absolute;transform:translate(-50%,-50%);width:32px;height:32px;border-radius:50%;border:2px solid white;background:#268884;color:white;font:bold 13px Arial;cursor:pointer;box-shadow:0 2px 6px #19385e22;transition:top .24s,left .24s}
.dot.A{background:#275fa6;cursor:default}.dot.B{background:#9e681d}
.dot.lit,.dot:focus-visible{outline:2px solid #18385f;outline-offset:2px}
.hint,aside{font-size:12px;line-height:1.6}
aside{background:#193b63;color:#d7e8fb;padding:20px;align-content:center}
aside strong{display:block;color:white;font-size:17px;margin-top:3px}
.reading{font:600 32px Arial;color:white;margin:6px 0}
.reading small{font-size:14px;margin-left:4px}
aside p{border-top:1px solid #ffffff36;padding-top:10px;margin:12px 0 0}
@media(max-width:850px){.swarm{display:block}.canvas{margin:14px}.tick span{font-size:10px}aside{padding:14px}.reading{font-size:24px}}
@media(prefers-reduced-motion:reduce){.dot{transition:none}}
</style>
