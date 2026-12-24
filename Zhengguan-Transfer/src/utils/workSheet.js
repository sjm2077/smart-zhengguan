export const templates=['导师跟进单','教务核查表','行政交接单']
export const reviewDate=(entry,role)=>entry.dates?.[role]??entry.due??''
export function workProgress(entries,role){
  let total=0,done=0,undated=0
  for(const entry of entries){
    const tasks=tasksFor(entry,role)
    const count=tasks.filter((_,j)=>entry.done?.[role+'-'+j]).length
    total+=tasks.length
    done+=count
    if(count<tasks.length && !reviewDate(entry,role)) undated++
  }
  return {total,done,undated}
}
export function tasksFor(entry,role){
  if(entry.key.startsWith('sample/')) return [
    '核对'+entry.area+'事项的模拟材料和办理范围',
    entry.actions[role],
    ['记录沟通要点，约定下次跟进','核对处理结果并更新台账','整理交接清单并确认接收回执'][role]
  ]
  if(entry.key.startsWith('coverage/')){
    const area=Number(entry.key.split('/')[1])
    return [
      ['核对最新培养计划和阶段字段','核对快照采集时间与同步范围','确认本组是否进入学位申请阶段'][area],
      [
        ['组会前确认下一培养节点与材料要求','核实课程与科研任务记录，无快照时先补查','确认申请材料及导师审核节点'],
        ['按培养方案复核阶段与年级的对应关系','复核课程、学分和科研快照的统计分母','按申请批次核对应归档人数和实际记录'],
        ['登记培养计划归档批次及经办岗位','记录数据来源、同步批次和复查安排','核对学位材料交接批次与归档回执']
      ][role][area],
      ['约定下次沟通日期','更新后重新统计覆盖人数','整理交接记录，注明已核实范围'][role]
    ]
  }
  const jobs=entry.key.startsWith('jobs/')
  const employment=entry.key.startsWith('assistant/employment/')
  if(jobs) return [
    '逐项打开原公告，确认发布单位、附件、修订和有效期',
    '核对专业目录、学历要求及报名和考试时间',
    ['与学生确认意向，约定下次跟进','核对岗位专业代码与培养专业的对应关系','复核通过后再拟转发通知，记录发布渠道'][role]
  ]
  if(employment) return ['逐项区分待核实、未知和明确未落实','回查最新去向记录及补录情况',
    ['约谈前核对学生当前意向','核对毕业名单与跟踪范围','汇总需补录的去向材料并安排复核'][role]]
  const enrollment=entry.key.startsWith('assistant/enrollment/')
  return [
    enrollment?'核对在读学籍与学位类型':'核对统计范围、记录日期及未覆盖人数',
    [enrollment?'核实指导名单与当前学籍':'对照培养方案核对节点期限，准备组会问题',
    enrollment?'复核学籍变动是否已同步':'核对同阶段培养要求与数据缺项',
    '登记需补齐的材料及负责岗位'][role],
    ['约定复查日期，记录下一次跟进','复核更正后的统计口径与人数','复核汇总数字，整理交接材料'][role]
  ]
}
const reportQueryKeys={
  '/query-results':['grade','major','groupA','groupB','metric','coverage'],
  '/employment-opportunities':['major','compare']
}
export function reportSourceLink(to,origin){
  const allowed=reportQueryKeys[to?.path]
  if(!allowed || typeof origin!=='string' || !/^https?:\/\//.test(origin)) return ''
  const query=new URLSearchParams()
  for(const key of allowed){
    const value=to.query?.[key]
    if(typeof value==='string' && value.length<=160 && !/[\r\n]/.test(value)) query.set(key,value)
  }
  return origin.replace(/\/$/,'')+'/#'+to.path+(query.size?'?'+query.toString():'')
}
export function taskSheet(entries,role){
  const rows=[['演示材料', '序号','来源','汇总','办理事项','办理岗位','计划复查日期','进度','核验与转发提示']]
  entries.forEach((e,i)=>tasksFor(e,role).forEach((task,j)=>{
    const employment=e.key.startsWith('jobs/')
    const pending=employment && e.lines.some(line=>line.includes('待核对'))
    const verification=e.reviewWarning || (employment
      ? pending ? '简报保存时待核对，仅供内部核查，请核对原文，暂不转发' : '简报保存时已核对；公告更新可能撤回核验，办理前请回查系统与原文'
      : '不适用')
    rows.push([templates[role],i+1,e.source,e.title,task,['导师','教务','行政'][role],reviewDate(e,role)||'待安排',e.done?.[role+'-'+j]?'已勾选':'待处理',verification])
  }))
  return '\ufeff'+rows.map(row=>row.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\r\n')
}

export function workDraft(entries,role){
  const lines=[templates[role]+' · 内部讨论稿（演示）']
  let pending=0
  entries.forEach((entry,i)=>{
    const todo=tasksFor(entry,role).filter((_,j)=>!entry.done?.[role+'-'+j])
    pending+=todo.length
    lines.push('',(i+1)+'．'+entry.title, ...entry.lines,entry.note)
    if(entry.reviewWarning) lines.push(entry.reviewWarning)
    else if(entry.key.startsWith('jobs/'))
      lines.push(entry.lines.some(l=>l.includes('待核对'))
        ? '本简报保存时有待核对公告，请先查原文，暂不转发。'
        : '简报保存时为已核对状态；公告更新可能撤回核验，办理前请回查系统与原文。')
    lines.push(...todo.map(t=>'□ '+t),todo.length?'复查日期　'+(reviewDate(entry,role)||'待安排'):'本轮清单已勾选，请复核办理结果。')
  })
  lines.splice(1,0,'汇总 '+entries.length+' 项，尚有 '+pending+' 个待办。')
  return lines.join('\n')
}

// Only explicit drafting commands enter this local workflow. Never infer permissions.
export function draftCommand(text){
  const request=text.normalize('NFKC').replace(/[，,。!\s]/gu,'')
  if(!/简报|工作单|待办清单|跟进单|跟进清单|核查表|核查清单|核对表|复核表|交接单|交接表|交接清单|组会提纲|组会清单/u.test(request)) return null
  // Unrecognised instructions about an internal document stay local for clarification.
  const roles=[/导师|组会|指导老师/u,/教务|教学秘书/u,/行政|办公室/u]
    .flatMap((re,i)=>re.test(request)?[i]:[])
  if(roles.length!==1) return 'clarify'
  const forms=[/跟进单|跟进清单|组会提纲/u,/核查表|核查清单|核对表|复核表/u,/交接单|交接表|交接清单/u]
  if(forms.some((pattern,i)=>i!==roles[0] && pattern.test(request))) return 'clarify'
  const rest=request.replace(/指导老师|教学秘书|教务老师|行政老师|导师|组会|教务|行政|办公室|工作单|待办清单|跟进单|跟进清单|核查表|核查清单|核对表|复核表|交接单|交接表|交接清单|提纲|清单|简报|请|麻烦|帮我|帮忙|帮|给我|为我|用|把|按|基于|根据|将|当前|已有|现有|本次|这份|里的|中的|内容|整理|生成|起草|草拟|拟写|拟|准备|工作|出|做|一份|一个|一下|个|成|为|的|给|要/gu,'')
  return rest ? 'clarify' : roles[0]
}
// Local all-day reminders. Never put report contents, filters or identities in a calendar.
// The dates array survives a refresh of the same brief item, but not a logout.
const calendarIds=new WeakMap()
function eventVersion(entry,role,signature,stamp){
  const owner=entry.dates || entry
  if(!calendarIds.has(owner)) calendarIds.set(owner,new Map())
  const versions=calendarIds.get(owner)
  const prev=versions.get(role)
  if(prev?.signature===signature) return prev
  const uid=prev?.uid || Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('')
  const version={uid,stamp,signature,sequence:prev?prev.sequence+1:0}
  versions.set(role,version)
  return version
}
export function reviewCalendar(entries,role,now=new Date()){
  if(!templates[role]) return ''
  const stamp=now.toISOString().replace(/[-:]/g,'').replace(/\.\d{3}/,'')
  const events=[]
  entries.forEach((e,i)=>{
    const due=reviewDate(e,role)
    if(!/^\d{4}-\d\d-\d\d$/.test(due)) return
    const day=new Date(due+'T00:00:00Z')
    if(!Number.isFinite(day.getTime()) || day.toISOString().slice(0,10)!==due) return
    if(tasksFor(e,role).every((_,j)=>e.done?.[role+'-'+j])) return
    const date=due.replaceAll('-','')
    day.setUTCDate(day.getUTCDate()+1)
    const next=day.toISOString().slice(0,10).replaceAll('-','')
    const version=eventVersion(e,role,date+'/'+i,stamp)
    events.push('BEGIN:VEVENT','UID:'+version.uid+'@zhengguan.local','DTSTAMP:'+version.stamp,
      'SEQUENCE:'+version.sequence,
      'DTSTART;VALUE=DATE:'+date,'DTEND;VALUE=DATE:'+next,'CLASS:PRIVATE','TRANSP:TRANSPARENT',
      'SUMMARY:【演示】复查 · '+templates[role]+' #'+(i+1),
      'DESCRIPTION:模拟数据，仅供内部演练。','END:VEVENT')
  })
  if(!events.length) return ''
  return ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Zhengguan//Review Calendar//ZH',...events,'END:VCALENDAR',''].join('\r\n')
}

