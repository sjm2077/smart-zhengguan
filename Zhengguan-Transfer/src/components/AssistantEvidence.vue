<template>
  <section class="evidence" :aria-label="data.title">
    <div class="title"><b>{{ data.title }}</b><span>共 {{ fmt(data.total) }} 人</span></div>
    <template v-if="data.total">
      <div class="bar" aria-hidden="true">
        <i v-for="r in data.rows" :key="r.label" :style="{ flexGrow:r.count }"></i>
      </div>
      <div v-for="(r,i) in data.rows" :key="r.label" class="metric">
        <i :class="'dot c'+i"></i>{{ r.label }}<span>{{ fmt(r.count) }} 人</span><b>{{ r.percent.toFixed(1) }}%</b>
      </div>
    </template>
    <details>
      <summary>查看计算依据</summary>
      <div v-if="data.total" class="formula">{{ fmt(data.rows[0].count) }} ÷ {{ fmt(data.total) }} ≈ {{ data.rows[0].percent.toFixed(1) }}%</div>
      <p v-for="line in data.notes" :key="line">{{ line }}</p>
    </details>
  </section>
</template>
<script setup>
defineProps({ data: { type: Object, required: true } })
const fmt = n => n.toLocaleString('zh-CN')
</script>
<style scoped>
.evidence{background:linear-gradient(145deg,#f1f6ff,#f8fbff);border:1px solid #dbe6f6;border-radius:14px;padding:16px;margin:12px 0;font-variant-numeric:tabular-nums;font-size:14px}
.title,.bar,.metric{display:flex;align-items:center;gap:8px}
.title{justify-content:space-between}
.title span{font-size:12px;color:#496286}
.bar{height:10px;gap:0;overflow:hidden;border-radius:10px;margin:17px 0 12px}
i{height:100%;background:#2c65d6}
.bar i:nth-child(2),.c1{background:#0eaa9b}
.bar i:nth-child(3),.c2{background:#ce8924}
.dot{height:9px;width:9px;border-radius:3px}
.metric{margin:5px 0}
.metric span{margin-left:auto}
.metric b{text-align:right;min-width:56px}
details{border-top:1px solid #dae4f3;padding-top:10px;margin-top:12px;font-size:13px}
summary{color:#1c55ad;cursor:pointer}
.formula{background:white;text-align:center;padding:8px;border-radius:7px;font-weight:600;font-size:16px;margin-top:10px}
p{color:#455e7d;margin-top:7px}
</style>
