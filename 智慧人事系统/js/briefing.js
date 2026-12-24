/* Local questions over the loaded roster. Results, lists and exports share one model. */
const briefFields = {
  category: {name:'人员类别', read:p=>p.staffCategory},
  degree: {name:'学历', read:uiDegree},
  title: {name:'职称', read:p=>uiClean(p.professionalTitle?.title)},
  org: {name:'机构', read:execMajor}
};
const briefHistory = [];
let briefCurrent;
function briefParse(question, previous) {
  let q = question.replace(/\s+/g,'');
  const continuation = /^(其中|这些人|他们|这批人|那|再看|只看|这群人)|呢[?？]?$/.test(q);
  const scope = continuation && previous ? {...previous} : {};
  if (/^(全院|整个学院)/.test(q)) for (const k of Object.keys(scope)) delete scope[k];
  const orgs = [];
  const names = [...new Set(personnelData.map(execMajor).filter(Boolean))];
  const aliases = names.flatMap(name=>[name,atlasShort(name),name.startsWith('科社系、')?'科社系':'']
    .filter(Boolean).map(s=>[s.replace(/\s+/g,''),name])).sort((a,b)=>b[0].length-a[0].length);
  // Longest match first so combined office names do not also select their shorter components.
  for (const [alias,name] of aliases) {
    if (!q.includes(alias)) continue;
    if (!orgs.includes(name)) orgs.push(name);
    q=q.replaceAll(alias,'#');
  }
  orgs.sort((a,b)=>question.indexOf(a)-question.indexOf(b));
  if (orgs.length) scope.org=orgs;
  if (orgs.length>2) return {error:'一次可以对比两个机构。请保留两个机构名称，或直接问各机构的排名。'};
  const rank = /哪个机构|哪个系|哪些机构|各系|各机构|各部门|哪个部门|机构分布|机构排名|集中在哪|分布在哪|哪几个系|哪所机构|哪个单位|哪些部门|各个系|各个机构|机构最多|多少个?机构|最多的机构|最多的系|哪些系|哪一个系/.test(q);
  if (rank) delete scope.org;
  const performance = /绩效|教学得分|科研得分|服务得分/.test(q);
  const acrossSchool = /占(?:全院|学院|全校)/.test(q);
  const years = [...new Set(q.match(/(?:19|20)\d{2}/g)||[])].sort();
  const wantRatio = /占|比例|比重|百分比/.test(q);
  const field = /职称|梯队/.test(q)?'title':/学历|学位/.test(q)?'degree':'category';
  let measure;
  const patterns = {
    category:/全职教师|专任教师|博士后|行政人员|行政岗|教师|老师|行政/g,
    degree:/博士|硕士|本科|专科/g,
    title:/副教授|教授|讲师|助教|助理研究员|副研究员|研究员/g
  };
  const labels = {专任教师:'全职教师',老师:'全职教师',教师:'全职教师',行政岗:'行政人员',行政:'行政人员'};
  for (const [key,re] of Object.entries(patterns)) {
    const values=[...new Set((q.match(re)||[]).map(x=>labels[x]||x))];
    if(values.length>1) return {error:'同一维度请先选择一项。也可以直接问“人员类别构成”“学历结构”或“职称分布”。'};
    if(values.length) {scope[key]=values[0]; measure=key;}
    q=q.replace(re,'');
  }
  const distribution = /结构|构成|梯队|分布|学历|学位|职称|人员类别/.test(q);
  if(distribution && !rank && !scope[field]) measure=undefined;
  const remainder = q.replace(/哪个系|各系|哪几个系|系所|院系|各部门|哪个部门|哪个单位|哪些部门|各个系|哪些系|最多的系|哪一个系/g,'');
  if (/系|中心|办公室|研究院|学院办|学院楼|大学|团队|基地|部门|教研室/.test(remainder))
    return {error:'没有识别到完整的机构名称。请从机构列表中选择，或使用名录里的全称。'};
  if (/预测|明年|未来|年龄|岁|男|女|性别|退休|入职|薪|工资|电话|手机|身份|住址|考核|优秀|论文|成果|荣誉|培训|晋升|经费|招生|招聘|为什么|原因|排除|除去|不含|以外|非全|不是|以下|以上|正高|副高|高级|青年|最少|最低|最好|最差|学生|研究生|项目|邮箱|合同|兼职|籍贯|民族|受聘|海外|留学|海归|缺口|在读|党员|不包括|缺少|全校/.test(q) || /本科生|博士生|硕士生/.test(question.replace(/本科生教务办公室/g,''))
      || (!performance && (years.length || /趋势|去年|今年|近年|变化|增长|相比去年/.test(q)))
      || (!rank && !performance && !distribution && !measure && !orgs.length && !/概况|规模|多少人|人数|队伍|总览|多少名|特点|多少位|有几人|教职工/.test(q)))
    return {error:'这个问题超出了当前的本地分析范围。可以查询人员数量、机构对比、学历与职称构成，或按年份查看绩效均分。'};
  if(performance && (rank || scope.org?.length===2 || /最好|最高|排名|去年|今年/.test(q)))
    return {error:'绩效支持单个范围的年度均分。请指定一个机构或全院，并使用具体年份。'};
  if(wantRatio && !measure && !distribution && !scope.org && !rank)
    return {error:'请指定要计算占比的人员，例如“全院博士后占比多少？”'};
  return {scope,measure,field,rank,performance,years,wantRatio,acrossSchool};
}
function briefSubset(scope) {
  return personnelData.filter(p=>Object.entries(scope).every(([k,v])=>k==='org'
    ?v.includes(execMajor(p)):briefFields[k].read(p)===v));
}
function briefScope(scope) {
  return [scope.org?.join('、')||'全院',scope.category,scope.degree,scope.title].filter(Boolean).join(' · ');
}
function briefDelta(a,b,unit='个百分点') {
  const d=Number((a-b).toFixed(unit==='分'?2:1));
  return d===0?'持平':(d>0?'高 ':'低 ')+Math.abs(d)+' '+unit;
}
function briefRow(name,people,base) {
  return {name,people,amount:people.length+' 人',detail:execPct(people.length,base),
    value:base?people.length/base:0};
}

