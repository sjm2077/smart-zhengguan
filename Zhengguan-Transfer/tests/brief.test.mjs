import test from 'node:test'
import {changedOpportunities} from '../src/utils/brief.js'
import {coverageBrief,changedCoverage} from '../src/utils/brief.js'
test('画像覆盖简报回查核对人数变化，并区分旧版无快照条目',()=>{
 const row={grade:'2024级',major:'国际关系',totalStudents:50,snapshotCount:35,degreeCoverageCount:10}
 const saved=coverageBrief(row,1)
 assert.deepEqual(changedCoverage(saved,coverageBrief(row,1)),[])
 assert.deepEqual(changedCoverage(saved,coverageBrief({...row,snapshotCount:30},1)),['覆盖人数或比例与简报保存时不同'])
 assert.deepEqual(changedCoverage({...saved,revisions:[]},saved),['旧版核查简报缺少覆盖快照，请重新核对来源记录'])
 assert.deepEqual(changedCoverage(saved,coverageBrief(row,2)),[])
 assert.ok(saved.revisions.every(r=>Object.keys(r).length===1 && /^[0-9a-f]{8}$/.test(r.fingerprint)))
})
test('同日更新与核对状态撤回可定位到具体公告',()=>{
 const rows=[1,2].map(id=>({id,updatedAt:'2026-12-19T10:00:00+08:00',reviewState:'已核对'}))
 const saved=jobsBrief(rows)
 assert.deepEqual(changedOpportunities(saved,jobsBrief(rows)),[])
 assert.deepEqual(changedOpportunities(saved,jobsBrief([...rows].reverse())),[])
 rows[0].updatedAt='2026-12-19T10:01:00+08:00'
 rows[1].reviewState='待核对'
 assert.deepEqual(changedOpportunities(saved,jobsBrief(rows)),['A · 公告版本有更新','B · 转为待核对'])
 const previous=jobsBrief(rows)
 rows[0].examAt='2026-12-20T09:00:00+08:00'
 assert.deepEqual(changedOpportunities(previous,jobsBrief(rows)),['A · 岗位内容、来源或排期有变化'])
})
test('资格条件变化也应提示，旧版无指纹简报提示人工核对',()=>{
 const rows=[1,2].map(id=>({id,requirements:'硕士',summary:'校内汇总',reviewState:'已核对'}))
 const before=jobsBrief(rows)
 rows[0].requirements='博士'
 assert.deepEqual(changedOpportunities(before,jobsBrief(rows)),['A · 岗位内容、来源或排期有变化'])
 delete before.revisions[0].fingerprint
 assert.deepEqual(changedOpportunities(before,jobsBrief(rows)),['A · 旧版简报缺少内容指纹，请重新核对原文'])
 assert.doesNotMatch(JSON.stringify(before),/硕士|校内汇总|博士/)
})
test('就业简报指纹覆盖来源、单位、专业依据及附件元信息且不保存原文',()=>{
 const baseline={id:1,title:'岗位',url:'https://example.org/1',sourceUrl:'https://feed.example.org',sourceName:'发布单位',
  status:'报名中',category:'事业单位',employerType:'事业单位',province:'北京',employer:'示例单位',publishedAt:'2026-12-01',
  registrationStart:'2026-12-10',registrationEnd:'2026-12-20',registrationEndDate:'2026-12-20',examAt:'2026-12-22',
  requirements:'硕士',summary:'仅测试摘要',relatedMajors:['公共管理'],matchKind:'专业目录',matchReasons:['岗位专业代码'],
  attachments:[{name:'岗位表',url:'https://example.org/a.pdf'}],metadata:{locationText:'北京市',sourceUpdatedAt:'2026-12-02'},reviewState:'已核对'}
 const saved=jobsBrief([baseline,{...baseline,id:2}])
 for(const [key,value] of Object.entries({sourceName:'新来源',category:'公务员',employer:'新单位',publishedAt:'2026-12-03',
   relatedMajors:['政治学'],matchReasons:['新专业依据'],attachments:[{name:'新附件',url:'https://example.org/b.pdf'}],
   metadata:{locationText:'上海市',sourceUpdatedAt:'2026-12-04'}})){
   const changed={...baseline,[key]:value}
   assert.deepEqual(changedOpportunities(saved,jobsBrief([changed,{...baseline,id:2}])),['A · 岗位内容、来源或排期有变化'],key)
 }
 assert.doesNotMatch(JSON.stringify(saved),/岗位专业代码|岗位表|北京市|仅测试摘要/)
})
import assert from 'node:assert/strict'
import {pairBrief,jobsBrief,changedPair} from '../src/utils/brief.js'
const rows=['国际关系','国际政治'].map((major,i)=>({major,grade:'2024级',totalStudents:50,snapshotCount:45,courseAverage:80+i,updatedAt:'2026-12-19T12:00:00+08:00',name:'禁止带出'}))
test('两组任一非零计数或互补人数小于五时不导出',()=>{
 for(const n of [1,4,46,49]){
   assert.equal(pairBrief([{...rows[0],snapshotCount:n},rows[1]],'courseAverage'),null)
   assert.equal(pairBrief([{...rows[0],awardCount:5},{...rows[1],awardCount:n}],'awardCount'),null)
 }
 for(const n of [0,5,45,50]) assert.ok(pairBrief(rows.map(r=>({...r,awardCount:n})),'awardCount'))
})
test('画像简报只保留汇总、不保存组名和自由文本，并可定位原组',()=>{
 const b=pairBrief(rows,'courseAverage')
 assert.equal(b.to.query.groupA,'2024级-国际关系')
 assert.ok(!JSON.stringify(b).includes('禁止带出'))
 assert.ok(b.lines.every(line=>!line.includes('国际关系')&&!line.includes('国际政治')))
 assert.ok(b.lines.every(line=>line.includes('数据更新 2026‑12‑19')))
 assert.equal(pairBrief([rows[0],{...rows[1],totalStudents:1}],'courseAverage'),null)
 assert.equal(pairBrief(rows,'name'),null)
})
test('画像简报以固定散列检测覆盖人数及数值变化，不保存指标原值',()=>{
 const saved=pairBrief(rows,'courseAverage')
 const changed=pairBrief([{...rows[0],courseAverage:79},rows[1]],'courseAverage')
 assert.deepEqual(changedPair(saved,changed),['A 组汇总数据有变化'])
 assert.deepEqual(changedPair(saved,pairBrief(rows,'courseAverage')),[])
 assert.deepEqual(changedPair({...saved,revisions:[{},saved.revisions[1]]},changed),['旧版画像简报缺少变化校验信息，请重新核对来源记录'])
 assert.ok(!JSON.stringify(changedPair(saved,changed)).match(/岗位|来源|排期/))
 assert.ok(saved.revisions.every(revision=>Object.keys(revision).length===1 && /^[0-9a-f]{8}$/.test(revision.fingerprint)))
})
test('就业简报不包含自由文本或外部链接',()=>{
 const b=jobsBrief([1,2].map(id=>({id,title:'禁止带出',url:'禁止带出',requirements:'禁止带出',registrationEndDate:'2026-12-20'})))
 assert.ok(!JSON.stringify(b).includes('禁止带出'))
 assert.equal(b.to.query.compare,'1,2')
 assert.ok(b.lines.some(line=>line.includes('同日截止')))
 assert.match(b.note,/2 项在简报保存时待核对，仅供内部核查/)
 assert.match(b.note,/生成时状态快照，公告更新可能撤回核验/)
 const verified={id:1,reviewState:'已核对'}
 assert.match(jobsBrief([verified,{id:2,reviewState:'未知'}]).note,/1 项在简报保存时待核对/)
 assert.doesNotMatch(jobsBrief([verified,{...verified,id:2}]).note,/待核对/)
})
