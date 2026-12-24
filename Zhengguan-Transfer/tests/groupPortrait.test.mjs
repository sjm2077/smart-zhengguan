import test from 'node:test'
import assert from 'node:assert/strict'
import {buildProfiles} from '../src/utils/groupPortrait.js'
const group=(id,n,grade='2024级')=>({id,grade,totalStudents:10,snapshotCount:10,researchOutputCount:n,projectParticipationCount:15,trainingCoverageCount:10,trainingObservedAverage:0})
test('画像使用同级有效快照，跨级组不参与排名',()=>{
 const {groups}=buildProfiles([group(1,25),group(2,23),group(3,26),group(4,90,'2023级')])
 assert.equal(groups[0].profile.title,'研有所获')
 assert.equal(groups[0].profile.primary.rank,2)
 assert.equal(groups[0].profile.primary.median,2.5)
 assert.equal(groups[3].profile.primary,undefined)
})
test('缺失、零值、全体同分及并列',()=>{
 const {groups,columns}=buildProfiles([group(1,0),group(2,20),group(3,20),{...group(4,30),snapshotCount:0}])
 assert.equal(groups[0].values[0],0)
 assert.equal(groups[3].values[0],null)
 assert.equal(groups[2].profile.primary.tied,true)
 assert.equal(columns[6].position(0),50)
 assert.equal(columns[0].n,3)
})
test('仅整组毕业时使用签约指标',()=>{
 const {groups}=buildProfiles([1,2,3,4].map(i=>({...group(i,10),graduatedCount:i===4?9:10,contractEmploymentRate:i*20})))
 assert.equal(groups[3].values[5],null)
 assert.equal(groups[2].profile.title,'职途初启')
})
