const fields = [
  ['人均科研成果','项',2,'研有所获'], ['人均实践时长','小时',1,'躬身力行'],
  ['人均参与项目数','项',2,'项目同行'], ['课程均分','分',1,'课业见长'],
  ['科研任务完成率','%',1,'研习有序'], ['毕业生签约占比','%',1,'职途初启'],
  ['培养进度','%',1], ['学分完成率','%',1]
]
export const indicators = fields.map(([label,unit,digits,title],index)=>({
  label,unit,title,index,digits,
  format(value,delta=false){
    return Number.isFinite(value) ? value.toFixed(digits)+(unit==='%'?(delta?' 个百分点':'%'):' '+unit) : '—'
  }
}))
function measurements(row){
  const n=row.snapshotCount
  const mean=x=>n>0 && Number.isFinite(x)?x/n:null
  const snap=x=>n>0?x:null
  const data=[mean(row.researchOutputCount),snap(row.practiceHoursAverage),mean(row.projectParticipationCount),
    snap(row.courseAverage),snap(row.researchTaskCompletionRate),
    row.totalStudents>0 && row.graduatedCount===row.totalStudents?row.contractEmploymentRate:null,
    row.trainingCoverageCount>0?row.trainingObservedAverage:null,snap(row.creditCompletionRate)]
  return data.map((x,i)=>Number.isFinite(x)?Number(x.toFixed(fields[i][2])):null)
}
function distribution(rows,i){
  const values=rows.map(r=>r.values[i]).filter(Number.isFinite).sort((a,b)=>a-b)
  const n=values.length,low=values[0],high=values[n-1]
  return {...indicators[i],values,low,high,n,
    median:n?(values[Math.floor(n/2)]+values[Math.floor((n-1)/2)])/2:null,
    position:x=>high===low?50:100*(x-low)/(high-low)}
}
function describe(group,peers){
  const options=[0,1,2,3,4,5].map(i=>{
    const metric=distribution(peers,i),value=group.values[i]
    if(value==null || metric.n<3 || metric.high===metric.low) return null
    const rank=1+metric.values.filter(x=>x>value).length
    const tied=metric.values.filter(x=>x===value).length>1
    return {...metric,value,rank,tied}
  }).filter(Boolean).sort((x,y)=>x.rank-y.rank)
  const primary=options.find(o=>o.index===5&&o.rank<=2)||options[0]
  if(!primary) return {title:group.row.snapshotCount?'群体概览':'快照待补'}
  const second=options.find(o=>o!==primary)
  const words=['科研','实践','项目','课业','研习','签约']
  const title=primary.rank<=2?primary.title:second?words[primary.index]+'与'+words[second.index]:'群体概览'
  return {title,primary,second}
}
export function buildProfiles(rows){
  const groups=rows.map(row=>({row,values:measurements(row)}))
  for(const g of groups){
    g.profile=describe(g,groups.filter(s=>s.row.grade===g.row.grade))
  }
  return {groups,columns:indicators.map((_,i)=>distribution(groups,i))}
}

