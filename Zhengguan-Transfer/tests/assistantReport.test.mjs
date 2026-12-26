import test from 'node:test'
import assert from 'node:assert/strict'
import {assistantBrief,routeSteps} from '../src/utils/assistantReport.js'
const e={summary:{kind:'employment',grade:'2024级',major:'',capturedAt:'2026-12-18T17:20:00Z',minimum:5,demo:true},total:20,
  rows:[{label:'已落实',count:15},{label:'待跟踪',count:5}],notes:['原始文本'],question:'原始文本'}
test('简报只存固定汇总与服务端范围，日期按北京时间显示',()=>{
 const b=assistantBrief(e)
 assert.ok(!JSON.stringify(b).includes('原始文本'))
 assert.match(b.lines[0],/2026-12-19/)
 assert.equal(b.to.query.grade,'2024级')
 assert.match(b.source,/演示/)
})
test('拒绝小组、错误分母、任意标签及未知专业',()=>{
 for(const p of [{summary:{...e.summary,minimum:6}},{total:21},{rows:[{label:'任意',count:20}]},{summary:{...e.summary,major:'任意'}}])
   assert.equal(assistantBrief({...e,...p}),null)
})
test('校内统计、模型、预览、回退及采用结果分开显示',()=>{
 assert.equal(routeSteps({preview:true}).at(-1),'等待确认')
 assert.equal(routeSteps({cancelled:true}).at(-1),'未外发')
 assert.equal(routeSteps({audit:{cloudAttempted:true}}).at(-1),'回退校内结果')
 assert.equal(routeSteps({audit:{cloudUsed:true,cloudAttempted:true}}).at(-1),'复核后采用')
 assert.ok(routeSteps({audit:{generationModel:'test'},routed:true}).includes('端侧模型建议'))
 assert.ok(!routeSteps({audit:{},evidence:e}).includes('端侧模型建议'))
})
import {previewSummary} from '../src/utils/assistantReport.js'
test('拟发摘要按实际编号组和字段并集统计，缺失内容或意外字段不开放确认',()=>{
 const plan={route:'cloud_eligible',payloadDigest:'sample',cloudPayload:{groups:[
  {group:'G1',studentCount:20,researchOutputCount:8},{group:'G2',studentCount:30,snapshotCount:20}]}}
 assert.deepEqual(previewSummary(plan),{count:2,total:50,labels:['组内人数','科研成果数','快照人数']})
 assert.equal(previewSummary({...plan,route:'local'}),null)
 assert.equal(previewSummary({...plan,payloadDigest:''}),null)
 assert.equal(previewSummary({...plan,cloudPayload:{groups:[]}}),null)
 plan.cloudPayload.groups[0].major='不应包含'
 assert.equal(previewSummary(plan),null)
})
