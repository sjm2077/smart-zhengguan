# -*- coding: utf-8 -*-
"""学院官网真实数据接口（主门户大屏 / 师生画像 / 词云 / 智能预警 / 树洞 / 登录页）。

research_system 的 Django ``DATABASES`` 指向 SQLite（只存子系统业务表），
而学院官网（pspa.sdu.edu.cn）爬虫采集的数据落在本机 MySQL ``zhhengguan_research``：

    api_pspa_stat          《学院简介》《师资队伍》原文指标 24 条
    api_pspa_teacher       全职教师名录 93 人（含个人主页 / 研究方向）
    api_pspa_achievement   学术成果 597 条
    api_pspa_notice        通知公告 899 条（含正文）
    api_pspa_leader        现任领导 9 人
    api_realteacherscore   教师绩效评分 103 人（2024 年度，学院真实评分表）
    api_teacherpaper       教师论文分级（A+/A/B/C/D）
    api_teacherresearch    教师项目数
    api_teacheraward       教师获奖
    api_guanwangpaper      官网论文题录 375 篇（含关键词）
    api_teachingcourse / api_teachinggrade / api_cnkipaper  教学快照与 CNKI 题录

本模块只做**只读**查询，全部数字来自上述真实表；连接失败时返回 503 与
明确的 ``error`` 字段，前端会展示"数据加载失败"，绝不编造。

连接参数可用环境变量覆盖：
``PSPA_MYSQL_HOST`` / ``PSPA_MYSQL_PORT`` / ``PSPA_MYSQL_USER`` /
``PSPA_MYSQL_PASSWORD`` / ``PSPA_MYSQL_DB``。
"""
import os
import re
import threading
import time
from collections import Counter
from functools import wraps

from django.http import JsonResponse

# ---------------------------------------------------------------------------
# MySQL 只读访问
# ---------------------------------------------------------------------------
MYSQL_HOST = os.getenv('PSPA_MYSQL_HOST', '127.0.0.1')
MYSQL_PORT = int(os.getenv('PSPA_MYSQL_PORT', '3306'))
MYSQL_USER = os.getenv('PSPA_MYSQL_USER', 'root')
MYSQL_PASSWORD = os.getenv('PSPA_MYSQL_PASSWORD', 'root')
MYSQL_DB = os.getenv('PSPA_MYSQL_DB', 'zhhengguan_research')

SOURCE = 'pspa.sdu.edu.cn（学院官网爬虫采集 + 学院绩效评分表）'
SNAPSHOT_TTL = 180      # 业务数据快照缓存：3 分钟
WORDCLOUD_TTL = 600     # 词云（jieba 分词）缓存：10 分钟


def _connect():
    import pymysql
    from pymysql.cursors import DictCursor
    return pymysql.connect(
        host=MYSQL_HOST, port=MYSQL_PORT, user=MYSQL_USER,
        password=MYSQL_PASSWORD, database=MYSQL_DB,
        charset='utf8mb4', cursorclass=DictCursor,
        connect_timeout=5, read_timeout=60, write_timeout=30,
        autocommit=True,
    )


def _error_response(exc):
    return JsonResponse(
        {
            'error': '官网数据接口不可用：%s' % exc,
            'hint': '请确认本机 MySQL 已启动且 zhhengguan_research 库可访问（%s:%s/%s）'
                    % (MYSQL_HOST, MYSQL_PORT, MYSQL_DB),
            'source': SOURCE,
        },
        status=503,
        json_dumps_params={'ensure_ascii': False},
    )


