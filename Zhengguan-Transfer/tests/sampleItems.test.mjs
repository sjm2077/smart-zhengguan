import test from 'node:test'
import assert from 'node:assert/strict'
import {sampleItems} from '../src/utils/sampleItems.js'
import {tasksFor,workDraft} from '../src/utils/workSheet.js'
test('九个模拟事项不重号，按北京时间排期，每种岗位有对应动作',()=>{
 const items=[0,1,2].flatMap(i=>sampleItems(i,new Date('2026-12-30T16:00:00Z')))
 assert.equal(new Set(items.map(i=>i.key)).size,9)
 assert.deepEqual(items.slice(0,3).map(i=>i.due),['2026-12-31','2027-01-01','2027-01-03'])
 for(const item of items){
   assert.equal(new Set([0,1,2].map(r=>tasksFor(item,r)[1])).size,3)
   assert.match(workDraft([item],0),/模拟事项|模拟 ·/)
 }
})
