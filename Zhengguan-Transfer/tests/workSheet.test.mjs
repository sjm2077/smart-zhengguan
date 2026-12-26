import test from 'node:test'
import assert from 'node:assert/strict'
import {workDraft,taskSheet,tasksFor,reportSourceLink} from '../src/utils/workSheet.js'
const sample={key:'jobs/1,2',title:'演示',lines:['公告编号 1 · 待核对'],note:'待核实',done:{'2-0':true},due:'2026-12-20',source:'就业机会对比'}
test('三岗位草稿按角色隔离办理进度',()=>{
 assert.match(workDraft([sample],0),/3 个待办/)
 assert.match(workDraft([sample],2),/2 个待办/)
 assert.match(workDraft([sample],2),/暂不转发/)
 assert.match(tasksFor(sample,1)[2],/专业代码/)
})
test('打印来源链接仅允许系统内画像/就业汇总筛选字段',()=>{
 assert.equal(reportSourceLink({path:'/query-results',query:{grade:'2024级',major:'国际关系',name:'个人名'}},'https://portal.example.edu'),
  'https://portal.example.edu/#/query-results?grade=2024%E7%BA%A7&major=%E5%9B%BD%E9%99%85%E5%85%B3%E7%B3%BB')
 assert.equal(reportSourceLink({path:'/employment-opportunities',query:{compare:'1,2',q:'private'}},'http://localhost:8765'),
  'http://localhost:8765/#/employment-opportunities?compare=1%2C2')
 assert.equal(reportSourceLink({path:'/admin',query:{}},'javascript:alert(1)'),'')
})
test('导出按事项逐行包含复查日期',()=>{
 const csv=taskSheet([sample],2)
 assert.equal(csv.split('\r\n').length,4)
 assert.match(csv,/已勾选/)
 assert.match(csv,/2026-12-20/)
 assert.match(csv,/简报保存时待核对，仅供内部核查，请核对原文，暂不转发/)
 assert.match(csv,/核验与转发提示/)
})
test('就业工作单与CSV明确区分待核验及已核验来源且不携带外链',()=>{
 const pending=taskSheet([sample],1)
 const draft=workDraft([sample],1)
 assert.match(pending,/简报保存时待核对，仅供内部核查，请核对原文，暂不转发/)
 assert.match(draft,/本简报保存时有待核对公告，请先查原文，暂不转发/)
 assert.doesNotMatch(pending,/https?:\/\//)
 const verified={...sample,lines:['A · 公告编号 1 · 已核对 · 更新 2026-12-20']}
 assert.match(taskSheet([verified],1),/简报保存时已核对；公告更新可能撤回核验/)
 assert.match(workDraft([verified],1),/简报保存时为已核对状态；公告更新可能撤回核验/)
})
test('公告详情暂不可读的人工回查警示进入三个岗位的草稿和每行导出',()=>{
 const unavailable={...sample,lines:['公告编号 1 · 简报存档时已核对'],reviewWarning:'公告暂时无法读取（编号 1），请复核后再办理或转发。'}
 for(const role of [0,1,2]){
  assert.ok(workDraft([unavailable],role).includes(unavailable.reviewWarning))
  assert.equal(taskSheet([unavailable],role).split(unavailable.reviewWarning).length-1,3)
 }
})
import {draftCommand} from '../src/utils/workSheet.js'
test('已核对公告回查发现变化，三个岗位的每行表格和草稿均提示暂不转发',()=>{
 const item={...sample,lines:['A · 简报保存时已核对'],reviewWarning:'回查发现公告变化，暂不转发。请核对原文并更新简报。'}
 for(const role of [0,1,2]){
   assert.ok(workDraft([item],role).includes(item.reviewWarning))
   assert.equal(taskSheet([item],role).split(item.reviewWarning).length-1,3)
 }
})
test('本地工作单命令明确区分岗位，不处理不明确的指令',()=>{
 for (const [text,role] of [['请起草导师跟进单',0],['帮我整理教务核查表',1],['根据本次简报生成行政交接单',2],['给教学秘书做一份待办清单',1]]) assert.equal(draftCommand(text),role)
 for (const request of ['把行政交接单发给学生','不要生成导师跟进单','导师和教务的简报','简报怎么用？','整理学号名单到教务核查表']) assert.equal(draftCommand(request),'clarify')
 assert.equal(draftCommand('导师指导的学生有多少？'),null)
})
import {reviewCalendar} from '../src/utils/workSheet.js'
import {sampleItems} from '../src/utils/sampleItems.js'
test('三岗位模拟事项在工作单、表格和每条日历事件中标明演示用途',()=>{
 for(const role of [0,1,2]){
   const items=sampleItems(role,new Date('2026-12-19T16:30Z'))
   assert.match(workDraft(items,role),/内部讨论稿（演示）/)
   assert.match(taskSheet(items,role),/演示材料/)
   const events=reviewCalendar(items,role).split('BEGIN:VEVENT').slice(1)
   assert.equal(events.length,3)
   events.forEach((event,index)=>{
     assert.ok(event.includes('DTSTART;VALUE=DATE:'+items[index].due.replaceAll('-','')))
     assert.match(event,/SUMMARY:【演示】复查/)
     assert.match(event,/DESCRIPTION:模拟数据，仅供内部演练。/)
     assert.ok(!event.includes(items[index].title) && !event.includes(items[index].lines[0]))
   })
 }
})
test('复查日历仅收录本岗位有日期的未完事项，跨年使用次日排他边界',()=>{
 const item={key:'jobs/1,2',due:'2026-12-31',title:'不得导出',lines:['敏感资料'],done:{'0-0':true,'0-1':true,'0-2':true}}
 assert.equal(reviewCalendar([item],0),'')
 const data=reviewCalendar([item,{...item,due:''},{...item,due:'2026-02-30'}],1)
 assert.match(data,/DTEND;VALUE=DATE:20270101/)
 assert.equal(data.match(/BEGIN:VEVENT/g).length,1)
 assert.doesNotMatch(data,/敏感资料|不得导出|jobs/)
 assert.ok(data.endsWith('END:VCALENDAR\r\n'))
})
import {workProgress} from '../src/utils/workSheet.js'
test('不同岗位的勾选和排期分别进入进度、起草、CSV 和复查日历',()=>{
 const item={...sample,dates:['2026-12-21','2026-12-22','']}
 assert.deepEqual(workProgress([item],2),{done:1,total:3,undated:1})
 assert.deepEqual(workProgress([item],0),{done:0,total:3,undated:0})
 assert.match(taskSheet([item],0),/2026-12-21/)
 assert.match(workDraft([item],2),/待安排/)
 assert.equal(reviewCalendar([item],2),'')
 assert.match(reviewCalendar([item],1),/DTSTART;VALUE=DATE:20261222/)
})
test('口语化请求支持组会、核查和交接，冲突和越界指令停留在本地澄清',()=>{
 for (const [text,role] of [['麻烦给指导老师拟一份跟进清单',0],['帮忙准备教学秘书工作单',1],['把这份简报做成办公室交接表',2]]) assert.equal(draftCommand(text),role)
 for (const text of ['请给导师做行政交接单','给导师出核查表','删掉交接单里的电话','把教务核查清单自动发出去','停止做导师简报','用简报里的学号制作跟进清单']) assert.equal(draftCommand(text),'clarify')
})
test('同一简报重复导出保持日程标识，改期与调整顺序递增版本，各岗位独立',()=>{
 const entry={...sample,dates:['2026-12-20','2026-12-20','']}
 const first=reviewCalendar([entry],0,new Date('2026-12-19T10:00Z'))
 const uid=data=>data.match(/^UID:(.+)$/m)[1]
 assert.equal(reviewCalendar([entry],0,new Date('2026-12-19T11:00Z')),first)
 assert.notEqual(uid(reviewCalendar([entry],1)),uid(first))
 entry.dates[0]='2026-12-24'
 const revised=reviewCalendar([{...entry}],0)
 assert.equal(uid(first),uid(revised))
 assert.match(revised,/SEQUENCE:1\r\nDTSTART;VALUE=DATE:20261224/)
 assert.match(reviewCalendar([{...sample,due:''},entry],0),/SEQUENCE:2/)
 assert.notEqual(uid(reviewCalendar([{...entry,dates:[...entry.dates]}],0)),uid(first))
})
