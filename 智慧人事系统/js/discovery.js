var discoveryState={org:'',category:'',degree:'',keyword:'',question:'学院队伍有什么特点？',view:'grid'};
function discoveryPeople(){
  const {org,category,degree,keyword}=discoveryState;
  const terms=keyword.toLowerCase().split(/\s+/).filter(Boolean);
  return personnelData.filter(p=>{
    if(org && p.department!==org || category && p.staffCategory!==category || degree && uiDegree(p)!==degree) return false;
    const values=[p.name,p.department,p.professionalTitle.title,...p.educationList.map(e=>e.school+' '+e.major)].join(' ').toLowerCase();
    return terms.every(t=>values.includes(t));
  });
}
function discoveryFinder(){
  const people=discoveryPeople();
  const state=discoveryState;
  const orgs=Array.from(new Set(personnelData.map(execMajor))).sort((a,b)=>a.localeCompare(b,'zh-CN'));
  const degrees=Array.from(new Set(personnelData.map(uiDegree)));
  const cards=people.map(x=>`<button data-exec-person="${escapeUI(x.id)}">
    <div class="finder-avatar">${escapeUI(x.name.slice(0,1))}</div>
    <h3>${escapeUI(x.name)}</h3><span>${escapeUI(x.staffCategory)}</span>
    <p>${escapeUI(x.professionalTitle.title)} · ${escapeUI(x.publicDegree)}</p>
    <p>${escapeUI(x.department)}</p><em>查看完整画像 ↗</em>
  </button>`).join('');
  return discoveryHead('人才发现','TALENT EXPLORER','按机构、学历与专业查找人员。多个关键词可用空格分开。')+`
    <form id="discoveryFilter" class="exec-scope">
      <label>机构<select name="org">${execOptions(orgs,state.org,'全部机构')}</select></label>
      <label>人员类别<select name="category">${execOptions(staffTypes,state.category,'全部类别')}</select></label>
      <label>学历<select name="degree">${execOptions(degrees,state.degree,'全部学历')}</select></label>
      <label>关键词<input name="keyword" value="${escapeUI(state.keyword)}" placeholder="姓名、职称、毕业院校、专业"></label>
      <button class="btn">发现人才</button><button class="btn btn-outline" type="button" id="resetDiscovery">重置</button>
    </form>
    <div class="finder-count"><strong>${people.length}</strong><span>名人员符合条件</span>
      <div class="finder-style" role="group" aria-label="显示方式">${[['grid','卡片','grip'],['rows','列表','list']].map(([key,title,icon])=>`
        <button data-finder-view="${key}" aria-label="${title}" title="${title}" aria-pressed="${state.view===key}"><i class="fas fa-${icon}"></i></button>`).join('')}
      </div>
    </div>
    <div class="finder-grid" data-style="${state.view}">${cards||'<p class="empty-state">没有匹配结果，请减少筛选条件。</p>'}</div>`;
}
var discoveryRender=renderExecutivePage;
renderExecutivePage=function(page){if(page==='planning')page='dashboard';if(!['atlas','insights','finder'].includes(page))return discoveryRender(page);disposeAllCharts();executiveGroups=[];document.getElementById('contentArea').innerHTML='<div class="executive-view">'+({atlas:discoveryAtlas,insights:discoveryInsights,finder:discoveryFinder})[page]()+'</div>';if(page==='atlas')initAtlas('');};
document.addEventListener('change',function(e){if(e.target.id==='atlasFocus')initAtlas(e.target.value);});
document.addEventListener('submit',function(e){if(e.target.id!=='discoveryFilter')return;e.preventDefault();var f=new FormData(e.target);['org','category','degree','keyword'].forEach(function(k){discoveryState[k]=String(f.get(k)||'').trim();});renderPage('finder');});
document.addEventListener('click',function(e){
  const a=e.target.closest('[data-atlas-focus]');
  if(a) initAtlas(a.dataset.atlasFocus);
  if(e.target.closest('#resetDiscovery')){
    Object.assign(discoveryState,{org:'',category:'',degree:'',keyword:''});
    renderPage('finder');
  }
  const view=e.target.closest('[data-finder-view]');
  if(view){
    discoveryState.view=view.dataset.finderView;
    document.querySelectorAll('[data-finder-view]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn===view)));
    document.querySelector('.finder-grid').dataset.style=discoveryState.view;
  }
});
function discoveryHead(title, en, description) {
  return `<header class="discovery-heading">
    <div class="campus-title"><h1>${title}</h1><span>${en}</span></div>
    <p>${description}</p>
  </header>`;
}
