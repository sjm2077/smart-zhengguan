/* Overview, analytic pages and shared chart bindings. */
function uiClean(value) { return String(value || '').replace(/^X-?/, ''); }
function uiDegree(p) { return uiClean(p.publicDegree); }
const campusColors = ['#19568a','#18847a','#d67934','#788fae','#c5a356','#884b40','#579db2'];
const categoryInks={'全职教师':campusColors[0],'行政人员':campusColors[1],'博士后':campusColors[2]};
const staffTypes = ['全职教师','博士后','行政人员'];
const seasons = [
  ['spring','春','春樱'],['summer','夏','夏荷'],['ginkgo','秋','秋杏'],['winter','冬','冬雪']
];
function selectedSeason(){
  try{
    const saved=localStorage.getItem('campus-season');
    if(seasons.some(([id])=>id===saved)) return saved;
  }catch{ /* Storage may be disabled in a private window. */ }
  return 'spring';
}
let campusSeason=selectedSeason();
function seasonPicker(){
  return `<div class="season-switch" role="group" aria-label="切换校园插画">
    ${seasons.map(([key,label,caption])=>`<button type="button" data-season="${key}" aria-label="${caption}" title="${caption}" aria-pressed="${key===campusSeason}">${label}</button>`).join('')}
  </div>`;
}
function changeSeason(button) {
  if(button.dataset.season===campusSeason) return;
  campusSeason=button.dataset.season;
  const header=button.closest('.campus-banner');
  header.classList.remove('is-turning');
  void header.offsetWidth;
  header.dataset.scene=campusSeason;
  header.classList.add('is-turning');
  header.querySelectorAll('button[data-season]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
  try{localStorage.setItem('campus-season',campusSeason);}catch{}
}
const overviewView = { dimension: 'category', layout: 'ranking', comparison:'number',paired:false,pairField:'category' };

function officialHeader(page) {
  const orgs = Array.from(new Set(personnelData.map(execMajor))).sort((a,b) => a.localeCompare(b,'zh-CN'));
  const date = personnelData.find(p=>p.collectedAt)?.collectedAt;
  const labels = {dashboard:'FACULTY OVERVIEW',structure:'TEAM STRUCTURE',development:'FACULTY DEVELOPMENT',comparison:'ORGANIZATION COMPARISON'};
  return `<header class="campus-banner" data-scene="${page==='dashboard'?campusSeason:page}">
    <div class="campus-title"><h1>${pageTitles[page]}</h1><span>${labels[page]}</span></div>
    <p class="campus-date"><i class="far fa-calendar" aria-hidden="true"></i> ${date ? '名录采集于 '+escapeUI(date) : '学院人员名录'}<button type="button" class="method-link" data-exec-method>统计口径 <i class="far fa-circle-question"></i></button></p>
    ${page==='comparison' && overviewView.paired && orgs.length>1 ? pairControls() : `<form id="execScopeForm" class="campus-actions">
      <input type="hidden" name="status" value="all">
      <label class="org-select"><i class="far fa-building" aria-hidden="true"></i>
        <select aria-label="按机构筛选" name="major">${execOptions(orgs,executiveState.major,'全部机构')}</select>
        <i class="fas fa-chevron-down" aria-hidden="true"></i>
      </label>
      <button type="button" class="btn" id="openShow"><i class="fas fa-play"></i>院情放映</button>
      <button type="button" class="btn btn-outline" data-exec-brief><i class="fas fa-download"></i>导出简报</button>
    </form>`}
    ${page==='dashboard' ? seasonPicker() : ''}
  </header>`;
}

function campusMetrics(people) {
  const orgCount = new Set(people.map(execMajor)).size;
  return '<div class="campus-metrics">'+['人员总量',...staffTypes].map((label,i)=>{
    const group = i ? people.filter(p=>p.staffCategory===label) : people;
    const detail = i ? '占比 <b>'+execPct(group.length,people.length)+'</b>' : '覆盖 <b>'+orgCount+'</b> 个机构';
    return `<button class="campus-metric" data-exec-group="${execGroup(label,group)}" title="查看${label}名单">
      <span>${label}<i class="fas fa-angle-right"></i></span>
      <strong>${group.length}<small>人</small></strong>
      <span class="metric-note">${detail}</span><i class="print-icon" aria-hidden="true"></i>
    </button>`;
  }).join('')+'</div>';
}

function campusTabs(key,options) {
  return '<div class="view-toggle">'+options.map(([value,name,icon])=>
    `<button data-toggle="${key}" value="${value}" aria-pressed="${overviewView[key]===value}" aria-label="${name}" title="${name}">${icon?'<i class="fas fa-'+icon+'"></i>':name}</button>`
  ).join('')+'</div>';
}

function campusRing(people) {
  const byCategory = overviewView.dimension==='category';
  const data = execDistribution(people,byCategory ? p=>p.staffCategory : uiDegree);
  let offset = 0;
  let arcs = '', list = '';
  data.forEach((g,i)=>{
    const id = execGroup(g.name,g.people);
    const color = byCategory ? (categoryInks[g.name]||campusColors[3]) : campusColors[i%campusColors.length];
    const share = g.value/people.length*100;
    const gap = data.length===1 ? 0 : Math.min(.95,share/4);
    arcs += `<circle data-exec-group="${id}" cx="100" cy="100" r="81" stroke="${color}" pathLength="100" stroke-dasharray="${share-gap} ${100-share+gap}" stroke-dashoffset="${-offset-gap/2}"><title>${escapeUI(g.name)} ${g.value} 人</title></circle>`;
    offset += share;
    list += `<button data-exec-group="${id}"><span><i style="background:${color}"></i>${escapeUI(g.name)}</span><strong>${g.value}<small>人</small></strong><em>${execPct(g.value,people.length)}</em></button>`;
  });
  return `<section class="campus-panel">
    <header><h2>队伍构成</h2>${campusTabs('dimension',[['category','人员类别'],['degree','学历层次']])}</header>
    <div class="ring-layout">
      <div class="ring-figure"><svg viewBox="0 0 200 200" aria-hidden="true">${arcs}</svg>
        <button data-exec-group="${execGroup('人员总量',people)}"><strong>${people.length}</strong>总人数</button>
      </div>
      <div class="ring-list">${list}</div>
    </div>
  </section>`;
}

function staffBenchmarks(people,all) {
  const tests=[
    ['全职教师',p=>p.staffCategory==='全职教师'],
    ['博士学历',p=>uiDegree(p)==='博士'],
    ['教授或副教授',p=>['教授','副教授'].includes(uiClean(p.professionalTitle.title))]
  ];
  return tests.map(([name,filter])=>{
    const current=people.filter(filter),total=all.filter(filter);
    const share=people.length?current.length*100/people.length:0;
    const avg=all.length?total.length*100/all.length:0;
    return {name,current,total,share,avg};
  });
}
function orgBenchmarks(people){
  const rows=staffBenchmarks(people,personnelData);
  return `<section class="campus-panel org-panel">
    <header><h2>与全院对照</h2><button class="more-orgs" data-workspace-nav="comparison">机构对照 <i class="fas fa-angle-right"></i></button></header>
    <div class="bench-chart">
      <div class="bench-key"><span>本机构 · ${people.length} 人</span><span>全院 · ${personnelData.length} 人</span></div>
      ${rows.map(r=>`<div class="bench-row">
        <button data-exec-group="${execGroup(executiveState.major+' · '+r.name,r.current)}" title="本机构 ${r.current.length} 人">
          <span>${r.name}</span><b>${execPct(r.current.length,people.length)}</b>
        </button>
        <button data-exec-group="${execGroup('全院 · '+r.name,r.total)}" aria-label="全院${r.name} ${r.total.length} 人">${execPct(r.total.length,personnelData.length)}</button>
        <div><i style="width:${r.share}%"></i><em style="left:${r.avg}%"></em></div>
      </div>`).join('')}
    </div></section>`;
}
function campusOrgs(people) {
  if(executiveState.major && people.length) return orgBenchmarks(people);
  const data = execDistribution(people,execMajor);
  const isRank = overviewView.layout==='ranking';
  data.forEach(g=>{g.group=execGroup(g.name,g.people);});
  const rows = data.map((g,i)=>`<button data-exec-group="${g.group}" title="${escapeUI(g.name)} · ${g.value} 人">
      <span class="rank-num">${String(i+1).padStart(2,'0')}</span><span class="rank-name">${escapeUI(chartOrgLabel(g.name))}</span>
      <span class="rank-track"><i style="width:${100*g.value/data[0].value}%"></i></span><strong>${g.value}<small>人</small></strong>
    </button>`).join('');
  const tree = isRank ? '' : '<div id="campusTree"></div>';
  if (!isRank) executiveCharts.push({id:'campusTree',data,type:'treemap',title:'机构分布'});
  return `<section class="campus-panel org-panel">
    <header><h2>机构分布</h2>${campusTabs('layout',[['ranking','人数排名','list-ol'],['tree','矩形树图','table-cells-large']])}
    <button class="more-orgs" data-workspace-nav="comparison">机构对照 <i class="fas fa-angle-right"></i></button></header>
    ${tree}<div class="rank-list" ${isRank?'':'hidden'}>${rows}</div>
  </section>`;
}

function chartOrgLabel(name) {
  return name==='科社系、当代社会主义研究基地' ? '科社系及基地' : atlasShort(name);
}

// Keep small cells legible on a projector. The full ranking and table stay ungrouped.
function treeData(spec) {
  const groups = spec.data;
  const items = groups.slice(0,4).map(({name,value,group})=>({name,value,group}));
  if(groups.length>4) {
    const rest=groups.slice(4);
    const people=rest.flatMap(d=>d.people);
    items.push({name:rest.length===1 ? rest[0].name : '其他机构',value:people.length,
      group:rest.length===1 ? rest[0].group : execGroup('其他机构',people)});
  }
  return items;
}

function officialOverview(m) {
  const links=[
    ['atlas','人才全景地图','按人员类别、学历或职称查看席位'],
    ['insights','智能院情简报','从当前范围开始提问'],
    ['finder','人才发现','按专业、院校等条件查找']
  ];
  return campusMetrics(m.people)+'<div class="campus-grid">'+campusRing(m.people)+campusOrgs(m.people)+'</div>'+
    '<div class="campus-links">'+links.map(([key,title,desc])=>`
      <button data-overview-link="${key}"><span><strong>${title}</strong>${desc}</span></button>`).join('')+'</div>';
}

function openOverviewLink(page) {
  const org=executiveState.major;
  if(page==='insights'){
    briefAsk((org||'学院')+'队伍有什么特点？');
    return;
  }
  if(page==='finder'){
    Object.assign(discoveryState,{category:'',degree:'',keyword:'',org});
  }
  if(page==='atlas'){
    atlasMode='hall';
    atlasCategory='';
  }
  renderPage(page);
  if(page==='atlas' && org) initAtlas(org);
}

function officialStructure(m) {
  const p=m.people;
  return '<div class="exec-grid">'+
    execChart('学历层次','按最高学历统计人数',execDistribution(p,uiDegree),'donut')+
    execChart('职称梯队','按各职称人数降序排列',execDistribution(p,x=>uiClean(x.professionalTitle.title)),'bar')+
    execChart('人员类别','各类人员在当前范围内的分布',execDistribution(p,x=>x.staffCategory),'rose')+
    execChart('机构布局','矩形面积代表机构人数',execDistribution(p,execMajor),'treemap')+'</div>';
}
// Keep raw workbook rows in the archive, exclude blank or placeholder events from totals.
function recordedEvents(list){
  return list.filter(r=>uiClean(r.name).trim()&&!/^不适用/.test(uiClean(r.name).trim()));
}
const performanceTable = officialDevelopment;
officialDevelopment=function(m) {
  const p=m.people;
  const awards=new Map(p.map(x=>[x,recordedEvents(x.honors)]));
  const training=new Map(p.map(x=>[x,recordedEvents(x.trainings)]));
  const years=Array.from(new Set(p.flatMap(x=>training.get(x).map(t=>uiClean(t.date).slice(0,4))))).filter(y=>/^\d{4}$/.test(y)).sort();
  const trend=years.map(y=>{
    const people=p.filter(x=>training.get(x).some(t=>uiClean(t.date).slice(0,4)===y));
    return {name:y,value:people.length,people};
  });
  const honors=execDistribution(p,x=>awards.get(x).length>2?'3 条及以上':awards.get(x).length?awards.get(x).length+' 条':'无记录');
  const attended=p.filter(x=>training.get(x).length);
  const recognized=p.filter(x=>awards.get(x).length);
  const total=p.reduce((n,x)=>n+training.get(x).length,0);
  const counts=[['参训人员',attended.length,'人',attended],['培训记录',total,'条',attended],['有荣誉记录',recognized.length,'人',recognized],['荣誉记录',p.reduce((n,x)=>n+awards.get(x).length,0),'条',recognized]];
  const strip='<section class="activity-strip">'+counts.map(([label,n,unit,who])=>`<button data-exec-group="${execGroup(label+' · 涉及人员',who)}"><span>${label}</span><strong>${n}</strong> ${unit}</button>`).join('')+'</section>';
  return strip+'<div class="exec-grid">'+execChart('培训参与趋势','每年按参加培训的人数去重统计',trend,'area')+
    execChart('荣誉记录分布','按每人的荣誉条数分组，不计空白和不适用记录',honors,'donut')+'</div>'+
    '<details class="ui-records"><summary>年度绩效明细</summary>'+performanceTable(m)+'</details>';
};
// Both the chart and its detail view are based on the current personnel scope.
const comparisonTable=officialComparison;
function compositionRows(people) {
  const orgs=execDistribution(people,execMajor);
  const max=orgs[0]?.value || 1;
  const normalized=overviewView.comparison==='ratio';
  const legend=execDistribution(people,p=>p.staffCategory);
  const rows=orgs.map(g=>{
    const segments=legend.map(({name})=>{
      const subset=g.people.filter(p=>p.staffCategory===name);
      const n=subset.length;
      const title=escapeUI(g.name+' · '+name+' '+n+' 人，'+execPct(n,g.value));
      return n?`<button data-exec-group="${execGroup(g.name+' · '+name,subset)}" style="--width:${100*n/(normalized?g.value:max)}%;--paint:${categoryInks[name]||campusColors[3]}" title="${title}" aria-label="${title}">${(n/(normalized?g.value:max)>.12)?(normalized?execPct(n,g.value):n):''}</button>`:'';
    }).join('');
    return `<div class="comparison-row"><button data-exec-group="${execGroup(g.name,g.people)}" title="${escapeUI(g.name)}">${escapeUI(chartOrgLabel(g.name))}</button>
      <div>${segments}</div><strong>${g.value} 人</strong></div>`;
  }).join('');
  return `<section class="campus-panel compare-plate"><header><h2>机构人员构成</h2>
    ${new Set(personnelData.map(execMajor)).size>1?'<button class="pair-switch" data-pair-mode="double"><i class="fas fa-code-compare"></i> 双机构对照</button>':''}
    ${campusTabs('comparison',[['number','按人数'],['ratio','按占比']])}</header>
    <div class="compare-legend">${legend.map(g=>`<button data-exec-group="${execGroup(g.name,g.people)}"><i style="background:${categoryInks[g.name]||campusColors[3]}"></i>${escapeUI(g.name)} <b>${g.value}</b></button>`).join('')}<span>点击机构或色块查看名单</span></div>
    ${rows || '<p>当前范围内暂无人员</p>'}</section>`;
}
function pairSelection(){
  const orgs=execDistribution(personnelData,execMajor);
  const a=orgs.find(g=>g.name===executiveState.compareA)||orgs.find(g=>g.name===executiveState.major)||orgs[0];
  const b=orgs.find(g=>g!==a&&g.name===executiveState.compareB)||orgs.find(g=>g!==a);
  return {a,b,orgs};
}
function pairControls(){
  const {a,b,orgs}=pairSelection();
  const select=(key,side,name)=>`<select data-pair="${key}" aria-label="${side}机构">${execOptions(orgs.map(g=>g.name),name)}</select>`;
  return `<div class="pair-controls">${select('compareA','左侧',a.name)}<button type="button" aria-label="交换机构" data-swap-pair><i class="fas fa-right-left"></i></button>${select('compareB','右侧',b.name)}</div>`;
}
function pairGroups(a,b,field) {
  const read={category:x=>x.staffCategory,degree:uiDegree,title:x=>uiClean(x.professionalTitle.title)}[field];
  return execDistribution([...a.people,...b.people],read).map(g=>{
    const left=a.people.filter(p=>(read(p)||'未填写')===g.name);
    const right=b.people.filter(p=>(read(p)||'未填写')===g.name);
    const rateA=100*left.length/a.value,rateB=100*right.length/b.value;
    return {name:g.name,left,right,rateA,rateB,gap:Math.abs(rateA-rateB)};
  });
}
function pairPanel(){
  const {a,b}=pairSelection();
  const rows=pairGroups(a,b,overviewView.pairField);
  const peak=rows.reduce((best,row)=>row.gap>best.gap?row:best);
  const ties=rows.filter(row=>Math.abs(row.gap-peak.gap)<1e-8);
  const label=g=>escapeUI(chartOrgLabel(g.name));
  const title=g=>`<button title="${escapeUI(g.name)}" data-exec-group="${execGroup(g.name,g.people)}">${label(g)} <strong>${g.value}</strong> 人</button>`;
  const bar=(g,r,people,rate)=>`<button ${people.length?'':'disabled'} data-exec-group="${execGroup(g.name+' · '+r.name,people)}" aria-label="${label(g)} ${escapeUI(r.name)} ${people.length} 人，占 ${rate.toFixed(1)}%">
     <span>${people.length} 人 <b>${rate.toFixed(1)}%</b></span><i><em style="width:${rate}%"></em></i></button>`;
  return `<section class="campus-panel compare-plate paired">
    <header><h2>双机构对照</h2><button class="pair-switch" data-pair-mode="single">返回机构列表</button>
    ${campusTabs('pairField',[['category','人员类别'],['degree','学历'],['title','职称']])}</header>
    <div class="pair-titles">${title(a)}<span>组内占比</span>${title(b)}</div>
    ${rows.map(r=>`<div class="pair-line">${bar(a,r,r.left,r.rateA)}<strong>${escapeUI(r.name)}</strong>${bar(b,r,r.right,r.rateB)}</div>`).join('')}
    <div class="pair-note"><i class="fas fa-bookmark"></i>${peak.gap<1e-8?'两个机构各组占比一致。':
      peak.gap<.05?'各组占比差距均小于 0.05 个百分点。':
      ties.length>1?`${ties.map(r=>escapeUI(r.name)).join('、')}的占比均相差 <b>${peak.gap.toFixed(1)}</b> 个百分点。`:
      `${escapeUI(peak.name)}占比差距最大，${label(peak.rateA>peak.rateB?a:b)}高出 <b>${peak.gap.toFixed(1)}</b> 个百分点。`}
      <span>各机构分别计算占比，点击图形查看名单。</span></div></section>`;
}
officialComparison=function(m) {
  if(overviewView.paired && pairSelection().b) return pairPanel();
  return compositionRows(m.people)+'<details class="ui-records"><summary>机构人数明细</summary>'+comparisonTable(m)+'</details>';
};

const defaultChartInit=execChartInit;
execChartInit=function() {
  const charts=executiveCharts;
  executiveCharts=charts.filter(s=>!['donut','treemap','rose','area','bar'].includes(s.type));
  defaultChartInit();
  const custom=charts.filter(s=>!executiveCharts.includes(s));
  executiveCharts=charts;
  custom.forEach(spec=>{
    const el=document.getElementById(spec.id);
    if (!el) return;
    if (typeof echarts==='undefined' || !spec.data.length) {
      if(spec.id==='campusTree'){el.hidden=true;el.nextElementSibling.hidden=false;}
      else el.innerHTML='<p class="empty-state">请展开统计表查看数据</p>';
      return;
    }
    const option={
      color:campusColors, animation:!matchMedia('(prefers-reduced-motion: reduce)').matches,
      tooltip:{trigger:'item',confine:true,renderMode:'richText',formatter:'{b}  {c} 人'}
    };
    const data=spec.data.map(d=>({name:d.name,value:d.value,group:d.group,...(categoryInks[d.name]?{itemStyle:{color:categoryInks[d.name]}}:{})}));
    if(spec.type==='bar') {
      option.grid={left:8,right:46,top:15,bottom:18,containLabel:true};
      option.xAxis={type:'value',minInterval:1,splitLine:{lineStyle:{color:'#e4e9e9',type:'dashed'}}};
      option.yAxis={type:'category',inverse:true,axisTick:{show:false},axisLine:{show:false},axisLabel:{color:'#345066'},data:data.map(d=>d.name)};
      option.series=[{type:'bar',barMaxWidth:16,data,label:{show:true,position:'right',formatter:'{c} 人'},itemStyle:{color:'#205b85',borderRadius:[0,3,3,0]}}];
    } else if (spec.type==='treemap') {
      option.color=['#174f7a','#287e80','#bd6239','#506b93','#997538'];
      option.series=[{type:'treemap',roam:false,nodeClick:false,breadcrumb:{show:false},width:'100%',height:'100%',
        label:{formatter:v=>chartOrgLabel(v.name)+'\n'+v.value+' 人',lineHeight:20,fontSize:13},
        itemStyle:{borderWidth:2,borderColor:'#fff',gapWidth:3,borderRadius:6},data:treeData(spec)}];
    } else if (spec.type==='area') {
      option.tooltip={trigger:'axis',renderMode:'richText'};
      option.grid={left:44,right:30,top:25,bottom:35};
      option.xAxis={type:'category',boundaryGap:false,data:data.map(d=>d.name)};
      option.yAxis={type:'value',minInterval:1};
      option.series=[{type:'line',name:'参与人数',itemStyle:{color:'#18847a'},label:{show:true,position:'top'},smooth:.18,areaStyle:{color:{type:'linear',x:0,y:0,x2:0,y2:1,colorStops:[{offset:0,color:'#198a8266'},{offset:1,color:'#198a8203'}]}},lineStyle:{width:3},symbolSize:9,data}];
    } else {
      const rose=spec.type==='rose';
      option.legend={bottom:0,type:'scroll',icon:'circle'};
      option.series=[{type:'pie',radius:rose?['15%','76%']:['47%','72%'],roseType:rose?'area':undefined,
        center:['50%','44%'],itemStyle:{borderColor:'#fff',borderWidth:3,borderRadius:6},
        label:{formatter:'{b}\n{c} 人',lineHeight:18},labelLine:{length:10,length2:6},data}];
    }
    const chart=createChart(el);
    chart.setOption(option);
    chart.on('click',e=>{if(e.data?.group!=null)execOpenGroup(e.data.group);});
  });
};

renderExecutivePage=function(page) {
  if(!officialData()) return legacyRenderExecutive(page);
  executiveState.status='all';
  executiveCharts=[];
  executiveGroups=[];
  executiveModel={people:execPopulation(false),year:'',today:execToday(),scope:executiveState.major||'全部人员'};
  const pageBody={dashboard:officialOverview,structure:officialStructure,development:officialDevelopment,comparison:officialComparison};
  document.getElementById('contentArea').innerHTML='<div class="executive-view">'+officialHeader(page)+pageBody[page](executiveModel)+'</div>';
  execChartInit();
};

document.addEventListener('change',e=>{
  if(e.target.matches('#execScopeForm.campus-actions select')){
    overviewView.paired=false;
    e.target.form.requestSubmit();
  }
  if(e.target.matches('select[data-pair]')){
    const {a,b}=pairSelection();
    const isLeft=e.target.dataset.pair==='compareA', name=e.target.value;
    executiveState.compareA=isLeft?name:(a.name===name?b.name:a.name);
    executiveState.compareB=isLeft?(b.name===name?a.name:b.name):name;
    renderPage('comparison');
    document.querySelector('[data-pair="'+e.target.dataset.pair+'"]').focus({preventScroll:true});
  }
});
document.addEventListener('click',e=>{
  const switchMode=e.target.closest('[data-pair-mode]');
  if(switchMode){
    overviewView.paired=switchMode.dataset.pairMode==='double';
    if(overviewView.paired && executiveState.major) executiveState.compareA=executiveState.major;
    return renderPage('comparison');
  }
  if(e.target.closest('[data-swap-pair]')){
    const {a,b}=pairSelection();
    executiveState.compareA=b.name;
    executiveState.compareB=a.name;
    renderPage('comparison');
    document.querySelector('[data-swap-pair]').focus({preventScroll:true});
    return;
  }
  const season=e.target.closest('button[data-season]');
  if(season) return changeSeason(season);
  const link=e.target.closest('[data-overview-link]');
  if(link) return openOverviewLink(link.dataset.overviewLink);
  const btn=e.target.closest('.view-toggle button');
  if(!btn || btn.getAttribute('aria-pressed')==='true') return;
  const key=btn.dataset.toggle;
  overviewView[key]=btn.value;
  renderPage(['comparison','pairField'].includes(key)?'comparison':'dashboard');
  document.querySelector('.view-toggle [data-toggle="'+key+'"][aria-pressed="true"]').focus({preventScroll:true});
});
