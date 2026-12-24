export function cohortLens(row) {
  const total = row.totalStudents
  const stages = (row.trainingStages || []).map(s=>({label:s.name,count:s.value}))
  const stageCount = stages.reduce((n,s)=>n+s.count,0)
  const groups = [
    ['培养阶段',stages,stageCount,'按每人最新培养计划统计，阶段分布只反映当前状态。','核对培养计划是否已同步、阶段字段是否完整。'],
    ['学业快照',[],row.snapshotCount,'每人取最新快照，课程、学分、科研均以有快照者为观察范围。','核对快照采集时间。缺少快照无法判断学业表现。'],
    ['学位记录',[],row.degreeCoverageCount,'统计已有学位记录的人数，记录存在不代表已授予学位。','先确认该年级是否已进入学位申请阶段，再核对归档。']
  ]
  return groups.map(([label,parts,count,note,action])=>{
    const valid = Number.isInteger(total) && total>0 && Number.isInteger(count) && count>=0 && count<=total &&
      parts.every(p=>Number.isInteger(p.count)&&p.count>=0) &&
      (label!=='培养阶段'||(Array.isArray(row.trainingStages)&&count<=row.trainingCoverageCount&&row.trainingCoverageCount<=total))
    if(!valid) return {label,parts:[],missing:null,note:'记录数量或统计范围待核实，暂不计算覆盖率。'}
    const missing = total-count
    const segments = parts.length ? [...parts] : [{label:'已有记录',count}]
    if(missing) segments.push({label:label==='培养阶段'?'阶段未记录':'未见记录',count:missing,missing:true})
    return {label,note,action,missing,count,percent:Math.round(count*1000/total)/10,
      parts:segments.filter(p=>p.count).map(p=>({...p,width:p.count*100/total}))}
  })
}
