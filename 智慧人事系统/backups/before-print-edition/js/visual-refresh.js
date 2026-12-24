/* Overview, analytic pages and shared chart bindings. */
function uiClean(value) { return String(value || '').replace(/^X-?/, ''); }
function uiDegree(p) { return uiClean(p.publicDegree); }
const campusColors = ['#336df5','#19b9ae','#ffae4e','#8b79ee','#68a9fb','#ed7992','#6579b6'];
const staffTypes = ['全职教师','博士后','行政人员'];
const overviewView = { dimension: 'category', layout: 'ranking' };

function officialHeader(page) {
  const orgs = Array.from(new Set(personnelData.map(execMajor))).sort((a,b) => a.localeCompare(b,'zh-CN'));
  const date = personnelData.find(p=>p.collectedAt)?.collectedAt;
  const labels = {dashboard:'FACULTY OVERVIEW',structure:'TEAM STRUCTURE',development:'FACULTY DEVELOPMENT',comparison:'ORGANIZATION COMPARISON'};
  return `<header class="campus-banner">
    <div class="campus-title"><h1>${pageTitles[page]}</h1><span>${labels[page]}</span></div>
    <p class="campus-date"><i class="far fa-calendar" aria-hidden="true"></i> ${date ? '名录采集于 '+escapeUI(date) : '学院人员名录'}</p>
    <form id="execScopeForm" class="campus-actions">
      <input type="hidden" name="status" value="all">
      <label class="org-select"><i class="far fa-building" aria-hidden="true"></i>
        <select aria-label="按机构筛选" name="major">${execOptions(orgs,executiveState.major,'全部机构')}</select>
        <i class="fas fa-chevron-down" aria-hidden="true"></i>
      </label>
      <button type="button" class="btn btn-outline" data-exec-method><i class="far fa-circle-question"></i>统计口径</button>
      <button type="button" class="btn" data-exec-brief><i class="fas fa-download"></i>导出院情简报</button>
    </form>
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
      <span class="metric-note">${detail}</span><i class="glass-icon" aria-hidden="true"></i>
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
    const color = byCategory ? ({'全职教师':campusColors[0],'行政人员':campusColors[1],'博士后':campusColors[2]}[g.name]||campusColors[3]) : campusColors[i%campusColors.length];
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

function campusOrgs(people) {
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
  const links = [['atlas','人才全景地图','浏览机构与成员','diagram-project'],['insights','智能院情简报','按主题生成队伍简报','wand-magic-sparkles'],['finder','人才发现','按专业、院校等条件查找','compass']];
  return campusMetrics(m.people)+'<div class="campus-grid">'+campusRing(m.people)+campusOrgs(m.people)+'</div>'+
    '<div class="campus-links">'+links.map(([key,title,desc,icon])=>`
      <button data-workspace-nav="${key}"><i class="fas fa-${icon}"></i><span><strong>${title}</strong>${desc}</span><i class="fas fa-arrow-right"></i></button>`).join('')+'</div>';
}

function officialStructure(m) {
  const p=m.people;
  return '<div class="exec-grid">'+
    execChart('学历层次','按最高学历统计人数',execDistribution(p,uiDegree),'donut')+
    execChart('职称梯队','按各职称人数降序排列',execDistribution(p,x=>uiClean(x.professionalTitle.title)),'bar')+
    execChart('人员类别','各类人员在当前范围内的分布',execDistribution(p,x=>x.staffCategory),'rose')+
    execChart('机构布局','矩形面积代表机构人数',execDistribution(p,execMajor),'treemap')+'</div>';
}
const performanceTable = officialDevelopment;
officialDevelopment=function(m) {
  const p=m.people;
  const years=Array.from(new Set(p.flatMap(x=>x.trainings.map(t=>uiClean(t.date).slice(0,4))))).filter(y=>/^\d{4}$/.test(y)).sort();
  const trend=years.map(y=>{
    const people=p.filter(x=>x.trainings.some(t=>uiClean(t.date).slice(0,4)===y));
    return {name:y,value:people.length,people};
  });
  const honors=execDistribution(p,x=>x.honors.length>2?'3 条及以上':x.honors.length+' 条');
  return '<div class="exec-grid">'+execChart('培训参与趋势','每年按参加培训的人数去重统计',trend,'area')+
    execChart('荣誉记录分布','按每人获得的荣誉数量分组',honors,'donut')+'</div>'+
    '<details class="ui-records"><summary>年度绩效明细</summary>'+performanceTable(m)+'</details>';
};
const comparisonTable=officialComparison;
officialComparison=function(m) {
  return execChart('机构规模对照','选择机构查看人员名单',execDistribution(m.people,execMajor),'bar')+comparisonTable(m);
};

const defaultChartInit=execChartInit;
execChartInit=function() {
  const charts=executiveCharts;
  executiveCharts=charts.filter(s=>!['donut','treemap','rose','area'].includes(s.type));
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
    const data=spec.data.map(d=>({name:d.name,value:d.value,group:d.group}));
    if (spec.type==='treemap') {
      option.color=['#2861db','#5579a8','#118783','#6357c7','#197cb7'];
      option.series=[{type:'treemap',roam:false,nodeClick:false,breadcrumb:{show:false},width:'100%',height:'100%',
        label:{formatter:v=>chartOrgLabel(v.name)+'\n'+v.value+' 人',lineHeight:20,fontSize:13},
        itemStyle:{borderWidth:2,borderColor:'#fff',gapWidth:3,borderRadius:6},data:treeData(spec)}];
    } else if (spec.type==='area') {
      option.tooltip={trigger:'axis',renderMode:'richText'};
      option.grid={left:44,right:30,top:25,bottom:35};
      option.xAxis={type:'category',boundaryGap:false,data:data.map(d=>d.name)};
      option.yAxis={type:'value',minInterval:1};
      option.series=[{type:'line',name:'参与人数',smooth:.25,areaStyle:{color:{type:'linear',x:0,y:0,x2:0,y2:1,colorStops:[{offset:0,color:'#4b91ff88'},{offset:1,color:'#4b91ff02'}]}},lineStyle:{width:3},symbolSize:9,data}];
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
  if(e.target.matches('#execScopeForm.campus-actions select')) e.target.form.requestSubmit();
});
document.addEventListener('click',e=>{
  const btn=e.target.closest('.view-toggle button');
  if(!btn || btn.getAttribute('aria-pressed')==='true') return;
  const key=btn.dataset.toggle;
  overviewView[key]=btn.value;
  renderPage('dashboard');
  document.querySelector('.view-toggle [data-toggle="'+key+'"][aria-pressed="true"]').focus({preventScroll:true});
});
