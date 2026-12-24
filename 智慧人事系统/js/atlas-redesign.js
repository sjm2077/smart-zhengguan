/* Readable, clustered organization canvas with progressive disclosure. */
var atlasCurrent='', atlasMode='hall', atlasCategory='', atlasDimension='staff';
const seatViews={
  staff:{label:'人员类别',read:p=>p.staffCategory},
  degree:{label:'学历',read:uiDegree},
  title:{label:'职称',read:p=>uiClean(p.professionalTitle.title)}
};
function seatKind(p){
  return seatViews[atlasDimension].read(p)||'未填写';
}
function atlasByDimension(people) {
  return execDistribution(people,seatKind).map((g,i)=>({
    ...g,color:categoryInks[g.name]||campusColors[i%campusColors.length]
  }));
}
function changeSeats(key){
  if(key===atlasDimension || !Object.hasOwn(seatViews,key)) return;
  const canvas=document.getElementById('atlasCanvas');
  const old=new Map(Array.from(canvas.querySelectorAll('.hall-seat'),seat=>[seat.dataset.execPerson,[seat.style.left,seat.style.top]]));
  atlasDimension=key;
  atlasCategory='';
  initAtlas(atlasCurrent);
  canvas.querySelector('[data-seat-view][aria-pressed=true]')?.focus({preventScroll:true});
  if(matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  canvas.querySelectorAll('.hall-seat').forEach(seat=>{
    const xy=old.get(seat.dataset.execPerson);
    if(!xy || !seat.animate) return;
    seat.style.animation='none';
    seat.animate([{left:xy[0],top:xy[1]},{left:seat.style.left,top:seat.style.top}],{duration:540,easing:'cubic-bezier(.22,.74,.3,1)'});
  });
}
function atlasShort(name){var map={'科社系、当代社会主义研究基地':'科社系 · 社会主义基地','党务、组织工作办公室':'党务组织办','团委、学生工作办公室':'团委学工办','MPA教育中心办公室':'MPA 中心','学院办公室 / MPA教育中心办公室':'院办 / MPA 中心','本科生教务办公室':'本科教务办','研究生教务办公室':'研究生教务办','人事工作办公室':'人事办','科研工作办公室':'科研办','外事工作办公室':'外事办'};return map[name]||name;}
function discoveryAtlas(){return '<div class="map-heading"><div><span class="map-eyebrow">PEOPLE & ORGANIZATION</span><h1>人才全景地图</h1><p>每席一人。选择席位查看画像，或按机构和姓名查找。</p></div><div class="map-heading-count"><b>'+personnelData.length+'</b> 人员 <i></i><b>'+new Set(personnelData.map(execMajor)).size+'</b> 机构</div></div><div class="map-toolbar"><div class="map-modes"><button data-map-mode="hall">全院席位</button><button data-map-mode="tree">机构关系</button></div><div class="map-breadcrumb"><button id="atlasHome">重置范围</button><span id="atlasCrumb"></span></div><label><i class="fas fa-search"></i><input id="atlasSearch" placeholder="搜索姓名或机构" aria-label="搜索姓名或机构"></label><select id="atlasFocus" aria-label="聚焦机构"><option value="">全部机构</option>'+execOptions(Array.from(new Set(personnelData.map(execMajor))),'')+'</select></div><section id="atlasCanvas" class="map-canvas"></section>';};
function initAtlas(focus){disposeAllCharts();atlasCurrent=focus||'';var canvas=document.getElementById('atlasCanvas');if(!canvas)return;document.getElementById('atlasFocus').value=atlasCurrent;document.getElementById('atlasCrumb').textContent=focus?' / '+atlasShort(focus):' / 全部机构';var groups=execDistribution(personnelData,execMajor),q=(document.getElementById('atlasSearch').value||'').trim().toLowerCase();
 executiveGroups=[];
 const people=personnelData.filter(p=>(!focus||execMajor(p)===focus)&&(!q||[p.name,execMajor(p)].join(' ').toLowerCase().includes(q)));
 document.querySelectorAll('[data-map-mode]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.mapMode===atlasMode)));
 canvas.classList.toggle('is-hall',atlasMode==='hall');
 if(atlasMode==='hall'){
   canvas.innerHTML=atlasHall(people);
   return;
 }
 if(focus||q){canvas.innerHTML='<div class="map-focus-title"><span class="map-node-icon">'+(q?'⌕':'▦')+'</span><div><h2>'+escapeUI(q?'搜索结果':atlasShort(focus))+'</h2><p>'+escapeUI(q?'匹配姓名与机构':focus)+'</p></div><strong>'+people.length+'<small> 人</small></strong></div><div class="map-members">'+people.map(function(p,i){return '<button class="map-person" data-exec-person="'+escapeUI(p.id)+'" title="'+escapeUI(p.name)+'"><span class="map-avatar tone-'+i%4+'">'+escapeUI(p.name.slice(0,1))+'</span><div><h3>'+escapeUI(p.name)+'</h3><p>'+escapeUI(p.professionalTitle.title)+' · '+escapeUI(p.staffCategory)+'</p></div><b>↗</b></button>';}).join('')+(people.length?'':'<div class="empty-state">没有匹配人员，请更换关键词。</div>')+'</div>';return;}
 var columns=[{label:'教学与研究',en:'ACADEMIC',icon:'◈',test:function(g){return /系|研究院|基地/.test(g.name);}},{label:'行政与支持',en:'ADMINISTRATION',icon:'▦',test:function(g){return !/系|研究院|基地/.test(g.name)&&!/X-|学院领导|党支部/.test(g.name);}},{label:'领导与其他',en:'LEADERSHIP & MORE',icon:'◎',test:function(g){return /X-|学院领导|党支部/.test(g.name);}}];
 canvas.innerHTML='<div class="map-root"><span class="map-root-mark"><i class="fas fa-building-columns"></i></span><div><h2>政治学与公共管理学院</h2><p>School of Political Science and Public Administration</p></div><span class="map-root-total">'+personnelData.length+'<small> 人</small></span></div><div class="map-trunk"></div><div class="map-clusters">'+columns.map(function(col,k){var gs=groups.filter(col.test);return '<section class="map-cluster cluster-'+k+'"><header><span>'+col.icon+'</span><div><h2>'+col.label+'</h2><small>'+col.en+'</small></div><b>'+gs.reduce(function(n,g){return n+g.value;},0)+'</b></header><div class="map-departments">'+gs.map(function(g){return '<button class="map-dept" data-atlas-focus="'+escapeUI(g.name)+'" title="'+escapeUI(g.name)+'"><div class="map-dept-top"><h3>'+escapeUI(atlasShort(g.name))+'</h3><strong>'+g.value+'<small> 人</small></strong></div><div class="map-name-preview">'+g.people.slice(0,4).map(function(p){return '<span>'+escapeUI(p.name)+'</span>';}).join('')+(g.value>4?'<span class="map-more">+'+(g.value-4)+'</span>':'')+'</div><div class="map-dept-foot"><span>查看全部成员</span><b>→</b></div></button>';}).join('')+'</div></section>';}).join('')+'</div>';
}
document.addEventListener('input',function(e){if(e.target.id==='atlasSearch')initAtlas(atlasCurrent);});

document.addEventListener('click',e=>{
  const switcher=e.target.closest('[data-seat-view]');
  if(switcher) return changeSeats(switcher.dataset.seatView);
  if(e.target.closest('#atlasHome')){
    document.getElementById('atlasSearch').value='';
    atlasCategory='';
    atlasDimension='staff';
    initAtlas('');
  }
  const mode=e.target.closest('[data-map-mode]');
  if(mode){
    atlasMode=mode.dataset.mapMode;
    atlasCategory='';
    initAtlas(atlasCurrent);
  }
  const group=e.target.closest('[data-highlight]');
  if(group){
    atlasCategory=atlasCategory===group.dataset.highlight?'':group.dataset.highlight;
    const hall=document.getElementById('atlasCanvas');
    hall.querySelectorAll('[data-highlight]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.highlight===atlasCategory)));
    hall.querySelectorAll('.hall-seat').forEach(seat=>seat.classList.toggle('is-muted',!!atlasCategory && seat.dataset.kind!==atlasCategory));
    hall.querySelector('.hall-label').textContent=atlasCategory||'全部人员';
    const count=hall.querySelectorAll('.hall-seat:not(.is-muted)').length;
    hall.querySelector('.hall-count').textContent=count;
    const link=hall.querySelector('.hall-roster');
    link.dataset.execGroup=atlasCategory?group.dataset.index:link.dataset.all;
    link.querySelector('b').textContent=count;
    document.getElementById('seatInfo').textContent='悬停查看姓名与机构，点击查看人才画像';
  }
});

// Fill the semicircle in concentric rows, ordering by angle to keep categories together.
function seatLayout(n){
  if(!n) return [];
  const count=Math.max(1,Math.round(Math.sqrt(n/4)));
  const radii=Array.from({length:count},(_,i)=>count===1 ? .79 : .39+.56*i/(count-1));
  const sum=radii.reduce((a,b)=>a+b,0);
  let seats=[],used=0,area=0;
  radii.forEach(r=>{
    area+=r;
    const row=Math.round(n*area/sum)-used;
    used+=row;
    for(let i=0;i<row;i++){
      const angle=Math.PI*(i+.5)/row;
      seats.push({angle,x:50-48*r*Math.cos(angle),y:93-88*r*Math.sin(angle)});
    }
  });
  return seats.sort((a,b)=>a.angle-b.angle);
}
function atlasHall(people){
  if(!people.length) return '<div class="empty-state">没有符合条件的人员，请更换机构或关键字。</div>';
  const groups=atlasByDimension(people);
  const palette=new Map(groups.map(g=>[g.name,g.color]));
  if(!groups.some(g=>g.name===atlasCategory)) atlasCategory='';
  const seats=seatLayout(people.length);
  const allIndex=execGroup(atlasCurrent||'当前范围',people);
  const choices=new Map(groups.map(g=>[g.name,execGroup(g.name,g.people)]));
  const selected=groups.find(g=>g.name===atlasCategory);
  const size=Math.min(6.7,36/Math.sqrt(people.length));
  const roster=groups.flatMap(g=>g.people);
  const buttons=roster.map((p,i)=>{
    const pos=seats[i], kind=seatKind(p), color=palette.get(kind);
    return `<button class="hall-seat${atlasCategory&&atlasCategory!==kind?' is-muted':''}" data-kind="${escapeUI(kind)}" data-exec-person="${escapeUI(p.id)}"
      aria-label="${escapeUI(p.name+' · '+execMajor(p)+' · '+kind)}" style="left:${pos.x}%;top:${pos.y}%;--paint:${color};--delay:${Math.round(pos.x*4)}ms"></button>`;
  }).join('');
  return `<div class="hall-layout"><div class="hall-plan">
    <div class="hall-seats" style="--seat:${size}%">${buttons}
      <div class="hall-total"><strong class="hall-count">${selected?.value??people.length}</strong><span class="hall-label">${escapeUI(atlasCategory||'全部人员')}</span></div>
    </div>
    <div class="seat-info" id="seatInfo" aria-live="polite">悬停查看姓名与机构，点击查看人才画像</div>
    </div>
    <aside><h2>席位分布</h2>
    <div class="seat-tabs" role="group" aria-label="按维度排列席位">${Object.entries(seatViews).map(([key,v])=>`<button data-seat-view="${key}" aria-pressed="${atlasDimension===key}">${v.label}</button>`).join('')}</div>
    <div class="seat-legend">
    ${groups.map(g=>`<button data-highlight="${escapeUI(g.name)}" data-index="${choices.get(g.name)}" aria-pressed="${atlasCategory===g.name}"><i style="background:${g.color}"></i>${escapeUI(g.name)}<b>${g.value} 人</b><span>${execPct(g.value,people.length)}</span></button>`).join('')}
    </div>
    <button class="hall-roster" data-all="${allIndex}" data-exec-group="${selected?choices.get(selected.name):allIndex}"><span>当前名单 · <b>${selected?.value??people.length}</b> 人</span> <i class="fas fa-arrow-right"></i></button></aside></div>`;
}
function showSeat(event){
  const button=event.target.closest('.hall-seat');
  if(!button) return;
  document.getElementById('seatInfo').textContent=button.getAttribute('aria-label');
}
document.addEventListener('mouseover',showSeat);
document.addEventListener('focusin',showSeat);
function clearSeat(event){
  if(!event.target.closest('.hall-seat'))return;
  const info=document.getElementById('seatInfo');
  if(info)info.textContent='悬停查看姓名与机构，点击查看人才画像';
}
document.addEventListener('mouseout',clearSeat);
document.addEventListener('focusout',clearSeat);
