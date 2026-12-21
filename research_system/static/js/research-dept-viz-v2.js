
(function(){
  const palette=['#4b6fff','#5b9cf6','#42b883','#d8a106','#e66a6a','#8064d6'];

  function hasPositive(arr){ return Array.isArray(arr) && arr.some(v => Number(v) > 0); }

  function empty(chart,message){
    chart.clear();
    chart.setOption({
      xAxis:{show:false}, yAxis:{show:false}, series:[],
      graphic:[{
        type:'text', left:'center', top:'middle',
        style:{text:message || '当前筛选范围暂无数据', fill:'#8a94a6', fontSize:16, fontWeight:500}
      }]
    }, true);
  }

  function wordCloud(chart,data,message){
    if(!Array.isArray(data) || !data.length){ empty(chart,message || '当前筛选范围暂无可提取研究主题'); return; }
    const historical=data.some(x=>x.scope==='historical');
    const max=Math.max(...data.filter(x=>x.scope!=='historical').map(x=>Number(x.value)||0),1);
    const normalized=data.map((x,i)=>({
      name:x.name,
      value: x.scope==='historical' ? 1 : Math.max(2,2+Math.round(8*(Number(x.value)||0)/max)),
      recordCount:Number(x.value)||0, scope:x.scope,
      textStyle:{color:x.scope==='historical'?'#91a2b9':palette[i%palette.length]}
    }));
    const sparse=normalized.length<14;
    const dom=chart.getDom();
    if(dom && dom.id==='wordCloudChart') {
      dom.style.height=sparse?'300px':'400px';
      dom.style.minHeight=sparse?'300px':'400px';
      chart.resize();
    }
    chart.clear();
    chart.setOption({
      title: historical?{subtext:'彩色：当前筛选范围   ·   灰蓝：历年档案主题参考',left:'center',top:0,subtextStyle:{fontSize:12,color:'#65758b'}}:undefined,
      tooltip:{show:true,formatter:p=>String(p.name).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))+'：'+p.data.recordCount+' 条'+(p.data.scope==='historical'?'（历年档案）':'（当前范围）')},
      series:[{
        type:'wordCloud',shape:'circle',gridSize:6,
        sizeRange:[16,sparse?42:58],
        rotationRange:[-15,15],rotationStep:15,
        width:'96%',height:historical?'79%':'92%',
        left:'center',top:historical?'12%':'center',drawOutOfBound:false,data:normalized
      }]
    },true);
  }

  // Every card uses the same finite-number formatter and backend-defined semantics.
  function statCard(id,data,key,unit=''){
    const el=document.getElementById(id);
    if(!el)return;
    const meta=(data.stat_card_meta||{})[key];
    const raw=meta?meta.value:data.stat_cards[key];
    const valid=raw!==null && raw!==undefined && Number.isFinite(Number(raw));
    const value=valid?Number(raw):0;
    const suffix=meta?meta.unit:unit;
    el.textContent=(meta?.signed&&value>0?'+':'')+value.toLocaleString('zh-CN',{maximumFractionDigits:2})+suffix;
    const card=el.closest('.stat-card');
    if(card){
      const label=card.querySelector('.label');
      if(label){if(!label.dataset.originalLabel)label.dataset.originalLabel=label.textContent;label.textContent=meta?meta.label:label.dataset.originalLabel;}
      card.title=meta?.detail || (valid?'当前筛选范围内已收录统计':'当前范围暂无已收录记录');
      card.setAttribute('aria-label',(label?.textContent||'')+' '+el.textContent+' '+card.title);
      // Display the qualification, rather than hide it in hover-only content.
      let note=card.querySelector('.stat-basis-note');
      if(!note){note=document.createElement('span');note.className='stat-basis-note';note.style.cssText='display:block;font-size:11px;color:#718096;line-height:1.35;margin-top:4px;max-width:220px';(label||el).appendChild(note);}
      note.textContent=meta?.detail && /不计算增速|没有有效分母|无有效同比基数/.test(meta.detail)?'按收录数量展示':meta?.detail && /年龄资料|未有可靠/.test(meta.detail)?'按科研档案统计':'';
      note.style.display=note.textContent?'block':'none';
    }
  }

  function bar(chart,categories,values,opts){
    opts=opts||{};
    if(!hasPositive(values)){ empty(chart,opts.emptyText || '当前筛选范围暂无统计数据'); return; }
    chart.clear();
    chart.setOption({
      tooltip:{trigger:'axis',axisPointer:{type:'shadow'}},
      grid:{left:opts.horizontal ? 110 : 52,right:28,top:28,bottom:opts.horizontal ? 30 : 55,containLabel:true},
      xAxis:opts.horizontal ? {type:'value',minInterval:1} : {type:'category',data:categories,axisLabel:{interval:0,rotate:categories.length>5?18:0}},
      yAxis:opts.horizontal ? {type:'category',data:categories,axisLabel:{interval:0}} : {type:'value',minInterval:1},
      series:[{type:'bar',barMaxWidth:42,data:values,itemStyle:{color:palette[0],borderRadius:opts.horizontal?[0,5,5,0]:[5,5,0,0]},label:{show:true,position:opts.horizontal?'right':'top'}}]
    },true);
  }

  function pie(chart,data,message){
    if(!Array.isArray(data) || !data.some(x=>Number(x.value)>0)){ empty(chart,message || '当前筛选范围暂无结构数据'); return; }
    chart.clear();
    chart.setOption({
      tooltip:{trigger:'item',formatter:'{b}<br>{c}（{d}%）'},
      color:palette,
      legend:{bottom:4,left:'center',type:'scroll',textStyle:{fontSize:12},formatter:name=>{const v=data.find(x=>x.name===name);return name+' '+(v?v.value:0)}},
      series:[{type:'pie',radius:['38%','66%'],center:['50%','44%'],avoidLabelOverlap:true,data:data,label:{show:false},labelLine:{show:false},itemStyle:{borderColor:'#fff',borderWidth:2}}]
    },true);
  }

  function radar(chart,indicators,values,message,total){
    chart.clear();
    const max=100;
    chart.setOption({
      title:{text:'成果覆盖率 · '+(Number.isInteger(total)?total+' 条成果（方向可多选）':''),left:'center',textStyle:{fontSize:12,color:'#66758a',fontWeight:'normal'}},
      tooltip:{trigger:'axis',valueFormatter:v=>v+'%'},
      grid:{left:16,right:52,top:50,bottom:30,containLabel:true},
      xAxis:{type:'value',min:0,max:max,axisLabel:{formatter:'{value}%'}},
      yAxis:{type:'category',data:indicators,inverse:true,axisLabel:{fontSize:13,color:'#475569',interval:0}},
      series:[{type:'bar',data:values,barMaxWidth:26,showBackground:true,backgroundStyle:{color:'#edf2f8'},itemStyle:{color:palette[0],borderRadius:[0,5,5,0]},label:{show:true,position:'right',formatter:'{c}%'}}]
    },true);
  }


  function barWithFrame(chart,categories,values,opts){
    bar(chart,categories,values,opts);
  }

  function radarWithFrame(chart,indicators,values,message,total){
    radar(chart,indicators,values,message,total);
  }

  window.ResearchDeptViz={statCard,empty,wordCloud,bar,pie,radar,barWithFrame,radarWithFrame,hasPositive};
})();
