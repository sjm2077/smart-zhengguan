"""Conservative extraction: explicit profile labels only; no inferred personal facts."""
import json, re, hashlib
from pathlib import Path
from collect_official import Tree, clean
ROOT=Path(__file__).resolve().parent.parent
D=ROOT/'data/official'
DATE='2026-11-20'
ADMIN='https://pspa.sdu.edu.cn/info/1174/16153.htm'
home=(D/'e1c5640c0fd0b279.html').read_text(encoding='utf8')
from urllib.parse import urljoin
LEAD=next((urljoin('https://pspa.sdu.edu.cn/',n.attrs['href']) for n in Tree(home).root.nodes() if n.tag=='a' and clean(n.text())=='现任领导'),'https://pspa.sdu.edu.cn/xygk/xrld.htm')
profiles=json.loads((D/'profiles.json').read_text(encoding='utf8'))
people={p['name']:dict(p,roles=[]) for p in profiles}
# Manually reviewed transcription of the cached official administration page.
offices=[('学院办公室','丁恺 薛璇 张博 鲁慧慧 何鲁燕'),('党务、组织工作办公室','胡希云'),('人事工作办公室','宋柏锟'),('团委、学生工作办公室','臧丽丽 赵玉洁 孔维彦 张苗 王之夏'),('本科生教务办公室','张恒 杜宇菲'),('研究生教务办公室','纪超群 尚丽'),('科研工作办公室','孙青云'),('外事工作办公室','马腾骏'),('MPA教育中心办公室','丁恺 王深 王娜 李欣然 曲美洁 白淼 李丽'),('学院机关党支部','石莹')]
for dept,names in offices:
 for name in names.split():
  if name not in people:people[name]=dict(name=name,department=dept,title='未公开',category='行政人员',url=ADMIN,index=ADMIN,text='',lines=[],error='',roles=[])
  elif dept not in people[name]['department']:people[name]['department']+=' / '+dept
leaders={'马奔':'院长、党委副书记','马勇':'党委书记','朱贵昌':'副院长','石莹':'党委副书记','孙宗锋':'副院长','张海英':'党委副书记','楼苏萍':'副院长','刘琳':'副院长','丁恺':'院长助理'}
for name,role in leaders.items():
 if name not in people:people[name]=dict(name=name,department='学院领导',title='未公开',category='行政人员',url=LEAD,index=LEAD,text='',lines=[],error='',roles=[])
 people[name]['roles'].append(role)
schema=json.loads((D/'schema.json').read_text(encoding='utf8'))
extra=['人员类别','所属系所','公开学历','来源链接','名录来源','采集日期','数据说明']
schema['教职工主表']+=extra
for name in schema:
 if name!='教职工主表':schema[name]+=['来源链接','采集日期','数据说明']
sheets={name:[headers] for name,headers in schema.items()}
def add(sheet,values):sheets[sheet].append([values.get(h,'未公开') for h in schema[sheet]])
review=[]
for p in people.values():
 ident='X-SDU-'+hashlib.sha256(p['name'].encode()).hexdigest()[:10].upper()
 lines=p['lines']; text=p['text']
 # Profile sidebar belongs to the teacher; student detail below does not.
 if p['name']=='王鹏权':lines=lines[:next((i for i,l in enumerate(lines) if '当前位置' in l),len(lines))]
 def label(key):
  for i,line in enumerate(lines):
   m=re.match(r'^'+re.escape(key)+r'\s*[：:]\s*(.*)$',line)
   if m:return m[1].strip() or (lines[i+1] if i+1<len(lines) and '：' not in lines[i+1] else '')
  return ''
 degree_label=label('学历'); degree='未公开'
 if '博士' in degree_label and '毕业' in degree_label:degree='博士'
 elif '硕士' in degree_label and '毕业' in degree_label:degree='硕士'
 elif ('本科' in degree_label or '大学' in degree_label) and '毕业' in degree_label:degree='本科'
 note='官网名录在列；不据此推断在职或离退休状态。X-SDU为虚拟关联编号，X-未公开为证件占位符。'
 if p['error'] or (p['category']!='行政人员' and not text):note+='个人页未能读取，仅保留名录事实。'
 if p['name']=='王鹏权':note+='名录链接为学生详情页，仅采集教师侧栏。'
 src={'来源链接':p['url'],'名录来源':p['index'],'采集日期':DATE,'数据说明':note}
 add('教职工主表',dict(src,工号=ident,姓名=p['name'],性别=label('性别') if label('性别') in ('男','女') else '未公开',身份证号='X-未公开-'+ident[6:],人员类别=p['category'],所属系所=p['department'],公开学历=degree))
 if p['title']!='未公开':add('专业技术职务',dict(src,工号=ident,职称=p['title'],专业=label('学科') or '未公开',来源链接=p['index'],数据说明='职称按官方名录分组；不是职称取得日期。'))
 if degree!='未公开':add('学习经历',dict(src,工号=ident,**{'学历/学位':degree,'毕业院校':label('毕业院校') or '未公开','数据说明':'官网学历字段：'+degree_label+'；起止日期未提取，不补造日期。'}))
 for role in p['roles']:add('党政职务',dict(src,工号=ident,职务名称=role,任职部门='政治学与公共管理学院',来源链接=LEAD,数据说明='现任领导页面列示职务，任职起始日期未公开。'))
 review.append({'name':p['name'],'id':ident,'degree':degree,'degreeEvidence':degree_label,'category':p['category'],'source':p['url'],'detailAvailable':bool(text),'note':note})
sheets['数据说明']=[['事项','统计/规则','范围','来源链接','采集日期','说明'],['数据性质','官网公开人员快照','合并教师、博士后、行政及领导名录','https://pspa.sdu.edu.cn/jytd/qzjs.htm',DATE,'不是内部人事台账，无法保证官网人员全部在职。'],['去重人数',len(people),'姓名标准化去重',ADMIN,DATE,'领导与教师/行政兼职合并，保留多职务；同名歧义需后续人工核实。'],['缺失规则','未公开','所有未披露或未可靠提取字段','',DATE,'未公开不等于没有；不推断生日、政治面貌、家庭、绩效、编制。'],['虚拟标识','X-SDU-* / X-未公开-*','关联编号 / 身份证占位符','',DATE,'均为虚拟占位，不是有效工号或身份证号。'],['学历口径','仅明确学历字段且已毕业','公开学历','',DATE,'不从博士生导师、博士后身份或学生详情推断学位。'],['抓取异常',7,'6个请求失败、1个空页面','',DATE,'名录事实保留；详情缺失。'],['未采集业务','空表','绩效、考核、家庭、薪酬等','',DATE,'未公开或未结构化核实，不虚构记录，也不作为零业绩。']]
(D/'workbook-data.json').write_text(json.dumps({'sheets':sheets},ensure_ascii=False,indent=2),encoding='utf8')
(D/'extraction-review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf8')
from collections import Counter
print(json.dumps({'people':len(people),'categories':dict(Counter(p['category'] for p in people.values())),'degrees':dict(Counter(p['degree'] for p in review)),'leaderSource':LEAD},ensure_ascii=False))
