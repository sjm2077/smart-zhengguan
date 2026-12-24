var http = require('http');
var fs = require('fs');
var path = require('path');
var XLSX = require('xlsx');

var PORT = Number(process.env.PORT) || 3000;
var ROOT = __dirname;
var EXCEL_PATH = path.join(__dirname, 'outputs', 'field-policy-20261120', '山东大学政管学院字段统一数据.xlsx');

// ===== P-01 数据缓存 =====
var DATA_CACHE = { data: null, json: null, mtimeMs: 0 };

function getPersonnelDataRaw() {
  var stat = fs.statSync(EXCEL_PATH);
  if (!DATA_CACHE.data || stat.mtimeMs !== DATA_CACHE.mtimeMs) {
    DATA_CACHE.data = buildPersonnelData();
    DATA_CACHE.json = JSON.stringify(DATA_CACHE.data);
    DATA_CACHE.mtimeMs = stat.mtimeMs;
  }
  return DATA_CACHE;
}

// ===== P-02 HTTP 缓存：基于数据内容生成 ETag =====
function calcETag(json) {
  var hash = require('crypto').createHash('md5').update(json).digest('hex');
  return '"' + hash + '"';
}

var MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.png': 'image/png', '.ico': 'image/x-icon' };

function readSheet(wb, name) { var s = wb.Sheets[name]; return s ? XLSX.utils.sheet_to_json(s, { defval: '' }) : []; }
function parseDate(val) { if (!val) return ''; if (typeof val === 'number') { var d = XLSX.SSF.parse_date_code(val); if (d) return d.y + '-' + String(d.m).padStart(2,'0') + '-' + String(d.d).padStart(2,'0'); } return String(val).trim(); }

