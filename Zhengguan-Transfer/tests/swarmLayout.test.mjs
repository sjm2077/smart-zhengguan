import test from 'node:test'
import assert from 'node:assert/strict'
import {swarmLayout} from '../src/utils/swarmLayout.js'
import {metrics} from '../src/utils/cohortPair.js'
test('中位数按有效组计算，偶数组标线落在两点正中，保留半个刻度',()=>{
 for(const [values,expected] of [[[80,82,86,88],84],[[87.2,null,87.1],87.15],[[88,0,82],82],[[0],0],[[],null]]){
   const rows=values.map((courseAverage,id)=>({id,courseAverage,totalStudents:id+10,snapshotCount:id+10}))
   const {points,median,medianX}=swarmLayout(rows,metrics[1],220)
   assert.equal(median,expected)
   if(points.length){
     const middle=Math.floor(points.length/2)
     assert.equal(medianX,(points[middle].x+points[middle-(points.length%2===0?1:0)].x)/2)
   }
 }
})
test('蜂群图同分不遮挡、横轴按数值定位，缺测不补零',()=>{
 const rows=[0,0,0,0.1,50,100,null].map((courseAverage,id)=>({id,courseAverage,totalStudents:9,snapshotCount:9}))
 for(const width of [220,800]){
   const {points,height}=swarmLayout(rows,metrics[1],width)
   assert.equal(points.length,6)
   for(const [i,p] of points.entries()){
     assert.ok(p.x>=16 && p.x<=width-16 && p.y>=16 && p.y<=height-16)
     for(const q of points.slice(i+1)){
       assert.ok(Math.hypot(p.x-q.x,p.y-q.y)>=32)
       if(p.value===q.value) assert.equal(p.x,q.x)
     }
   }
 }
 assert.equal(swarmLayout(rows.slice(-1),metrics[1],220).points.length,0)
 const dense=Array.from({length:240},(_,id)=>({id,courseAverage:87.1,totalStudents:10,snapshotCount:10}))
 const crowded=swarmLayout(dense,metrics[1],220)
 assert.equal(crowded.points.length,240)
 assert.ok(crowded.height>=8500)
 assert.equal(crowded.median,87.1)
 assert.equal(new Set(crowded.points.map(p=>p.y)).size,240)
})