function briefTrend(result, parsed, question) {
  const {scope,years}=parsed;
  const metric = /教学/.test(question)?'teaching':/科研/.test(question)?'research':/服务/.test(question)?'service':'total';
  const label = {teaching:'教学',research:'科研',service:'服务',total:'绩效总分'}[metric];
  const annual=new Map();
  let demo=false;
  for(const p of result.people){
    for(const entry of p.performanceHistory||p.demoPerformance||[]){
      const y=uiClean(entry.year);
      const raw=entry[metric], text=uiClean(String(raw??'')).trim();
      if(!/^\d{4}$/.test(y)||!text||!Number.isFinite(Number(text))) continue;
      if(/^X/.test(entry.year)||/^X/.test(raw)) demo=true;
      if(!annual.has(y)) annual.set(y,new Map());
      const map=annual.get(y);
      if(!map.has(p)) map.set(p,new Set());
      map.get(p).add(Number(text));
    }
  }
  const available=[...annual.keys()].sort();
  if(years.some(y=>!annual.has(y)) || !available.length)
    return {error:'当前范围没有所选年度的完整记录。'+(available.length?'有记录的年份为 '+available.join('、')+'。':'请换一个范围试试。')};
  let selected=years.length===1?years:years.length===2?available.filter(y=>y>=years[0]&&y<=years[1]):years.length?years:available;
  const span=question.match(/近([一二三四五六七八九十]|\d+)年/);
  if(span){
    const n=Number(span[1])||'零一二三四五六七八九十'.indexOf(span[1]);
    selected=selected.filter(y=>Number(y)>Number(selected.at(-1))-n);
  }
  const rows=selected.map(y=>{
    const clean=[...annual.get(y)].filter(([,scores])=>scores.size===1);
    const people=clean.map(([p])=>p);
    const value=people.length?clean.reduce((sum,[,s])=>sum+[...s][0],0)/people.length:null;
    return {name:y+' 年',people,value,amount:value===null?'暂无':value.toFixed(2)+' 分',detail:people.length+' 人'};
  });
  const a=rows[0], b=rows.at(-1);
  if(!a||a.value===null||b.value===null) return {error:'所选年份缺少一致的有效分数，请核对绩效记录或更换年份。'};
  result.rows=rows;
  result.title=b.name+'，'+label+'均值为 '+b.amount;
  result.text=(rows.length>1?'比 '+a.name+briefDelta(b.value,a.value,'分')+'。':'')+
    b.name+'有 '+b.people.length+' 人参与统计，覆盖所选人员的 '+execPct(b.people.length,result.people.length)+'。';
  const prior=rows.at(-2);
  if(rows.length>2 && prior.value!==null){
    const change=b.value-prior.value;
    const turn=(prior.value-a.value)*change<0;
    result.text+='与 '+prior.name+'相比，均分'+(Math.abs(change)<0.005?'持平':(turn?(change>0?'回升':'回落'):(change>0?'上升':'下降'))+' '+Math.abs(change).toFixed(2)+' 分')+'。';
  }
  result.people=b.people;
  result.subject=b.name+'计分人员';
  result.chart=label+'年度均值'+(demo?' · 演示数据':'');
  result.note='每人每年只计一次，缺失和分数冲突的记录不计入均值。各年统计人员可能不同。';
  result.next=['教学得分趋势','科研得分趋势','服务得分趋势'].filter(t=>!t.startsWith(label)).map(s=>'其中'+s);
  return result;
}

