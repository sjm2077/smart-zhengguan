import test from 'node:test'
import assert from 'node:assert/strict'
import {metrics,observe,difference} from '../src/utils/cohortPair.js'
test('缺测与零分区分',()=>{
 const row={totalStudents:10,snapshotCount:0,courseAverage:0}
 assert.equal(observe(row,metrics[1]).value,null)
 row.snapshotCount=7
 assert.deepEqual(observe(row,metrics[1]),{value:0,detail:'覆盖 7/10 人（70%） · 缺 3 人'})
 assert.equal(observe({...row,courseAverage:null},metrics[1]).value,null)
})
test('去向使用全组分母，未知不合入待核实',()=>{
 const row={totalStudents:20,employedCount:5,destinationPendingCount:2,unknownDestinationCount:1}
 assert.equal(observe(row,metrics[5]).value,25)
 assert.equal(observe(row,metrics[6]).value,10)
 assert.equal(observe({...row,totalStudents:0},metrics[6]).value,null)
})
test('对照方向和单位',()=>{
 assert.equal(difference(80.4,78.2,'分'),'A 高出 2.2 分')
 assert.equal(difference(0,78.2,'%'),'B 高出 78.2 个百分点')
 assert.equal(difference(null,0,'%'),'暂无可比值')
})
import {exploreGroups} from '../src/utils/cohortPair.js'
test('固定基准，缺测过滤保持差值刻度',()=>{
 const rows=[81,83,80,null].map((courseAverage,id)=>({id,totalStudents:10,snapshotCount:[10,10,9,0][id],courseAverage}))
 assert.deepEqual(exploreGroups(rows,rows[0],metrics[1]).map(g=>g.delta),[2,-1,null])
 assert.deepEqual(exploreGroups(rows,rows[0],metrics[1],true).map(g=>g.width),[25,0])
})
test('多专业优先展示差异最大的可比组，缺测组排在后面',()=>{
 const values=[81,79,84,77,null]
 const rows=values.map((courseAverage,id)=>({id,totalStudents:8,snapshotCount:courseAverage==null?0:8,courseAverage,major:'专业'+id}))
 assert.deepEqual(exploreGroups(rows,rows[0],metrics[1]).map(g=>g.delta),[-4,3,-2,null])
})
test('全在读不出毕业去向差值',()=>{
 for(const m of metrics.slice(5)) assert.equal(observe({activeCount:12,totalStudents:12,[m.key]:0},m).value,null)
})
