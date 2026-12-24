const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
function app() {
 const c = vm.createContext({console, Set, FormData, document:{addEventListener(){}},window:{addEventListener(){}}});
 vm.runInContext(fs.readFileSync('js/data.js','utf8'),c);
 vm.runInContext(fs.readFileSync('js/workspace.js','utf8'),c);
 vm.runInContext(fs.readFileSync('js/main.js','utf8').replace(/init\(\);\s*$/, ''),c);
 vm.runInContext(`indexPersonnelData(Array.from({length:31},(_,i)=>({id:'E'+String(i).padStart(3,'0'),name:'教师'+i,retireInfo:{isRetired:i>=25},partyPosition:{dept:i%2?'部门甲':'部门乙'},contact:{phone:'123',email:i%2?'':'mail@example.com'}}))); currentPage='basic';`,c);
 return c;
}
test('查询覆盖所有页；筛选后导出结果与记录总数一致',()=>{
 const c=app();vm.runInContext(`workspaceFilter.keyword='教师30'; var html=renderBasicTable();`,c);
 assert.equal(c.currentTableResult.rows.length,1);assert.equal(c.currentTableResult.rows[0][0],'E030');assert.match(c.html,/教师30/);
});
test('分页、排序及筛选边界',()=>{
 const c=app();vm.runInContext(`tablePageState.page=2;var html=renderBasicTable();`,c);assert.match(c.html,/教师15/);assert.doesNotMatch(c.html,/>教师0</);
 vm.runInContext(`tableSortState={col:0,dir:-1};tablePageState.page=1;html=renderBasicTable();`,c);assert.equal(c.currentTableResult.rows[0][0],'E030');
 vm.runInContext(`workspaceFilter.status='retired';tablePageState.page=99;html=renderBasicTable();`,c);assert.equal(c.currentTableResult.rows.length,6);assert.equal(c.tablePageState.page,1);
});
test('数据核查与组合筛选共用人员状态',()=>{
 const c=app();vm.runInContext(`workspaceFilter.quality='contact';workspaceFilter.department='部门甲';workspaceFilter.status='active';renderBasicTable();`,c);assert.equal(c.currentTableResult.rows.length,12);
});
test('空结果保留筛选及分页工具；输出转义',()=>{
 const c=app();vm.runInContext(`workspaceFilter.keyword='<script>';var html=renderBasicTable();`,c);assert.equal(c.currentTableResult.rows.length,0);assert.match(c.html,/没有符合条件/);assert.match(c.html,/pageSizeSelect/);assert.match(c.html,/&lt;script&gt;/);
});
test('首页学历每人只计一次，未知类别保留',()=>{
 const c=app();vm.runInContext(`var people=[{educationList:[{degree:'本科'},{degree:'硕士'},{degree:'硕士'}]},{educationList:[]}];var counts=overviewCounts(people,highestEducation);`,c);assert.equal(c.counts.reduce((n,d)=>n+d.value,0),2);assert.ok(c.counts.some(d=>d.name==='硕士'&&d.value===1));assert.ok(c.counts.some(d=>d.name==='未填写 / 未识别'));
});
test('最近考核年度去重，冲突与缺失分别统计',()=>{
 const c=app();vm.runInContext(`var summary=overviewAssessment([{annualAssessments:[{year:'2024',result:'优秀'},{year:'2025',result:'合格'},{year:'2025',result:'合格'}]},{annualAssessments:[{year:'2025',result:'优秀'},{year:'2025',result:'合格'}]},{annualAssessments:[]}]);`,c);assert.equal(c.summary.year,'2025');assert.equal(c.summary.data.reduce((n,d)=>n+d.value,0),3);assert.ok(c.summary.data.some(d=>d.name==='记录冲突'));assert.ok(c.summary.data.some(d=>d.name==='无该年度结果'));
});
