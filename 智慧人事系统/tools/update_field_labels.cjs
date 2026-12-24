const fs=require('fs');
for(const f of ['js/main.js','js/executive.js']){
 let s=fs.readFileSync(f,'utf8');
 s=s.replaceAll("(p.retireInfo.isRetired===null?'状态未核实':p.retireInfo.isRetired?'离退休':'在职')","(p.statusLabel|| (p.retireInfo.isRetired===null?'未填写':p.retireInfo.isRetired?'离退休':'在职'))");
 s=s.replaceAll("p.retireInfo.isRetired===null?'状态未核实':p.retireInfo.isRetired?'离退休':'在职'","p.statusLabel|| (p.retireInfo.isRetired===null?'未填写':p.retireInfo.isRetired?'离退休':'在职')");
 s=s.replaceAll("p.retireInfo.isRetired===null?'未公开':p.retireInfo.isRetired?'是':'否'","p.statusLabel|| (p.retireInfo.isRetired===null?'未填写':p.retireInfo.isRetired?'是':'否')");
 s=s.replaceAll('已确认博士人数','博士人数').replaceAll('<th>最高已完成层次</th>','<th>学历层次（X 为虚拟）</th>').replaceAll('<th>专业</th>','<th>机构 / 专业</th>');
 fs.writeFileSync(f,s);
}
let w=fs.readFileSync('js/workspace.js','utf8').replaceAll('任职部门 / 党支部','机构 / 部门（X 为虚拟）').replaceAll('全部部门 / 支部','全部机构 / 部门').replaceAll('>在职</option>','>在职（X 为虚拟）</option>').replaceAll('>离退休</option>','>离退休（X 为虚拟）</option>');
fs.writeFileSync('js/workspace.js',w);
let r=fs.readFileSync('README.md','utf8');r=r.replaceAll('outputs/official-20261120/山东大学政管学院公开人员数据.xlsx','outputs/field-policy-20261120/山东大学政管学院字段统一数据.xlsx');r=r.replace('X-SDU 编号与 X-未公开 证件字段均为虚拟占位。来源、抓取异常与缺失规则见 [公开数据说明](docs/公开数据说明.md)。','姓名、人员类别为全部真实字段，其余业务字段整列虚拟并统一以 X 开头。完整分类见 [字段真实性清单](docs/字段真实性清单.md)。旧公开快照保留供追溯，不参与当前统计。');r=r.replace('没有公开依据的绩效或规划缺口不生成假数字。','虚拟绩效和规划测算均标注为演示，不代表实际业务。');fs.writeFileSync('README.md',r);