function buildPersonnelData() {
  try {
    var wb = XLSX.readFile(EXCEL_PATH);
    var mainData = readSheet(wb, '教职工主表');
    var education = readSheet(wb, '学习经历');
    var work = readSheet(wb, '工作经历');
    var family = readSheet(wb, '家庭成员');
    var assessments = readSheet(wb, '年度考核');
    var transfers = readSheet(wb, '校内调动');
    var staffing = readSheet(wb, '编制记录');
    var positions = readSheet(wb, '岗位信息');
    var partyPos = readSheet(wb, '党政职务');
    var profTitles = readSheet(wb, '专业技术职务');
    var skills = readSheet(wb, '工勤技能');
    var dual = readSheet(wb, '双聘信息');
    var abroad = readSheet(wb, '公派出国');
    var teacherCerts = readSheet(wb, '教师资格证');
    var trainings = readSheet(wb, '培训记录');
    var honors = readSheet(wb, '荣誉称号');
    var social = readSheet(wb, '社会兼职');
    var contacts = readSheet(wb, '联系方式');
    var perfScores = readSheet(wb, '绩效得分');
    var promoHistory = readSheet(wb, '晋升历史');

    function groupBy(arr) { var m = {}; arr.forEach(function(r) { var id = r['工号']; if (!id) return; if (!m[id]) m[id] = []; m[id].push(r); }); return m; }
    function singleMap(arr) { var m = {}; arr.forEach(function(r) { var id = r['工号']; if (id && !m[id]) m[id] = r; }); return m; }

    var eduMap = groupBy(education); var workMap = groupBy(work); var familyMap = groupBy(family);
    var assessMap = groupBy(assessments); var transferMap = groupBy(transfers); var trainingMap = groupBy(trainings);
    var honorMap = groupBy(honors); var socialMap = groupBy(social); var perfMap = groupBy(perfScores); var promoMap = groupBy(promoHistory);
    var staffingMap = singleMap(staffing); var positionMap = singleMap(positions); var partyPosMap = singleMap(partyPos);
    var profTitleMap = singleMap(profTitles); var skillMap = singleMap(skills); var dualMap = singleMap(dual);
    var abroadMap = singleMap(abroad); var teacherCertMap = singleMap(teacherCerts); var contactMap = singleMap(contacts);

    var personnel = mainData.map(function(row) {
      var id = row['工号'], name = row['姓名'];

      var educationList = (eduMap[id] || []).map(function(e) { return { degree: e['学历/学位']||'', school: e['毕业院校']||'', major: e['专业']||'', start: parseDate(e['入学日期']), end: parseDate(e['毕业日期']) }; });
      var workList = (workMap[id] || []).map(function(w) { return { company: w['单位']||'', position: w['职务']||'', start: parseDate(w['开始日期']), end: parseDate(w['结束日期']) }; });
      var familyMembers = (familyMap[id] || []).map(function(f) { return { name: f['成员姓名']||'', relation: f['关系']||'', workplace: f['工作单位']||'', phone: f['联系方式']||'' }; });
      var annualAssessments = (assessMap[id] || []).map(function(a) { return { year: String(a['年度']||''), result: a['考核结果']||'' }; });
      var internalTransfers = (transferMap[id] || []).map(function(t) { return { fromDept: t['原部门']||'', toDept: t['新部门']||'', date: parseDate(t['调动日期']) }; });
      var retireStatus = row['离退休状态'] || '';
      var isRetired = retireStatus === '退休' || retireStatus === '离休' ? true : retireStatus === '在职' ? false : null;
      var s = staffingMap[id] || {}; var staffingType = { type: s['编制类型']||'', entryDate: parseDate(s['入编日期']) };
      var pos = positionMap[id] || {}; var positionInfo = { title: pos['岗位名称']||'', level: pos['岗位等级']||'', hireDate: parseDate(pos['聘用日期']) };
      var pp = partyPosMap[id] || {}; var partyPosition = { title: pp['职务名称']||'', dept: pp['任职部门']||'', startDate: parseDate(pp['任职开始日期']) };
      var pt = profTitleMap[id] || {}; var professionalTitle = { title: pt['职称']||'', major: pt['专业']||'', obtainDate: parseDate(pt['获得日期']) };
      var sk = skillMap[id] || {}; var skillLevel = { level: sk['技能等级']||'', trade: sk['工种']||'', cert: sk['证书编号']||'' };
      var du = dualMap[id] || {}; var dualEmployment = { unit: du['双聘单位']||'', position: du['岗位']||'', startDate: parseDate(du['开始日期']) };
      var ab = abroadMap[id] || {}; var abroadInfo = { country: ab['国家']||'', institution: ab['访学单位']||'', period: ab['起止时间']||'' };
      var tc = teacherCertMap[id] || {}; var teacherCert = { type: tc['资格种类']||'', subject: tc['学科']||'', issueDate: parseDate(tc['颁发日期']) };
      var trainingList = (trainingMap[id] || []).map(function(t) { return { name: t['培训名称']||'', date: parseDate(t['时间']), location: t['地点']||'' }; });
      var honorList = (honorMap[id] || []).map(function(h) { return { name: h['称号名称']||'', grantor: h['授予单位']||'', date: parseDate(h['授予日期']) }; });
      var socialList = (socialMap[id] || []).map(function(sp) { return { org: sp['组织名称']||'', title: sp['职务']||'' }; });
      var ct = contactMap[id] || {}; var contact = { phone: ct['手机']||'', email: ct['邮箱']||'', officePhone: ct['办公电话']||'', address: ct['地址']||'' };
      var perfRecords = (perfMap[id] || []).sort(function(a,b) { return String(b['年份']).localeCompare(String(a['年份'])); });
      var latestPerf = perfRecords[0] || {};
      function nullableScore(v) { var n = parseFloat(v); return Number.isFinite(n) ? n : null; }
      var performanceScore = nullableScore(latestPerf['总分']);
      var teachingScore = nullableScore(latestPerf['教学得分']);
      var researchScore = nullableScore(latestPerf['科研得分']);
      var serviceScore = nullableScore(latestPerf['服务得分']);

      // ===== FIXED: Promotion history =====
      var promoRecords = promoMap[id] || [];
      var promoByYear = {};
      for (var i = 0; i < promoRecords.length; i++) {
        var year = parseInt(promoRecords[i]['年份']);
        if (isNaN(year)) continue;
        var str = promoRecords[i]['晋升概率（实际/预测）'] || '';
        if (str.indexOf('实际') >= 0) {
          promoByYear[year] = 1.0;
        } else if (str.indexOf('预测') >= 0) {
          var prob = parseFloat(str.replace('%', '')) / 100;
          if (!isNaN(prob)) promoByYear[year] = prob;
        }
      }
      var promoKeys = Object.keys(promoByYear).map(Number).sort(function(a,b) { return a-b; });
      var promotionHistory = [];
      if (promoKeys.length > 0) {
        var minY = promoKeys[0], maxY = promoKeys[promoKeys.length-1];
        for (var y = minY; y <= maxY; y++) {
          promotionHistory.push({ year: y, prob: promoByYear[y] !== undefined ? promoByYear[y] : 0 });
        }
      }
      var promotionProbability = promotionHistory.length > 0 ? promotionHistory[promotionHistory.length-1].prob : null;

      return {
        sourceType: 'official', sourceUrl: row['来源链接'] || '', directoryUrl: row['名录来源'] || '', collectedAt: row['采集日期'] || '', sourceNote: row['数据说明'] || '',
        fieldPolicy: 'column-uniform', statusLabel: row['离退休状态'],
        demoPerformance: perfRecords.map(function(r){ return {year:r['年份'],teaching:r['教学得分'],research:r['科研得分'],service:r['服务得分'],total:r['总分']}; }),
        staffCategory: row['人员类别'], department: row['所属系所'], publicDegree: row['学历层次'],
        id: id, name: name, gender: row['性别']||'', birthdate: parseDate(row['出生日期']), nation: row['民族']||'', nativePlace: row['籍贯']||'', idCard: row['身份证号']||'',
        politicalStatus: row['政治面貌']||'未公开', partyJoinDate: parseDate(row['入党时间']), partyBranch: row['所属党支部']||'',
        educationList: educationList, workList: workList, familyMembers: familyMembers,
        annualAssessments: annualAssessments, internalTransfers: internalTransfers,
        retireInfo: { isRetired: isRetired, retireDate: parseDate(row['退休日期']) },
        staffingType: staffingType, positionInfo: positionInfo, partyPosition: partyPosition,
        professionalTitle: professionalTitle, skillLevel: skillLevel, dualEmployment: dualEmployment,
        abroadInfo: abroadInfo, teacherCert: teacherCert,
        trainings: trainingList, honors: honorList, socialPositions: socialList, contact: contact,
        performanceHistory: perfRecords.map(function(r) {
          function score(v) { if (v === '' || v == null) return null; var n = Number(v); return Number.isFinite(n) ? n : null; }
          return { year: String(r['年份'] || ''), total: r['总分'], teaching: r['教学得分'], research: r['科研得分'], service: r['服务得分'] };
        }),
        performanceScore: performanceScore, teachingScore: teachingScore, researchScore: researchScore, serviceScore: serviceScore,
        promotionProbability: promotionProbability, promotionHistory: promotionHistory
      };
    });
    return personnel;
  } catch (e) { console.error('Error:', e.message); return null; }
}

