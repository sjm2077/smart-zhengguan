(function(){
  window.setResearchScoreMode=function(sample){
    document.getElementById('researchScoreMode')?.remove();
    if(sample&&!document.title.includes('课程演示'))document.title += ' · 课程演示';
  };
  window.researchBubbleOption=function(rows){
    const groups={};rows.forEach(r=>(groups[r.dept||'教师']??=[]).push({name:r.name,value:r.value,teacher_id:r.teacher_id}));
    const axis=(name,i)=>({name,type:'value',min:({min})=>Math.max(0,Math.floor((min-4)/5)*5),max:({max})=>Math.min(100,Math.ceil((max+4)/5)*5),nameTextStyle:{color:'#52637a'},splitLine:{lineStyle:{type:'dashed',color:'#e3e9f0'}}});
    return {color:['#4266cc','#44a59b','#d5a24a','#886fc0','#d87876'],legend:{top:5},grid:{left:58,right:80,top:55,bottom:52,containLabel:true},
      tooltip:{trigger:'item',formatter:p=>{const e=document.createElement('span');e.textContent=p.name;return e.innerHTML+'<br>科研：'+p.value[0]+'<br>教学：'+p.value[1]+'<br>综合：'+p.value[2];}},
      xAxis:axis('科研能力',0),yAxis:axis('教学质量',1),
      series:Object.entries(groups).map(([name,data])=>({name,type:'scatter',data,symbolSize:v=>10+Math.max(0,Math.min(100,v[2]))*.16,itemStyle:{opacity:.72,borderColor:'#fff',borderWidth:1},emphasis:{scale:1.3}}))};
  };
  function activate(){
    const path=location.pathname==='/research-app/'?'/':location.pathname;
    const active=path==='/project-detail/'?'/project/':path==='/achievement-detail/'?'/achievement/':path;
    document.querySelectorAll('.research-sidebar [data-route]').forEach(el=>{
      const yes=el.dataset.route===active;
      el.classList.toggle('active',yes);
      if(yes)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');
    });
  }
  document.addEventListener('DOMContentLoaded',activate);
  window.addEventListener('load',()=>requestAnimationFrame(activate));
})();
