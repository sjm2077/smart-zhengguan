/* A local, read-only presentation of the current selection. No person details. */
function showChapters(people){
  const n=people.length;
  if(!n) return [];
  const types=execDistribution(people,p=>p.staffCategory);
  const orgs=execDistribution(people,execMajor);
  const degrees=execDistribution(people,uiDegree);
  const titles=execDistribution(people,p=>uiClean(p.professionalTitle.title));
  const profs=titles.filter(g=>g.name==='教授'||g.name==='副教授');
  const seniorCount=profs.reduce((count,r)=>count+r.value,0);
  const top=orgs.slice(0,3).reduce((sum,g)=>sum+g.value,0);
  const degree=degrees.find(d=>d.name==='博士')||degrees[0];
  const chapters=[
    {name:'队伍概况',art:'spring',headline:'名录覆盖 '+orgs.length+' 个机构',metric:n+' 人',
      detail:types.map(g=>g.name+' '+g.value+' 人').join('，')+'。',rows:types},
    {name:'机构分布',art:'summer',headline:orgs.length>3?'人数前三的机构合计占比':'人数最多的机构占比',
      metric:execPct(orgs.length>3?top:orgs[0].value,n),
      detail:orgs.length>3?'前三个机构共 '+top+' 人。下方按人数列出前 '+Math.min(5,orgs.length)+' 个机构。':orgs[0].name+'共有 '+orgs[0].value+' 人。',rows:orgs.slice(0,5)},
    {name:'学历结构',art:'ginkgo',headline:degree.name+'学历人员占比',metric:execPct(degree.value,n),
      detail:'在 '+n+' 名人员中，'+degree.value+' 人的学历为'+degree.name+'。',rows:degrees},
    {name:'职称分布',art:'winter',
      headline:profs.length?profs.map(g=>g.name).join('与')+(profs.length===2?'合计':'')+'占比':'名录中的职称类别',
      metric:profs.length?execPct(seniorCount,n):titles.length+' 类',
      detail:'共 '+titles.length+' 类职称，'+(profs.length?profs:titles.slice(0,3)).map(g=>g.name+' '+g.value+' 人').join('，')+'。',
      rows:titles}
  ];
  return orgs.length===1?chapters.filter(c=>c.name!=='机构分布'):chapters;
}
// A dot is one roster entry. Large cohorts switch to a compact proportional bar.
function showVisual(c,total) {
  const ink=(r,i)=>categoryInks[r.name]||campusColors[i%campusColors.length];
  if(c.name==='职称分布'){
    const segments=c.rows.map((r,j)=>
      `<i style="flex:${r.value};background:${ink(r,j)}"></i>`).join('');
    const items=c.rows.map((r,j)=>`<li><i style="background:${ink(r,j)}"></i>${escapeUI(r.name)}
      <b>${r.value} 人</b><span>${execPct(r.value,total)}</span></li>`).join('');
    return `<div class="title-band" aria-hidden="true">${segments}</div><ul class="title-key">${items}</ul>`;
  }
  if(c.name==='队伍概况' && total<=144 && c.rows.length<=3){
    return `<div class="show-dots">${c.rows.map((r,j)=>
      `<article style="--ink-dot:${ink(r,j)}"><h3>${escapeUI(r.name)} <b>${r.value} 人</b><span>${execPct(r.value,total)}</span></h3>
        <div aria-hidden="true">${'<i></i>'.repeat(r.value)}</div></article>`).join('')}</div>`;
  }
  if(c.name==='学历结构' && c.rows.length<=5){
    let current=0;
    const stops=c.rows.map((r,j)=>{
      const start=current;
      current+=r.value*100/total;
      return `${ink(r,j)} ${start}% ${current}%`;
    });
    return `<div class="show-degree"><div style="background:conic-gradient(${stops.join(',')})"><b>${total} 人</b></div>
      <section>${c.rows.map((r,j)=>`<p><i style="background:${ink(r,j)}"></i>${escapeUI(r.name)} <b>${r.value} 人</b><span>${execPct(r.value,total)}</span></p>`).join('')}</section></div>`;
  }
  return c.rows.map((r,j)=>`<div class="show-bar" title="${escapeUI(r.name)}"><span>${escapeUI(chartOrgLabel(r.name))}</span><i><em style="width:${100*r.value/total}%;background:${ink(r,j)}"></em></i><b>${r.value} 人</b><span>${execPct(r.value,total)}</span></div>`).join('');
}
function startShow(model){
  const chapters=showChapters(model.people);
  if(!chapters.length) return;
  const dialog=document.createElement('dialog');
  dialog.className='edition-show';
  dialog.setAttribute('aria-label','院情放映');
  const scope=escapeUI(model.scope==='全部人员'?'全院':model.scope);
  const date=model.people.find(p=>p.collectedAt)?.collectedAt;
  dialog.innerHTML=`<header><div>山东大学政治学与公共管理学院 <span>／ ${scope}</span></div>
    <div><button data-show="play">自动播放</button><button data-show="full">全屏</button><button data-show="exit" autofocus>退出 <span>Esc</span></button></div>
    </header><main aria-live="polite"></main>
    <footer><button data-show="prev" aria-label="上一页">←</button>
    <nav>${chapters.map((c,i)=>`<button data-index="${i}">0${i+1} <span>${c.name}</span></button>`).join('')}</nav>
    <button data-show="next" aria-label="下一页">→</button></footer>`;
  document.body.appendChild(dialog);
  let page=0, timer;
  const play=dialog.querySelector('[data-show="play"]');
  const full=dialog.querySelector('[data-show="full"]');
  if(!document.fullscreenEnabled) full.hidden=true;
  const draw=i=>{
    page=(i+chapters.length)%chapters.length;
    const c=chapters[page];
    dialog.style.setProperty('--progress',((page+1)*100/chapters.length)+'%');
    dialog.querySelector('main').innerHTML=`<section class="show-scene" data-scene="${c.art}">
      <small>0${page+1}　/　${c.name}</small>
      <h2>${escapeUI(c.headline)}</h2><strong>${c.metric.replace(/ (人|类)$/,' <span>$1</span>')}</strong><p>${escapeUI(c.detail)}</p>
    </section>
    <section class="show-chart">
      ${showVisual(c,model.people.length)}
      <small>${date?'名录采集于 '+escapeUI(date)+'　·　':''}${c.name==='队伍概况'&&model.people.length<=144&&c.rows.length<=3?'每个圆点代表一人　·　':''}占比以当前范围内的 ${model.people.length} 人为基数</small>
    </section>`;
    dialog.querySelectorAll('nav button').forEach((el,j)=>el.setAttribute('aria-current',String(page===j)));
  };
  const pause=()=>{clearInterval(timer);timer=null;play.textContent='自动播放';};
  const go=i=>{pause();draw(i);};
  function togglePlay(){
    if(timer) pause();
    else {timer=setInterval(()=>draw(page+1),9000);play.textContent='暂停播放';}
  }
  let swipe;
  dialog.addEventListener('touchstart',e=>{
    swipe=e.touches.length===1 && e.target.closest('main')?e.touches[0]:null;
  },{passive:true});
  dialog.addEventListener('touchend',e=>{
    if(!swipe) return;
    const dx=e.changedTouches[0].clientX-swipe.clientX, dy=e.changedTouches[0].clientY-swipe.clientY;
    if(Math.abs(dx)>60 && Math.abs(dx)>Math.abs(dy)*1.5)go(page+(dx<0?1:-1));
    swipe=null;
  });
  const visibility=()=>{if(document.hidden)pause();};
  document.addEventListener('visibilitychange',visibility);
  dialog.addEventListener('keydown',e=>{
    if(['ArrowRight','ArrowLeft','PageUp','PageDown','Home','End'].includes(e.key)){
      e.preventDefault();
      go({PageUp:page-1,PageDown:page+1,ArrowRight:page+1,ArrowLeft:page-1,Home:0,End:chapters.length-1}[e.key]);
    }
  });
  const syncFull=()=>{full.textContent=document.fullscreenElement?'退出全屏':'全屏';};
  document.addEventListener('fullscreenchange',syncFull);
  dialog.addEventListener('click',async e=>{
    const btn=e.target.closest('button');
    if(!btn)return;
    if(btn.dataset.index!==undefined) go(Number(btn.dataset.index));
    switch(btn.dataset.show){
      case 'prev':go(page-1);break;
      case 'next':go(page+1);break;
      case 'exit':dialog.close();break;
      case 'play':
        togglePlay();
        break;
      case 'full':
        try{
          if(document.fullscreenElement) await document.exitFullscreen();
          else await document.documentElement.requestFullscreen();
        }catch{ full.hidden=true; }
    }
  });
  const priorFullscreen=!!document.fullscreenElement;
  dialog.addEventListener('close',()=>{
    pause();
    document.removeEventListener('visibilitychange',visibility);
    document.removeEventListener('fullscreenchange',syncFull);
    if(!priorFullscreen&&document.fullscreenElement) document.exitFullscreen().catch(()=>{});
    dialog.remove();
  },{once:true});
  draw(0);
  dialog.showModal();
  syncFull();
}
document.addEventListener('click',e=>{
  if(e.target.closest('#openShow'))startShow(executiveModel);
});
