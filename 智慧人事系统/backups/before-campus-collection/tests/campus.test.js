const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function setup() {
  const panel={};
  const ctx=vm.createContext({
    console, window:{addEventListener(){}},
    document:{addEventListener(){},getElementById:()=>panel},
    pageTitles:{dashboard:'院情总览'},matchMedia:()=>({matches:false})
  });
  for (const name of ['data','workspace','executive','official','visual-refresh','discovery','briefing','atlas-redesign','showcase']) {
    vm.runInContext(fs.readFileSync('js/'+name+'.js','utf8'),ctx);
  }
  vm.runInContext(`
    indexPersonnelData(['甲系','乙系','甲系'].map((department,i)=>({
      id:String(i), name:'成员'+i, department, sourceType:'official',
      staffCategory:['全职教师','行政人员','博士后'][i],
      publicDegree:i===1?'硕士':i?'X-博士':'博士'
    })));
  `,ctx);
  return {ctx,panel};
}
test('机构树图与列表共用人员分组，点击后能定位对应人员',()=>{
  const {ctx}=setup();
  let option,click,opened;
  ctx.echarts={};
  ctx.createChart=()=>({setOption:v=>{option=v;},on:(name,fn)=>{click=fn;}});
  ctx.execOpenGroup=id=>{opened=ctx.executiveGroups[id];};
  vm.runInContext("overviewView.layout='tree';renderExecutivePage('dashboard')",ctx);
  const a=option.series[0].data.find(x=>x.name==='甲系');
  click({data:a});
  assert.equal(opened.title,'甲系');
  assert.equal(opened.people.length,2);
  assert.ok(opened.people.every(x=>x.department==='甲系'));
});
test('首页切换机构后重新计算学历和人数，保留原始资料的 X 前缀',()=>{
  const {ctx,panel}=setup();
  vm.runInContext("overviewView.dimension='degree';executiveState.major='甲系';renderExecutivePage('dashboard')",ctx);
  assert.equal(ctx.executiveModel.people.length,2);
  assert.equal(ctx.executiveGroups.find(x=>x.title==='博士').people.length,2);
  assert.equal(ctx.executiveModel.people[1].publicDegree,'X-博士');
  assert.match(panel.innerHTML,/100\.0%/);
});
test('智能简报按所选主题切换名单和构成',()=>{
  const {ctx}=setup();
  ctx.discoveryState.question='哪个机构人员最多？';
  assert.match(ctx.discoveryInsights(),/查看 2 人的名单/);
  ctx.discoveryState.question='学院队伍有什么特点？';
  assert.match(ctx.discoveryInsights(),/查看 3 人的名单/);
});
test('小机构合并后不丢人，展开分组仍按原始机构显示',()=>{
  const {ctx}=setup();
  const data=Array.from({length:7},(_,i)=>({name:'机构'+i,people:[{id:i}],group:i,value:1}));
  const tiles=ctx.treeData({data});
  assert.equal(tiles.length,5);
  assert.equal(tiles.reduce((acc,item)=>acc+item.value,0),7);
  assert.equal(data.length,7);
  assert.equal(tiles[4].name,'其他机构');
  assert.equal(ctx.executiveGroups[tiles[4].group].people.map(p=>p.id).join(','),'4,5,6');
});

test('讲堂座位数量与筛选结果一致，位置互不重复且全部在画布内',()=>{
  const {ctx}=setup();
  for(const n of [0,1,2,7,19,39,122,300]){
    const seats=ctx.seatLayout(n);
    assert.equal(seats.length,n);
    assert.equal(new Set(seats.map(p=>[p.x,p.y].join(','))).size,n);
    assert.ok(seats.every(p=>p.x>0&&p.x<100&&p.y>0&&p.y<100));
  }
  const hall=vm.runInContext("atlasCategory='博士后';atlasHall(personnelData)",ctx);
  assert.equal((hall.match(/data-exec-person/g)||[]).length,3);
  assert.equal((hall.match(/is-muted/g)||[]).length,2);
  assert.match(hall,/当前名单 · <b>1<\/b>/);
});
test('机构对照切换分母后保持原始分类及对应名单',()=>{
  const {ctx}=setup();
  const byCount=vm.runInContext('compositionRows(personnelData)',ctx);
  const byRate=vm.runInContext("overviewView.comparison='ratio';compositionRows(personnelData)",ctx);
  assert.equal((byCount.match(/--width:50%/g)||[]).length,3);
  assert.equal((byRate.match(/--width:50%/g)||[]).length,2);
  assert.match(byRate,/--width:100%/);
  assert.equal(ctx.executiveGroups.find(g=>g.title==='甲系 · 博士后').people[0].id,'2');
});
test('院情放映跟随机构筛选，不生成单机构排名',()=>{
  const {ctx}=setup();
  const all=vm.runInContext('showChapters(personnelData)',ctx);
  assert.equal(all.length,4);
  assert.equal(all[0].metric,'3 人');
  assert.equal((ctx.showVisual(all[0],3).match(/<i><\/i>/g)||[]).length,3);
  assert.match(ctx.showVisual(all[1],3),/show-bar/);
  assert.match(ctx.showVisual(all[2],3),/conic-gradient/);
  const focused=vm.runInContext("showChapters(personnelData.filter(p=>p.department==='甲系'))",ctx);
  assert.equal(focused.length,3);
  assert.equal(focused[0].metric,'2 人');
  assert.equal(focused[1].metric,'100.0%');
  assert.equal(ctx.showChapters([]).length,0);
});
test('发展汇总排除空名称和不适用占位行，保留原始记录',()=>{
  const {ctx}=setup();
  const raw=[{name:'X-不适用（演示）'},{name:''},{name:'X-教学名师'},{name:'优秀教师'}];
  assert.equal(ctx.recordedEvents(raw).length,2);
  assert.equal(raw.length,4);
});
