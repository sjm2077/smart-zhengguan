
import re
from collections import Counter

STOP_PHRASES = {
    '研究','分析','机制','路径','模式','视角','背景','体系','问题','发展','建设','实践',
    '年度','基于','面向','我国','中国','新时代','探索','评价','评估','影响','对策','创新',
}

DOMAIN_TERMS = [
    '数字政府','数字治理','区块链','人工智能','大数据','智慧城市','公共政策','政策执行',
    '绩效评估','社区治理','基层治理','应急管理','公共安全','公共服务','社会保障','乡村振兴',
    '政府改革','行政管理','营商环境','共同富裕','国家治理','治理现代化','政治思想','比较政治',
    '政治制度','政党政治','党的建设','民主治理','全过程人民民主','法治','政治参与','国家建构',
    '全球治理','国际组织','地缘政治','国际安全','区域国别','中美关系','大国关系','战略竞争',
    '国际秩序','一带一路','区域合作','多边合作','气候治理','能源安全','海洋治理','公共卫生',
    '马克思主义','中国特色社会主义','中国式现代化','意识形态','理论创新','文化自信','制度优势',
]

COUNTRY_REGION_RULES = [
    ('美国','北美'),('中美','北美'),('加拿大','北美'),
    ('墨西哥','拉美'),('巴西','拉美'),('拉美','拉美'),
    ('英国','欧洲'),('法国','欧洲'),('德国','欧洲'),('欧盟','欧洲'),('欧洲','欧洲'),
    ('日本','亚洲'),('韩国','亚洲'),('东亚','亚洲'),('东南亚','亚洲'),('印度','亚洲'),('亚洲','亚洲'),
    ('中东','亚洲'),('俄罗斯','欧洲'),('非洲','非洲'),('澳大利亚','大洋洲'),('大洋洲','大洋洲'),
]

DIRECTION_RULES = {
    '科学社会主义系': [
        ('中国特色社会主义',['中国特色社会主义','社会主义']),
        ('国家治理与现代化',['国家治理','治理现代化','中国式现代化']),
        ('党的建设与政党治理',['党建','党的建设','政党治理','政党']),
        ('共同富裕与社会发展',['共同富裕','社会发展','民生']),
        ('马克思主义理论',['马克思主义','理论创新','意识形态']),
    ],
    '政治学系': [
        ('政治思想与理论',['政治思想','思想','理论']),
        ('比较政治与制度',['比较政治','政治制度','制度','政体']),
        ('政党政治',['政党','党建']),
        ('民主与治理',['民主','治理','全过程人民民主']),
        ('公共政策与智库',['政策','智库','咨询']),
    ],
    '国际政治系': [
        ('地缘政治与区域格局',['地缘政治','地缘','区域','格局']),
        ('大国关系与战略竞争',['大国','战略竞争','中美','博弈']),
        ('全球治理与国际组织',['全球治理','国际组织','多边']),
        ('区域国别研究',['区域国别','国别','东亚','欧洲','非洲','中东','东南亚']),
        ('国际安全',['国际安全','安全','防务','冲突','军备']),
    ],
    '公共管理系': [
        ('数字治理',['数字政府','数字治理','大数据','人工智能','智慧城市']),
        ('公共政策',['公共政策','政策执行','政策','评估']),
        ('社区与基层治理',['社区治理','基层治理','社区','基层']),
        ('应急与风险治理',['应急管理','公共安全','风险治理','应急']),
        ('公共服务与社会保障',['公共服务','社会保障','民生']),
        ('政府改革与行政管理',['政府改革','行政管理','营商环境','行政改革']),
    ],
}