def _json_view(fn):
    """统一异常处理 + 中文不转义。"""
    @wraps(fn)
    def wrapper(request, *args, **kwargs):
        try:
            payload = fn(request, *args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - 需要把失败原因回传给前端
            return _error_response(exc)
        return JsonResponse(payload, json_dumps_params={'ensure_ascii': False})
    return wrapper


# ---------------------------------------------------------------------------
# 进程内缓存（开发环境足够；数据每 3 分钟自动刷新）
# ---------------------------------------------------------------------------
_cache = {}
_cache_lock = threading.Lock()


def _cached(key, producer, ttl=SNAPSHOT_TTL):
    """进程内缓存：读命中原样返回；未命中时在锁外构建，避免阻塞其他接口。"""
    now = time.time()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    value = producer()
    with _cache_lock:
        _cache[key] = (time.time(), value)
    return value


# ---------------------------------------------------------------------------
# 通用小工具
# ---------------------------------------------------------------------------
def _num(value, ndigits=None):
    """Decimal/str -> int(整数时) 或 float。"""
    try:
        f = float(value or 0)
    except (TypeError, ValueError):
        return 0
    if ndigits is None:
        return int(f) if abs(f - round(f)) < 1e-9 else round(f, 2)
    return round(f, ndigits)


def _norm_name(name):
    return re.sub(r'\s+', '', name or '')


def _norm_title_text(text):
    """标题归一化：只保留中英文与数字，便于跨表匹配。"""
    return re.sub(r'[^0-9A-Za-z\u4e00-\u9fff]', '', text or '').lower()


def _year_of(date_str):
    m = re.match(r'(\d{4})', str(date_str or ''))
    return m.group(1) if m else ''


def _split_keywords(raw):
    """官网论文关键词：分号/逗号/顿号分隔，去重保序。"""
    parts = re.split(r'[;；,，、\/]+', raw or '')
    seen, out = set(), []
    for p in parts:
        w = p.strip()
        if 2 <= len(w) <= 30 and w not in seen:
            seen.add(w)
            out.append(w)
    return out


def _split_directions(raw):
    """教师主页研究方向：空格 / 顿号 / 逗号分隔。"""
    parts = re.split(r'[、,，;；\/／\s]+', raw or '')
    seen, out = set(), []
    for p in parts:
        w = p.strip(' .。')
        if 2 <= len(w) <= 30 and w not in seen:
            seen.add(w)
            out.append(w)
    return out


def _top_words(counter, limit, cooccur=None, edges=None, edge_min=2):
    """构造词云面板数据 + 共现关系。"""
    words = []
    keep = set(w for w, _ in counter.most_common(limit))
    for name, value in counter.most_common(limit):
        item = {'name': name, 'value': int(value)}
        years = (cooccur or {}).get('years', {}).get(name) if cooccur else None
        if years:
            item['years'] = {str(k): int(v) for k, v in years.items()}
        words.append(item)
    relation = {}
    if cooccur:
        for name in keep:
            rel = cooccur['rel'].get(name)
            if rel:
                relation[name] = [w for w, _ in rel.most_common(6) if w in keep]
    edge_list = []
    if edges:
        for (a, b), cnt in edges.most_common(240):
            if cnt >= edge_min and a in keep and b in keep:
                edge_list.append({'source': a, 'target': b, 'value': int(cnt)})
    return words, relation, edge_list


# ---------------------------------------------------------------------------
# 数据快照（一次查询，各接口复用）
# ---------------------------------------------------------------------------
def _build_snapshot():
    conn = _connect()
    data = {}
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT stat_key, label, value, unit, raw_text FROM api_pspa_stat ORDER BY id')
            data['stats'] = cur.fetchall()

            cur.execute('SELECT name, title, dept, url, research, profile_status '
                        'FROM api_pspa_teacher ORDER BY id')
            data['teachers'] = cur.fetchall()

            cur.execute('SELECT category, title, publish_date, url '
                        'FROM api_pspa_achievement ORDER BY publish_date DESC, id DESC')
            data['achievements'] = cur.fetchall()

            cur.execute('SELECT id, title, publish_date, url, content '
                        'FROM api_pspa_notice ORDER BY publish_date DESC, id DESC')
            data['notices'] = cur.fetchall()

            cur.execute('SELECT post, name, duty, source_url FROM api_pspa_leader ORDER BY id')
            data['leaders'] = cur.fetchall()

            cur.execute('SELECT teacher_name, year, course_score, paper_score, research_score, '
                        'partjob_score, award_score, eduachievement_score, sum_score '
                        'FROM api_realteacherscore ORDER BY id')
            data['scores'] = cur.fetchall()

            cur.execute('SELECT teacher_name, a_plus, a, b, c, d FROM api_teacherpaper')
            data['papers'] = cur.fetchall()

            cur.execute('SELECT teacher_name, project_count, research_score FROM api_teacherresearch')
            data['projects'] = cur.fetchall()

            cur.execute('SELECT teacher_name, award_name, score FROM api_teacheraward ORDER BY id')
            data['awards'] = cur.fetchall()

            cur.execute('SELECT title, keywords, journal, doi, url FROM api_guanwangpaper')
            data['guanwang_papers'] = cur.fetchall()

            cur.execute('SELECT course_code, course_name, credit, hours, course_type '
                        'FROM api_teachingcourse')
            data['courses'] = cur.fetchall()

            cur.execute('SELECT course_name, grade_type, score FROM api_teachinggrade')
            data['grades'] = cur.fetchall()

            cur.execute('SELECT COUNT(*) AS c FROM api_cnkipaper')
            row = cur.fetchone() or {}
            data['cnki_count'] = int(row.get('c') or 0)
    finally:
        conn.close()
    data['updated_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
    return data


def _snapshot():
    return _cached('snapshot', _build_snapshot, SNAPSHOT_TTL)


def _stats_map(snap):
    out = {}
    for row in snap['stats']:
        out[row['stat_key']] = {
            'key': row['stat_key'],
            'label': row['label'],
            'value': _num(row['value']),
            'unit': row['unit'] or '',
            'raw': row['raw_text'] or '',
        }
    return out


def _stat(stats, key, default=0):
    item = stats.get(key)
    return int(item['value']) if item else default


# ---------------------------------------------------------------------------
# 1. 全院总览（大屏 KPI / 培养层次 / 各系规模 / 科研产出）
# ---------------------------------------------------------------------------
# 官网只公布"每年招生规模"，在校生按标准学制换算（页面明确标注"估算"）
ENROLL_LEVELS = [
    # (key, 名称, stat_key, 标准学制/年)
    ('undergrad', '本科生', 'enroll_undergrad', 4),
    ('master', '学术型硕士', 'enroll_master', 3),
    ('doctor', '博士研究生', 'enroll_doctor', 4),
    ('mpa', '公共管理硕士（MPA）', 'enroll_mpa', 3),
    ('intl', '全英文项目留学生', 'enroll_intl', 3),
]


@_json_view
def pspa_college_overview(request):
    stats = _stats_map(_snapshot())

    enrollment = []
    for key, name, stat_key, years in ENROLL_LEVELS:
        per_year = _stat(stats, stat_key)
        enrollment.append({
            'key': key,
            'name': name,
            'per_year': per_year,
            'years': years,
            'in_school': per_year * years,
        })

    by_key = {e['key']: e for e in enrollment}
    undergrad = by_key['undergrad']['in_school']
    graduate = sum(e['in_school'] for e in enrollment if e['key'] != 'undergrad')
    master = by_key['master']['in_school'] + by_key['mpa']['in_school']
    doctor = by_key['doctor']['in_school']
    intl = by_key['intl']['in_school']
    per_year_all = sum(e['per_year'] for e in enrollment)

    faculty = {
        'total': _stat(stats, 'teacher_total'),
        'professor': _stat(stats, 'teacher_professor'),
        'associate': _stat(stats, 'teacher_associate'),
        'lecturer': _stat(stats, 'teacher_lecturer'),
        'postdoc': _stat(stats, 'teacher_postdoc'),
        'phd': _stat(stats, 'teacher_phd'),
        'overseas': _stat(stats, 'teacher_overseas'),
        'supervisor_phd': _stat(stats, 'supervisor_phd'),
        'supervisor_master': _stat(stats, 'supervisor_master'),
    }

    research = {
        'paper_total': _stat(stats, 'paper_total'),
        'paper_cssci': _stat(stats, 'paper_cssci'),
        'paper_ssci': _stat(stats, 'paper_ssci'),
        'book_total': _stat(stats, 'book_total'),
        'thinktank_report': _stat(stats, 'thinktank_report'),
        'project_major': _stat(stats, 'project_major'),
        'project_nssf': _stat(stats, 'project_nssf'),
        'project_nsfc': _stat(stats, 'project_nsfc'),
        'project_ministry': _stat(stats, 'project_ministry'),
        'project_total': (_stat(stats, 'project_major') + _stat(stats, 'project_nssf')
                          + _stat(stats, 'project_nsfc') + _stat(stats, 'project_ministry')),
        'fund_total': _stat(stats, 'fund_total'),
    }

    snap = _snapshot()
    dept_counter = Counter()
    for t in snap['teachers']:
        dept = (t['dept'] or '').strip()
        if dept:
            dept_counter[dept] += 1
    dept_dist = [{'name': name, 'value': int(value)} for name, value in dept_counter.most_common()]

    return {
        'enrollment': enrollment,
        'totals': {
            'undergrad': undergrad,
            'graduate': graduate,
            'master': master,
            'doctor': doctor,
            'intl': intl,
            'all': undergrad + graduate,
            'per_year_all': per_year_all,
        },
        'faculty': faculty,
        'research': research,
        'dept_dist': dept_dist,
        'teacher_count': len(snap['teachers']),
        'achievement_count': len(snap['achievements']),
        'notice_count': len(snap['notices']),
        'estimated': True,
        'method': '在校生 = 官网每年招生规模 × 标准学制（本科4年 / 学硕3年 / 博士4年 / MPA 3年 / 留学生3年）',
        'source': SOURCE,
        'updated_at': snap['updated_at'],
    }


# ---------------------------------------------------------------------------
# 2. 教师职称分布（官网全职教师名录 93 人，按职称归一化）
# ---------------------------------------------------------------------------
TITLE_NORMALIZE = {
    '教授': '教授',
    '副教授': '副教授',
    '副研究员': '副教授',
    '讲师': '讲师',
    '助理研究员': '讲师',
    '博士后': '博士后',
    '全职博士后': '博士后',
}
TITLE_ORDER = ['教授', '副教授', '讲师', '博士后']


def _norm_title(title):
    return TITLE_NORMALIZE.get((title or '').strip(), (title or '未标注').strip())


def _title_counter(teachers):
    counter = Counter()
    for t in teachers:
        counter[_norm_title(t['title'])] += 1
    return counter


@_json_view
def pspa_faculty_title_dist(request):
    snap = _snapshot()
    counter = _title_counter(snap['teachers'])
    ordered = [{'name': name, 'value': int(counter.get(name, 0))}
               for name in TITLE_ORDER if counter.get(name)]
    for name, value in counter.items():
        if name not in TITLE_ORDER:
            ordered.append({'name': name, 'value': int(value)})
    return {
        'data': ordered,
        'total': len(snap['teachers']),
        'source': SOURCE,
        'note': '按教师名录原始职称归一化：副研究员计入副教授、助理研究员计入讲师',
    }


# ---------------------------------------------------------------------------
# 3. 官网权威指标（《学院简介》原文 24 项）
# ---------------------------------------------------------------------------
@_json_view
def pspa_profile(request):
    stats = _stats_map(_snapshot())
    items = list(stats.values())
    data = {key: item['value'] for key, item in stats.items()}
    project_total = (data.get('project_major', 0) + data.get('project_nssf', 0)
                     + data.get('project_nsfc', 0) + data.get('project_ministry', 0))
    return {
        'items': items,
        'data': data,
        'derived': {
            'project_total': int(project_total),
            'enroll_per_year_all': int(
                data.get('enroll_undergrad', 0) + data.get('enroll_master', 0)
                + data.get('enroll_doctor', 0) + data.get('enroll_mpa', 0)
                + data.get('enroll_intl', 0)),
        },
        'count': len(items),
        'source': 'pspa.sdu.edu.cn/xygk/xyjj.htm（《学院简介》原文）',
    }


# ---------------------------------------------------------------------------
# 4. 官网学术成果统计（按年 / 按类别）
# ---------------------------------------------------------------------------
@_json_view
def pspa_achievement_stats(request):
    snap = _snapshot()
    years = Counter()
    cats = Counter()
    for a in snap['achievements']:
        y = _year_of(a['publish_date'])
        if y:
            years[y] += 1
        cats[(a['category'] or '未分类').strip()] += 1
    return {
        'by_year': [{'name': y, 'value': int(c)} for y, c in sorted(years.items())],
        'by_category': [{'name': c, 'value': int(v)} for c, v in cats.most_common()],
        'total': len(snap['achievements']),
        'source': 'pspa.sdu.edu.cn/xsky/xscg.htm（学术成果栏目爬取）',
    }


# ---------------------------------------------------------------------------
# 5. 师生画像（教师名录 + 绩效评分 + 论文分级 + 项目 + 获奖）
# ---------------------------------------------------------------------------
NAN = '—'


def _score_payload(row):
    if not row:
        return None
    return {
        'year': int(row.get('year') or 2024),
        'course': _num(row.get('course_score'), 2),
        'paper': _num(row.get('paper_score'), 2),
        'research': _num(row.get('research_score'), 2),
        'partjob': _num(row.get('partjob_score'), 2),
        'award': _num(row.get('award_score'), 2),
        'eduachievement': _num(row.get('eduachievement_score'), 2),
        'sum': _num(row.get('sum_score'), 2),
    }


@_json_view
def pspa_faculty_portrait(request):
    snap = _snapshot()
    teachers = snap['teachers']

    score_by_name = {_norm_name(r['teacher_name']): r for r in snap['scores']}
    paper_by_name = {_norm_name(r['teacher_name']): r for r in snap['papers']}
    project_by_name = {_norm_name(r['teacher_name']): r for r in snap['projects']}

    award_by_name = {}
    for r in snap['awards']:
        key = _norm_name(r['teacher_name'])
        entry = award_by_name.setdefault(key, {'count': 0, 'names': []})
        entry['count'] += 1
        if r.get('award_name'):
            entry['names'].append(r['award_name'])

    faculty, title_counter, title_matched = [], Counter(), Counter()
    for t in teachers:
        key = _norm_name(t['name'])
        sc = _score_payload(score_by_name.get(key))
        pg_row = paper_by_name.get(key) or {}
        pr_row = project_by_name.get(key) or {}
        aw = award_by_name.get(key)
        title = _norm_title(t['title'])
        title_counter[title] += 1
        if sc:
            title_matched[title] += 1
        faculty.append({
            'name': t['name'],
            'title': title,
            'dept': (t['dept'] or '').strip(),
            'url': t['url'] or '',
            'research': (t['research'] or '').strip(),
            'matched': bool(sc),
            'has_profile': (t['profile_status'] or '') == 'ok',
            'score': sc,
            'paper_grade': {
                'a_plus': int(pg_row.get('a_plus') or 0),
                'a': int(pg_row.get('a') or 0),
                'b': int(pg_row.get('b') or 0),
                'c': int(pg_row.get('c') or 0),
                'd': int(pg_row.get('d') or 0),
            },
            'project': {'project_count': int(pr_row.get('project_count') or 0)},
            'award': {'count': int(aw['count']), 'names': aw['names'][:5]} if aw else {'count': 0, 'names': []},
        })

    # 有绩效评分的教师排在前面，其余保持名录顺序
    faculty.sort(key=lambda f: (0 if f['matched'] else 1, -(f['score']['sum'] if f['score'] else 0)))

    rank = [
        {'name': r['teacher_name'], 'score': _num(r['sum_score'], 2),
         'year': int(r.get('year') or 2024)}
        for r in sorted(snap['scores'], key=lambda x: float(x.get('sum_score') or 0), reverse=True)
    ]

    score_rows = snap['scores']
    score_max = {
        'course': _num(max((float(r['course_score'] or 0) for r in score_rows), default=0), 2),
        'paper': _num(max((float(r['paper_score'] or 0) for r in score_rows), default=0), 2),
        'research': _num(max((float(r['research_score'] or 0) for r in score_rows), default=0), 2),
        'partjob': _num(max((float(r['partjob_score'] or 0) for r in score_rows), default=0), 2),
        'award': _num(max((float(r['award_score'] or 0) for r in score_rows), default=0), 2),
        'eduachievement': _num(max((float(r['eduachievement_score'] or 0) for r in score_rows), default=0), 2),
        'sum': _num(max((float(r['sum_score'] or 0) for r in score_rows), default=0), 2),
    }
    if score_rows:
        n = len(score_rows)
        score_avg = {
            'course': round(sum(float(r['course_score'] or 0) for r in score_rows) / n, 2),
            'paper': round(sum(float(r['paper_score'] or 0) for r in score_rows) / n, 2),
            'research': round(sum(float(r['research_score'] or 0) for r in score_rows) / n, 2),
            'partjob': round(sum(float(r['partjob_score'] or 0) for r in score_rows) / n, 2),
            'award': round(sum(float(r['award_score'] or 0) for r in score_rows) / n, 2),
            'eduachievement': round(sum(float(r['eduachievement_score'] or 0) for r in score_rows) / n, 2),
        }
    else:
        score_avg = {k: 0 for k in ['course', 'paper', 'research', 'partjob', 'award', 'eduachievement']}

    achievement_year = Counter()
    achievement_cat = Counter()
    for a in snap['achievements']:
        y = _year_of(a['publish_date'])
        if y:
            achievement_year[y] += 1
        achievement_cat[(a['category'] or '未分类').strip()] += 1

    notice_year = Counter()
    for n in snap['notices']:
        y = _year_of(n['publish_date'])
        if y:
            notice_year[y] += 1

    paper_kw = Counter()
    for p in snap['guanwang_papers']:
        paper_kw.update(_split_keywords(p['keywords']))

    titles = [
        {'name': name, 'value': int(title_counter.get(name, 0)),
         'matched': int(title_matched.get(name, 0))}
        for name in TITLE_ORDER if title_counter.get(name)
    ]

    overall = {
        'teacher_count': len(teachers),
        'profile_count': sum(1 for t in teachers if (t['profile_status'] or '') == 'ok'),
        'score_matched': sum(1 for f in faculty if f['matched']),
        'score_total': len(score_rows),
        'score_year': int(score_rows[0].get('year') or 2024) if score_rows else 2024,
        'achievement_count': len(snap['achievements']),
        'notice_count': len(snap['notices']),
        'paper_count': len(snap['guanwang_papers']),
        'titles': titles,
        'score_max': score_max,
        'score_avg': score_avg,
        'achievement_year': [{'year': y, 'count': int(c)} for y, c in sorted(achievement_year.items())],
        'achievement_category': [{'name': c, 'value': int(v)} for c, v in achievement_cat.most_common()],
        'notice_year': [{'year': y, 'count': int(c)} for y, c in sorted(notice_year.items())],
        'paper_keywords': [{'name': name, 'value': int(v)} for name, v in paper_kw.most_common(60)],
        'nan': NAN,
        'source': SOURCE,
        'updated_at': snap['updated_at'],
    }

    return {
        'overall': overall,
        'rank': rank,
        'faculty': faculty,
        'source': SOURCE,
        'updated_at': snap['updated_at'],
    }


# ---------------------------------------------------------------------------
# 6. 词云（科研关键词 / 教师研究方向 / 通知公告热词）
# ---------------------------------------------------------------------------
_WC_STOP = {
    '通知', '关于', '学院', '年度', '组织', '评选', '山东大学', '山东省', '政管',
    '工作', '相关', '进行', '情况', '办法', '规定', '要求', '时间', '名单',
    '公示', '公告', '通知公告', '政管学院', '附件', '研究', '社科', '社会科学',
    '人文', '我院', '我校', '全院', '有关', '以上',
}


def _jieba_tags(text, top_k=12):
    try:
        import jieba.analyse
    except Exception:  # 分词库不可用时退化为标题切分
        return []
    tags = jieba.analyse.extract_tags(text or '', topK=top_k)
    out = []
    for t in tags:
        t = t.strip()
        if len(t) < 2 or t.isdigit() or t in _WC_STOP:
            continue
        out.append(t)
    return out


def _pair_key(a, b):
    return (a, b) if a <= b else (b, a)


_TITLE_PREFIX_RE = re.compile(r'^[\[【(（]\s*[^\]】)）]{1,8}\s*[\]】)）]\s*')


def _title_body(raw):
    """去掉栏目前缀（[论文]）与作者前缀（"王某："），得到论文标题本体。"""
    text = _TITLE_PREFIX_RE.sub('', (raw or '').strip())
    for sep in ('：', ':'):
        if sep in text:
            left, right = text.split(sep, 1)
            if len(left.strip()) <= 20 and len(right.strip()) >= 8:
                text = right.strip()
            break
    return text.replace('…', '').replace('...', '').strip()


def _title_key(raw):
    return _norm_title_text(_title_body(raw))


def _build_wordcloud():
    snap = _snapshot()

    # ---- 面板一：官网论文题录关键词（375 篇）----
    research_counter = Counter()
    research_years = {}
    research_rel = {}
    research_edges = Counter()
    papers_kw = []
    for p in snap['guanwang_papers']:
        kws = _split_keywords(p['keywords'])
        papers_kw.append((_title_key(p['title']), kws))
        research_counter.update(kws)
        for i, a in enumerate(kws):
            for b in kws[i + 1:]:
                research_edges[_pair_key(a, b)] += 1

    # 用官网"学术成果"栏目的同题论文补出关键词的年度分布（真实发布日期）
    ach_keys = []
    for a in snap['achievements']:
        if (a['category'] or '').strip() != '论文':
            continue
        year = _year_of(a['publish_date'])
        key = _title_key(a['title'])
        if key and year:
            ach_keys.append((key, year))

    for title_key, kws in papers_kw:
        if not title_key:
            continue
        year = ''
        for ak, ay in ach_keys:
            if ak[:12] in title_key:
                year = ay
                break
        if not year:
            continue
        for w in kws:
            research_years.setdefault(w, Counter())[year] += 1

    for a, b in research_edges:
        research_rel.setdefault(a, Counter())[b] += research_edges[(a, b)]
        research_rel.setdefault(b, Counter())[a] += research_edges[(a, b)]

    research_words, research_map, research_edge_list = _top_words(
        research_counter, 60,
        cooccur={'rel': research_rel, 'years': research_years},
        edges=research_edges, edge_min=2)

    # ---- 面板二：教师主页研究方向 ----
    course_counter = Counter()
    course_rel = {}
    course_edges = Counter()
    for t in snap['teachers']:
        dirs = _split_directions(t['research'])
        course_counter.update(dirs)
        for i, a in enumerate(dirs):
            for b in dirs[i + 1:]:
                course_edges[_pair_key(a, b)] += 1
    for a, b in course_edges:
        course_rel.setdefault(a, Counter())[b] += course_edges[(a, b)]
        course_rel.setdefault(b, Counter())[a] += course_edges[(a, b)]
    course_words, course_map, course_edge_list = _top_words(
        course_counter, 50,
        cooccur={'rel': course_rel, 'years': {}},
        edges=course_edges, edge_min=1)

    # ---- 面板三：通知公告热词（jieba 自动抽取，不是手工词表）----
    eval_counter = Counter()
    eval_years = {}
    eval_rel = {}
    eval_edges = Counter()
    for n in snap['notices']:
        text = '%s。%s' % ((n['title'] or ''), (n['content'] or '')[:1200])
        tags = _jieba_tags(text, top_k=12)
        if not tags:
            continue
        eval_counter.update(tags)
        year = _year_of(n['publish_date'])
        for w in tags:
            eval_years.setdefault(w, Counter())[year] += 1
        for i, a in enumerate(tags):
            for b in tags[i + 1:]:
                eval_edges[_pair_key(a, b)] += 1
    for a, b in eval_edges:
        eval_rel.setdefault(a, Counter())[b] += eval_edges[(a, b)]
        eval_rel.setdefault(b, Counter())[a] += eval_edges[(a, b)]
    eval_words, eval_map, eval_edge_list = _top_words(
        eval_counter, 60,
        cooccur={'rel': eval_rel, 'years': eval_years},
        edges=eval_edges, edge_min=3)

    profiled = sum(1 for t in snap['teachers'] if (t['profile_status'] or '') == 'ok')
    with_dir = sum(1 for t in snap['teachers'] if (t['research'] or '').strip())

    return {
        'panels': {
            'research': research_words,
            'course': course_words,
            'evaluation': eval_words,
        },
        'cooccurrence': {
            'research': research_map,
            'course': course_map,
            'evaluation': eval_map,
        },
        'edges': {
            'research': research_edge_list,
            'course': course_edge_list,
            'evaluation': eval_edge_list,
        },
        'source': {
            'research': '官网论文题录 %d 篇' % len(snap['guanwang_papers']),
            'course': '官网教师个人主页 %d 人（含研究方向 %d 人）' % (profiled, with_dir),
            'evaluation': '官网通知公告 %d 条（jieba 自动抽取）' % len(snap['notices']),
        },
        'notice_docs': len(snap['notices']),
        'updated_at': snap['updated_at'],
    }


@_json_view
def pspa_wordcloud(request):
    return _cached('wordcloud', _build_wordcloud, WORDCLOUD_TTL)


# ---------------------------------------------------------------------------
# 7. 通知公告（树洞资讯 / 预警）
# ---------------------------------------------------------------------------
NOTICE_RULES = [
    ('招生', ('招生', '推免', '免试', '复试', '预报名', '录取', '报考', '调剂', '夏令营', '转专业')),
    ('学位', ('学位', '答辩', '开题', '盲审', '送审')),
    ('招聘', ('招聘', '招收', '博士后', '人才引进', '应聘', '岗位')),
    ('奖助', ('奖学金', '助学金', '资助', '评优', '补贴', '助学')),
    ('学术', ('学术', '讲座', '论坛', '会议', '报告会', '研讨', '工作坊', '征稿')),
    ('公示', ('公示', '公告', '名单', '结果')),
]
CATEGORY_LABEL = {
    '招生': '招生信息', '学位': '学位与论文', '招聘': '人才招聘',
    '奖助': '奖助学金', '学术': '学术活动', '公示': '公示公告', 'notice': '通知公告',
}


def _classify_notice(title):
    text = title or ''
    for category, keywords in NOTICE_RULES:
        if any(k in text for k in keywords):
            return category
    return 'notice'


@_json_view
def pspa_notices(request):
    snap = _snapshot()
    try:
        limit = int(request.GET.get('limit', '20'))
    except (TypeError, ValueError):
        limit = 20
    limit = max(1, min(limit, 200))
    q = (request.GET.get('q') or '').strip()

    rows = snap['notices']
    if q:
        rows = [n for n in rows if q in (n['title'] or '')]

    data = []
    for n in rows[:limit]:
        category = _classify_notice(n['title'])
        data.append({
            'id': n['id'],
            'category': category,
            'categoryLabel': CATEGORY_LABEL.get(category, '通知公告'),
            'title': (n['title'] or '').strip(),
            'date': n['publish_date'] or '',
            'url': n['url'] or '',
            'has_body': bool((n['content'] or '').strip()),
        })
    return {
        'total': len(rows),
        'data': data,
        'source': 'pspa.sdu.edu.cn/tzgg1.htm（通知公告栏目爬取）',
        'updated_at': snap['updated_at'],
    }


# ---------------------------------------------------------------------------
# 8. 学术成果列表
# ---------------------------------------------------------------------------
@_json_view
def pspa_achievements(request):
    snap = _snapshot()
    try:
        limit = int(request.GET.get('limit', '20'))
    except (TypeError, ValueError):
        limit = 20
    limit = max(1, min(limit, 500))
    category = (request.GET.get('category') or '').strip()
    q = (request.GET.get('q') or '').strip()

    rows = snap['achievements']
    if category:
        rows = [a for a in rows if (a['category'] or '').strip() == category]
    if q:
        rows = [a for a in rows if q in (a['title'] or '')]

    data = [{
        'id': None,
        'title': (a['title'] or '').strip(),
        'category': (a['category'] or '未分类').strip(),
        'date': a['publish_date'] or '',
        'url': a['url'] or '',
    } for a in rows[:limit]]
    return {
        'total': len(rows),
        'data': data,
        'source': 'pspa.sdu.edu.cn/xsky/xscg.htm（学术成果栏目爬取）',
        'updated_at': snap['updated_at'],
    }


# ---------------------------------------------------------------------------
# 9. 现任领导（登录页岗位对照）
# ---------------------------------------------------------------------------
@_json_view
def pspa_leaders(request):
    snap = _snapshot()
    data = [{
        'post': (l['post'] or '').strip(),
        'name': (l['name'] or '').strip(),
        'duty': (l['duty'] or '').strip(),
        'url': l['source_url'] or '',
    } for l in snap['leaders']]
    return {
        'data': data,
        'count': len(data),
        'source': 'pspa.sdu.edu.cn/xygk/xrld.htm（现任领导）',
        'updated_at': snap['updated_at'],
    }


# ---------------------------------------------------------------------------
# 10. 科研子系统概览（预警规则：教师评分 / CNKI）
# ---------------------------------------------------------------------------
@_json_view
def real_overview(request):
    snap = _snapshot()
    scores = snap['scores']
    avg = round(sum(float(r['sum_score'] or 0) for r in scores) / len(scores), 1) if scores else 0
    return {
        'teacher_count': len(scores),
        'avg_sum_score': avg,
        'cnki_count': snap['cnki_count'],
        'paper_count': len(snap['guanwang_papers']),
        'year': int(scores[0].get('year') or 2024) if scores else 2024,
        'source': '学院绩效评分表 api_realteacherscore（%d 人）' % len(scores),
        'updated_at': snap['updated_at'],
    }


# ---------------------------------------------------------------------------
# 11. 官网论文关键词（大屏词云）
# ---------------------------------------------------------------------------
@_json_view
def paper_keywords(request):
    snap = _snapshot()
    try:
        limit = int(request.GET.get('limit', '40'))
    except (TypeError, ValueError):
        limit = 40
    limit = max(1, min(limit, 200))
    counter = Counter()
    for p in snap['guanwang_papers']:
        counter.update(_split_keywords(p['keywords']))
    return {
        'data': [{'name': n, 'value': int(v)} for n, v in counter.most_common(limit)],
        'total': sum(counter.values()),
        'papers': len(snap['guanwang_papers']),
        'source': '官网论文题录 %d 篇的原始关键词' % len(snap['guanwang_papers']),
    }


# ---------------------------------------------------------------------------
# 12. 课程类型分布（教学快照 api_teachingcourse）
# ---------------------------------------------------------------------------
COURSE_TYPE_LABEL = {
    'required': '必修课',
    'elective': '选修课',
    'public': '公共课',
    'basic': '基础课',
    'practice': '实践课',
}


@_json_view
def course_type_dist(request):
    snap = _snapshot()
    counter = Counter()
    for c in snap['courses']:
        raw = (c['course_type'] or '').strip().lower()
        counter[COURSE_TYPE_LABEL.get(raw, raw or '未标注')] += 1
    return {
        'data': [{'name': n, 'value': int(v)} for n, v in counter.most_common()],
        'total': len(snap['courses']),
        'source': '教学子系统课程快照 api_teachingcourse（%d 门）' % len(snap['courses']),
    }


# ---------------------------------------------------------------------------
# 13. 成绩及格率（教学快照 api_teachinggrade，取期末成绩）
# ---------------------------------------------------------------------------
@_json_view
def grade_stat(request):
    snap = _snapshot()
    by_type = {}
    for g in snap['grades']:
        kind = (g['grade_type'] or '').strip() or 'unknown'
        bucket = by_type.setdefault(kind, {'total': 0, 'passed': 0})
        bucket['total'] += 1
        if float(g['score'] or 0) >= 60:
            bucket['passed'] += 1
    final = by_type.get('final') or {'total': 0, 'passed': 0}
    rate = round(final['passed'] / final['total'] * 100, 2) if final['total'] else 0
    return {
        'pass_rate': rate,
        'total': final['total'],
        'passed': final['passed'],
        'fail': final['total'] - final['passed'],
        'by_type': {k: {
            'total': v['total'],
            'passed': v['passed'],
            'pass_rate': round(v['passed'] / v['total'] * 100, 2) if v['total'] else 0,
        } for k, v in by_type.items()},
        'source': '教学子系统成绩快照 api_teachinggrade（期末成绩 %d 条）' % final['total'],
    }
