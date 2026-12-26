import test from 'node:test'
import assert from 'node:assert/strict'
import {opportunitySchedule} from '../src/utils/employmentHub.js'
test('同刻考试统一到北京时间并提示',()=>{
 const days=opportunitySchedule([{examAt:'2026-01-01T16:30:00Z'},{examAt:'2026-01-02T00:30:00+08:00'}])
 assert.equal(days[0].day,'2026-01-02')
 assert.match(days[0].warnings[0],/同刻/)
})
test('同日不同场次仅提醒核对',()=>{
 const days=opportunitySchedule([{examAt:'2026-01-01T11:00:00+08:00'},{examAt:'2026-01-01T15:00:00+08:00'}])
 assert.match(days[0].warnings[0],/同日/)
})
test('未知排除、日期不补时刻、截止聚集提醒',()=>{
 assert.deepEqual(opportunitySchedule([{}, {examAt:'invalid'}]),[])
 const days=opportunitySchedule([{registrationEndDate:'2026-01-02'},{registrationStart:'2026-01-01T08:00:00Z',registrationEnd:'2026-01-02T08:00:00Z'}])
 assert.equal(days[0].day,'2026-01-01')
 assert.ok(days[1].entries.some(e=>e.time==='时刻待核实'))
 assert.match(days[1].warnings[0],/同日截止/)
})
