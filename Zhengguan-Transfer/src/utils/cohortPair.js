export const metrics = [
  ['trainingObservedAverage','培养进度','每人最新培养计划的完成比例取平均。不同培养阶段不宜据此判断优劣。','trainingCoverageCount'],
  ['courseAverage','课程均分','每人最新快照中的课程均分取平均，未覆盖者不补零。','snapshotCount'],
  ['creditCompletionRate','学分完成','每人最新快照中的学分完成比例取平均。','snapshotCount'],
  ['researchTaskCompletionRate','科研任务','每人最新快照中的科研任务完成比例取平均。','snapshotCount'],
  ['awardCount','奖助覆盖','获奖助人数去重后除以全组人数。未见记录不代表未获得奖助。'],
  ['employedCount','去向已落实','已落实去向人数含升学等，除以全组人数，含在读生。与就业跟踪页分母不同。'],
  ['destinationPendingCount','去向待核实','待核实人数除以全组人数。未知、在读和明确未落实另列。']
].map(([key,label,note,coverage])=>({key,label,note,coverage,unit:key==='courseAverage'?'分':'%'}))

export function observe(row, metric) {
  const total = row.totalStudents
  if (['employedCount','destinationPendingCount'].includes(metric.key) && total>0 && row.activeCount===total)
    return {value:null,detail:'全组在读，暂不比较毕业去向'}
  const n = row[metric.coverage || metric.key]
  const valid = Number.isInteger(n) && n >= 0 && n <= total && total > 0
  const ratio = valid ? Math.round(n * 1000 / total) / 10 : null
  const raw = metric.coverage ? row[metric.key] : ratio
  const value = valid && (!metric.coverage || n > 0) && Number.isFinite(raw) ? raw : null
  const detail = !valid ? '人数待核实' : metric.coverage
    ? '覆盖 '+n+'/'+total+' 人（'+ratio+'%） · 缺 '+(total-n)+' 人'
    : metric.label+' '+n+' / '+total+' 人'
  return {value, detail}
}

export function difference(a,b,unit) {
  if (a == null || b == null) return '暂无可比值'
  const delta = Math.round(a*10)-Math.round(b*10)
  if (!delta) return '两组持平'
  return (delta>0?'A 高出 ':'B 高出 ')+(Math.abs(delta)/10).toFixed(1)+(unit==='%'?' 个百分点':' 分')
}

export function exploreGroups(rows,anchor,metric,missingOnly=false){
  const base=observe(anchor,metric).value
  const groups=rows.filter(r=>r.id!==anchor.id).map(row=>{
    const {value,detail}=observe(row,metric)
    const delta=value==null || base==null ? null : (Math.round(value*10)-Math.round(base*10))/10
    const missing=metric.coverage && Number.isInteger(row[metric.coverage]) ? row.totalStudents-row[metric.coverage] : null
    return {row,delta,detail,missing}
  })
  const max=Math.max(1,...groups.map(g=>Math.abs(g.delta||0)))
  return groups.filter(g=>!missingOnly || g.missing>0 || g.delta==null)
    .sort((a,b)=>{
      if(a.delta==null) return b.delta==null ? String(a.row.major).localeCompare(String(b.row.major),'zh-CN') : 1
      if(b.delta==null) return -1
      return Math.abs(b.delta)-Math.abs(a.delta) || String(a.row.major).localeCompare(String(b.row.major),'zh-CN')
    })
    .map(g=>({...g,width:Math.abs(g.delta||0)*50/max}))
}