// Display assets are served locally. Only these files in node_modules are public.
const displayFiles = new Map([
  ['/vendor/echarts.min.js', 'echarts/dist/echarts.min.js'],
  ['/vendor/echarts-wordcloud.min.js','echarts-wordcloud/dist/echarts-wordcloud.min.js'],
  ['/vendor/css/all.min.css','@fortawesome/fontawesome-free/css/all.min.css']
]);
for (const font of ['fa-solid-900','fa-regular-400','fa-brands-400','fa-v4compatibility']) {
  displayFiles.set('/vendor/webfonts/'+font+'.woff2','@fortawesome/fontawesome-free/webfonts/'+font+'.woff2');
}
var server = http.createServer(function(req, res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');
  if (req.method === 'OPTIONS') { res.writeHead(204); res.end(); return; }
  var pathname;
  try { pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname); }
  catch (e) { res.writeHead(400); res.end('Bad Request'); return; }
  if (pathname === '/api/personnel') {
    var cache;
    try { cache = getPersonnelDataRaw(); }
    catch (e) { console.error(e.message); res.writeHead(500, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify({ error: '无法读取人员数据，请检查 Excel 文件' })); return; }
    if (!cache.data) { res.writeHead(500, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify({ error: 'Failed' })); return; }
    var etag = calcETag(cache.json);
    var ifNoneMatch = req.headers['if-none-match'];
    res.setHeader('Cache-Control', 'no-cache');
    res.setHeader('ETag', etag);
    if (ifNoneMatch === etag) {
      res.writeHead(304);
      res.end();
      return;
    }
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(cache.json);
    return;
  }
  var filePath = pathname === '/' ? '/index.html' : pathname;
  const vendor = displayFiles.get(filePath);
  if (!(vendor || filePath === '/index.html' || /^\/(css|js)\/[\w.-]+\.(css|js)$/.test(filePath) ||
      /^\/assets\/(campus|metrics|ginkgo|bridge|arcade|engravings|spring|summer|winter|study|walk|stacks)\.webp$/.test(filePath))) { res.writeHead(404); res.end('Not Found'); return; }
  filePath = vendor ? path.join(ROOT,'node_modules',vendor) : path.join(ROOT, filePath);
  if (!filePath.startsWith(ROOT + path.sep)) { res.writeHead(403); res.end('Forbidden'); return; }
  var ext = path.extname(filePath);
  var ct = ext === '.webp' ? 'image/webp' : ext === '.woff2' ? 'font/woff2' : MIME[ext] || 'application/octet-stream';
  fs.readFile(filePath, function(err, content) {
    if (err) { res.writeHead(err.code === 'ENOENT' ? 404 : 500); res.end(err.code === 'ENOENT' ? 'Not Found' : 'Error'); return; }
    res.writeHead(200, { 'Content-Type': ct, 'Cache-Control': vendor ? 'private, max-age=86400' : 'no-cache' }); res.end(content);
  });
});

server.on('error', function(err) { if (err.code === 'EADDRINUSE') { console.error('端口 '+PORT+' 被占用'); process.exit(1); } else throw err; });
server.listen(PORT, process.env.HR_HOST || undefined, function() {
  console.log('服务器已启动: http://localhost:' + PORT);
  console.log('数据来源: ' + EXCEL_PATH);
});