def clean_title(text):
    text = (text or '').strip()
    text = re.sub(r'[\s《》“”"\'（）()【】\[\]：:；;，,。.!！?？、/\\\-—_]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()

def infer_keywords(text, limit=8):
    clean = clean_title(text)
    found = []
    for term in DOMAIN_TERMS:
        if term in clean and term not in found:
            found.append(term)

    chunks = re.split(r'[ 与和及的]', clean)
    for chunk in chunks:
        chunk = chunk.strip()
        chunk = re.sub(r'^(基于|面向|关于|我国|中国)', '', chunk)
        chunk = re.sub(r'(研究|分析|机制|路径|模式|体系|建设|实践|评价|评估|问题)$', '', chunk)
        if 2 <= len(chunk) <= 10 and chunk not in STOP_PHRASES and chunk not in found:
            found.append(chunk)

    return found[:limit]

def infer_direction(dept_name, text):
    rules = DIRECTION_RULES.get(dept_name, [])
    scores = []
    for label, keywords in rules:
        score = sum(1 for keyword in keywords if keyword in (text or ''))
        if score:
            scores.append((score, label))
    scores.sort(key=lambda x: (-x[0], x[1]))
    return scores[0][1] if scores else ''

# Additional bilingual terms, kept separate from the legacy one-label classifier.
DIRECTION_TERMS = {
    '地缘政治与区域格局': ['geopolitics','regional order','regional integration','地缘战略','区域合作','区域秩序','国际格局'],
    '大国关系与战略竞争': ['great power','us-china','china-us','sino-us','strategic competition','major power','中俄','中欧','中日','美国对华','大国关系','战略关系'],
    '全球治理与国际组织': ['global governance','international organization','united nations','multilateral','world order','联合国','国际制度','全球秩序','国际合作'],
    '区域国别研究': ['east asia','southeast asia','country studies','european union','africa','middle east','japan','korea','中国与','日本','韩国','美国','俄罗斯','欧盟','拉美'],
    '国际安全': ['international security','national security','military','armed conflict','security dilemma','terrorism','战争','外交安全','战略安全','安全治理'],
    '政治思想与理论': ['political theory','political thought','political philosophy','政治哲学','政治理论'],
    '比较政治与制度': ['comparative politics','institutions','political system','比较制度','制度变迁'],
    '政党政治': ['political party','party politics','party system','政党制度','党的领导'],
    '民主与治理': ['democracy','governance','民主政治','政治参与'],
    '公共政策与智库': ['public policy','think tank','policy making','决策咨询'],
    '中国特色社会主义': ['socialism','中国式现代化','社会主义道路'],
    '国家治理与现代化': ['modernization','governance','国家治理体系','社会治理'],
    '党的建设与政党治理': ['party building','party governance','中国共产党','从严治党'],
    '共同富裕与社会发展': ['common prosperity','social development','社会公平','乡村振兴'],
    '马克思主义理论': ['marxism','marxist','马克思','历史唯物主义'],
    '数字治理': ['digital governance','digital government','artificial intelligence','e-government','数字化'],
    '公共政策': ['public policy','policy implementation','policy evaluation'],
    '社区与基层治理': ['community governance','grassroots','community','村庄','乡村治理'],
    '应急与风险治理': ['emergency management','risk assessment','disaster','risk governance','韧性','灾害','危机管理'],
    '公共服务与社会保障': ['public service','social security','social welfare','health insurance','养老','医疗保险','社会福利'],
    '政府改革与行政管理': ['public administration','administrative reform','government reform','bureaucracy','政府绩效','政府管理'],
}

# Terms grounded in the disciplines, including terminology from recent publications.
DIRECTION_TERMS['数字治理'] += ['算法','数字平台','数字形式主义','数字孪生','政务数字化','algorithm','digital twin','automated decision','human-machine']
DIRECTION_TERMS['政府改革与行政管理'] += ['行政负担','政务服务','政府回应','行政人员','公务员','官僚','安全生产','监管','政府信任','government responsiveness','civil servants','public employees','red tape','accountability']
DIRECTION_TERMS['应急与风险治理'] += ['应急决策','风险识别','危机','安全事故','防灾','emergency','crisis','risk','warning information','resilience']
DIRECTION_TERMS['公共服务与社会保障'] += ['社会保险','基本医疗保险','公共服务均衡','生活质量','医疗','社会救助','quality of life','health policy','social insurance']
DIRECTION_TERMS['社区与基层治理'] += ['村庄','驻村','街巷','党建引领','城市更新','社区建设','resettlement','city governance']
DIRECTION_TERMS['公共政策'] += ['政策创新','政策扩散','政策变迁','政策工具','政策执行','policy diffusion','policy uncertainty']
DIRECTION_TERMS['地缘政治与区域格局'] += ['印太','亚太','基础设施联通','一带一路','regional security']
DIRECTION_TERMS['大国关系与战略竞争'] += ['对美','对华','战略竞争','战略自主','战略转型']
DIRECTION_TERMS['区域国别研究'] += ['法国','英国','巴基斯坦','澳菲','南亚','中亚','欧洲','indo-pacific']
DIRECTION_TERMS['全球治理与国际组织'] += ['国际机构','气候治理','全球气候','国际基础设施','多边合作']
DIRECTION_TERMS['政治思想与理论'] += ['卢梭','鲁迅','政治主体性','政治学概念','公民','民族主义']
DIRECTION_TERMS['民主与治理'] += ['人民城市','政治行为','公共生活']
DIRECTION_TERMS['政党政治'] += ['共产党','先锋队','工党','政党','统一战线']
DIRECTION_TERMS['党的建设与政党治理'] += ['党的领导','党史党建','党的作风','自我革命','统一战线']
DIRECTION_TERMS['共同富裕与社会发展'] += ['民生治理','人口发展','脱贫','返贫','社会保障']
DIRECTION_TERMS['马克思主义理论'] += ['资本主义','苏东','社会主义现代化']
DIRECTION_TERMS['中国特色社会主义'] += ['社会主义现代化','中国式现代化']

def archive_directions(dept_name, text):
    text = (text or '').casefold()
    result = []
    for label, words in DIRECTION_RULES.get(dept_name, []):
        if any((re.search(r'(?<![a-z])'+re.escape(word.casefold())+r'(?![a-z])',text)
                if word.isascii() else word in text)
               for word in words + DIRECTION_TERMS.get(label, [])):
            result.append(label)
    return result


# Canonical country/region aliases, counted once even across Chinese/English variants.
GEO_ALIASES = {
    '美国':('北美','美国','中美','American','United States','U.S.','USA','Biden','Trump','拜登','特朗普'),
    '加拿大':('北美','加拿大','Canada'),
    '欧盟':('欧洲','欧盟','European Union','EU'),
    '德国':('欧洲','德国','Germany','German'), '法国':('欧洲','法国','France','French'),
    '英国':('欧洲','英国','Britain','British','United Kingdom','UK','脱欧'),
    '俄罗斯':('欧洲','俄罗斯','中俄','俄乌','Russia','Russian'),
    '乌克兰':('欧洲','乌克兰','俄乌','Ukraine','Ukrainian'),
    '日本':('亚洲','日本','中日','中日韩','Japan','Japanese'),
    '韩国':('亚洲','韩国','中韩','中日韩','South Korea','Korean'),
    '印度':('亚洲','印度','中印','India','Indian'),
    '巴基斯坦':('亚洲','巴基斯坦','Pakistan'), '东盟':('亚洲','东盟','ASEAN'),
    '新加坡':('亚洲','新加坡','Singapore'), '马来西亚':('亚洲','马来西亚','Malaysia'),
    '印度尼西亚':('亚洲','印度尼西亚','印尼','Indonesia'),
    '菲律宾':('亚洲','菲律宾','Philippines'),
    '越南':('亚洲','越南','Vietnam'), '泰国':('亚洲','泰国','Thailand'),
    '南非':('非洲','南非','South Africa'), '巴西':('拉美','巴西','Brazil'),
    '墨西哥':('拉美','墨西哥','Mexico'), '澳大利亚':('大洋洲','澳大利亚','Australia'),
    '中东':('亚洲','中东','Middle East'), '中亚':('亚洲','中亚','Central Asia'),
    '南亚':('亚洲','南亚','South Asia'), '东南亚':('亚洲','东南亚','Southeast Asia'),
    '东北亚':('亚洲','东北亚','Northeast Asia'), '东亚':('亚洲','东亚','East Asia'),
    '北极':('','北极','Arctic'), '印太':('','印太','Indo-Pacific'),
}
REGION_ONLY = {'北美':'北美','欧洲':'欧洲','非洲':'非洲','拉美':'拉美','大洋洲':'大洋洲','亚洲':'亚洲'}

def _term_in(term, text):
    if term.isascii():
        return bool(re.search(r'(?<![a-z0-9])'+re.escape(term.casefold())+r'(?![a-z0-9])',text.casefold()))
    # Avoid recognizing 印度 as part of 印度尼西亚.
    if term == '印度':
        return bool(re.search(r'印度(?!尼西亚)', text))
    if term == '东亚':
        return bool(re.search(r'(?<!北)东亚',text))
    return term in text

def geo_mentions(text):
    text = text or ''
    matches = {name: values[0] for name,values in GEO_ALIASES.items()
               if any(_term_in(alias,text) for alias in values[1:])}
    for token, region in REGION_ONLY.items():
        if token in text and region not in matches.values():
            matches[token] = region
    return matches

def infer_geo(text):
    locations=geo_mentions(text)
    return '、'.join(locations), next((r for r in locations.values() if r), '')

# Specific bilingual concepts; only count where present in a title/keywords.
TOPIC_ALIASES = {
    '全球气候治理':('global climate governance','气候治理','全球气候治理'),
    '清洁能源':('clean energy','清洁能源'), '能源转型':('energy transition','能源转型'),
    '能源外交':('energy diplomacy','清洁能源外交','能源外交'),
    '碳中和':('carbon neutrality','碳中和'), '气候安全':('climate security','气候安全'),
    '气候变化':('climate change','气候变化'), '能源正义':('energy justice','能源正义'),
    '能源危机':('energy crisis','能源危机'), '能源安全':('energy security','能源安全'),
    '关键矿产':('critical minerals','关键矿产'), '公正转型':('just transition','公正转型'),
    '战略文化':('strategic culture','strategic cultures','战略文化'),
    '战略自主':('strategic autonomy','战略自主'), '国际秩序':('international order','world order','世界秩序','国际秩序'),
    '国际组织':('international organization','international organizations','国际组织','国际机构'),
    '国际合作':('international cooperation','国际合作'), '国际安全':('international security','国际安全'),
    '区域合作':('regional cooperation','regional integration','区域合作','区域一体化','区域联通'),
    '多边主义':('multilateralism','多边主义'), '全球治理':('global governance','全球治理'),
    '地缘政治':('geopolitics','地缘政治','地缘战略','地缘博弈'),
    '战略竞争':('strategic competition','战略竞争','大国竞争'),
    '人类命运共同体':('人类命运共同体',), '全球化':('globalization','全球化'),
    '国际制度':('international institutions','国际制度'), '国家软实力':('soft power','软权力','软实力'),
    '话语权':('话语权','discourse power'), '身份建构':('身份建构','身份构建','identity construction'),
    '霸权':('hegemony','霸权'), '安全合作':('security cooperation','安全合作'),
    '国际贸易':('international trade','国际贸易'), '政治参与':('political participation','政治参与'),
    '绿色发展':('green development','绿色发展','绿色联通','绿色转型'),
    '乌克兰危机':('Ukraine crisis','乌克兰危机'), '政治转型':('political transition','政治转型'),
    '社会主义运动':('社会主义运动','共产主义运动'), '政党政治':('party politics','政党政治','议会左翼'),
    '关系主义':('relationalism','关系主义'), '绿色产业':('绿色产业','green industry'),
    '对外政策':('foreign policy','对外政策','对华政策'), '政治经济':('political economy','政治经济'),
}

def keyword_cloud(rows, limit=40, department=None):
    counter = Counter()
    aliases = dict(TOPIC_ALIASES) if department == '国际政治系' else {}
    terms = list(DOMAIN_TERMS)
    if department:
        for label, words in DIRECTION_RULES.get(department, []):
            terms.extend(t for t in words+DIRECTION_TERMS.get(label,[]) if len(t)>=2 and t not in {'思想','理论','治理','制度','政策','安全','区域','格局','基层','社区'})
    for row in rows:
        raw = getattr(row, 'keywords', '') or ''
        title = getattr(row, 'project_name', '') or getattr(row, 'title', '') or ''
        text = title+' '+raw
        words = [w.strip(' ?？“”《》\t') for w in re.split(r"[;；、，,|\n]+", raw) if w.strip()]
        words = {w for w in words if 2 <= len(w) <= 24 and w not in STOP_PHRASES
                 and (not re.search(r"[\u4e00-\u9fff]", w) or len(w) <= 12)}
        # Preserve explicit metadata, while also extracting specific title concepts.
        if department:
            words.update(t for t in terms if not t.isascii() and _term_in(t,text))
        elif not words:
            words.update(t for t in DOMAIN_TERMS if t in title)
        for canonical, variants in aliases.items():
            if any(_term_in(t,text) for t in variants):
                words.difference_update(t for t in variants if t != canonical)
                words.add(canonical)
        if department == '国际政治系':
            words.update(geo_mentions(text))
        counter.update(words)
    return [{'name': n,'value':v} for n,v in sorted(counter.items(),key=lambda x:(-x[1],x[0]))[:limit]]

def cloud_with_context(current, historical, limit=36):
    """Use historical topics as a separate reference when a year is sparse."""
    result=[{**x,'scope':'selected'} for x in current[:limit]]
    seen={x['name'] for x in result}
    if len(result)<24:
        result.extend({**x,'scope':'historical'} for x in historical if x['name'] not in seen)
    return result[:limit]

def direction_counts(rows, labels):
    c = Counter()
    for row in rows:
        direction = (getattr(row, 'research_direction', '') or '').strip()
        if direction:
            c[direction] += 1
    return [c.get(label, 0) for label in labels]

def geo_counts(rows):
    c = Counter()
    for row in rows:
        region = (getattr(row, 'region', '') or '').strip()
        if region:
            c[region] += 1
    regions = ['亚洲','欧洲','北美','拉美','非洲','大洋洲']
    return regions, [c.get(r, 0) for r in regions]
