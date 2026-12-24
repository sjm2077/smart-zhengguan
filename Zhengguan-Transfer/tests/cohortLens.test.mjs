import test from 'node:test'
import assert from 'node:assert/strict'
import {cohortLens} from '../src/utils/cohortLens.js'
const row={totalStudents:10,trainingStages:[{name:'开题',value:7}],trainingCoverageCount:9,snapshotCount:0,degreeCoverageCount:10}
test('阶段缺失包含有计划但阶段为空者',()=>{
 const [stage,snapshot,degree]=cohortLens(row)
 assert.equal(stage.missing,3)
 assert.equal(stage.parts[1].width,30)
 assert.equal(snapshot.parts[0].missing,true)
 assert.equal(degree.percent,100)
})
test('范围冲突与缺失字段不推算',()=>{
 assert.deepEqual(cohortLens({...row,trainingCoverageCount:5,snapshotCount:null,degreeCoverageCount:11}).map(s=>s.missing),[null,null,null])
})
test('学位记录缺项独立于培养阶段和学业快照，不能从覆盖率推断已经授予学位',()=>{
 const [stage,snapshot,degree]=cohortLens({
   totalStudents:134,trainingStages:[{name:'论文研究',value:134}],trainingCoverageCount:134,
   snapshotCount:134,degreeCoverageCount:128
 })
 assert.equal(stage.percent,100)
 assert.equal(snapshot.percent,100)
 assert.equal(degree.percent,95.5)
 assert.equal(degree.missing,6)
 assert.deepEqual(degree.parts.map(part=>part.count),[128,6])
 assert.match(degree.note,/不代表已授予学位/)
 assert.match(degree.action,/是否已进入学位申请阶段/)
})
