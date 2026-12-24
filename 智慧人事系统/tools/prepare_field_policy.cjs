// All-or-nothing column provenance. Read mock workbook only; export via artifact-tool.
const fs=require('fs'),path=require('path'),XLSX=require('xlsx');
const root=path.resolve(__dirname,'..'),dir=path.join(root,'data/field-policy');fs.mkdirSync(dir,{recursive:true});
const original=JSON.parse(fs.readFileSync(path.join(root,'data/official/workbook-data.json'),'utf8')).sheets;
const schema=JSON.parse(fs.readFileSync(path.join(root,'data/official/schema.json'),'utf8'));
const objects=rows=>rows.slice(1).map(r=>Object.fromEntries(rows[0].map((h,i)=>[h,r[i]])));
const roster=objects(original['教职工主表']);
const mock=XLSX.readFile(path.join(root,'人事平台虚拟数据.xlsx'));
const mockSheets=Object.fromEntries(mock.SheetNames.map(n=>[n,XLSX.utils.sheet_to_json(mock.Sheets[n],{defval:''})]));
const meta=['来源链接','名录来源','采集日期','数据说明'];
schema['教职工主表'].push('人员类别','所属系所','学历层次');
const sheets={},manifest=[];
const real=new Set(['姓名','人员类别']);
function synthetic(v,h,i){
 if(v===''||v==null)return 'X-不适用（演示）';
 if(typeof v==='number'&&/日期|时间/.test(h)&&v>20000){const d=XLSX.SSF.parse_date_code(v);if(d)v=`${d.y}-${String(d.m).padStart(2,'0')}-${String(d.d).padStart(2,'0')}`;}
 if(h==='身份证号')return 'X-ID-'+String(i+1).padStart(6,'0');
 if(/手机|办公电话|联系方式/.test(h))return 'X-PHONE-'+String(i+1).padStart(6,'0');
 if(h==='邮箱')return 'X-demo'+String(i+1)+'@example.invalid';
 return 'X-'+String(v).replace(/^X-/,'');
}
for(const [sheet,headers] of Object.entries(schema)){
 const cols=headers.concat(meta);sheets[sheet]=[cols];
 for(const h of cols)manifest.push([sheet,h,real.has(h)?'全部真实':meta.includes(h)?'真实元数据':'全部虚拟',meta.includes(h)?'采集与生成说明；官网链接只证明姓名和人员类别':real.has(h)?'完整官方名录覆盖':'每个单元格以 X 开头；与本人实际情况无关']);
 roster.forEach((person,i)=>{
  const mockId=mockSheets['教职工主表'][i%mockSheets['教职工主表'].length]['工号'];
  let records=(mockSheets[sheet]||[]).filter(r=>r['工号']===mockId);
  if(!records.length)records=[{}];
  records.forEach(record=>{
   const row={};
   for(const h of headers)row[h]=h==='工号'?person['工号']:real.has(h)?person[h]:synthetic(record[h],h,i);
   if(sheet==='教职工主表'){
    row['身份证号']='X-ID-'+String(i+1).padStart(6,'0');
    row['所属系所']='X-演示机构'+String(i%6+1);
    const edu=mockSheets['学习经历'].filter(r=>r['工号']===mockId).map(r=>r['学历/学位']).join(' ');
    row['学历层次']='X-'+(/博士/.test(edu)?'博士':/硕士/.test(edu)?'硕士':'本科');
   }
   row['来源链接']=person['来源链接'];row['名录来源']=person['名录来源'];row['采集日期']=person['采集日期'];
   row['数据说明']='姓名、人员类别来自官网名录；其余业务字段整列虚拟，所有 X 值仅用于实训演示，与本人实际情况无关。';
   sheets[sheet].push(cols.map(h=>row[h]));
  });
 });
}
sheets['字段分类']=[['工作表','字段','数据类型','规则'],...manifest];
sheets['数据说明']=[['事项','规则'],['真实业务字段','姓名、人员类别；共122人，来自2026-11-20官网名录快照'],['虚拟业务字段','除姓名、人员类别外的全部业务字段，整列使用 X 前缀；包括原先能找到部分真实值的性别、学历、职称和机构'],['来源元数据','来源链接、名录来源、采集日期、数据说明为实际采集或生成说明，不属于模拟业务值'],['模拟规则','按原项目虚拟工作簿生成；没有模拟记录时为 X-不适用（演示）；不表示真实无记录'],['统计规则','人员数量和类别分布为名录统计；其他图表为虚拟演示统计，不代表学院实际情况'],['历史文件','data/official 和 outputs/official-20261120 保留旧公开快照；平台改读当前字段统一版本']];
fs.writeFileSync(path.join(dir,'workbook-data.json'),JSON.stringify({sheets},null,2));
fs.writeFileSync(path.join(dir,'field-policy.json'),JSON.stringify(manifest.map(r=>({sheet:r[0],field:r[1],type:r[2]})),null,2));
const lines=['# 字段真实性清单','','业务字段以整个数据集为判断范围：仅姓名、人员类别保留全部真实值；其他字段整列虚拟，全部以 X 开头。','来源链接、名录来源、采集日期、数据说明为真实元数据，只为姓名和人员类别提供来源。','','| 工作表 | 全部真实业务字段 | 全部虚拟业务字段 |','| --- | --- | --- |'];
for(const [n,hs] of Object.entries(schema))lines.push(`| ${n} | ${hs.filter(h=>real.has(h)).join('、')||'无'} | ${hs.filter(h=>!real.has(h)).join('、')} |`);
lines.push('','原来只有部分人员有真实值的性别、学历、职称、系所等，已整列改为虚拟值。虚拟数值、日期、状态和联系方式也保留 X 前缀；X-不适用（演示）是虚拟占位，不是事实判断。');
fs.writeFileSync(path.join(root,'docs/字段真实性清单.md'),lines.join('\n'));
console.log('Prepared',roster.length,'people;',manifest.length,'column policies');
