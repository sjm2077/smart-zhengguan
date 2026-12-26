window.addEventListener('load', async()=>{
 const $=id=>document.getElementById(id);
 if(!$('archive-analytics'))return;
 let page=1,seq=0,total=0;
 async function json(url){const r=await fetch(url);if(!r.ok)throw Error('读取失败');return r.json();}
 function opt(select,value,label){select.add(new Option(label,value));}
 function cell(row,value){const td=row.insertCell();td.textContent=value??'—';return td;}
 async function detail(id){
  const dialog=$('archiveDetail'), body=$('archiveDetailBody');
  $('archiveDetailTitle').textContent='读取中';body.replaceChildren();dialog.showModal();
  try {
   const d=await json('/api/real-research/records/'+encodeURIComponent(id)+'/');
   $('archiveDetailTitle').textContent=d.title;
   for(const [name,value] of [['作者',d.authors_raw],['期刊/出版或获奖来源',d.journal],['年份',d.publish_year],['关键词',d.keywords],['摘要',d.abstract],['DOI',d.doi]]){
    if(!value)continue;
    const p=document.createElement('p'),strong=document.createElement('strong');strong.textContent=name+'：';p.append(strong,String(value));body.append(p);
   }
   for(const [label,url] of [['官网来源',d.sources?.find(x=>x.official_url)?.official_url],['知网来源',d.sources?.find(x=>x.cnki_url)?.cnki_url]]){
    if(!url)continue;const link=document.createElement('a');link.textContent=label;link.href=url;link.target='_blank';link.rel='noopener noreferrer';body.append(link,'　');
   }
  } catch(e) { $('archiveDetailTitle').textContent='读取失败'; }
 }
 $('archiveClose').onclick=()=>$('archiveDetail').close();
 let active=new URLSearchParams({record_scope:"achievement"});
 let annual,types,yearsAll=[];
 function filters(){
  const q=new URLSearchParams({record_scope:"achievement"});
  for(const [id,key] of [['archiveQuery','q'],['archiveYear','year'],['archiveKind','record_type'],['archiveDept','dept']]){
   const v=$(id).value.trim();if(v)q.set(key,v);
  }
  return q;
 }
 async function records(){
  const current=++seq;
  try{
   const q=new URLSearchParams(active);q.set('page',String(page));q.set('page_size','12');
   const d=await json('/api/real-research/records/?'+q);if(current!==seq)return;
   const tbody=$('archiveRecent');tbody.replaceChildren();
   for(const item of d.items){
    const row=tbody.insertRow();
    const title=item.title||'题名待核';
    const td=cell(row,/^[A-Za-z-]+,\s*[A-Z]+\s*\(.*?\)\s*;/.test(title)?'题名待核':title);
    td.title=title;
    const button=document.createElement('button');button.type='button';button.className='archive-title-button';button.textContent=td.textContent;td.replaceChildren(button);
    button.addEventListener('click',()=>detail(item.id));
    const authors=cell(row,'');
    if(item.linked_teachers?.length){
      for(const [i,t] of item.linked_teachers.entries()){
       if(i)authors.append('、');
       const a=document.createElement('a');a.textContent=t.name;a.href='/analysis/teacher/?teacher_id='+encodeURIComponent(t.id);authors.append(a);
      }
    }else authors.textContent=item.authors_raw||'—';
    cell(row,[...new Set((item.linked_teachers||[]).map(t=>t.department).filter(Boolean))].join('、')||'—');
    cell(row,item.record_type_label);cell(row,item.publish_year);
   }
   if(!d.items.length){const td=tbody.insertRow().insertCell();td.colSpan=5;td.textContent='当前筛选条件下暂无收录成果';td.style.textAlign='center';}
   total=d.total;
   $('archiveStats').replaceChildren();
   for(const [label,value] of [['收录科研成果',d.total],['关联教师',d.matched_teachers],['作者关联',d.author_pairs]]){
     const card=document.createElement('div'),n=document.createElement('strong');card.textContent=label;n.textContent=value;card.append(n);$('archiveStats').append(card);
   }
   const observed=new Map(d.by_year.map(x=>[x.year,x.count]));
   annual.setOption({tooltip:{trigger:'axis'},grid:{left:45,right:15,bottom:50,top:20},xAxis:{type:'category',data:yearsAll},yAxis:{type:'value',minInterval:1},series:[{type:'bar',data:yearsAll.map(y=>observed.get(y)??null),itemStyle:{color:'#409EFF'}}]},true);
   const typesByName=new Map(d.by_type.map(x=>[x.label,x.count]));
   const labels=['期刊论文','著作','译著','研究报告','决策咨询','奖项','标准','其他科研记录','类型待核'];
   const breakdown=labels.map(name=>({name,value:typesByName.get(name)||0}));
   if(window.ResearchDeptViz) ResearchDeptViz.pie(types,breakdown);
   else types.setOption({tooltip:{trigger:'item'},legend:{bottom:0,type:'scroll'},series:[{type:'pie',radius:['34%','65%'],center:['50%','44%'],label:{show:false},data:breakdown}]},true);
   $('archivePage').textContent='第 '+page+' / '+Math.max(1,Math.ceil(total/12))+' 页 · 共 '+total+' 条';
   $('archivePrev').disabled=page<=1;$('archiveNext').disabled=page*12>=total;
  }catch(e){if(current===seq)$('archivePage').textContent='读取失败，请重试';}
 }
 try {
  const d=await json('/api/real-research/overview/');
  annual=echarts.init($('archiveAnnual')); types=echarts.init($('archiveType'));
  yearsAll=d.available_years.slice().reverse();
  window.addEventListener('resize',()=>{annual.resize();types.resize();});
  d.available_years.forEach(y=>opt($('archiveYear'),y,y+'年'));
  (d.record_types||d.by_type).filter(x=>x.type!=="project").forEach(x=>opt($('archiveKind'),x.type,x.label));
  (d.departments||[]).forEach(x=>opt($('archiveDept'),x,x));
  $('archiveSearchForm').addEventListener('submit',e=>{e.preventDefault();active=filters();page=1;records();});
  $('archiveReset').onclick=()=>{$('archiveSearchForm').reset();active=filters();page=1;records();};
  $('archiveExport').onclick=()=>{const q=new URLSearchParams(active);q.set('format','csv');location.href='/api/real-research/records/?'+q;};
  $('archivePrev').onclick=()=>{if(page>1){page--;records();}};
  $('archiveNext').onclick=()=>{if(page*12<total){page++;records();}};
  records();
  const id=new URLSearchParams(location.search).get("record_id");if(id&&/^\d+$/.test(id))detail(id);
 }catch(e){$('archivePage').textContent='科研成果读取失败，请刷新页面。';}
});
