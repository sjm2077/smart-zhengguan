const fs=require('fs');
const base=JSON.parse(fs.readFileSync('data/field-policy/workbook-data.json','utf8')).sheets;
const real=JSON.parse(fs.readFileSync('data/official/workbook-data.json','utf8')).sheets;
const valid=v=>v!==undefined&&v!==null&&v!==''&&v!=='未公开';
for(const [name,rows] of Object.entries(base)){
 if(!real[name]||name==='数据说明'||name==='字段分类')continue;
 const rh=real[name][0],by=new Map();for(const r of real[name].slice(1)){const id=r[rh.indexOf('工号')];if(!by.has(id))by.set(id,[]);by.get(id).push(r);}
 const seen=new Map();for(const r of rows.slice(1)){const id=r[0],n=seen.get(id)||0;seen.set(id,n+1);const original=(by.get(id)||[])[n];
 if(original)rows[0].forEach((h,i)=>{const j=rh.indexOf(h);if(j>=0&&valid(original[j])&&h!=='数据说明')r[i]=original[j];});
 const note=rows[0].indexOf('数据说明');r[note]='无 X 前缀为官网资料，X 前缀为虚拟补全；虚拟值与本人实际情况无关。';
 }
}
const main=base['教职工主表'],old=real['教职工主表'];for(let i=1;i<main.length;i++){const d=old[i][old[0].indexOf('公开学历')];if(valid(d))main[i][main[0].indexOf('学历层次')]=d;}
const manifest=[];for(const [s,rows] of Object.entries(base)){if(['字段分类','数据说明'].includes(s))continue;rows[0].forEach((h,i)=>{const values=rows.slice(1).map(r=>r[i]);const x=values.filter(v=>String(v).startsWith('X')).length;manifest.push([s,h,x===0?'全部真实':x===values.length?'全部虚拟':'部分真实部分虚拟',values.length-x,x]);});}
base['字段分类']=[['工作表','字段','分类','真实单元格数','虚拟单元格数'],...manifest];base['数据说明']=[['事项','说明'],['填充规则','保留已有官网真实值，缺失单元格用 X 前缀虚拟值补全；所有业务单元格非空。'],['统计规则','包含 X 数据的结构、绩效和规划统计仅供实训演示。'],['来源','来源链接对应官网原始资料，不能证明 X 前缀的虚拟内容。']];
fs.writeFileSync('data/field-policy/workbook-data.json',JSON.stringify({sheets:base},null,2));fs.writeFileSync('data/field-policy/field-policy.json',JSON.stringify(manifest.map(r=>({sheet:r[0],field:r[1],type:r[2]})),null,2));
fs.writeFileSync('docs/字段真实性清单.md','# 字段真实性清单\n\n保留真实值，缺失用 X 虚拟值补全。来源链接、名录来源、采集日期、数据说明是来源元数据。\n\n|工作表|字段|分类|真实数量|虚拟数量|\n|---|---|---|---|---|\n'+manifest.map(r=>'|'+r.join('|')+'|').join('\n'));
console.log(JSON.stringify(Object.fromEntries(['全部真实','全部虚拟','部分真实部分虚拟'].map(t=>[t,manifest.filter(r=>r[2]===t).map(r=>r[0]+'.'+r[1])])),null,2));
