import {REAL_GRADES,REAL_MAJORS} from './graduateCatalog.js'
import {shanghaiDate} from './employmentHub.js'

export const topics={
  enrollment:['在读学生构成','在读学生中，硕士占多少？',['硕士','博士','学位类型待核实'],'仅统计在读学生，硕士含学术型与专业型。'],
  employment:['毕业去向跟踪','跟踪范围落实率怎么算？',['已落实','待跟踪'],'按每人最新年度去向统计，排除在读、学籍异动及无记录者。待跟踪不等于未就业。'],
  training:['在读学生培养快照','在读学生的逾期比例是多少？',['有逾期任务','未见逾期'],'仅计有快照的在读学生，每人取最新快照。逾期不代表延期毕业。']
}
export function validScope({kind,grade,major}){
  return Object.hasOwn(topics,kind) && typeof kind==='string' &&
    (grade===''||REAL_GRADES.includes(grade)) && (major===''||REAL_MAJORS.includes(major))
}
export function assistantBrief(evidence){
  const {summary:s,total,rows}=evidence||{}
  if(!s || !validScope(s) || !Number.isSafeInteger(s.minimum) || s.minimum<1 || !Number.isSafeInteger(total)
    || total<Math.max(2,s.minimum) || !Array.isArray(rows) || !shanghaiDate(s.capturedAt)) return null
  const [title,,labels,note]=topics[s.kind]
  if(rows.length<2 || rows.length>labels.length || rows.some((r,i)=>r.label!==labels[i] ||
    !Number.isSafeInteger(r.count) || r.count<0 || r.count>total ||
    [r.count,total-r.count].some(n=>n>0 && n<Math.max(2,s.minimum))) ||
    rows.reduce((sum,r)=>sum+r.count,0)!==total) return null
  const {kind,grade,major}=s
  return {
    key:['assistant',kind,grade,major].join('/'),title:title+' · '+total+' 人',
    source:'研小智 · 校内统计'+(s.demo?' · 含演示档案':''),
    lines:[(grade||'全部年级')+' · '+(major||'全部专业')+' · 查询于 '+shanghaiDate(s.capturedAt),
      ...rows.map(r=>r.label+'　'+r.count+' / '+total+' 人（'+(100*r.count/total).toFixed(1)+'%）')],
    note,to:{path:'/home',query:{recheck:kind,grade,major}}
  }
}

const fields={
  studentCount:'组内人数',activeCount:'在读人数',graduatedCount:'毕业人数',demoRecordCount:'演示人数',
  snapshotCount:'快照人数',courseAverage:'课程均分',creditCompletionRate:'学分完成率',trainingProgress:'培养进度',
  planCount:'计划人数',overdueStudentCount:'逾期人数',researchOutputCount:'科研成果数',practiceHoursAverage:'平均实践时长',
  researchTaskCompletionRate:'科研任务完成率',destinations:'去向分布'
}
export function previewSummary(plan){
  const groups=plan?.cloudPayload?.groups
  if(plan?.route!=='cloud_eligible'||!plan.payloadDigest||!Array.isArray(groups)||!groups.length) return null
  if(groups.some((g,i)=>!g || g.group!=='G'+(i+1) || !Number.isSafeInteger(g.studentCount) || g.studentCount<1)) return null
  const keys=new Set(groups.flatMap(g=>Object.keys(g).filter(k=>k!=='group')))
  if([...keys].some(k=>!Object.hasOwn(fields,k))) return null
  return {count:groups.length,total:groups.reduce((n,g)=>n+g.studentCount,0),labels:[...keys].map(k=>fields[k])}
}

export function routeSteps(t){
  const a=t.audit
  if(t.error) return ['执行异常','请核对任务状态']
  if(t.preview) return ['校内统计','端侧分流','隐私检查通过','等待确认']
  if(t.cancelled) return ['校内统计','预览已取消','未外发']
  if(!a) return t.executing==='cloud'?['已确认','重新检查','等待结果']:['校内处理']
  if(a.cloudUsed) return ['校内统计','隐私检查','云端辅助','复核后采用']
  if(a.cloudAttempted) return ['校内统计','已请求云端','回退校内结果']
  if(t.evidence) return ['校内取数','本地计算','未外发']
  if(!t.routed) return ['校内处理','未外发']
  return ['校内统计','端侧分流',a.generationModel?'端侧模型建议':'本地规则','未外发']
}
