var workspaceFilter = { keyword: '', status: '', department: '', quality: '' };
var currentTableResult = null;
function escapeUI(value) { return String(value == null ? '' : value).replace(/[&<>"']/g, function(c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
function personDepartment(p) { return p.department || p.partyPosition.dept || p.partyBranch || ''; }
function missingContact(p) { return !p.contact.phone || !p.contact.email; }
function workspaceMatches(row) {
  var p = findPersonById(row[0]);
  if (!p) return false;
  var f = workspaceFilter;
  var status=p.fieldPolicy==='column-uniform'?(p.statusLabel==='X-在职'?'active':/X-(离休|退休)/.test(p.statusLabel)?'retired':'unknown'):(p.retireInfo.isRetired === null ? 'unknown' : p.retireInfo.isRetired ? 'retired' : 'active');
  if (f.status && status !== f.status) return false;
  if (f.department && personDepartment(p) !== f.department) return false;
  if (f.quality === 'contact' && !missingContact(p)) return false;
  var haystack = row.concat([p.name,p.id,p.contact.phone,p.contact.email,p.professionalTitle.title,personDepartment(p),p.educationList.map(function(e){return e.degree+' '+e.major;}).join(' ')]).join(' ').toLowerCase();
  return f.keyword.trim().toLowerCase().split(/\s+/).every(function(k){return haystack.indexOf(k)!==-1;});
}
function renderWorkspaceTable(columns, sourceRows) {
  var rows = sourceRows.filter(workspaceMatches).slice();
  if (tableSortState.col >= 0) {
    var col = tableSortState.col;
    rows.sort(function(a,b){return String(a[col] == null ? '' : a[col]).localeCompare(String(b[col] == null ? '' : b[col]),'zh-CN',{numeric:true})*tableSortState.dir;});
  }
  tablePageState.page = Math.max(1,Math.min(tablePageState.page,Math.ceil(rows.length/tablePageState.pageSize)||1));
  currentTableResult = {page:currentPage,columns:columns,rows:rows};
  var departments = Array.from(new Set(personnelData.map(personDepartment).filter(Boolean))).sort();
  var start = (tablePageState.page-1)*tablePageState.pageSize;
  var filtered = Object.values(workspaceFilter).some(Boolean);
  var html = '<section class="workspace-heading"><div><div class="eyebrow">PERSONNEL MANAGEMENT</div><h1>'+escapeUI(pageTitles[currentPage])+'</h1><p>集中查询人员档案与业务记录，支持组合筛选、排序和结果导出。</p></div><span class="source-label"><i class="fas fa-database"></i> Excel 数据源 · '+personnelData.length+' 人</span></section>';
  html += '<form class="query-panel" id="workspaceQuery"><label class="keyword-field">关键词<input name="keyword" value="'+escapeUI(workspaceFilter.keyword)+'" placeholder="姓名 / 工号 / 职称 / 业务内容" autocomplete="off"></label><label>人员状态<select name="status"><option value="">全部状态</option><option value="active"'+(workspaceFilter.status==='active'?' selected':'')+'>在职</option><option value="retired"'+(workspaceFilter.status==='retired'?' selected':'')+'>离退休</option></select></label><label>机构 / 部门<select name="department"><option value="">全部机构 / 部门</option>'+departments.map(function(d){return '<option'+(workspaceFilter.department===d?' selected':'')+' value="'+escapeUI(d)+'">'+escapeUI(d)+'</option>';}).join('')+'</select></label><div class="query-actions"><button class="btn" type="submit"><i class="fas fa-search"></i> 查询</button><button class="btn btn-outline" type="button" data-reset-query>重置</button></div></form>';
  html += '<section class="card records-card"><div class="card-header"><div><h3>业务记录 <span class="record-count">'+rows.length+'</span></h3><p class="result-summary">'+(filtered?'已应用筛选 · ':'全部记录 · ')+'涉及 '+new Set(rows.map(function(r){return r[0];})).size+' 名人员'+(workspaceFilter.quality==='contact'?' · 联系方式待完善':'')+'</p></div><button class="btn btn-outline" onclick="window.exportTable()"'+(!rows.length?' disabled':'')+'><i class="fas fa-arrow-down-to-line"></i> 导出结果</button></div><div class="table-responsive"><table><thead><tr>';
  columns.forEach(function(c,i){html+='<th class="sortable-th" tabindex="0" role="button" aria-sort="'+(tableSortState.col===i?(tableSortState.dir===1?'ascending':'descending'):'none')+'" data-col="'+i+'">'+escapeUI(c)+' <i class="fas fa-sort'+(tableSortState.col===i?(tableSortState.dir===1?'-up':'-down'):'')+' sort-icon-active"></i></th>';});
  html+='<th class="action-column">操作</th></tr></thead><tbody>';
  rows.slice(start,start+tablePageState.pageSize).forEach(function(row){html+='<tr>';row.forEach(function(cell,i){html+='<td'+(i===0?' class="employee-code"':'')+'>'+(i===1?'<button class="person-link clickable-name" data-id="'+escapeUI(row[0])+'">'+escapeUI(cell)+'</button>':escapeUI(cell==null||cell===''?'—':cell))+'</td>';});html+='<td class="action-column"><button class="person-link" data-open-person="'+escapeUI(row[0])+'">查看档案 <i class="fas fa-angle-right"></i></button></td></tr>';});
  if(!rows.length) html+='<tr><td colspan="'+(columns.length+1)+'"><div class="empty-state"><i class="fas fa-magnifying-glass"></i><h3>没有符合条件的记录</h3><p>尝试缩短关键词或重置筛选条件</p><button class="btn btn-outline" data-reset-query>重置筛选</button></div></td></tr>';
  return html+'</tbody></table></div>'+renderPagination(rows.length)+'</section>';
}
function renderOverviewIntro(){return '<section class="workspace-heading"><div><div class="eyebrow">WORKFORCE OVERVIEW</div><h1>人事工作台</h1><p>掌握人员结构与档案情况，从数据概览快速进入具体业务。</p></div><button class="btn" data-workspace-nav="basic">进入人员台账 <i class="fas fa-arrow-right"></i></button></section>';}
function renderDataHealth(){
 var missing = personnelData.filter(missingContact).length;
 var fields = personnelData.reduce(function(n,p){return n+Number(!!p.contact.phone)+Number(!!p.contact.email);},0);
 var rate = personnelData.length ? Math.round(fields/(personnelData.length*2)*100) : 0;
 return '<section class="workbench-grid"><div class="card health-card"><div class="card-header"><h3>档案数据核查</h3><span class="source-label">手机、邮箱字段</span></div><div class="health-content"><div><strong>'+rate+'<small>%</small></strong><p>联系字段填写率</p></div><div class="health-note"><span class="status-pill">'+(missing?'待完善 '+missing+' 人':'字段已填写完整')+'</span><p>仅核查是否填写，不代表格式或真实性校验。</p><button class="person-link" data-health-contact>查看待完善人员 <i class="fas fa-arrow-right"></i></button></div></div></div><div class="card shortcuts-card"><div class="card-header"><h3>常用业务</h3><span class="source-label">快速访问</span></div><div class="shortcut-grid">'+[['basic','人员台账','fa-address-card'],['assessment','年度考核','fa-calendar-check'],['performance','绩效分析','fa-chart-column'],['portrait','个人画像','fa-id-card']].map(function(x){return '<button data-workspace-nav="'+x[0]+'"><i class="fas '+x[2]+'"></i>'+x[1]+'<i class="fas fa-angle-right"></i></button>';}).join('')+'</div></div></section>';
}
document.addEventListener('submit',function(e){if(e.target.id!=='workspaceQuery')return;e.preventDefault();var form=new FormData(e.target);['keyword','status','department'].forEach(function(k){workspaceFilter[k]=String(form.get(k)||'');});tablePageState.page=1;renderPage(currentPage,currentParent);});
document.addEventListener('click',function(e){
 var reset=e.target.closest('[data-reset-query]');if(reset){workspaceFilter={keyword:'',status:'',department:'',quality:''};tablePageState.page=1;renderPage(currentPage,currentParent);}
 var nav=e.target.closest('[data-workspace-nav]');if(nav)renderPage(nav.dataset.workspaceNav);
 if(e.target.closest('[data-health-contact]')){renderPage('basic');workspaceFilter.quality='contact';renderPage('basic');}
 var person=e.target.closest('[data-open-person]');if(person)showDetailModal(person.dataset.openPerson);
});
document.addEventListener('keydown',function(e){if(e.key==='Escape'){window.closeModal();}if((e.key==='Enter'||e.key===' ')&&e.target.matches('.sortable-th')){e.preventDefault();e.target.click();}});

function renderAnalysisHeading(title, description) { return '<section class="workspace-heading"><div><div class="eyebrow">WORKFORCE ANALYTICS</div><h1>'+escapeUI(title)+'</h1><p>'+escapeUI(description)+'</p></div><span class="source-label">统计来源：人员工作簿</span></section>'; }

function overviewCard(title, note, id) {
 return '<section class="chart-card"><h3 class="chart-title">'+title+'</h3><p class="chart-note">'+note+'</p><div class="chart-wrap" id="'+id+'"></div></section>';
}
function highestEducation(person) {
 var ranks = ['博士','硕士','本科','专科','高中 / 中专'];
 var best = 99;
 person.educationList.forEach(function(e) {
  var value = String(e.degree || '');
  var rank = /博士/.test(value)?0:/硕士/.test(value)?1:/本科|学士/.test(value)?2:/专科|大专/.test(value)?3:/高中|中专|中职/.test(value)?4:99;
  best = Math.min(best, rank);
 });
 return ranks[best] || '未填写 / 未识别';
}
function overviewCounts(people, getCategory) {
 var counts = new Map();
 people.forEach(function(p) { var key=String(getCategory(p)||'未填写').trim()||'未填写'; counts.set(key,(counts.get(key)||0)+1); });
 return Array.from(counts, function(pair){return {name:pair[0],value:pair[1]};}).sort(function(a,b){return b.value-a.value;});
}
function overviewAssessment(people) {
 var years = people.flatMap(function(p){return p.annualAssessments.map(function(a){return String(a.year);});}).filter(function(y){return /^\d{4}$/.test(y);}).sort();
 var year=years[years.length-1];
 return {year:year, data:year?overviewCounts(people,function(p){
  var results=Array.from(new Set(p.annualAssessments.filter(function(a){return String(a.year)===year;}).map(function(a){return String(a.result||'').trim();}).filter(Boolean)));
  return results.length>1?'记录冲突':results[0]||'无该年度结果';
 }):[]};
}
function initOverviewCharts() {
 var active=personnelData.filter(function(p){return !p.retireInfo.isRetired;});
 var assessment=overviewAssessment(personnelData);
 var charts=[['overview-staffing',overviewCounts(active,function(p){return p.staffingType.type;}),active.length],['overview-title',overviewCounts(active,function(p){return p.professionalTitle.title;}),active.length],['overview-degree',overviewCounts(active,highestEducation),active.length],['overview-assessment',assessment.data,personnelData.length]];
 charts.forEach(function(entry){
  var el=document.getElementById(entry[0]);if(!el)return;
  if(entry[0]==='overview-assessment')el.previousElementSibling.textContent=assessment.year?assessment.year+' 年 · 全体 '+personnelData.length+' 人；同年重复结果去重，冲突与无结果单列':'未找到有效考核年度';
  if(!entry[1].length){el.innerHTML='<div class="empty-state">暂无可统计记录</div>';return;}
  if(typeof echarts==='undefined'){el.innerHTML='<div class="empty-state">图表组件加载失败，请检查网络后刷新</div>';return;}
  el.style.height=Math.max(280,entry[1].length*36+60)+'px';
  createChart(el).setOption({tooltip:{trigger:'axis',axisPointer:{type:'shadow'},formatter:function(params){var item=params[0];return escapeUI(item.name)+'<br/>'+item.value+' 人 · '+(entry[2]?(item.value/entry[2]*100).toFixed(1):0)+'%';}},grid:{left:16,right:52,top:12,bottom:30,containLabel:true},xAxis:{type:'value',minInterval:1,name:'人',splitLine:{lineStyle:{type:'dashed',color:'#E5E7EB'}}},yAxis:{type:'category',inverse:true,data:entry[1].map(function(d){return d.name;}),axisLabel:{width:140,overflow:'truncate',fontSize:12},axisTick:{show:false},axisLine:{show:false}},series:[{type:'bar',barMaxWidth:20,data:entry[1].map(function(d){return d.value;}),itemStyle:{color:'#2F6BFF'},label:{show:true,position:'right',formatter:'{c} 人'}}]});
 });
}
