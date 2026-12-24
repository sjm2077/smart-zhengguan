const fs=require('fs');
for(const p of ['js/official.js','js/main.js','js/workspace.js','js/executive.js']){
 let s=fs.readFileSync(p,'utf8');
 s=s.replace(/（(?:X 为虚拟|X为虚拟数据|真实|虚拟|虚拟演示|含虚拟数据|含虚拟补全)）/g,'');
 if(p==='js/official.js'){
 s=s.replace(/<section class="card"><h2>字段使用规则<\/h2>[\s\S]*?<\/section>/,'');
 s=s.replace(/<p>保留官网真实资料；缺失资料以 X 前缀虚拟数据补全。<\/p>/,'<p>掌握学院人才队伍与发展情况。</p>');
 s=s.replace(/<br>X 表示虚拟演示值，与本人实际情况无关。/,'');
 s=s.replace(/<p>下列年份[\s\S]*?<\/p>/,'').replace(/<p>使用虚拟学历[\s\S]*?<\/p>/,'');
 s=s.replace(/<p class="exec-note">姓名和人员类别真实[\s\S]*?<\/p>/,'');
 s=s.replace(/真实机构保留；X 前缀机构为虚拟补全。/g,'按机构统计人员数量。').replace(/真实职称保留，缺失部分用 X 职称补全。/g,'按职称统计人员数量。').replace(/真实学历保留，缺失部分用 X 学历补全。/g,'按学历层次统计人员数量。');
 s=s.replaceAll(' · 虚拟演示','').replaceAll('模拟分组人数','人数').replaceAll('演示目标比例','目标比例').replaceAll('虚拟博士人数','博士人数').replaceAll('总量固定的演示差额','总量固定的差额').replaceAll('仅新增博士的演示增量','仅新增博士的增量').replaceAll('字段分类','统计口径');
 s=s.replace(/真实资料保留 · 缺失用 X 虚拟补全 · /g,'');
 s=s.replace(/<h2>真实名录与虚拟业务资料<\/h2>/g,'<h2>人员资料与来源</h2>').replace(/<p>真实：/g,'<p>').replace(/；其他业务资料全部为虚拟演示。/g,'').replace(/<p>官网链接仅用于追溯真实名录，不作为 X 字段的事实依据。<\/p>/g,'').replaceAll("['字段','虚拟值']","['字段','内容']");
 s=s.replace(/\\n\\n真实业务字段：[\s\S]*?\\n来源：/,'\\n\\n来源：');
 const last=s.lastIndexOf('execMethod=function()');s=s.slice(0,last)+`execMethod=function(){document.getElementById('modalContent').innerHTML='<div class="modal-header"><h2>统计口径</h2><button class="close-btn" onclick="window.closeModal()">×</button></div><p>人员按关联编号去重。机构、职称、学历按当前工作簿字段分组，点击图表可查看构成人员。</p>';document.getElementById('modalOverlay').style.display='flex';};\n`;
 }
 fs.writeFileSync(p,s);
}