function briefAnalyze(question, previous, parsed=briefParse(question,previous)) {
  if(!personnelData.length) return {error:'当前没有可分析的人员记录。'};
  if(parsed.error) return parsed;
  const {scope,field,measure,rank,wantRatio,acrossSchool}=parsed;
  const people=briefSubset(scope);
  const baseScope={...scope};
  if(measure) delete baseScope[measure];
  const base=briefSubset(baseScope);
  const result={scope,people,subject:briefScope(scope),note:'按当前名录统计，百分比四舍五入至小数点后一位。',next:[]};
  const label=scope[measure]||'人员';
  if(parsed.performance) return briefTrend(result,parsed,question);
  if(scope.org?.length===2){
    const rows=scope.org.map(org=>{
      const all=briefSubset({...baseScope,org:[org]});
      const selected=people.filter(p=>execMajor(p)===org);
      const row=briefRow(org,selected,all.length);
      row.base=all.length;
      if(!measure) {
        row.detail=execPct(selected.length,personnelData.length);
        row.value=selected.length/personnelData.length;
      }
      return row;
    });
    const [a,b]=rows;
    if(measure && rows.some(r=>!r.base)) return {error:'其中一个机构没有符合基础条件的人员，无法对比占比。请放宽人员范围。'};
    const gap=a.people.length-b.people.length;
    result.title=wantRatio&&measure?a.name+'与'+b.name+'相比，'+label+'占比'+briefDelta(a.value*100,b.value*100)
      :gap===0?'两机构'+label+'数量相同':(gap>0?a.name:b.name)+'比'+(gap>0?b.name:a.name)+'多 '+Math.abs(gap)+' 名'+label;
    result.text=rows.map(r=>measure?r.name+'的 '+r.base+' 人中有 '+r.amount+'符合条件，占 '+r.detail:r.name+'有 '+r.amount).join('；')+'。';
    if(measure && !wantRatio) result.text+='两者占比相差 '+Math.abs(a.value*100-b.value*100).toFixed(1)+' 个百分点。';
    if(!measure) {
      const differences=execDistribution(people,briefFields[field].read).map(g=>{
        const rates=rows.map(r=>100*r.people.filter(p=>briefFields[field].read(p)===g.name).length/r.people.length);
        return {name:g.name,rates,diff:Math.abs(rates[0]-rates[1])};
      }).sort((x,y)=>y.diff-x.diff);
      if(a.people.length&&b.people.length&&differences[0]?.diff>0){
        const {name,rates}=differences[0];
        result.text+=name+'占比差距最大，分别为 '+rates.map(r=>r.toFixed(1)+'%').join(' 和 ')+'。';
      }
    }
    result.rows=rows;
    result.chart=measure?label+'占各自范围的比例':'人数及占全院比例';
    result.next=scope.org.map(org=>org+'的职称结构如何？');
    return result;
  }
  if(!people.length && !measure) return {error:'没有符合条件的人员。可以换一个机构或减少筛选条件。'};
  if(rank) {
    const ratio=wantRatio&&measure&&!acrossSchool;
    const rows=execDistribution(ratio?base:people,execMajor).map(g=>{
      const members=ratio?g.people.filter(p=>briefFields[measure].read(p)===label):g.people;
      return briefRow(g.name,members,ratio?g.value:people.length);
    }).sort((a,b)=>b.value-a.value);
    if(!rows.length||!people.length) return {error:'当前筛选没有匹配到人员，无法进行机构排名。'};
    const winners=rows.filter(r=>r.value===rows[0].value);
    const top=rows[0];
    result.title=winners.length>1?(winners.length===2?winners.map(r=>r.name).join('和'):winners.length+' 个机构')+'并列第一，'+(ratio?'占比均为 '+top.detail:'各有 '+top.amount)
      :top.name+'的'+label+(ratio?'占比最高，达 '+top.detail:'最多，共 '+top.amount);
    result.text=people.length+' 人分布在 '+new Set(people.map(execMajor)).size+' 个机构。';
    if(winners.length>2) result.text+='并列机构包括'+winners.slice(0,3).map(r=>r.name).join('、')+'等。';
    if(winners.length===1) result.text+=
      ratio?'该机构共有 '+top.amount+'符合条件。':top.name+'占所选 '+people.length+' 人的 '+top.detail+'。';
    if(!ratio && rows.length>3) result.text+='人数前三的机构合计占 '+execPct(rows.slice(0,3).reduce((s,r)=>s+r.people.length,0),people.length)+'。';
    if(ratio) result.note='按各机构内的占比排序。人数少的机构占比容易波动，请结合人数解读。';
    result.chart=ratio?label+'占各机构人员的比例':'各机构人数与构成比';
    result.rows=rows;
    result.people=winners.flatMap(r=>r.people);
    result.subject=winners.length>1?'并列第一的机构':top.name;
    if(winners.length===1) result.scope={...scope,org:[top.name]};
    result.next=[top.name+'的学历结构如何？',...(rows.length>1?[top.name+'和'+rows[1].name+'对比']:[])];
    return result;
  }
  const dimension=measure?(measure==='degree'?'title':'degree'):field;
  const groups=execDistribution(people,briefFields[dimension].read);
  result.chart=briefFields[dimension].name+'构成';
  result.rows=groups.map(g=>briefRow(g.name,g.people,people.length));
  if(measure) {
    if(!base.length) return {error:'当前范围没有符合基础条件的人员，无法计算占比。'};
    result.title=label+'共 '+people.length+' 人，占 '+execPct(people.length,base.length);
    result.text='统计范围为'+briefScope(baseScope)+'，共 '+base.length+' 人。';
    if(scope.org){
      const school={...baseScope};delete school.org;
      const all=briefSubset(school), part=briefSubset({...school,[measure]:label});
      if(acrossSchool){
        const denominator=question.includes('占全院总人数')?personnelData:part;
        if(!denominator.length) return {error:'全院没有符合条件的人员，无法计算占比。'};
        result.title=label+'共 '+people.length+' 人，占 '+execPct(people.length,denominator.length);
        result.text='分母为'+(denominator===personnelData?'全院人员':briefScope({...school,[measure]:label}))+'，共 '+denominator.length+' 人。';
      } else result.text+='全院同口径占比为 '+execPct(part.length,all.length)+'，该机构与全院相比'+briefDelta(100*people.length/base.length,100*part.length/all.length)+'。';
    } else if(people.length){
      const orgs=execDistribution(people,execMajor);
      result.text+='分布在 '+orgs.length+' 个机构，'+orgs[0].name+'有 '+orgs[0].value+' 人。';
    }
    if(!people.length) result.chart='没有符合条件的人员';
  } else {
    const top=groups[0], tied=groups.filter(g=>g.value===top.value);
    result.title=people.length+' 人中，'+(tied.length>1?tied.length+' 类人员并列最多':top.name+'占 '+execPct(top.value,people.length));
    if(scope.org && wantRatio) result.title=scope.org[0]+'共 '+people.length+' 人，占全院 '+execPct(people.length,personnelData.length);
    result.text=groups.slice(0,3).map(g=>g.name+' '+g.value+' 人').join('，')+'。';
    if(scope.org) {
      const same={...scope};delete same.org;
      const all=briefSubset(same), n=all.filter(p=>briefFields[dimension].read(p)===top.name).length;
      result.text+=top.name+'占比与全院同口径相比'+briefDelta(100*top.value/people.length,100*n/all.length)+'。';
    } else if(dimension==='degree' && !scope.category){
      const teachers=people.filter(p=>p.staffCategory==='全职教师');
      const doctors=teachers.filter(p=>uiDegree(p)==='博士').length;
      if(teachers.length) result.text+='其中，全职教师 '+teachers.length+' 人，具有博士学历的有 '+doctors+' 人，占全职教师的 '+execPct(doctors,teachers.length)+'。';
    } else if(dimension==='title'){
      const faculty=people.filter(p=>['教授','副教授'].includes(briefFields.title.read(p)));
      if(faculty.length) result.text+='教授和副教授合计 '+faculty.length+' 人，占所选人员的 '+execPct(faculty.length,people.length)+'。';
    } else {
      const orgs=execDistribution(people,execMajor), sum=orgs.slice(0,3).reduce((n,g)=>n+g.value,0);
      if(orgs.length>3) result.text+='人数最多的三个机构集中了 '+sum+' 人，占 '+execPct(sum,people.length)+'。';
    }
  }
  result.next=[!scope.degree&&dimension!=='degree'?'其中博士占比多少？':'',!scope.title&&dimension!=='title'?'其中职称结构如何？':'',
    !scope.category?'其中全职教师有多少人？':'',!scope.org?'其中哪个机构人员最多？':'','其中绩效趋势如何？'].filter(Boolean).slice(0,3);
  return result;
}

