const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');

function setup(){
  const ctx=vm.createContext({document:{addEventListener(){}},window:{addEventListener(){}},pageTitles:{}});
  for(const name of ['data','workspace','executive','official','visual-refresh','discovery','briefing','atlas-redesign'])
    vm.runInContext(fs.readFileSync('js/'+name+'.js','utf8'),ctx);
  ctx.indexPersonnelData([
    ['甲系','全职教师','博士','副教授',[80,80]],
    ['甲系','全职教师','硕士','教授',[70,90]],
    ['甲系','博士后','X-博士','讲师',[]],
    ['乙系','全职教师','X-博士','X-教授',[0]],
    ['乙系','博士后','博士','讲师',[]],
    ['学院办公室 / MPA教育中心办公室','行政人员','本科','助教',[]],
    ['学院办公室','行政人员','硕士','助教',[]]
  ].map(([department,staffCategory,publicDegree,title,scores],i)=>({
    department,staffCategory,publicDegree,professionalTitle:{title},id:String(i),sourceType:'official',
    performanceHistory:[{year:'X-2023',total:'X-50'},...scores.map(n=>({year:'X-2024',total:'X-'+n}))]
  })));
  return ctx;
}
test('嵌套筛选以所选教师为分母，连续追问沿用名单，新问题重置范围',()=>{
  const c=setup(), m=c.briefBuild('甲系的全职教师中，博士占比多少？');
  assert.match(m.title,/50.0%/);
  assert.match(m.text,/66.7%/);
  assert.equal(c.briefBuild('其中职称结构如何？',m.scope).rows[0].name,'副教授');
  assert.equal(c.briefBuild('学院队伍有什么特点？',m.scope).people.length,7);
  assert.equal(c.briefBuild('全院博士后有多少人？').people.length,2);
  assert.equal(c.briefBuild('教授有多少人？').people.length,2);
});
test('机构对比以各自人数为分母，并区分占本机构和占全院同类人员',()=>{
  const c=setup(),m=c.briefBuild('甲系与乙系的全职教师占比对比');
  assert.match(m.title,/16.7 个百分点/);
  assert.equal(m.rows[0].detail,'66.7%');
  assert.equal(m.rows[1].detail,'50.0%');
  assert.match(c.briefBuild('乙系全职教师占全院全职教师多少？').title,/33.3%/);
  assert.equal(c.briefBuild('学院办公室 / MPA教育中心办公室有多少人').people.length,1);
});
test('机构分布处理并列，按比例和人数排序彼此独立',()=>{
  const c=setup(),m=c.briefBuild('博士后分布在哪些机构？');
  assert.equal(m.people.length,2);
  assert.match(m.title,/并列/);
  assert.equal(c.briefBuild('哪个系博士后占比最高').rows[0].name,'乙系');
  assert.equal(c.briefBuild('哪个机构人员最多？').people.length,3);
});
test('绩效趋势保留零分，排除冲突，去重并支持指定年份和导出',()=>{
  const c=setup(),m=c.briefBuild('近两年绩效趋势如何？');
  assert.equal(m.people.length,2);
  assert.equal(m.rows[1].amount,'40.00 分');
  assert.match(m.text,/低 10 分/);
  assert.equal(c.briefBuild('2023年绩效').rows.length,1);
  assert.match(c.briefBuild('2025年绩效').error,/2024/);
  assert.match(c.briefExport(m),/演示数据/);
  assert.match(c.briefFullReport(),/6．近五年绩效/);
});
test('无法识别的机构、缺失资料和不支持的问题不回退到全院数字',()=>{
  const c=setup();
  for(const q of ['丙系有几名教师','明年预测','全院教师平均年龄','本年度优秀考核有多少人','给我手机号','你好'])
    assert.ok(c.briefBuild(q).error,q);
  c.discoveryState.question='<img onerror=alert(1)>甲系有多少人';
  assert.doesNotMatch(c.discoveryInsights(),/<img/);
  c.indexPersonnelData([]);
  assert.ok(c.briefBuild('学历结构如何？').error);
});
