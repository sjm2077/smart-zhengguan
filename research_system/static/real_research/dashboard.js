"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const api = "/api/real-research/";
  const state = {page:1, pages:1, overview:null, teachers:[], tab:"overview", filter:new URLSearchParams(), seq:{}, loaded:new Set()};
  const el = (tag, text, cls) => {
    const n = document.createElement(tag);
    if (text !== undefined && text !== null) n.textContent = String(text);
    if (cls) n.className = cls;
    return n;
  };
  const svg = (tag, attrs={}) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg",tag);
    Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,String(v)));
    return n;
  };
  const stext = (x,y,value,attrs={}) => {const n=svg("text",{x,y,...attrs});n.textContent=value;return n;};
  const num = n => Number(n).toLocaleString("zh-CN");
  const show = value => value === null || value === undefined || value === "" ? "—" : String(value);
  const status = (id,msg,bad=false) => {const n=$(id);n.textContent=msg;n.classList.toggle("error",bad);};
  const error = e => e instanceof Error ? e.message : "未知错误";
  async function get(path,params) {
    const url=api+path+(params && params.toString() ? "?"+params.toString():"");
    const res=await fetch(url,{headers:{Accept:"application/json"},credentials:"same-origin",cache:"no-store"});
    if(!res.ok) {let msg="请求失败（"+res.status+"）";try{msg=(await res.json()).error||msg;}catch{}throw Error(msg);}
    return res.json();
  }
  function run(key,fn) {
    const seq=(state.seq[key]||0)+1;state.seq[key]=seq;
    return fn(()=>state.seq[key]===seq);
  }
  function btn(text,action,cls="text-button") {const b=el("button",text,cls);b.type="button";b.addEventListener("click",action);return b;}
  function optionList(id,items,first) {
    const n=$(id),old=n.value;n.replaceChildren(new Option(first,""));
    items.forEach(([v,t])=>n.append(new Option(t,v)));
    if([...n.options].some(o=>o.value===old))n.value=old;
  }
  function bars(id,rows) {
    const root=$(id);
    root.replaceChildren();
    if(!rows.length){root.append(el("p","暂无数据","empty"));return;}
    const max=Math.max(1,...rows.map(x=>x.count));
    for(const r of rows){const row=el("div",null,"bar-row"),track=el("div",null,"bar-track"),fill=el("div",null,"bar-fill");
      fill.style.width=(100*r.count/max)+"%";track.append(fill);
      row.append(el("span",r.label),track,el("span",num(r.count),"bar-value"));root.append(row);}
  }
  function coverage(root,label,count,total) {
    const title=el("p",label+" · "+count+" / "+total+"（"+(total?100*count/total:0).toFixed(1)+"%）","muted");
    const track=el("div",null,"bar-track"),fill=el("div",null,"bar-fill");fill.style.width=(total?100*count/total:0)+"%";track.append(fill);root.append(title,track);
  }
  async function loadOverview() {
    return run("overview",async current=>{
      status("overview-status","正在读取数据库…");
      try{
        const d=await get("overview/");if(!current())return;state.overview=d;
        const metrics=[
          ["独立科研记录",d.canonical_records,"原始 "+d.raw_records+" 条 · 重复标记 "+d.marked_duplicates+" 条"],
          ["教师作者关联",d.canonical_author_pairs,"关联 "+d.records_with_linked_teachers+" 条独立记录"],
          ["已关联科研记录的教师",d.teachers_with_records,"统一标识教师 "+d.roster_teachers+" 位"],
          ["教师教育背景",d.education_records,"匹配 "+d.matched_education_records+" 条 · "+d.teachers_with_education+" 位教师"]
        ];
        $("kpis").replaceChildren(...metrics.map(([label,value,desc])=>{const n=el("div",null,"kpi");n.append(el("span",label),el("strong",num(value)),el("small",desc));return n;}));
        const years=d.by_year.filter(r=>r.year!==null),unknown=d.by_year.find(r=>r.year===null);
        $("year-note").textContent="未标记年份："+(unknown?.count||0)+" 条；各年份仅统计已导入记录。";
        bars("year-chart",years.map(r=>({label:String(r.year),count:r.count})));
        bars("type-chart",d.by_type.map(r=>({label:r.label,count:r.count})));
        $("coverage").replaceChildren();coverage($("coverage"),"教师科研记录关联",d.teachers_with_records,d.roster_teachers);
        coverage($("coverage"),"科研记录关联教师",d.records_with_linked_teachers,d.canonical_records);
        coverage($("coverage"),"教育背景匹配",d.matched_education_records,d.education_records);
        const choices=[...years].reverse().map(r=>[r.year,r.year]);
        optionList("year",choices,"全部年份");optionList("network-year",choices,"全部年份");
        optionList("kind",d.by_type.map(r=>[r.type,r.label]),"全部类型");
        status("overview-status","已读取真实科研数据 · "+new Date().toLocaleTimeString("zh-CN"));
      }catch(e){if(current())status("overview-status","读取失败："+error(e),true);}
    });
  }
  async function loadTeachers() {
    try{
      const d=await get("teachers/");
      state.teachers=d.items;
      const options=d.items.map(t=>[t.employee_no,t.name+(t.department?" · "+t.department:"")]);
      optionList("teacher-select",options,"选择教师");optionList("record-teacher",options,"全部教师");
    }catch(e){status("teacher-status","教师列表读取失败："+error(e),true);status("record-status","教师筛选项读取失败："+error(e),true);}
  }
  function setTab(tab) {
    state.tab=tab;
    document.querySelectorAll("[data-tab]").forEach(n=>{const active=n.dataset.tab===tab;n.setAttribute("aria-selected",String(active));$(n.dataset.tab).hidden=!active;});
    if(tab==="records"&&!state.loaded.has(tab))loadRecords();
    if(tab==="network"&&!state.loaded.has(tab))loadNetwork();
    if(tab==="education"&&!state.loaded.has(tab))loadEducation();
  }
  function teacherLink(t) {return btn(t.name,()=>openTeacher(t.employee_no));}
  function openTeacher(employeeNo) {
    setTab("teacher");const n=$("teacher-select");
    if(![...n.options].some(o=>o.value===employeeNo))n.append(new Option(employeeNo,employeeNo));
    n.value=employeeNo;loadTeacher();
  }
  function recordButton(r){return btn(r.title,()=>loadDetail(r.id),"record-title");}
  function cell(tr,content){const td=el("td");td.append(content instanceof Node?content:document.createTextNode(show(content)));tr.append(td);return td;}
  function emptyRow(root,cols,msg){const tr=el("tr"),td=el("td",msg,"empty");td.colSpan=cols;tr.append(td);root.append(tr);}
  function readFilters(){
    const p=new URLSearchParams();
    for (const [key,id] of [["q","keyword"],["year","year"],["record_type","kind"],["employee_no","record-teacher"]]){
      const v=$(id).value.trim();if(v)p.set(key,v);
    }state.filter=p;state.page=1;loadRecords();
  }
  async function loadRecords(){
    return run("records",async current=>{
      status("record-status","正在查询…");$("prev").disabled=$("next").disabled=true;
      const p=new URLSearchParams(state.filter);p.set("page",state.page);p.set("page_size","20");
      try{
        const d=await get("records/",p);if(!current())return;
        state.loaded.add("records");state.pages=Math.max(1,Math.ceil(d.total/d.page_size));
        const root=$("record-rows");root.replaceChildren();
        for(const r of d.items){const tr=el("tr");const title=cell(tr,recordButton(r));title.append(el("span",show(r.authors_raw),"raw"));
          cell(tr,r.publish_year);cell(tr,r.record_type_label);cell(tr,r.journal);
          const linked=el("div");r.linked_teachers.forEach((t,i)=>{if(i)linked.append(document.createTextNode("、"));linked.append(teacherLink(t));});
          cell(tr,r.linked_teachers.length?linked:"未关联");cell(tr,r.source_count);root.append(tr);}
        if(!d.items.length)emptyRow(root,6,"没有符合条件的记录");
        status("record-status","共 "+num(d.total)+" 条独立科研记录");
        $("page-info").textContent="第 "+d.page+" / "+state.pages+" 页";
        $("prev").disabled=d.page<=1;$("next").disabled=d.page>=state.pages;
      }catch(e){if(current()){state.loaded.delete("records");$("record-rows").replaceChildren();$("page-info").textContent="";status("record-status","查询失败："+error(e),true);}}
    });
  }
  function detailField(root,name,value){const p=el("p",null,"detail-field");p.append(el("strong",name+"："),document.createTextNode(show(value)));root.append(p);}
  function link(root,name,value){
    try{const u=new URL(value);if(!["http:","https:"].includes(u.protocol))return;const a=el("a",name);a.href=u.href;a.target="_blank";a.rel="noopener noreferrer";root.append(a);}catch{}
  }
  async function loadDetail(id){
    const dialog=$("detail"),root=$("detail-body");if(!dialog.open)dialog.showModal();root.replaceChildren(el("p","正在读取详情…","status"));
    return run("detail",async current=>{
      try{
        const d=await get("records/"+encodeURIComponent(id)+"/");if(!current()||!dialog.open)return;
        root.replaceChildren(el("h3",d.title));detailField(root,"类型",d.record_type_label);detailField(root,"作者原文",d.authors_raw);detailField(root,"刊物 / 年份",[d.journal,d.publish_year].filter(Boolean).join(" · "));detailField(root,"关键词",d.keywords);detailField(root,"摘要",d.abstract);detailField(root,"基金",d.funding);detailField(root,"DOI（来源原文）",d.doi);
        const related=el("div");related.append(el("strong","已关联教师："));d.linked_teachers.forEach((t,i)=>{if(i)related.append(document.createTextNode("、"));related.append(btn(t.name,()=>{dialog.close();openTeacher(t.employee_no);}));});if(!d.linked_teachers.length)related.append(document.createTextNode("无"));root.append(related);
        root.append(el("h3","原始来源（"+d.source_count+" 条）"));
        for(const s of d.sources){const box=el("div",null,"source-card");box.append(el("strong",s.title));detailField(box,"作者原文",s.authors_raw);detailField(box,"刊物",s.journal);detailField(box,"来源标记",s.source_flags);detailField(box,"DOI 原文",s.doi);if(s.abstract)detailField(box,"摘要",s.abstract);if(s.keywords)detailField(box,"关键词",s.keywords);if(s.funding)detailField(box,"基金",s.funding);link(box,"知网来源",s.cnki_url);link(box,"官网来源",s.official_url);if(!s.official_url&&s.official_url_raw)detailField(box,"官网原始路径（未解析）",s.official_url_raw);root.append(box);}
      }catch(e){if(current())root.replaceChildren(el("p","读取失败："+error(e),"status error"));}
    });
  }
  async function loadTeacher(){
    const id=$("teacher-select").value;
    return run("teacher",async current=>{
      const root=$("teacher-content");root.replaceChildren();if(!id){status("teacher-status","请选择教师");return;}
      status("teacher-status","正在读取教师画像…");
      try{
        const d=await get("teachers/"+encodeURIComponent(id)+"/");if(!current())return;
        status("teacher-status","教师科研画像 · 基于已建立关联的科研记录");
        root.append(el("h3",d.teacher.name+" · "+[d.teacher.department,d.teacher.title].filter(Boolean).join(" ")));
        const metrics=el("div",null,"statline");metrics.append(el("strong",d.record_count+" 条"),el("span","关联科研记录"),el("strong",d.education_records.length+" 条"),el("span","教育背景"));root.append(metrics);
        root.append(btn("查看该教师全部关联成果",()=>{setTab("records");$("keyword").value="";$("year").value="";$("kind").value="";$("record-teacher").value=id;readFilters();},"secondary"));
        const year=el("div");year.id="teacher-years";root.append(el("h3","年份分布"),year);
        bars("teacher-years",d.by_year.map(r=>({label:r.year===null?"未知年份":String(r.year),count:r.count})));
        root.append(el("h3","近期关联成果"));if(!d.recent_records.length)root.append(el("p","暂无已关联成果","muted"));
        d.recent_records.forEach(r=>{const line=el("p");line.append(recordButton(r),el("span"," · "+show(r.publish_year),"muted"));root.append(line);});
        root.append(el("h3","教育背景"));if(!d.education_records.length)root.append(el("p","暂无已匹配教育背景","muted"));
        d.education_records.forEach(r=>root.append(el("p",show(r.degree_stage)+" · "+show(r.institution_name))));
      }catch(e){if(current())status("teacher-status","读取失败："+error(e),true);}
    });
  }
  function graph(d){
    const root=$("network-graph");root.replaceChildren();if(!d.edges.length){root.append(el("p","当前条件没有学院内部共同署名关系","empty"));return;}
    const connected=new Set(d.edges.flatMap(e=>[e.source,e.target])),nodes=d.nodes.filter(n=>connected.has(n.id)),pos=new Map();
    const w=720,h=420,chart=svg("svg",{viewBox:"0 0 "+w+" "+h,class:"chart-svg",role:"img","aria-label":"共同署名关系图"});
    nodes.forEach((n,i)=>{const a=2*Math.PI*i/nodes.length-Math.PI/2;pos.set(n.id,[w/2+270*Math.cos(a),h/2+155*Math.sin(a)]);});
    d.edges.forEach(e=>{if(!pos.has(e.source)||!pos.has(e.target))return;const [x1,y1]=pos.get(e.source),[x2,y2]=pos.get(e.target);chart.append(svg("line",{x1,y1,x2,y2,stroke:"#85a9ca","stroke-width":Math.min(7,1+e.weight),opacity:.8}));});
    nodes.forEach(n=>{const [x,y]=pos.get(n.id),circle=svg("circle",{cx:x,cy:y,r:Math.min(15,6+Math.sqrt(n.record_count)),fill:"#2573bd",class:"interactive",tabindex:0,role:"button","aria-label":n.name+" 教师画像"});
      circle.append(svg("title"));circle.firstChild.textContent=n.name+" · "+n.record_count+" 条记录";circle.addEventListener("click",()=>openTeacher(n.employee_no));circle.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();openTeacher(n.employee_no);}});chart.append(circle,stext(x,y-16,n.name,{"text-anchor":"middle"}));});
    root.append(chart,el("p","图中展示 "+nodes.length+" 位存在共同署名边的教师；另有 "+(d.nodes.length-nodes.length)+" 位关联记录未形成内部共同署名边。","muted"));
  }
  async function loadNetwork(){
    return run("network",async current=>{
      status("network-status","正在读取共同署名关系…");const p=new URLSearchParams();if($("network-year").value)p.set("year",$("network-year").value);
      try{const d=await get("cooperation/",p);if(!current())return;state.loaded.add("network");status("network-status",d.nodes.length+" 位教师 · "+d.edges.length+" 对共同署名关系");
        graph(d);const root=$("edge-rows"),nodes=new Map(d.nodes.map(n=>[n.id,n]));root.replaceChildren();
        d.edges.forEach(e=>{const tr=el("tr");cell(tr,teacherLink(nodes.get(e.source)));cell(tr,teacherLink(nodes.get(e.target)));cell(tr,e.weight);root.append(tr);});
        if(!d.edges.length)emptyRow(root,3,"暂无关系");
      }catch(e){if(current()){state.loaded.delete("network");$("network-graph").replaceChildren();$("edge-rows").replaceChildren();status("network-status","读取失败："+error(e),true);}}
    });
  }
  function plot(items){
    const root=$("education-plot");root.replaceChildren();if(!items.length){root.append(el("p","暂无有效坐标","empty"));return;}
    const chart=svg("svg",{viewBox:"0 0 760 400",class:"chart-svg",role:"img","aria-label":"教育机构经纬度散点图"});
    const x=lon=>30+(lon+180)/360*700,y=lat=>20+(90-lat)/180*350;
    for(let lon=-180;lon<=180;lon+=60){chart.append(svg("line",{x1:x(lon),x2:x(lon),y1:20,y2:370,stroke:"#d4e2ee"}),stext(x(lon),390,lon+"°",{"text-anchor":"middle"}));}
    for(let lat=-90;lat<=90;lat+=30){chart.append(svg("line",{x1:30,x2:730,y1:y(lat),y2:y(lat),stroke:"#d4e2ee"}),stext(27,y(lat)+4,lat+"°",{"text-anchor":"end"}));}
    const desc=el("p","选择散点或在下方查看机构明细","muted");
    items.forEach(r=>{const c=svg("circle",{cx:x(r.longitude),cy:y(r.latitude),r:Math.min(14,4+Math.sqrt(r.record_count)*2),fill:"#2573bd","fill-opacity":.72,stroke:"#fff",tabindex:0,class:"interactive",role:"button","aria-label":r.institution_name+" "+r.record_count+" 条"});
      const t=svg("title");t.textContent=r.institution_name+" · "+r.record_count+" 条";c.append(t);const reveal=()=>desc.textContent=r.institution_name+" · "+r.record_count+" 条教育背景 · "+r.teacher_count+" 位教师 · "+r.longitude+", "+r.latitude;c.addEventListener("click",reveal);c.addEventListener("focus",reveal);chart.append(c);});
    root.append(chart,desc);
  }
  async function loadEducation(){
    return run("education",async current=>{
      status("education-status","正在读取教育背景…");
      try{const d=await get("education-map/");if(!current())return;state.loaded.add("education");status("education-status","匹配 "+d.matched_records+" 条 · 可定位 "+d.mapped_records+" 条 · 无法定位 "+d.unmappable_records+" 条");
        plot(d.items);const root=$("education-rows");root.replaceChildren();
        d.items.forEach(r=>{const tr=el("tr");cell(tr,r.institution_name);cell(tr,r.record_count);cell(tr,r.teacher_count);cell(tr,Object.entries(r.degree_stages).map(([k,v])=>k+" "+v).join("；"));cell(tr,r.longitude+", "+r.latitude);root.append(tr);});
        if(!d.items.length)emptyRow(root,5,"暂无可定位教育背景");
      }catch(e){if(current()){state.loaded.delete("education");$("education-plot").replaceChildren();$("education-rows").replaceChildren();status("education-status","读取失败："+error(e),true);}}
    });
  }
  document.querySelectorAll("[data-tab]").forEach(n=>n.addEventListener("click",()=>setTab(n.dataset.tab)));
  $("search-form").addEventListener("submit",e=>{e.preventDefault();readFilters();});
  $("reset").addEventListener("click",()=>{["keyword","year","kind","record-teacher"].forEach(id=>$(id).value="");readFilters();});
  $("prev").addEventListener("click",()=>{if(state.page>1){state.page--;loadRecords();}});
  $("next").addEventListener("click",()=>{if(state.page<state.pages){state.page++;loadRecords();}});
  $("teacher-load").addEventListener("click",loadTeacher);$("teacher-select").addEventListener("change",loadTeacher);
  $("network-load").addEventListener("click",loadNetwork);
  $("close-detail").addEventListener("click",()=>$("detail").close());
  $("refresh").addEventListener("click",()=>{state.loaded.clear();loadOverview();loadTeachers();if(state.tab==="records")loadRecords();if(state.tab==="teacher")loadTeacher();if(state.tab==="network")loadNetwork();if(state.tab==="education")loadEducation();});
  loadOverview();loadTeachers();
})();