function briefExport(model) {
  return ['学院人才队伍简报',execToday(),model.question,briefScope(model.filter),
    model.title,model.text,'',model.chart,...model.rows.map(r=>[r.name,r.amount,r.detail].join('    ')),
    '',model.note].join('\n');
}
function briefFullReport(){
  const sections=['学院队伍有什么特点？','哪个机构人员最多？','学历结构如何？',
    '全职教师的职称结构如何？','博士后分布在哪些机构？','近五年绩效趋势如何？'];
  return ['学院人才队伍综合简报',execToday(),...sections.map((q,i)=>{
    const m=briefBuild(q);
    const heading=(i+1)+'．'+q;
    return m.error?heading+'\n'+m.error:[heading,m.title,m.text,m.chart,
      ...m.rows.map(r=>[r.name,r.amount,r.detail].join('    ')),m.note].join('\n');
  })].join('\n\n');
}
function briefAsk(question, previous) {
  const clean=question.trim();
  if(!clean) return;
  if(briefCurrent?.question && !briefCurrent.error) {
    briefHistory.unshift(briefCurrent);
    briefHistory.length=Math.min(8,briefHistory.length);
  }
  discoveryState.question=clean;
  briefCurrent=briefBuild(clean,previous);
  renderPage('insights');
  document.getElementById('contentArea').scrollTop=0;
}
function briefBuild(question,previous) {
  const parsed=briefParse(question,previous);
  const model=briefAnalyze(question,previous,parsed);
  return {...model,question,filter:parsed.scope||{},previous};
}
function briefButton(q,label=q,active=false) {
  return `<button class="insight-prompt" aria-pressed="${active}" data-insight-question="${escapeUI(q)}">${escapeUI(label)}<i class="fas fa-angle-right"></i></button>`;
}
function briefView(m) {
  if(m.error) return `<article class="card brief-error" role="status"><h2>换个范围试试</h2><p>${escapeUI(m.error)}</p>
    ${briefButton('全职教师中博士占比多少？')}${briefButton('哪个机构人员最多？')}</article>`;
  const max=Math.max(...m.rows.map(r=>r.value),0.01);
  const items=m.rows.map((r,i)=>`<button class="brief-row" data-exec-group="${execGroup(r.name,r.people)}" ${r.people.length?'':'disabled'}>
    <span>${escapeUI(r.name)}</span><i><em style="width:${Math.max(0,100*r.value/max)}%;--brief-ink:${categoryInks[r.name]||campusColors[i%campusColors.length]}"></em></i>
    <strong>${escapeUI(r.amount)}</strong><small>${escapeUI(r.detail)}</small></button>`);
  return `<article class="insight-answer" aria-live="polite">
      <span><i class="fas fa-wand-magic-sparkles"></i> ${escapeUI(briefScope(m.filter))} &nbsp; / &nbsp; ${escapeUI(m.question)}</span>
      <h2>${escapeUI(m.title)}</h2><p>${escapeUI(m.text)}</p>
      ${m.people.length?`<button data-exec-group="${execGroup(m.subject,m.people)}">查看 ${m.people.length} 人的名单 <i class="fas fa-arrow-right"></i></button>`:''}
    </article>
    <article class="card insight-composition">
      <div class="exec-card-title"><h2>${escapeUI(m.chart)}</h2><span>点击查看名单</span></div>
      ${items.slice(0,5).join('')}
      ${items.length>5?`<details><summary>展开其余 ${items.length-5} 项</summary>${items.slice(5).join('')}</details>`:''}
      <p class="brief-note">${escapeUI(m.note)}</p>
    </article>
    <section class="brief-next"><b>继续追问</b>${m.next.map(q=>briefButton(q)).join('')}</section>`;
}
function discoveryInsights() {
  const q=discoveryState.question;
  if(briefCurrent?.question!==q) briefCurrent=briefBuild(q);
  const m=briefCurrent;
  const orgs=execDistribution(personnelData,execMajor).map(g=>g.name);
  const examples=[
    ['学院队伍有什么特点？','队伍概览'],
    ['哪个机构人员最多？','机构集中度'],
    ['学历结构如何？','学历构成'],
    ['全职教师的职称结构如何？','教师职称梯队'],
    ['博士后分布在哪些机构？','博士后分布'],
    ['近五年绩效趋势如何？','年度绩效趋势']
  ];
  if(orgs.length>1) examples.splice(2,0,[orgs[0]+'和'+orgs[1]+'的全职教师占比对比','两大机构对比']);
  return discoveryHead('智能院情简报','FACULTY BRIEFING','按机构、人员类别、学历或职称提问，也可以用“其中”继续追问。')+
    `<form id="briefAsk" class="brief-ask">
      <i class="fas fa-wand-magic-sparkles"></i>
      <input name="question" aria-label="输入院情问题" maxlength="120" required autocomplete="off" placeholder="试着问问：${escapeUI(orgs[0]||'全院')}的全职教师中，博士占比多少？" value="${m.error?escapeUI(q):''}">
      <select aria-label="插入机构名称" id="briefOrg">${execOptions(orgs,'','插入机构')}</select>
      <button class="btn"><i class="fas fa-arrow-up"></i> 提问</button>
    </form>
    <div class="insight-layout briefing">
      <aside class="card">
        <h2>常用分析</h2>
        ${examples.map(([question,label])=>briefButton(question,label,q===question)).join('')}
        <div class="brief-tools">
        <button id="briefBack" ${briefHistory.length?'':'disabled'}><i class="fas fa-arrow-left"></i> 上一问</button>
        <button id="downloadInsights" ${m.error?'disabled':''}><i class="fas fa-download"></i> 导出本页</button>
        </div><button id="briefFull" class="btn btn-outline brief-all"><i class="fas fa-file-lines"></i> 下载全院综合简报</button>
        <p class="brief-note">本地分析 · 数据来自当前工作簿</p>
      </aside>
      <section>${briefView(m)}</section>
    </div>`;
}
document.addEventListener('submit',e=>{
  if(e.target.id!=='briefAsk')return;
  e.preventDefault();
  briefAsk(e.target.elements.question.value,briefCurrent?.scope||briefCurrent?.previous);
});
document.addEventListener('change',e=>{
  if(e.target.id!=='briefOrg'||!e.target.value)return;
  const input=e.target.form.elements.question;
  input.setRangeText(e.target.value,input.selectionStart,input.selectionEnd,'end');
  e.target.value='';
  input.focus();
});
document.addEventListener('click',e=>{
  const prompt=e.target.closest('[data-insight-question]');
  if(prompt) briefAsk(prompt.dataset.insightQuestion,briefCurrent?.scope);
  if(e.target.closest('#briefBack') && briefHistory.length){
    briefCurrent=briefHistory.shift();
    discoveryState.question=briefCurrent.question;
    renderPage('insights');
    document.getElementById('contentArea').scrollTop=0;
  }
  const full=e.target.closest('#briefFull');
  if(full || (e.target.closest('#downloadInsights') && briefCurrent && !briefCurrent.error)){
    const url=URL.createObjectURL(new Blob(['\ufeff'+(full?briefFullReport():briefExport(briefCurrent))],{type:'text/plain;charset=utf-8'}));
    const a=document.createElement('a');
    a.href=url;
    a.download=(full?'全院综合简报-':'院情简报-')+execToday()+'.txt';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
});

