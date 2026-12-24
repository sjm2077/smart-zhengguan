import test from 'node:test'
import assert from 'node:assert/strict'
import {coverageBrief} from '../src/utils/brief.js'
import {tasksFor,workDraft} from '../src/utils/workSheet.js'
const row={grade:'2024级',major:'国际关系',totalStudents:15,snapshotCount:10,degreeCoverageCount:0,trainingCoverageCount:15,trainingStages:[{name:'不应带出',value:15}],name:'不应带出'}
test('仅输出组别、覆盖数字和口径，定位原页所选来源',()=>{
 for(const i of [0,1,2]){
   const item=coverageBrief(row,i)
   assert.equal(item.to.query.coverage,String(i))
   assert.ok(!JSON.stringify(item).includes('不应带出'))
   assert.equal(new Set([0,1,2].map(role=>tasksFor(item,role)[1])).size,3)
 }
 assert.match(workDraft([coverageBrief(row,1)],1),/10 \/ 15 人/)
 assert.match(workDraft([coverageBrief(row,2)],2),/学位材料交接/)
})
test('不导出单人、小分组、互补小组及缺失或矛盾的统计',()=>{
 for(const n of [1,4,11,14,16,null]) assert.equal(coverageBrief({...row,snapshotCount:n},1),null)
 assert.equal(coverageBrief({...row,totalStudents:1,snapshotCount:1},1),null)
 assert.equal(coverageBrief(row,3),null)
})
