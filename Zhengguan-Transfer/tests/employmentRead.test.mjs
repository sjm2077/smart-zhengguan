import test from 'node:test'
import assert from 'node:assert/strict'
import {readOpportunities} from '../src/utils/employmentRead.js'
test('公告详情部分失败时保留成功项并按请求顺序返回失效编号',async()=>{
 const result=await readOpportunities([3,1,2],async id=>{
   if(id!==1) throw new Error('暂时不可用')
   return {id,title:'合成公告'}
 })
 assert.deepEqual(result.rows,[{id:1,title:'合成公告'}])
 assert.deepEqual(result.failed,[3,2])
})
test('全部成功时不产生失效项',async()=>{
 assert.deepEqual(await readOpportunities([2,4],async id=>({id})),{rows:[{id:2},{id:4}],failed:[]})
})
