import { REAL_GRADES, REAL_MAJORS } from './graduateCatalog.js'
import { metrics, observe, difference } from './cohortPair.js'
import { opportunitySchedule } from './employmentHub.js'
import { cohortLens } from './cohortLens.js'

export function coverageBrief(row,index){
  if(!group(row) || !Number.isInteger(index)) return null
  const item=cohortLens(row)[index]
  if(!item || item.missing==null || [item.count,item.missing].some(n=>n>0 && n<5)) return null
  const {grade,major,totalStudents}=row
  const fingerprint=hashBriefParts([index,totalStudents,item.count,item.missing,item.percent])
  return {
    key:['coverage',index,grade,major].join('/'),
    revisions:[{fingerprint}],
    title:item.label+' · '+(item.missing?'未见记录 '+item.missing+' 人':'全组有记录'),
    source:'跨模块画像 · 记录核查',
    lines:[grade+' · '+major+' · 组别更新 '+date(row.updatedAt),
      '覆盖 '+item.count+' / '+totalStudents+' 人（'+item.percent.toFixed(1)+'%） · 未见记录 '+item.missing+' 人'],
    note:item.note+(item.missing?item.action:'覆盖完整仍需按业务要求核对内容。'),
    to:{path:'/query-results',query:{grade,major,coverage:String(index)}}
  }
}

export function changedCoverage(saved,current){
  if(!saved || !current || saved.key!==current.key || !Array.isArray(current.revisions)) return []
  const old=saved.revisions?.[0]?.fingerprint
  if(!old) return ['旧版核查简报缺少覆盖快照，请重新核对来源记录']
  return old===current.revisions[0]?.fingerprint ? [] : ['覆盖人数或比例与简报保存时不同']
}

export function changedPair(saved,current){
  if(!saved || !current || saved.key!==current.key || !Array.isArray(current.revisions)) return []
  return current.revisions.flatMap((revision,index)=>{
    const previous=saved.revisions?.[index]
    if(!previous?.fingerprint) return ['旧版画像简报缺少变化校验信息，请重新核对来源记录']
    return previous.fingerprint===revision.fingerprint ? [] : ['AB'[index]+' 组汇总数据有变化']
  })
}

const date = v => /^\d{4}-\d{2}-\d{2}/.test(v) ? v.slice(0,10).replaceAll('-','‑') : '日期待核实'
const group = r => REAL_GRADES.includes(r.grade) && REAL_MAJORS.includes(r.major) && Number.isInteger(r.totalStudents) && r.totalStudents>1
function hashBriefParts(parts){
  const text=parts.join('\u001f')
  let hash=2166136261
  for(let i=0;i<text.length;i++) hash=Math.imul(hash^text.charCodeAt(i),16777619)
  return (hash>>>0).toString(16).padStart(8,'0')
}
export function pairBrief(rows,key) {
  const metric=metrics.find(m=>m.key===key)
  if(!metric || rows.length!==2 || !rows.every(group)) return null
  const [a,b]=rows
  if(rows.some(row=>{
    const n=row[metric.coverage || key]
    return [n,row.totalStudents-n].some(size=>size>0 && size<5)
  })) return null
  const facts=rows.map(r=>observe(r,metric))
  if(facts.some(f=>!Number.isFinite(f.value))) return null
  const query=a.grade===b.grade?{grade:a.grade}:a.major===b.major?{major:a.major}:null
  if(!query) return null
  return {
    key:hashBriefParts([a.grade,a.major,b.grade,b.major,key]),
    revisions:rows.map(row=>({fingerprint:hashBriefParts([row.totalStudents,row[metric.coverage||key],row[key]])})),
    title:metric.label+' · '+difference(facts[0].value,facts[1].value,metric.unit),
    source:'跨模块画像',
    lines:rows.map((r,i)=>'AB'[i]+' 组 · '+r.grade+' · 数据更新 '+date(r.updatedAt)+'　'+facts[i].value.toFixed(1)+metric.unit+' · '+facts[i].detail),
    note:metric.note,
    to:{path:'/query-results',query:{...query,groupA:a.grade+'-'+a.major,groupB:b.grade+'-'+b.major,metric:key}}
  }
}

function opportunityFingerprint(row) {
  // Hash every decision-relevant field shown in the opportunity comparison and
  // source detail. Keep raw announcement text out of the in-memory brief entry.
  const fields=['title','url','sourceUrl','sourceName','status','category','employerType','province','employer',
    'publishedAt','registrationStart','registrationEnd','registrationEndDate','examAt','requirements','summary',
    'relatedMajors','matchKind','matchReasons','attachments']
  const value=Object.fromEntries(fields.map(key=>[key,row[key]??null]))
  value.locationText=row.metadata?.locationText??null
  value.sourceUpdatedAt=row.metadata?.sourceUpdatedAt??null
  const text=JSON.stringify(value)
  let hash=2166136261
  for(let i=0;i<text.length;i++) hash=Math.imul(hash^text.charCodeAt(i),16777619)
  return (hash>>>0).toString(16).padStart(8,'0')
}

export function changedOpportunities(saved,current) {
  if(!saved || !current || saved.key!==current.key || !Array.isArray(current.revisions)) return []
  return current.revisions.flatMap((revision,index)=>{
    const previous=saved.revisions?.[index]
    const reasons=[]
    if(previous?.checked!==revision.checked) reasons.push(revision.checked?'已核对':'转为待核对')
    if(previous?.time!==revision.time) reasons.push('公告版本有更新')
    if(previous?.fingerprint && previous.fingerprint!==revision.fingerprint) reasons.push('岗位内容、来源或排期有变化')
    if(!previous?.fingerprint) reasons.push('旧版简报缺少内容指纹，请重新核对原文')
    return reasons.length ? ['ABC'[index]+' · '+reasons.join('，')] : []
  })
}

export function jobsBrief(rows) {
  if(rows.length<2 || rows.length>3 || !rows.every(r=>Number.isSafeInteger(r.id)&&r.id>0)) return null
  const days=opportunitySchedule(rows)
  const pending=rows.filter(row=>row.reviewState!=='已核对').length
  const ids=rows.map(r=>r.id).join(',')
  const alerts=days.flatMap(d=>d.warnings.map(w=>d.day+' · '+w))
  return {
    key:'jobs/'+ids,
    revisions:rows.map(r=>({checked:r.reviewState==='已核对',time:typeof r.updatedAt==='string' && Number.isFinite(Date.parse(r.updatedAt)) ? new Date(r.updatedAt).toISOString() : null,fingerprint:opportunityFingerprint(r)})),
    title:rows.length+' 项就业机会 · '+(days.length?'涉及 '+days.length+' 天日程':'日程待核实'),
    source:'就业机会对比',
    lines:[...rows.map((r,i)=>'ABC'[i]+' · 公告编号 '+r.id+' · 简报保存时'+(r.reviewState==='已核对'?'已核对':'待核对')+' · 记录更新 '+date(r.updatedAt)),
      ...days.map(d=>d.day+'　'+d.entries.map(e=>e.slot+' '+e.label+' '+e.time).join(' / ')),...alerts],
    note:(pending ? pending+' 项在简报保存时待核对，仅供内部核查，请勿转发。' : '')+'本简报为生成时状态快照，公告更新可能撤回核验；办理前请返回系统及原文复核。北京时间。仅统计明确日期，缺失节点不参与提示。资格及场次以原公告为准。',
    to:{path:'/employment-opportunities',query:{compare:ids}}
  }
}


