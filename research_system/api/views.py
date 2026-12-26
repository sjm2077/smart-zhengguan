from decimal import Decimal, InvalidOperation
from datetime import date, timedelta
import json
import csv
from collections import Counter
import random
import math
import re

from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from .display_scores import display_score_rows
from .project_scope import business_projects, business_funds, business_budgets, business_cooperations, business_warnings, public_awards_for, showcase_active, SHOWCASE_SOURCE, formal_projects, display_mode
from .project_archive_display import department_awards
from .year_scope import DISPLAY_YEARS, latest_observed
from .presentation_data import PUBLIC_2024, coauthor_graph, teacher_records, real_record_distribution, department_archive
from .models import ResearchPaper, TeacherEducation
from .research_data import canonical_papers
from django.http import HttpResponse, JsonResponse
from django.db import transaction
from django.db.models import (
    Sum,
    Count,
    Avg,
    Max,
    Q,
    F,
)

from .models import (
    User,
    Project,
    FundDetail,
    FundBudget,
    Achievement,
    TeacherScore,
    Cooperation,
    Dept,
    DeptResource,
    RiskWarning
)
from .research_analysis import keyword_cloud, direction_counts, geo_counts

from .research_metrics import teacher_research_metrics, teacher_real_score_rows, teacher_real_years

# ==================================================
# 公共年份工具
# ==================================================

def observed_years(qs, field, end=None, limit=5):
    values = sorted({int(y) for y in qs.values_list(field, flat=True) if y is not None and (end is None or y <= end)})
    return values[-limit:] if limit else values


def observed_value(qs, field, year, amount=False):
    rows = qs.filter(**{field: year})
    return (round(float(rows.aggregate(v=Sum('amount'))['v']), 2) if rows.exists() else None) if amount else (rows.count() if rows.exists() else None)


def get_available_years():
    """获取系统中实际存在科研数据的年份"""
    years = set()

    # 项目年份
    project_years = business_projects().dates(
        'start_date',
        'year'
    )
    years.update(item.year for item in project_years)

    # 经费年份
    fund_years = business_funds().values_list(
        'year',
        flat=True
    ).distinct()
    years.update(year for year in fund_years if year is not None)

    # 成果年份
    achievement_years = Achievement.objects.values_list(
        'publish_year',
        flat=True
    ).distinct()
    years.update(
        year for year in achievement_years
        if year is not None
    )

    # 教师绩效年份
    # 全局年份筛选仅使用原有非演示绩效，避免模拟年份影响其他业务页面。
    score_years = TeacherScore.objects.filter(
        is_demo=False
    ).values_list(
        'year',
        flat=True
    ).distinct()
    years.update(year for year in score_years if year is not None)

    years.update(observed_years(canonical_papers(),'publish_year',limit=None))
    return sorted(years)


def get_latest_year(default=2025):
    """获取系统最新数据年份"""
    years = get_available_years()
    return years[-1] if years else default


def get_recent_years(count=5):
    """获取截至最新数据年份的最近 N 年"""
    latest_year = get_latest_year()
    return list(
        range(
            latest_year - count + 1,
            latest_year + 1
        )
    )
def available_years(request):
    """返回指定业务范围内真实存在的年份及相应筛选选项。"""
    scope = request.GET.get('scope', 'all')
    response_data = {}

    if scope == 'project':
        project_years = business_projects().dates(
            'start_date',
            'year',
            order='DESC'
        )
        years = [item.year for item in project_years]
        subjects = list(
            business_projects()
            .exclude(subject__isnull=True)
            .exclude(subject__exact='')
            .values_list('subject', flat=True)
            .distinct()
            .order_by('subject')
        )
        response_data['subjects'] = subjects

    elif scope == 'fund':
        fund_years = business_funds().values_list(
            'year',
            flat=True
        ).distinct()
        years = sorted(
            {int(year) for year in fund_years if year is not None},
            reverse=True
        )

    elif scope == 'achievement':
        achievement_years = Achievement.objects.values_list(
            'publish_year',
            flat=True
        ).distinct()
        years = sorted(
            {int(year) for year in achievement_years if year is not None},
            reverse=True
        )

        subjects = list(
            Achievement.objects
            .exclude(subject__isnull=True)
            .exclude(subject__exact='')
            .values_list('subject', flat=True)
            .distinct()
            .order_by('subject')
        )
        response_data['subjects'] = subjects

        subject_options = [
            {'value': subject, 'label': subject}
            for subject in subjects
        ]
        has_unclassified = Achievement.objects.filter(
            Q(subject__isnull=True) | Q(subject__exact='')
        ).exists()
        if has_unclassified:
            subject_options.append({
                'value': '__unclassified__',
                'label': '未分类'
            })
        response_data['subject_options'] = subject_options

    else:
        years = sorted(get_available_years(), reverse=True)

    response_data.update({
        'years': DISPLAY_YEARS,
        'observed_years': years,
        'latest_year': latest_observed(years),
    })
    return JsonResponse(response_data)


def fund_trend(request):
    years = observed_years(business_funds().all(),'year')

    data = business_funds().filter(
        year__in=years
    ).values('year').annotate(
        total=Sum('amount')
    )

    result = {
        item['year']: float(item['total'])
        for item in data
    }

    return JsonResponse({
        'years': years,
        'values': [result.get(y) for y in years]
    })
# ==================================================
# 首页概览接口
# ==================================================

# ---------- 1. 顶部卡片数据（当前年份）----------
def main_card(request):
    year = int(request.GET.get('year', get_latest_year()))
    # 在研项目总数（status='在研'）
    project_count = business_projects().filter(status='在研').count()
    # 经费总额（按年份筛选 FundDetail）
    fund_total = business_funds().filter(year=year).aggregate(total=Sum('amount'))['total'] or 0
    # 成果总数（按年份）
    achievement_count = canonical_papers().filter(publish_year=year).count()
    return JsonResponse({
        'project_count': project_count,
        'fund_total': round(fund_total, 2),
        'achievement_count': achievement_count,
    })

# ---------- 2. 六个 mini 卡片数据 ----------
def mini_cards(request):
    year = int(request.GET.get('year', get_latest_year()))
    # 按项目类型统计
    type_counts = business_projects().filter(start_date__year=year).values('project_type').annotate(cnt=Count('id'))
    type_dict = {item['project_type']: item['cnt'] for item in type_counts}
    national = type_dict.get('国家级', 0)
    provincial = type_dict.get('省部级', 0)
    horizontal = type_dict.get('横向', 0)
    # CSSCI 论文数
    cssci_count = Achievement.objects.filter(
        achievement_type='期刊论文', level='CSSCI', publish_year=year
    ).count()
    # 专著/教材数
    monograph_count = Achievement.objects.filter(
        achievement_type='学术著作', publish_year=year
    ).count()
    # 在研率（当年所有项目中在研的比例）
    total_projects = business_projects().filter(start_date__year=year).count()
    ongoing = business_projects().filter(status='在研', start_date__year=year).count()
    ongoing_rate = round(ongoing / total_projects * 100) if total_projects else None
    return JsonResponse({
        'published_annual': PUBLIC_2024,
        'national': national,
        'provincial': provincial,
        'horizontal': horizontal,
        'cssci': cssci_count,
        'monograph': monograph_count,
        'ongoing_rate': ongoing_rate,
    })

# ---------- 3. 趋势数据（用于主图及小趋势图）----------

def trend_project_fund(request):
    """返回经费和项目数两个序列，用于双轴图"""
    years_param = request.GET.get('years')
    if years_param:
        years = [
            int(y)
            for y in years_param.split(',')
            if y.strip()
        ]
    else:
        years = sorted(set(observed_years(business_projects().all(),'start_date__year')) | set(observed_years(business_funds().all(),'year')))[-5:]
    
    fund_data = []
    proj_data = []
    for y in years:
        fund = observed_value(business_funds().all(),'year',y,True)
        proj = observed_value(business_projects().all(),'start_date__year',y)
        fund_data.append(fund)
        proj_data.append(proj)
    return JsonResponse({'years': years, 'fund': fund_data, 'project': proj_data})

# ---------- 4. 教师项目数量 TOP10 ----------
def teacher_top_projects(request):
    limit = int(request.GET.get('limit', 10))
    # 按负责人分组计数
    top_teachers = business_projects().values('leader__real_name').annotate(cnt=Count('id')).order_by('-cnt')[:limit]
    names = [item['leader__real_name'] for item in top_teachers][::-1]  # 反转用于横向柱状图
    counts = [item['cnt'] for item in top_teachers][::-1]
    return JsonResponse({'names': names, 'values': counts})

# ---------- 5. 子学科气泡图数据 ----------
def dept_bubble(request):
    depts = Dept.objects.all()
    result = []
    for dept in depts:
        # 成果数量
        achievement_count = Achievement.objects.filter(dept=dept).count()
        # 学术影响力（平均被引次数）
        avg_citation = Achievement.objects.filter(dept=dept).aggregate(avg=Avg('citation_count'))['avg'] or 0
        # 团队人数（教师数）
        teacher_count = User.objects.filter(dept=dept, role='teacher').count()
        # 经费总额（该系所有项目的 FundDetail 总和，按项目关联）
        fund_total = business_funds().filter(project__dept=dept).aggregate(total=Sum('amount'))['total'] or 0
        result.append({
            'name': dept.dept_name,
            'achievement': achievement_count,
            'influence': round(avg_citation, 1),
            'teacher_count': teacher_count,
            'fund': round(fund_total, 2),
        })
    return JsonResponse({'data': result})

# ---------- 6. 合作网络图 ----------
def cooperation_network(request):
    raw = request.GET.get("teacher_id", "").strip()
    raw_year = request.GET.get("year", "").strip()
    try:
        teacher_id = int(raw) if raw else None
        year = int(raw_year) if raw_year and raw_year != "all" else None
    except ValueError:
        return JsonResponse({"error": "筛选参数无效"}, status=400)
    if teacher_id is not None and not User.objects.filter(pk=teacher_id, role="teacher").exists():
        return JsonResponse({"error": "未找到教师"}, status=404)
    return JsonResponse(coauthor_graph(teacher_id, year))


def sankey(request):
    year = int(request.GET.get('year', 2025))
    # 节点：来源类型 + 学科
    source_types = ['国家社科', '教育部', '省级项目', '横向课题', '政府委托']
    depts = Dept.objects.all()
    nodes = [{'name': s} for s in source_types] + [{'name': d.dept_name} for d in depts]
    # 构建链接：来源 -> 学科，金额从 FundDetail 聚合（关联 project__dept）
    links = []
    for src in source_types:
        for dept in depts:
            amount = business_funds().filter(
                source_type=src,
                year=year,
                project__dept=dept
            ).aggregate(total=Sum('amount'))['total'] or 0
            if amount > 0:
                links.append({'source': src, 'target': dept.dept_name, 'value': round(amount, 2)})
    return JsonResponse({'nodes': nodes, 'links': links})
# ==================================================
# 科研总览分析接口
# ==================================================

# ---------- 8. 词云数据（静态或从成果标题提取）----------
# 1. 词云接口
def wordcloud(request):
    data = [
        {'name': '数字政府', 'value': 120}, {'name': '公共政策', 'value': 115},
        {'name': '社区治理', 'value': 110}, {'name': '应急管理', 'value': 108},
        {'name': '乡村振兴', 'value': 105}, {'name': '营商环境', 'value': 100},
        {'name': '大数据治理', 'value': 98}, {'name': '公共服务', 'value': 95},
        {'name': '政府改革', 'value': 92}, {'name': '基层治理', 'value': 90},
        {'name': '治理现代化', 'value': 88}, {'name': '政策评估', 'value': 85},
        {'name': '社会治理', 'value': 82}, {'name': '行政体制改革', 'value': 80},
        {'name': '数字治理', 'value': 78}, {'name': '公共管理创新', 'value': 75},
        {'name': '跨部门协同', 'value': 72}, {'name': '智慧治理', 'value': 70},
        {'name': '社会政策', 'value': 68}, {'name': '地方治理', 'value': 65},
        {'name': '政府治理能力', 'value': 62}, {'name': '政策执行', 'value': 60},
        {'name': '公共行政', 'value': 58}, {'name': '行政改革', 'value': 55},
        {'name': '基层公共管理', 'value': 52}, {'name': '政府创新', 'value': 50},
        {'name': '公共服务供给', 'value': 48}, {'name': '治理工具', 'value': 45},
        {'name': '数字经济治理', 'value': 42}, {'name': '政府数字化转型', 'value': 40},
        {'name': '马克思主义', 'value': 95}, {'name': '中国特色社会主义', 'value': 110},
        {'name': '国家治理', 'value': 100}, {'name': '政党治理', 'value': 92},
        {'name': '中国式现代化', 'value': 90}, {'name': '共同富裕', 'value': 88},
        {'name': '全过程人民民主', 'value': 85}, {'name': '人类命运共同体', 'value': 82},
        {'name': '党的建设', 'value': 80}, {'name': '国际共运', 'value': 75},
    ]
    return JsonResponse({'data': data})

# 2. 历年项目数量趋势
def trend_project_count(request):
    qs = business_projects().all()
    raw = request.GET.get('years')
    try:
        years = [int(y) for y in raw.split(',')] if raw else observed_years(qs, 'start_date__year')
    except ValueError:
        return JsonResponse({'error':'年份参数无效'},status=400)
    return JsonResponse({'years': years, 'values': [observed_value(qs, 'start_date__year', y, False) for y in years]})

def trend_fund_total(request):
    qs = business_funds().all()
    raw = request.GET.get('years')
    try:
        years = [int(y) for y in raw.split(',')] if raw else observed_years(qs, 'year')
    except ValueError:
        return JsonResponse({'error':'年份参数无效'},status=400)
    return JsonResponse({'years': years, 'values': [observed_value(qs, 'year', y, True) for y in years]})

def trend_achievement_count(request):
    qs = canonical_papers()
    raw = request.GET.get('years')
    try:
        years = [int(y) for y in raw.split(',')] if raw else observed_years(qs, 'publish_year')
    except ValueError:
        return JsonResponse({'error':'年份参数无效'},status=400)
    return JsonResponse({'years': years, 'values': [observed_value(qs, 'publish_year', y, False) for y in years]})

def _filtered_project_queryset(request):
    """统一解析项目页面的年份和学科筛选条件。"""
    qs = business_projects().all()
    year = request.GET.get('year', 'all')
    subject = request.GET.get('subject', 'all')

    if year not in ('all', '', None):
        try:
            year_value = int(year)
        except (TypeError, ValueError):
            return None, JsonResponse({'error': '年份参数无效'}, status=400)
        qs = qs.filter(start_date__year=year_value)

    if subject not in ('all', '', None):
        qs = qs.filter(subject=subject)

    return qs, None


def project_status_pie(request):
    """按当前年份和学科筛选条件统计项目状态。"""
    qs, error_response = _filtered_project_queryset(request)
    if error_response is not None:
        return error_response

    status_counts = qs.values('status').annotate(count=Count('id'))
    counts = {
        (item['status'] or '未设置'): item['count']
        for item in status_counts
    }
    preferred_order = ['在研', '结题', '立项', '审核中']
    status_names = [name for name in preferred_order if counts.get(name, 0) > 0]
    status_names.extend(sorted(
        name for name, count in counts.items()
        if count > 0 and name not in preferred_order
    ))
    data = [{'name': name, 'value': counts[name]} for name in status_names]
    return JsonResponse({
        'data': data,
        'total': sum(item['value'] for item in data)
    })


def project_subject_year_counts(request):
    """按当前筛选条件返回项目学科/年份数量；全部年份时覆盖完整的项目台账。"""
    year_param = request.GET.get('year', 'all')
    subject = request.GET.get('subject', 'all')

    if year_param not in ('all', '', None):
        try:
            selected_year = int(year_param)
        except (TypeError, ValueError):
            return JsonResponse({'error': '年份参数无效'}, status=400)
        years = [selected_year]
    else:
        years = sorted(set(DISPLAY_YEARS) | {item.year for item in business_projects().dates('start_date','year')})

    if not years:
        return JsonResponse({
            'years': [],
            'subjects': [subject] if subject not in ('all', '', None) else [],
            'series': []
        })

    qs = business_projects().filter(start_date__year__in=years)
    if subject not in ('all', '', None):
        qs = qs.filter(subject=subject)

    grouped_counts = qs.values('subject', 'start_date__year').annotate(
        count=Count('id')
    )

    if subject not in ('all', '', None):
        subjects = [subject]
    else:
        subjects = sorted({
            item['subject'] or '未分类'
            for item in grouped_counts
        })

    count_map = {}
    for item in grouped_counts:
        subject_name = item['subject'] or '未分类'
        key = (subject_name, item['start_date__year'])
        count_map[key] = count_map.get(key, 0) + item['count']

    series = []
    for project_year in years:
        series.append({
            'name': f'{project_year}年',
            'type': 'bar',
            'barMaxWidth': 48,
            'data': [
                count_map.get((subject_name, project_year), 0)
                for subject_name in subjects
            ]
        })

    return JsonResponse({
        'years': years,
        'subjects': subjects,
        'series': series,
        'total': sum(sum(item['data']) for item in series)
    })


def project_list_api(request):
    """项目列表数据（支持年份、学科筛选，按经费降序）。"""
    qs, error_response = _filtered_project_queryset(request)
    if error_response is not None:
        return error_response

    qs = qs.select_related('leader').order_by('-fund_amount')
    projects = []
    for p in qs:
        leader_name = p.leader.real_name if p.leader else '未指定'
        start_year = p.start_date.year if p.start_date else None
        end_year = p.end_date.year if p.end_date else None
        if start_year and end_year:
            start_end = f'{start_year}-{end_year}'
        elif start_year:
            start_end = f'{start_year}—'
        elif end_year:
            start_end = f'—{end_year}'
        else:
            start_end = '—'

        projects.append({
            'id': p.id,
            'name': p.project_name,
            'leader': leader_name,
            'subject': p.subject or '未分类',
            'fund': float(p.fund_amount or 0),
            'start_end': start_end,
            'status': p.status or '未设置',
        })
    return JsonResponse({'projects': projects, 'total': len(projects)})



def project_detail_api(request):
    """
    返回单个科研项目的详情及关联经费、预算和合作记录。
    只读接口，不修改数据库，也不改变现有项目列表接口。
    请求方式：GET /api/project/detail?id=<项目ID>
    """
    if request.method != 'GET':
        return JsonResponse(
            {'error': '仅支持 GET 请求'},
            status=405
        )

    raw_project_id = request.GET.get('id', '').strip()
    if not raw_project_id:
        return JsonResponse(
            {'error': '缺少项目ID参数'},
            status=400
        )

    try:
        project_id = int(raw_project_id)
    except (TypeError, ValueError):
        return JsonResponse(
            {'error': '项目ID必须是有效整数'},
            status=400
        )

    if project_id <= 0:
        return JsonResponse(
            {'error': '项目ID必须大于0'},
            status=400
        )

    try:
        project = (
            business_projects()
            .select_related('leader', 'leader__dept', 'dept')
            .get(pk=project_id)
        )
    except Project.DoesNotExist:
        return JsonResponse(
            {'error': '未找到该科研项目，项目可能已被删除'},
            status=404
        )

    fund_queryset = (
        business_funds()
        .filter(project_id=project.id)
        .order_by('year', 'usage_type', 'source_type', 'id')
    )

    budget_queryset = (
        business_budgets()
        .filter(project_id=project.id)
        .order_by('year')
    )

    # 项目详情默认只展示原有合作记录；教师画像接口会单独展示并标注演示合作关系。
    cooperation_queryset = (
        business_cooperations()
        .filter(project_id=project.id)
        .order_by('id')
    )

    actual_fund_total = (
        fund_queryset.aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )
    budget_total = (
        budget_queryset.aggregate(total=Sum('budget_amount'))['total']
        or Decimal('0')
    )

    fund_details = [
        {
            'id': item.id,
            'year': item.year,
            'source_type': item.source_type or '未注明',
            'usage_type': item.usage_type or '未注明',
            'amount': round(float(item.amount or 0), 2),
        }
        for item in fund_queryset
    ]

    budget_details = [
        {
            'year': item.year,
            'budget_amount': round(float(item.budget_amount or 0), 2),
        }
        for item in budget_queryset
    ]

    cooperation_records = [
        {
            'source': item.source or '未注明',
            'target': item.target or '未注明',
            'count': item.coop_count,
        }
        for item in cooperation_queryset
    ]

    leader = project.leader
    leader_department = (
        leader.dept.dept_name
        if leader and leader.dept
        else '未分配'
    )

    project_data = {
        'id': project.id,
        'project_no': project.project_no or '—',
        'name': project.project_name or '未命名项目',
        'leader_id': project.leader_id,
        'dept_id': project.dept_id,
        'leader': leader.real_name if leader else '未指定',
        'leader_title': leader.title if leader and leader.title else '—',
        'leader_department': leader_department,
        'department': project.dept.dept_name if project.dept else '未分配',
        'subject': project.subject or '未分类',
        'project_type': project.project_type or '未设置',
        'fund_amount': round(float(project.fund_amount or 0), 2),
        'start_date': project.start_date.isoformat() if project.start_date else None,
        'end_date': project.end_date.isoformat() if project.end_date else None,
        'status': project.status or '未设置',
        'actual_progress': int(project.actual_progress or 0),
    }

    return JsonResponse({
        'project': project_data,
        'fund_summary': {
            'actual_total': round(float(actual_fund_total), 2),
            'budget_total': round(float(budget_total), 2),
            'fund_detail_count': len(fund_details),
            'budget_record_count': len(budget_details),
        },
        'fund_details': fund_details,
        'budgets': budget_details,
        'cooperations': cooperation_records,
    })


# ==================================================
# 科研项目新建/编辑 API
# ==================================================

def project_options_api(request):
    """返回项目表单所需的负责人、部门、类型和状态选项。"""
    if request.method != 'GET':
        return JsonResponse(
            {'error': '仅支持 GET 请求'},
            status=405
        )

    leaders = []
    for user in User.objects.filter(role='teacher').select_related('dept').order_by('real_name', 'id'):
        leaders.append({
            'id': user.id,
            'name': user.real_name,
            'title': user.title or '',
            'role': user.get_role_display(),
            'department': user.dept.dept_name if user.dept else '',
        })

    departments = [
        {'id': dept.id, 'name': dept.dept_name}
        for dept in Dept.objects.order_by('dept_name', 'id')
    ]

    return JsonResponse({
        'leaders': leaders,
        'departments': departments,
        'types': [
            {'value': value, 'label': label}
            for value, label in Project.TYPE_CHOICES
        ],
        'statuses': [
            {'value': value, 'label': label}
            for value, label in Project.STATUS_CHOICES
        ],
    })


@transaction.atomic
def project_save_api(request):
    """
    新建或编辑科研项目。
    POST /api/project/save：新建
    PUT  /api/project/save：编辑，JSON 中需提供 id

    注意：当前项目尚未接入服务端身份认证/角色授权。该写接口仅适用于本地开发演示；
    在部署到共享服务器或公网前，必须接入真实登录并在服务端校验管理员权限。
    """
    if request.method not in ('POST', 'PUT'):
        return JsonResponse(
            {'error': '仅支持 POST 或 PUT 请求'},
            status=405
        )

    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse(
            {'error': '请求内容不是有效的 JSON 数据'},
            status=400
        )

    if not isinstance(payload, dict):
        return JsonResponse(
            {'error': '请求数据格式错误，应为 JSON 对象'},
            status=400
        )

    project = None
    if request.method == 'PUT':
        raw_id = payload.get('id')
        try:
            project_id = int(raw_id)
        except (TypeError, ValueError):
            return JsonResponse(
                {'error': '编辑项目时必须提供有效的项目 ID'},
                status=400
            )

        if project_id <= 0:
            return JsonResponse(
                {'error': '项目 ID 必须大于 0'},
                status=400
            )

        try:
            project = business_projects().select_for_update().get(pk=project_id)
        except Project.DoesNotExist:
            return JsonResponse(
                {'error': '未找到要编辑的项目，该项目可能已被删除'},
                status=404
            )

    project_no = str(payload.get('project_no') or '').strip()
    project_name = str(payload.get('project_name') or '').strip()
    subject = str(payload.get('subject') or '').strip()

    if not project_no:
        return JsonResponse({'error': '项目编号不能为空'}, status=400)
    if len(project_no) > 50:
        return JsonResponse({'error': '项目编号不能超过 50 个字符'}, status=400)
    if not project_name:
        return JsonResponse({'error': '项目名称不能为空'}, status=400)
    if len(project_name) > 200:
        return JsonResponse({'error': '项目名称不能超过 200 个字符'}, status=400)
    if len(subject) > 50:
        return JsonResponse({'error': '学科分类不能超过 50 个字符'}, status=400)

    duplicate_qs = Project.objects.filter(project_no=project_no)
    if project is not None:
        duplicate_qs = duplicate_qs.exclude(pk=project.pk)
    if duplicate_qs.exists():
        return JsonResponse({'error': '该项目编号已存在，请检查后重新填写'}, status=400)

    try:
        leader_id = int(payload.get('leader_id'))
    except (TypeError, ValueError):
        return JsonResponse({'error': '请选择有效的项目负责人'}, status=400)

    try:
        leader = User.objects.get(pk=leader_id, role='teacher')
    except User.DoesNotExist:
        return JsonResponse({'error': '所选负责人不存在，请刷新页面后重试'}, status=400)

    raw_dept_id = payload.get('dept_id')
    dept = None
    if raw_dept_id not in (None, ''):
        try:
            dept_id = int(raw_dept_id)
        except (TypeError, ValueError):
            return JsonResponse({'error': '归属部门参数无效'}, status=400)

        try:
            dept = Dept.objects.get(pk=dept_id)
        except Dept.DoesNotExist:
            return JsonResponse({'error': '所选部门不存在，请刷新页面后重试'}, status=400)

    project_type = str(payload.get('project_type') or '').strip()
    valid_types = {value for value, _label in Project.TYPE_CHOICES}
    if project_type not in valid_types:
        return JsonResponse({'error': '请选择有效的项目类型'}, status=400)

    status_value = str(payload.get('status') or '').strip()
    valid_statuses = {value for value, _label in Project.STATUS_CHOICES}
    if status_value not in valid_statuses:
        return JsonResponse({'error': '请选择有效的项目状态'}, status=400)

    try:
        fund_amount = Decimal(str(payload.get('fund_amount') or '').strip())
    except (InvalidOperation, ValueError):
        return JsonResponse({'error': '项目经费必须是有效数字'}, status=400)

    if not fund_amount.is_finite():
        return JsonResponse({'error': '项目经费必须是有限数值'}, status=400)
    if fund_amount < 0:
        return JsonResponse({'error': '项目经费不能小于 0'}, status=400)
    if fund_amount >= Decimal('100000000'):
        return JsonResponse({'error': '项目经费超出当前字段允许的最大范围'}, status=400)
    if fund_amount.as_tuple().exponent < -2:
        return JsonResponse({'error': '项目经费最多保留两位小数'}, status=400)

    try:
        start_date = date.fromisoformat(str(payload.get('start_date') or '').strip())
    except (TypeError, ValueError):
        return JsonResponse({'error': '请选择有效的项目开始日期'}, status=400)

    try:
        end_date = date.fromisoformat(str(payload.get('end_date') or '').strip())
    except (TypeError, ValueError):
        return JsonResponse({'error': '请选择有效的项目结束日期'}, status=400)

    if start_date > end_date:
        return JsonResponse({'error': '项目开始日期不能晚于结束日期'}, status=400)

    raw_progress = str(payload.get('actual_progress', '0')).strip()
    if not re.fullmatch(r'\d{1,3}', raw_progress):
        return JsonResponse({'error': '项目进度必须为 0 至 100 的整数'}, status=400)

    actual_progress = int(raw_progress)
    if actual_progress < 0 or actual_progress > 100:
        return JsonResponse({'error': '项目进度范围应为 0 至 100'}, status=400)

    if project is not None:
        expenses = business_funds().filter(project=project)
        budgets = business_budgets().filter(project=project)
        if (expenses.exclude(year__range=(start_date.year,end_date.year)).exists() or
                budgets.exclude(year__range=(start_date.year,end_date.year)).exists()):
            return JsonResponse({'error':'调整后的项目周期不能排除已有正式经费记录'}, status=400)
        if any((qs.aggregate(total=Sum(field))['total'] or 0)>fund_amount
               for qs,field in ((expenses,'amount'),(budgets,'budget_amount'))):
            return JsonResponse({'error':'项目金额不能低于已登记支出或预算合计'}, status=400)
    if project is None:
        project = Project(data_source="manual")

    project.project_no = project_no
    project.project_name = project_name
    project.leader = leader
    project.dept = dept
    project.project_type = project_type
    project.fund_amount = fund_amount
    project.start_date = start_date
    project.end_date = end_date
    project.status = status_value
    project.actual_progress = actual_progress
    project.subject = subject or None
    project.save()

    return JsonResponse({
        'success': True,
        'message': '项目创建成功' if request.method == 'POST' else '项目修改成功',
        'project': {
            'id': project.id,
            'project_no': project.project_no,
            'project_name': project.project_name,
        }
    })


def fund_overview(request):
    """科研经费顶部概览：实际经费使用 FundDetail；预算只使用正式 FundBudget。"""
    year = int(request.GET.get('year', business_funds().aggregate(v=Max('year'))['v'] or get_latest_year()))
    subject = request.GET.get('subject', 'all')

    actual_qs = business_funds().filter(year=year)
    last_actual_qs = business_funds().filter(year=year - 1)
    budget_qs = business_budgets().filter(year=year)
    last_budget_qs = business_budgets().filter(year=year - 1)

    if subject != 'all':
        actual_qs = actual_qs.filter(project__subject=subject)
        last_actual_qs = last_actual_qs.filter(project__subject=subject)
        budget_qs = budget_qs.filter(project__subject=subject)
        last_budget_qs = last_budget_qs.filter(project__subject=subject)

    total_amount = actual_qs.aggregate(total=Sum('amount'))['total'] or Decimal(0)
    last_year_total = last_actual_qs.aggregate(total=Sum('amount'))['total'] or Decimal(0)
    budget_total = budget_qs.aggregate(total=Sum('budget_amount'))['total'] or Decimal(0)
    last_budget_total = last_budget_qs.aggregate(total=Sum('budget_amount'))['total'] or Decimal(0)

    growth_rate = (
        float((total_amount - last_year_total) / last_year_total * 100)
        if last_year_total and actual_qs.exists() else None
    )

    budget_available = budget_total > 0
    execution_rate = None
    surplus = None
    execution_rate_change = None

    if budget_available:
        execution_rate = float(total_amount / budget_total * 100)
        surplus = budget_total - total_amount
        if last_budget_total > 0:
            last_execution_rate = float(last_year_total / last_budget_total * 100)
            execution_rate_change = execution_rate - last_execution_rate

    return JsonResponse({
        'year': year,
        'total_amount': round(float(total_amount), 2),
        'budget_total': round(float(budget_total), 2) if budget_available else None,
        'budget_available': budget_available,
        'fund_record_count': actual_qs.count(),
        'source_totals': [{'name':x['source_type'],'value':round(float(x['value']),2)} for x in actual_qs.values('source_type').annotate(value=Sum('amount')).order_by('-value')],
        'fund_project_count': actual_qs.order_by().values('project_id').distinct().count(),
        'budget_data_mode': ('showcase' if showcase_active() else 'real') if budget_available else 'none',
        'budget_sources': list(
            budget_qs.order_by().values_list('data_source', flat=True).distinct()
        ),
        'execution_rate': round(execution_rate, 2) if execution_rate is not None else None,
        'execution_rate_change': (
            round(execution_rate_change, 2)
            if execution_rate_change is not None else None
        ),
        'surplus': round(float(surplus), 2) if surplus is not None else None,
        'growth_rate': round(growth_rate, 2) if growth_rate is not None else None,
    })

def fund_sankey(request):
    """桑基图数据：来源 → 学科 → 教师个人"""
    year = request.GET.get('year', get_latest_year())
    subject = request.GET.get('subject', 'all')
    # 获取符合条件的经费明细，并关联项目、学科、负责人
    qs = business_funds().filter(year=year).select_related('project__leader', 'project__dept')
    if subject != 'all':
        qs = qs.filter(project__subject=subject)
    # Include incomplete metadata instead of silently losing amounts; stage labels distinguish collisions.
    groups = [{}, {}, {}]
    edges = [{}, {}]
    for fd in qs:
        labels = (fd.source_type or '未登记来源', fd.project.subject or '未分类',
                  fd.project.leader.real_name or '未登记负责人')
        for stage, label in enumerate(labels):
            groups[stage][label] = None
        for stage in (0, 1):
            key = (labels[stage], labels[stage+1])
            edges[stage][key] = edges[stage].get(key, Decimal('0')) + fd.amount
    names = {}
    nodes = []
    stage_names = ('来源','学科','负责人')
    for stage, group in enumerate(groups):
        for label in sorted(group):
            collision = sum(label in other for other in groups) > 1
            name = f'{label}（{stage_names[stage]}）' if collision else label
            while name in names.values():
                name += '·'
            names[(stage,label)] = name
            nodes.append({'name':name,'depth':stage})
    links = [
        {'source':names[(stage,src)],'target':names[(stage+1,dst)],'value':round(value,2)}
        for stage, edge in enumerate(edges) for (src,dst),value in sorted(edge.items())
    ]

    return JsonResponse({'nodes': nodes, 'links': links})

def fund_gauge(request):
    """年度预算执行率仪表盘：仅使用正式预算。"""
    year = int(request.GET.get('year', business_funds().aggregate(v=Max('year'))['v'] or get_latest_year()))
    subject = request.GET.get('subject', 'all')

    actual_qs = business_funds().filter(year=year)
    budget_qs = business_budgets().filter(year=year)

    if subject != 'all':
        actual_qs = actual_qs.filter(project__subject=subject)
        budget_qs = budget_qs.filter(project__subject=subject)

    actual_total = actual_qs.aggregate(total=Sum('amount'))['total'] or Decimal(0)
    budget_total = budget_qs.aggregate(total=Sum('budget_amount'))['total'] or Decimal(0)

    if budget_total <= 0:
        return JsonResponse({
            'budget_available': False,
            'budget_data_mode': 'none',
            'budget_sources': [],
            'value': None,
            'actual_total': round(float(actual_total), 2),
            'budget_total': None,
            'source_totals': list(actual_qs.values('source_type').annotate(value=Sum('amount')).order_by('-value')),
        })

    rate = float(actual_total / budget_total * 100)
    return JsonResponse({
        'budget_available': True,
        'budget_data_mode': 'showcase' if showcase_active() else 'real',
        'budget_sources': list(
            budget_qs.order_by().values_list('data_source', flat=True).distinct()
        ),
        'value': round(rate, 2),
        'actual_total': round(float(actual_total), 2),
        'budget_total': round(float(budget_total), 2),
    })

def fund_expense_bar(request):
    """以所选年份为截止年份，展示近三年经费支出对比"""

    subject = request.GET.get('subject', 'all')

    # 如果前端没有传年份，则默认使用经费数据中的最新年份
    latest_fund_year = business_funds().aggregate(
        latest=Max('year')
    )['latest']

    if latest_fund_year is None:
        latest_fund_year = get_latest_year()

    end_year = int(
        request.GET.get(
            'year',
            latest_fund_year
        )
    )

    # 以所选年份为截止年份，向前取三年
    years = [
        end_year - 2,
        end_year - 1,
        end_year
    ]

    result = {
        year: {
            '设备费': 0,
            '业务费': 0,
            '劳务费': 0,
            '其他支出': 0
        }
        for year in years
    }

    qs = business_funds().filter(
        year__in=years
    ).select_related('project')

    if subject != 'all':
        qs = qs.filter(
            project__subject=subject
        )

    for fd in qs:
        usage = fd.usage_type if fd.usage_type in ('设备费','业务费','劳务费') else '其他支出'
        result[fd.year][usage] += float(fd.amount)

    return JsonResponse({
        'years': years,
        'device': [
            result[year]['设备费']
            for year in years
        ],
        'business': [
            result[year]['业务费']
            for year in years
        ],
        'labor': [
            result[year]['劳务费']
            for year in years
        ],
        'other': [result[year]['其他支出'] for year in years],
    })

def fund_dept_ring(request):
    """各学科经费分配环形图"""
    year = request.GET.get('year', get_latest_year())
    qs = business_funds().filter(year=year).select_related('project')
    dept_funds = {}
    for fd in qs:
        sub = fd.project.subject or '未分类'
        dept_funds[sub] = dept_funds.get(sub, 0) + fd.amount
    data = [{'name': sub, 'value': round(val,2)} for sub, val in dept_funds.items()]
    return JsonResponse({'data': data})


def fund_export(request):
    """导出当前筛选条件下的科研经费明细 CSV（Excel 可直接打开）。"""
    if request.method != 'GET':
        return JsonResponse(
            {'error': '仅支持 GET 请求'},
            status=405
        )

    # 默认使用经费明细中实际存在的最新年份，避免被其他业务数据年份影响。
    raw_year = request.GET.get('year', '').strip()
    if raw_year:
        try:
            year = int(raw_year)
        except (TypeError, ValueError):
            return JsonResponse(
                {'error': '年份参数无效，请重新选择年度。'},
                status=400
            )
    else:
        year = business_funds().aggregate(latest=Max('year'))['latest']
        if year is None:
            return JsonResponse(
                {'error': '当前没有可导出的科研经费数据。'},
                status=404
            )

    subject = request.GET.get('subject', 'all')
    subject = subject.strip() if isinstance(subject, str) else 'all'

    queryset = (
        business_funds()
        .filter(year=year)
        .select_related('project', 'project__leader')
        .order_by(
            'project__subject',
            'project__project_name',
            'id'
        )
    )

    if subject not in ('all', '', None, '__all__'):
        queryset = queryset.filter(project__subject=subject)

    if not queryset.exists():
        return JsonResponse(
            {
                'error': (
                    f'{year} 年当前学科筛选条件下没有可导出的科研经费明细。'
                )
            },
            status=404
        )

    response = HttpResponse(
        content_type='text/csv; charset=utf-8'
    )
    # UTF-8 BOM 可避免 Excel 打开 CSV 时中文乱码。
    response.write('\ufeff')
    response['Content-Disposition'] = (
        f'attachment; filename="fund_details_{year}.csv"'
    )

    writer = csv.writer(response)
    writer.writerow([
        '年度',
        '项目编号',
        '项目名称',
        '项目负责人',
        '学科',
        '经费来源',
        '支出类型',
        '实际金额（万元）',
    ])

    for record in queryset.iterator():
        project = record.project
        leader = getattr(project, 'leader', None) if project else None
        writer.writerow([
            record.year,
            (getattr(project, 'project_no', '') or '') if project else '',
            (getattr(project, 'project_name', '') or '') if project else '',
            getattr(leader, 'real_name', '') or '未指定',
            (getattr(project, 'subject', '') or '未分类') if project else '未分类',
            record.source_type or '未注明',
            record.usage_type or '未注明',
            format(record.amount or Decimal('0'), '.2f'),
        ])

    return response


# ==================================================
# 科研成果分析接口
# ==================================================

_ACHIEVEMENT_APPLICATION_VALUE = {
    # Achievement 模型没有独立的“应用价值”字段。
    # 为保持原有气泡图结构，这里保留按成果类型配置的参考分值；
    # 学术影响力、成果数量、年份和学科均来自数据库实际记录。
    '期刊论文': 85,
    '学术著作': 75,
    '研究报告': 65,
    '专利': 50,
    '获奖': 90,
    '决策咨询': 70,
}

# 词云采用“领域词典最长匹配”，只从标题中识别实际出现的完整主题词，
# 不再把标题机械拆成连续字片段，避免出现“的数”“的应急管”等无意义词项。
_ACHIEVEMENT_KEYWORD_PHRASES = tuple(sorted({
    '中国式现代化', '全过程人民民主', '国际共产主义运动', '中国化时代化',
    '国家治理体系', '治理能力现代化', '政府数字化转型', '公共服务均等化',
    '公共服务均衡性', '公共服务可及性', '公共服务供给', '社会保障制度',
    '公共部门算法治理', '人工智能算法', '数字技术赋能', '数字政府建设',
    '应急管理体系', '政府债务风险', '国家治理', '马克思主义', '党的建设',
    '党建引领', '思想政治教育', '自主知识体系', '标识性概念', '揭榜挂帅',
    '投资于人', '目标建构', '系统性回顾', '社区网格化', '网格化治理',
    '地方政府', '营商环境', '产业政策', '公共政策', '政策评估', '政策执行',
    '政策调适', '政策工具', '政策创新', '政策过程', '政策网络', '政策反馈',
    '政策效果', '政策扩散', '政策优化', '社会政策', '外交政策', '区块链技术',
    '区块链', '云计算', '大数据治理', '大数据', '人工智能', '数字治理',
    '数字政府', '数字经济', '数字化转型', '数字鸿沟', '数字技术', '应急管理',
    '公共安全', '风险预警', '风险治理', '风险管理', '社会风险', '社会治理',
    '社区治理', '基层治理', '智慧治理', '智能治理', '算法治理', '平台治理',
    '网络治理', '数据治理', '政府治理', '政府职能', '政府绩效', '政府债务',
    '政府创新', '政府监管', '营商环境', '公共服务', '公共管理', '公共行政',
    '行政管理', '行政改革', '行政体制改革', '机构改革', '行政审批', '行政许可',
    '政务服务', '政务公开', '绩效管理', '干部考核', '社会保障', '养老保障',
    '医疗保障', '社会救助', '民生保障', '养老服务', '教育政策', '教育公平',
    '劳动就业', '乡村振兴', '乡村治理', '城乡融合', '生态文明', '环境治理',
    '绿色发展', '基层党建', '基层协商', '社区协商', '治理模式', '协同治理',
    '治理效能', '治理体系', '治理工具', '治理能力', '制度建设', '制度创新',
    '制度变迁', '社会组织', '政治参与', '政治信任', '民主治理', '国际关系',
    '国际政治', '政治学理论', '政治发展', '共同富裕', '理论与实践', '实践维度',
    '内在机理', '可及性', '公共部门', '公共价值', '公共资源', '公共财政',
    '公共卫生', '突发事件', '社区服务', '社区建设', '社会公平', '社会福利',
    '公民参与', '社会资本', '数据安全', '隐私保护', '个人信息保护', '地方治理',
    '现代化建设', '治理创新', '中国共产党', '社会主义', '中国政治', '政策分析',
    '马克思主义理论', '行政体制', '公共服务', '数字化', '公共部门',
}, key=lambda phrase: (-len(phrase), phrase)))

_ACHIEVEMENT_ENGLISH_STOPWORDS = {
    'the', 'and', 'for', 'with', 'from', 'into', 'that', 'this', 'these',
    'those', 'are', 'was', 'were', 'been', 'being', 'have', 'has', 'had',
    'its', 'their', 'our', 'your', 'you', 'they', 'them', 'who', 'what',
    'when', 'where', 'which', 'while', 'how', 'why', 'about', 'after',
    'before', 'between', 'through', 'towards', 'toward', 'over', 'under',
    'using', 'based', 'study', 'research', 'analysis', 'evidence', 'case',
    'cases', 'approach', 'effect', 'effects', 'role', 'new', 'china',
}


def _achievement_metadata():
    """科研成果筛选元数据：只返回数据库中实际存在的年份和学科。"""
    years = sorted(
        {
            int(year)
            for year in Achievement.objects.values_list(
                'publish_year',
                flat=True
            ).distinct()
            if year is not None
        },
        reverse=True
    )
    subjects = list(
        Achievement.objects
        .exclude(subject__isnull=True)
        .exclude(subject__exact='')
        .values_list('subject', flat=True)
        .distinct()
        .order_by('subject')
    )
    subject_options = [
        {'value': subject, 'label': subject}
        for subject in subjects
    ]
    has_unclassified = Achievement.objects.filter(
        Q(subject__isnull=True) | Q(subject__exact='')
    ).exists()
    if has_unclassified:
        subject_options.append({
            'value': '__unclassified__',
            'label': '未分类'
        })

    return {
        'years': years,
        'subjects': subjects,
        'subject_options': subject_options,
        'latest_year': years[0] if years else None,
    }


def _filtered_achievement_queryset(request):
    """统一解析成果页面的年份和学科筛选条件。"""
    qs = Achievement.objects.all()

    year = request.GET.get('year', 'all')
    year = year.strip() if isinstance(year, str) else year
    if year not in ('all', '', None):
        try:
            year_value = int(year)
        except (TypeError, ValueError):
            return None, JsonResponse(
                {'error': '年份参数无效'},
                status=400
            )
        qs = qs.filter(publish_year=year_value)

    subject = request.GET.get('subject', 'all')
    subject = subject.strip() if isinstance(subject, str) else subject
    if subject not in ('all', '', None):
        if subject == '__unclassified__':
            qs = qs.filter(
                Q(subject__isnull=True) | Q(subject__exact='')
            )
        else:
            qs = qs.filter(subject=subject)

    return qs, None


def achievement_bubble(request):
    """按筛选条件统计成果类型、平均被引次数及成果数量。"""
    qs, error_response = _filtered_achievement_queryset(request)
    if error_response is not None:
        return error_response

    type_stats = qs.values('achievement_type').annotate(
        count=Count('id'),
        avg_citation=Avg('citation_count')
    ).order_by('achievement_type')

    colors = {
        '期刊论文': '#409EFF',
        '学术著作': '#48A999',
        '研究报告': '#F09868',
        '专利': '#9C27B0',
        '获奖': '#D4AF37',
        '决策咨询': '#17A2B8',
    }

    data = []
    for stat in type_stats:
        average_citation = stat['avg_citation']
        influence = (
            round(float(average_citation), 2)
            if average_citation is not None
            else 0
        )
        achievement_type = stat['achievement_type'] or '未分类'
        application_value = _ACHIEVEMENT_APPLICATION_VALUE.get(
            achievement_type,
            60
        )

        data.append({
            'name': achievement_type,
            'value': [
                influence,
                application_value,
                stat['count']
            ],
            'color': colors.get(achievement_type, '#409EFF')
        })

    response_data = {'data': data}
    response_data.update(_achievement_metadata())
    return JsonResponse(response_data)


def achievement_bar(request):
    """Canonical archived output by linked department, deduplicated within department."""
    from .real_research_views import Snapshot
    snap=Snapshot()
    known=sorted({r['publish_year'] for r in snap.records.values() if r['publish_year']})
    raw=request.GET.get('years','')
    try: years=sorted(set(int(v) for v in raw.split(',') if v.strip())) if raw else known[-3:]
    except ValueError:return JsonResponse({'error':'年份参数无效'},status=400)
    if len(years)>10:return JsonResponse({'error':'一次最多查询10个年份'},status=400)
    years=[y for y in years if y in known]
    counts=Counter()
    for pk,r in snap.records.items():
        y=r['publish_year']
        if y not in years:continue
        departments={snap.teachers[t].dept.dept_name for t in snap.author_ids.get(pk,()) if snap.teachers[t].dept_id}
        for dept in departments or {'其他成果'}:counts[y,dept]+=1
    subjects=sorted({d for y,d in counts})
    series=[{'name':str(y),'type':'bar','barMaxWidth':48,'data':[counts[y,d] for d in subjects]} for y in years]
    return JsonResponse({'years':years,'subjects':subjects,'series':series,'total':sum(counts.values())})


def achievement_top(request):
    """按被引次数排序的高影响力成果脱敏榜单。"""
    raw_limit = request.GET.get('limit', '20')
    try:
        limit = int(raw_limit)
    except (TypeError, ValueError):
        return JsonResponse(
            {'error': 'limit 必须是整数'},
            status=400
        )
    limit = max(1, min(limit, 100))

    achievements = (
        Achievement.objects
        .order_by('-citation_count', '-publish_year', 'title', 'id')[:limit]
    )

    data = []
    for rank, achievement in enumerate(achievements, 1):
        data.append({
            'rank': rank,
            'type': achievement.achievement_type or '未分类',
            # subject 是成果学科；dept 是院系，两者不能混用。
            'subject': achievement.subject or '未分类',
            'level': achievement.level or '无',
            'year': achievement.publish_year or '—',
        })

    return JsonResponse({
        'data': data,
        'total': len(data)
    })


def _achievement_title_tokens(title):
    """提取完整、有意义的成果主题词；不使用中文 n-gram 片段兜底。"""
    if not title:
        return set()

    title_text = re.sub(r'\s+', ' ', str(title)).strip()
    if not title_text:
        return set()

    result = set()

    # 领域词典最长匹配。只加入真实出现在标题中的词，不凭空生成关键词。
    # 词典按长度降序排列，因此同一位置优先识别更完整的专业术语。
    index = 0
    while index < len(title_text):
        matched_phrase = None
        for phrase in _ACHIEVEMENT_KEYWORD_PHRASES:
            if title_text.startswith(phrase, index):
                matched_phrase = phrase
                break

        if matched_phrase:
            result.add(matched_phrase)
            index += len(matched_phrase)
        else:
            index += 1

    # 英文标题按完整英文单词提取，并过滤常见虚词；不拆中文标题制造碎片。
    # 数据源中带尾部省略号的英文标题属于截断文本，不从中抽取不完整主题。
    has_trailing_ellipsis = re.search(r"(?:\.{2,}|…)\s*$", title_text) is not None
    if not has_trailing_ellipsis:
        for match in re.finditer(r"[A-Za-z][A-Za-z+#-]{2,}", title_text):
            token = match.group(0)
            normalized = token.lower().strip('-+#.')
            if len(normalized) >= 3 and normalized not in _ACHIEVEMENT_ENGLISH_STOPWORDS:
                result.add(normalized)

    return result


def achievement_wordcloud(request):
    """基于成果标题、学科和成果类型统计词云词频。"""
    qs, error_response = _filtered_achievement_queryset(request)
    if error_response is not None:
        return error_response

    word_counts = Counter()
    total = 0

    for achievement in qs.only(
        'title',
        'subject',
        'achievement_type'
    ).iterator():
        total += 1
        terms = _achievement_title_tokens(achievement.title or '')

        # 分类信息也来自当前成果记录，可补充短标题中的有效主题词。
        if achievement.subject and achievement.subject.strip():
            terms.add(achievement.subject.strip())
        if achievement.achievement_type:
            terms.add(achievement.achievement_type.strip())

        word_counts.update(terms)

    wordcloud_data = [
        {'name': word, 'value': count}
        for word, count in sorted(
            word_counts.items(),
            key=lambda item: (-item[1], item[0])
        )[:80]
    ]

    return JsonResponse({
        'data': wordcloud_data,
        'total': total,
        'source': 'achievement_titles_and_categories'
    })



# ===================== 科研成果管理 API =====================
# 当前版本使用现有 Achievement 字段，不修改数据模型、不要求数据库迁移。
# 与现有项目写接口相同，这些写接口尚未接入服务端登录/角色授权，仅用于本地开发演示。


def _achievement_management_queryset(request):
    """统一解析成果管理列表和导出的筛选条件。"""
    qs = Achievement.objects.select_related('author', 'dept').filter(is_demo=False).exclude(title__icontains='验收测试').exclude(title__icontains='保存测试')

    query = request.GET.get('q', '').strip()
    if len(query) > 100:
        return None, JsonResponse({'error': '搜索内容不能超过 100 个字符'}, status=400)
    if query:
        qs = qs.filter(
            Q(title__icontains=query)
            | Q(author__real_name__icontains=query)
            | Q(subject__icontains=query)
        )

    raw_year = request.GET.get('year', 'all').strip()
    if raw_year not in ('', 'all'):
        try:
            year = int(raw_year)
        except (TypeError, ValueError):
            return None, JsonResponse({'error': '年份参数无效'}, status=400)
        qs = qs.filter(publish_year=year)

    achievement_type = request.GET.get('type', 'all').strip()
    if achievement_type not in ('', 'all'):
        valid_types = {value for value, _label in Achievement.TYPE_CHOICES}
        if achievement_type not in valid_types:
            return None, JsonResponse({'error': '成果类型参数无效'}, status=400)
        qs = qs.filter(achievement_type=achievement_type)

    level = request.GET.get('level', 'all').strip()
    if level not in ('', 'all'):
        if level == '__unclassified__':
            qs = qs.filter(Q(level__isnull=True) | Q(level__exact=''))
        else:
            qs = qs.filter(level=level)

    raw_dept_id = request.GET.get('dept_id', 'all').strip()
    if raw_dept_id not in ('', 'all'):
        if raw_dept_id == '__unassigned__':
            qs = qs.filter(dept__isnull=True)
        else:
            try:
                dept_id = int(raw_dept_id)
            except (TypeError, ValueError):
                return None, JsonResponse({'error': '系别参数无效'}, status=400)
            qs = qs.filter(dept_id=dept_id)

    raw_subject = request.GET.get('subject', 'all').strip()
    if raw_subject not in ('', 'all'):
        if raw_subject == '__unclassified__':
            qs = qs.filter(Q(subject__isnull=True) | Q(subject__exact=''))
        else:
            qs = qs.filter(subject=raw_subject)

    return qs.order_by('-publish_year', '-citation_count', 'title', 'id'), None


def achievement_options_api(request):
    """返回成果登记表单和筛选器需要的真实字典数据。"""
    if request.method != 'GET':
        return JsonResponse({'error': '仅支持 GET 请求'}, status=405)

    authors = []
    for teacher in User.objects.filter(role='teacher').select_related('dept').order_by(
        'dept__dept_name', 'real_name', 'id'
    ):
        authors.append({
            'id': teacher.id,
            'name': teacher.real_name,
            'dept_id': teacher.dept_id,
            'dept_name': teacher.dept.dept_name if teacher.dept else '',
        })

    departments = [
        {'id': dept.id, 'name': dept.dept_name}
        for dept in Dept.objects.order_by('dept_name', 'id')
    ]
    years = DISPLAY_YEARS
    levels = sorted({
        value.strip()
        for value in Achievement.objects.exclude(level__isnull=True).exclude(level__exact='')
        .values_list('level', flat=True).distinct()
        if value and value.strip()
    })
    subjects = sorted({
        value.strip()
        for value in Achievement.objects.exclude(subject__isnull=True).exclude(subject__exact='')
        .values_list('subject', flat=True).distinct()
        if value and value.strip()
    })

    return JsonResponse({
        'authors': authors,
        'departments': departments,
        'types': [
            {'value': value, 'label': label}
            for value, label in Achievement.TYPE_CHOICES
        ],
        'years': years,
        'levels': levels,
        'subjects': subjects,
        'has_unclassified_subject': Achievement.objects.filter(
            Q(subject__isnull=True) | Q(subject__exact='')
        ).exists(),
        'has_unclassified_level': Achievement.objects.filter(
            Q(level__isnull=True) | Q(level__exact='')
        ).exists(),
        'has_unassigned_department': Achievement.objects.filter(dept__isnull=True).exists(),
    })


def achievement_list_api(request):
    """成果管理列表：支持搜索、筛选和服务端分页。"""
    if request.method != 'GET':
        return JsonResponse({'error': '仅支持 GET 请求'}, status=405)

    qs, error_response = _achievement_management_queryset(request)
    if error_response is not None:
        return error_response

    try:
        page = int(request.GET.get('page', '1'))
        page_size = int(request.GET.get('page_size', '10'))
    except (TypeError, ValueError):
        return JsonResponse({'error': '分页参数必须为整数'}, status=400)

    if page < 1:
        return JsonResponse({'error': '页码必须大于 0'}, status=400)
    if page_size not in (10, 20, 50):
        return JsonResponse({'error': '每页条数仅支持 10、20 或 50'}, status=400)

    total = qs.count()
    pages = max(1, math.ceil(total / page_size))
    if page > pages:
        page = pages

    items = []
    start = (page - 1) * page_size
    for item in qs[start:start + page_size]:
        items.append({
            'id': item.id,
            'title': item.title or '',
            'author_id': item.author_id,
            'author_name': item.author.real_name if item.author else '未指定',
            'dept_id': item.dept_id,
            'dept_name': item.dept.dept_name if item.dept else '未分配',
            'achievement_type': item.achievement_type or '',
            'level': item.level or '',
            'publish_year': item.publish_year,
            'citation_count': item.citation_count or 0,
            'is_international': bool(item.is_international),
            'subject': item.subject or '',
        })

    return JsonResponse({
        'items': items,
        'pagination': {
            'page': page,
            'page_size': page_size,
            'total': total,
            'pages': pages,
        },
    })


def achievement_detail_api(request):
    """返回单条成果详情，用于详情查看和编辑表单回填。"""
    if request.method != 'GET':
        return JsonResponse({'error': '仅支持 GET 请求'}, status=405)

    raw_id = request.GET.get('id', '').strip()
    try:
        achievement_id = int(raw_id)
        if achievement_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return JsonResponse({'error': '请提供有效的成果 ID'}, status=400)

    try:
        item = Achievement.objects.select_related('author', 'dept').get(pk=achievement_id)
    except Achievement.DoesNotExist:
        return JsonResponse({'error': '未找到该成果记录'}, status=404)

    return JsonResponse({
        'item': {
            'id': item.id,
            'title': item.title or '',
            'author_id': item.author_id,
            'author_name': item.author.real_name if item.author else '未指定',
            'dept_id': item.dept_id,
            'dept_name': item.dept.dept_name if item.dept else '未分配',
            'achievement_type': item.achievement_type or '',
            'level': item.level or '',
            'publish_year': item.publish_year,
            'citation_count': item.citation_count or 0,
            'is_international': bool(item.is_international),
            'subject': item.subject or '',
        }
    })


def achievement_save_api(request):
    """登记或编辑成果。POST 新建，PUT 编辑；不提供删除接口以避免误删历史成果。"""
    if request.method not in ('POST', 'PUT'):
        return JsonResponse({'error': '仅支持 POST 或 PUT 请求'}, status=405)

    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'error': '请求内容不是有效的 JSON 数据'}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({'error': '请求数据格式错误，应为 JSON 对象'}, status=400)

    item = None
    if request.method == 'PUT':
        try:
            item_id = int(payload.get('id'))
            if item_id <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return JsonResponse({'error': '编辑成果时必须提供有效的成果 ID'}, status=400)
        try:
            item = Achievement.objects.get(pk=item_id)
        except Achievement.DoesNotExist:
            return JsonResponse({'error': '未找到要编辑的成果记录'}, status=404)

    title = str(payload.get('title') or '').strip()
    if not title:
        return JsonResponse({'error': '成果名称不能为空'}, status=400)
    if len(title) > 200:
        return JsonResponse({'error': '成果名称不能超过 200 个字符'}, status=400)

    try:
        author_id = int(payload.get('author_id'))
        if author_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return JsonResponse({'error': '请选择有效的成果作者'}, status=400)
    try:
        author = User.objects.select_related('dept').get(pk=author_id, role='teacher')
    except User.DoesNotExist:
        return JsonResponse({'error': '成果作者必须是系统中的有效教师'}, status=400)

    raw_dept_id = payload.get('dept_id')
    if raw_dept_id in (None, ''):
        dept = author.dept
    else:
        try:
            dept_id = int(raw_dept_id)
        except (TypeError, ValueError):
            return JsonResponse({'error': '所属系别参数无效'}, status=400)
        try:
            dept = Dept.objects.get(pk=dept_id)
        except Dept.DoesNotExist:
            return JsonResponse({'error': '所选系别不存在，请刷新页面后重试'}, status=400)

    achievement_type = str(payload.get('achievement_type') or '').strip()
    valid_types = {value for value, _label in Achievement.TYPE_CHOICES}
    if achievement_type not in valid_types:
        return JsonResponse({'error': '请选择有效的成果类型'}, status=400)

    level = str(payload.get('level') or '').strip()
    if len(level) > 50:
        return JsonResponse({'error': '成果级别/收录信息不能超过 50 个字符'}, status=400)

    try:
        publish_year = int(payload.get('publish_year'))
    except (TypeError, ValueError):
        return JsonResponse({'error': '发表年份必须为整数'}, status=400)
    if publish_year < 1900 or publish_year > date.today().year + 1:
        return JsonResponse({'error': f'发表年份应在 1900 至 {date.today().year + 1} 年之间'}, status=400)

    try:
        citation_count = int(payload.get('citation_count', 0))
    except (TypeError, ValueError):
        return JsonResponse({'error': '被引次数必须为非负整数'}, status=400)
    if citation_count < 0 or citation_count > 2147483647:
        return JsonResponse({'error': '被引次数超出允许范围'}, status=400)

    subject = str(payload.get('subject') or '').strip()
    if len(subject) > 50:
        return JsonResponse({'error': '所属学科不能超过 50 个字符'}, status=400)

    raw_international = payload.get('is_international', False)
    if isinstance(raw_international, bool):
        is_international = raw_international
    elif raw_international in (0, 1):
        is_international = bool(raw_international)
    elif isinstance(raw_international, str) and raw_international.strip().lower() in ('true', 'false', '1', '0'):
        is_international = raw_international.strip().lower() in ('true', '1')
    else:
        return JsonResponse({'error': '国际发表标记无效'}, status=400)

    duplicate_qs = Achievement.objects.filter(
        title=title,
        author=author,
        publish_year=publish_year,
    )
    if item is not None:
        duplicate_qs = duplicate_qs.exclude(pk=item.pk)
    if duplicate_qs.exists():
        return JsonResponse({
            'error': '检测到相同成果名称、作者和发表年份的记录，请核对后再保存'
        }, status=400)

    if item is None:
        item = Achievement()
    item.title = title
    item.author = author
    item.dept = dept
    item.achievement_type = achievement_type
    item.level = level
    item.publish_year = publish_year
    item.citation_count = citation_count
    item.is_international = is_international
    item.subject = subject or None
    item.save()

    return JsonResponse({
        'success': True,
        'message': '成果登记成功' if request.method == 'POST' else '成果修改成功',
        'item': {
            'id': item.id,
            'title': item.title,
            'author_name': item.author.real_name,
            'publish_year': item.publish_year,
        }
    })


def achievement_export_api(request):
    """按当前筛选条件导出全部匹配成果为 Excel 可打开的 UTF-8 CSV。"""
    if request.method != 'GET':
        return JsonResponse({'error': '仅支持 GET 请求'}, status=405)
    qs, error_response = _achievement_management_queryset(request)
    if error_response is not None:
        return error_response

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response.write('\ufeff')
    response['Content-Disposition'] = f'attachment; filename="research_achievements_{date.today().strftime("%Y%m%d")}.csv"'
    writer = csv.writer(response)
    writer.writerow([
        '成果名称', '作者', '所属系别', '成果类型', '成果级别/收录',
        '发表年份', '被引次数', '国际发表', '所属学科', '成果ID'
    ])
    for item in qs.iterator():
        writer.writerow([
            item.title or '',
            item.author.real_name if item.author else '',
            item.dept.dept_name if item.dept else '',
            item.achievement_type or '',
            item.level or '',
            item.publish_year,
            item.citation_count or 0,
            '是' if item.is_international else '否',
            item.subject or '',
            item.id,
        ])
    return response



# ===================== 教师版智能分析 API =====================


def _teacher_from_request(request):
    """校验 teacher_id，并返回真实教师对象或标准错误响应。"""
    raw_teacher_id = request.GET.get('teacher_id', '').strip()
    if not raw_teacher_id:
        return None, JsonResponse({'error': '缺少 teacher_id 参数'}, status=400)

    try:
        teacher_id = int(raw_teacher_id)
        if teacher_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return None, JsonResponse({'error': 'teacher_id 必须是正整数'}, status=400)

    try:
        teacher = User.objects.select_related('dept').get(
            pk=teacher_id,
            role='teacher'
        )
    except User.DoesNotExist:
        return None, JsonResponse({'error': '未找到该教师'}, status=404)

    return teacher, None


def _teacher_data_years(teacher):
    return teacher_real_years(teacher)

def teacher_directory(request):
    query = request.GET.get('q', '').strip()
    teachers = User.objects.filter(role='teacher').select_related('dept')
    if query:
        teachers = teachers.filter(
            Q(real_name__icontains=query)
            | Q(title__icontains=query)
            | Q(dept__dept_name__icontains=query)
        )
    teachers = teachers.order_by('dept__dept_name', 'real_name', 'id')
    data = []
    for teacher in teachers:
        metrics = teacher_research_metrics(teacher)
        data.append({
            'id': teacher.id,
            'real_name': teacher.real_name,
            'title': teacher.title or '',
            'dept': teacher.dept.dept_name if teacher.dept else '未分配',
            'project_count': metrics['project_count'],
            'achievement_count': teacher_records(teacher).count(),
        })
    return JsonResponse({'teachers': data, 'total': len(data)})

def teacher_info(request):
    teacher, error = _teacher_from_request(request)
    if error is not None: return error
    metrics = teacher_research_metrics(teacher)
    records = teacher_records(teacher)
    score_rows, demo = display_score_rows(teacher=teacher)
    score_years = sorted({r.year for r in score_rows})
    latest = score_rows[-1] if score_rows else None
    first = score_rows[-3] if len(score_rows)>=3 else (score_rows[0] if len(score_rows)>1 else None)
    growth = _growth(float(latest.comprehensive_score),float(first.comprehensive_score)) if latest and first else None
    years = observed_years(records,'publish_year',limit=None)
    graph = coauthor_graph(teacher.pk)
    awards=public_awards_for(teacher=teacher)
    approved=awards.aggregate(v=Sum('award_amount'))['v']
    personal_projects=formal_projects().filter(leader=teacher)
    personal_fund_records=business_funds().filter(project__leader=teacher)
    return JsonResponse({
        'id':teacher.pk,'real_name':teacher.real_name,'title':teacher.title or '',
        'dept':teacher.dept.dept_name if teacher.dept else '未分配','join_year':None,
        'education_records':list(TeacherEducation.objects.filter(teacher=teacher,match_status='matched').values('degree_stage','institution_name')),
        'research_keywords':keyword_cloud(records,limit=8),
        'project_count': metrics['project_count'],'public_award_count':awards.count(),
        'public_award_amount':float(approved) if approved is not None else None,
        'project_record_count':personal_projects.count(),'fund_record_count':personal_fund_records.count(),'ongoing_projects':metrics['ongoing_projects'],'fund_total':metrics['fund_total'],
        'achievements_count':records.count(),'total_citation':None,'h_index':None,'cooperation_count':graph['total'],
        'comprehensive':float(latest.comprehensive_score) if latest else None,'score_year':latest.year if latest else None,
        'growth_rate':growth,'years':years,'score_years':score_years,'available_years':DISPLAY_YEARS,'latest_year':years[-1] if years else None,
        'score_is_demo':demo,'growth_rate_is_demo':demo,'demo_score_count':len(score_rows) if demo else 0,
        'demo_cooperation_count':0,'existing_cooperation_count':graph['total'],'has_demo_score_data':demo,
        'has_demo_cooperation_data':False,'has_demo_data':demo,
    })


def teacher_trend(request):
    teacher,error = _teacher_from_request(request)
    if error is not None: return error
    limits={'5year':5,'3year':3,'all':None}
    trend_type=request.GET.get('type','5year')
    if trend_type not in limits: return JsonResponse({'error':'年份范围无效'},status=400)
    rows,demo=display_score_rows(teacher=teacher)
    scores={r.year:float(r.comprehensive_score) for r in rows}
    records=teacher_records(teacher)
    limit=limits[trend_type]
    achievement_years=observed_years(records,'publish_year',limit=limit)
    years=sorted(scores)
    if limit: years=years[-limit:]
    return JsonResponse({'years':years,'scores':[scores[y] for y in years],
      'projects':[observed_value(business_projects().filter(leader=teacher),'start_date__year',y) for y in years],
      'achievements':[observed_value(records,'publish_year',y) for y in years],
      'achievement_years':achievement_years,'achievement_counts':[records.filter(publish_year=y).count() for y in achievement_years],
      'score_is_demo':[demo for y in years],'score_data_sources':['simulation' if demo else 'formal' for y in years],
      'has_demo_scores':demo})


def teacher_ability(request):
    teacher,error=_teacher_from_request(request)
    if error is not None:return error
    rows,demo=display_score_rows(teacher=teacher)
    try: year=int(request.GET.get('year') or max((r.year for r in rows),default=0))
    except ValueError:return JsonResponse({'error':'年份参数无效'},status=400)
    row=next((r for r in rows if r.year==year),None)
    return JsonResponse({'year':year,'data':[
      {'name':label,'value':float(getattr(row,field))} for label,field in
      [('科研得分','research_score'),('教学得分','teaching_score'),('服务得分','service_score')]
      ] if row else [],'is_demo':demo,'data_source':'simulation' if demo else 'formal'})


def teacher_projects_progress(request):
    """返回该教师全部项目的实际状态、进度和时间信息。"""
    teacher, error_response = _teacher_from_request(request)
    if error_response is not None:
        return error_response

    projects = business_projects().filter(leader=teacher).order_by('-start_date', 'project_name')
    data = [
        {
            'id': project.id,
            'project_no': project.project_no or '',
            'name': project.project_name,
            'progress': project.actual_progress,
            'status': project.status or '未设置',
            'project_type': project.project_type or '未设置',
            'fund_amount': round(float(project.fund_amount or 0), 2),
            'start_date': project.start_date.isoformat() if project.start_date else None,
            'end_date': project.end_date.isoformat() if project.end_date else None,
        }
        for project in projects
    ]
    awards=[{'title':a.title,'project_no':a.official_no,'category':a.category,
             'award_year':a.award_year,'announcement_year':a.announcement_year,
             'award_amount':float(a.award_amount) if a.award_amount is not None else None,
             'source_url':a.source_url,'paper_count':a.paper_links.count()}
            for a in public_awards_for(teacher=teacher)]
    return JsonResponse({'data': data, 'total': len(data),'public_awards':awards})


def teacher_achievement_types(request):
    teacher, error_response = _teacher_from_request(request)
    if error_response is not None:
        return error_response
    raw = request.GET.get("year", "").strip()
    try:
        year = int(raw) if raw else None
    except ValueError:
        return JsonResponse({"error": "年份参数无效"}, status=400)
    data = real_record_distribution(teacher, year)
    return JsonResponse({"year": year, "data": data, "total": sum(r["value"] for r in data)})


def teacher_fund_usage(request):
    """返回该教师真实经费分类汇总和年度汇总；支持按项目 ID 筛选。"""
    teacher, error_response = _teacher_from_request(request)
    if error_response is not None:
        return error_response

    projects = business_projects().filter(leader=teacher).order_by('project_name', 'id')
    queryset = business_funds().filter(project__leader=teacher)

    raw_project_id = request.GET.get('project_id', '').strip()
    if raw_project_id:
        try:
            project_id = int(raw_project_id)
        except (TypeError, ValueError):
            return JsonResponse({'error': 'project_id 必须是有效整数'}, status=400)
        if not projects.filter(pk=project_id).exists():
            return JsonResponse({'error': '该项目不属于所选教师或项目不存在'}, status=404)
        queryset = queryset.filter(project_id=project_id)
    else:
        # 兼容旧页面曾使用的 project_name 参数。
        project_name = request.GET.get('project_name', '').strip()
        if project_name and project_name != 'all':
            queryset = queryset.filter(project__project_name=project_name)

    categories = [choice[0] for choice in FundDetail.USAGE_CHOICES]
    usage_totals = queryset.values('usage_type').annotate(total=Sum('amount'))
    usage_map = {
        item['usage_type']: float(item['total'] or 0)
        for item in usage_totals
    }
    categories += sorted(set(usage_map)-set(categories))
    values = [round(usage_map.get(category, 0), 2) for category in categories]

    yearly_totals = queryset.values('year').annotate(
        total=Sum('amount')
    ).order_by('year')
    year_totals = [
        {'year': item['year'], 'total': round(float(item['total'] or 0), 2)}
        for item in yearly_totals
    ]

    project_options = [
        {'id': project.id, 'name': project.project_name}
        for project in projects
    ]
    return JsonResponse({
        'categories': categories,
        'values': values,
        'has_data': queryset.exists(),
        'year_totals': year_totals,
        'projects': project_options,
    })


def teacher_project_reference(request):
    """Department preview for missing personal records. No simulated rows belong to the teacher."""
    teacher,error=_teacher_from_request(request)
    if error is not None:return error
    projects=Project.objects.filter(is_demo=True,data_source=SHOWCASE_SOURCE,dept_id=teacher.dept_id) if teacher.dept_id and display_mode(request)=='showcase' else Project.objects.none()
    options=list(projects.order_by('project_name').values('id','project_name'))
    counts=projects.values('status').annotate(value=Count('id')).order_by('status')
    statuses=[{'name':x['status'] or '未设置','value':x['value']} for x in counts]
    funds=FundDetail.objects.filter(project__in=projects,is_demo=True,data_source=SHOWCASE_SOURCE)
    annual=[{'year':x['year'],'total':float(x['total'])} for x in funds.values('year').annotate(total=Sum('amount')).order_by('year')]
    raw=request.GET.get('project_id','').strip()
    if raw:
        try: pid=int(raw)
        except ValueError:return JsonResponse({'error':'project_id 必须是有效整数'},status=400)
        if not projects.filter(pk=pid).exists():
            return JsonResponse({'error':'该项目不在当前系别参考范围'},status=404)
        funds=funds.filter(project_id=pid)
    categories=[x[0] for x in FundDetail.USAGE_CHOICES]
    amounts={x['usage_type']:float(x['total']) for x in funds.values('usage_type').annotate(total=Sum('amount'))}
    return JsonResponse({'scope':'department_showcase','department':teacher.dept.dept_name if teacher.dept_id else '',
        'status':statuses,'year_totals':annual,'categories':categories,'values':[amounts.get(x,0) for x in categories],
        'has_data':funds.exists(),'projects':[{'id':x['id'],'name':x['project_name']} for x in options]})


def _get_project_risk_info(project, today):
    """根据项目真实进度和结题日期识别风险；只计算结果，不写入数据库。"""
    progress = int(project.actual_progress or 0)
    end_date = project.end_date
    days_remaining = (end_date - today).days if end_date else None

    reasons = []
    suggestions = []
    high_risk = False

    # 进度风险：沿用原有低于50%的提醒范围，并区分高、中风险。
    if progress < 30:
        reasons.append('项目实际进度低于30%')
        suggestions.append('优先核对项目任务安排与实际进度')
        high_risk = True
    elif progress < 50:
        reasons.append('项目实际进度低于50%')
        suggestions.append('关注阶段性任务并及时更新进度')

    # 期限风险：仅对在研、立项项目调用本函数。
    if days_remaining is not None:
        if days_remaining < 0:
            reasons.append('已超过计划结题日期，项目仍处于在研或立项状态')
            suggestions.append('核实逾期原因并确认项目当前状态')
            high_risk = True
        elif days_remaining <= 7:
            reasons.append('距离计划结题日期不超过7天')
            suggestions.append('尽快核对结题材料与验收安排')
            high_risk = True
        elif days_remaining <= 30:
            reasons.append('距离计划结题日期不超过30天')
            suggestions.append('提前准备结题材料和验收工作')

    if not reasons:
        return None

    return {
        'project_id': project.id,
        'project_no': project.project_no or '—',
        'project_name': project.project_name,
        'end_date': end_date.strftime('%Y-%m-%d') if end_date else '—',
        'status': project.status,
        'progress': progress,
        'days_remaining': days_remaining,
        'risk_level': '高' if high_risk else '中',
        'risk_reason': '；'.join(reasons),
        'suggestion': '；'.join(suggestions),
    }


def teacher_risk_warnings(request):
    """教师个人科研风险预警：依据本人项目进度和结题期限动态计算。"""
    teacher, error_response = _teacher_from_request(request)
    if error_response is not None:
        return error_response

    today = date.today()
    projects = business_projects().filter(
        leader=teacher,
        status__in=['在研', '立项'],
    ).select_related('leader').order_by('end_date', 'project_name')

    warnings = []
    for project in projects:
        risk_info = _get_project_risk_info(project, today)
        if risk_info is not None:
            warnings.append(risk_info)

    warnings.sort(key=lambda item: (
        0 if item['risk_level'] == '高' else 1,
        item['days_remaining'] if item['days_remaining'] is not None else 999999,
        item['project_name'],
    ))

    return JsonResponse({
        'warnings': warnings,
        'total': len(warnings),
        'high_risk_count': sum(1 for item in warnings if item['risk_level'] == '高'),
        'medium_risk_count': sum(1 for item in warnings if item['risk_level'] == '中'),
        'check_date': today.strftime('%Y-%m-%d'),
    })


# ==================== 管理员版智能分析 API ====================


def _score_scope(request):
    rows,demo=display_score_rows()
    raw=request.GET.get('year','all')
    if raw!='all':
        rows=[r for r in rows if str(r.year)==raw]
    return rows,demo


def admin_perf_bubble(request):
    rows,demo=_score_scope(request)
    groups={}
    for r in rows:groups.setdefault(r.teacher_id,[]).append(r)
    data=[{'teacher_id':tid,'name':rs[0].teacher.real_name, 'dept':rs[0].teacher.dept.dept_name if rs[0].teacher.dept else '未分配',
           'value':[round(sum(float(getattr(r,f)) for r in rs)/len(rs),1)
                    for f in ('research_score','teaching_score','comprehensive_score')]} for tid,rs in groups.items()]
    return JsonResponse({'data':data,'is_demo':demo})


def admin_rank(request):
    rows,demo=_score_scope(request)
    rows=sorted(rows,key=lambda r:float(r.comprehensive_score),reverse=True)[:12]
    return JsonResponse({'names':[r.teacher.real_name for r in rows],
       'teach':[float(r.teaching_score) for r in rows],'research':[float(r.research_score) for r in rows],
       'service':[float(r.service_score) for r in rows],'is_demo':demo})


def admin_trend(request):
    rows,demo=display_score_rows()
    years=sorted({r.year for r in rows})[-5:]
    scores=[round(sum(float(r.comprehensive_score) for r in rows if r.year==y)/sum(r.year==y for r in rows),2) for y in years]
    return JsonResponse({'years':years,'months':years,'scores':scores,'granularity':'year','is_demo':demo,'available_years':DISPLAY_YEARS,'latest_year':latest_observed(years)})


def admin_develop(request):
    p=business_projects().all(); a=canonical_papers(); f=business_funds().all()
    years=sorted(set(observed_years(p,'start_date__year')) | set(observed_years(a,'publish_year')) | set(observed_years(f,'year')))[-5:]
    pc=[observed_value(p,'start_date__year',y) for y in years]
    return JsonResponse({'years':years,'scale':pc,'project_counts':pc,
      'achievements':[observed_value(a,'publish_year',y) for y in years],
      'funds':[observed_value(f,'year',y,True) for y in years],'fund_unit':'万元'})


def admin_heat(request):
    rows,demo=_score_scope(request)
    fields = [('科研','research_score'),('教学','teaching_score'),('服务','service_score'),('综合','comprehensive_score')]
    rows=sorted(rows,key=lambda r:(-float(r.comprehensive_score),r.teacher_id))
    return JsonResponse({'data':[[j,i,float(getattr(r,f))] for i,r in enumerate(rows) for j,(_,f) in enumerate(fields)],
       'xAxis':[label for label,_ in fields],'yAxis':[r.teacher.real_name for r in rows],
       'is_demo':demo,'metric':'performance_dimensions'})


def admin_teacher_status(request):
    rows,demo=display_score_rows()
    latest=max((r.year for r in rows),default=None)
    high,middle,low=[],[],[]
    for r in sorted((r for r in rows if r.year==latest),key=lambda r:float(r.comprehensive_score),reverse=True):
        v=float(r.comprehensive_score)
        (high if v>=85 else middle if v>=60 else low).append({'teacher_id':r.teacher_id,'name':r.teacher.real_name,'score':v})
    return JsonResponse({'year':latest,'high':high,'middle':middle,'low':low,'total':len(high)+len(middle)+len(low),'is_demo':demo})


def admin_progress_gauge(request):
    """全院科研整体进度（所有在研/立项项目的平均进度）"""
    projects = business_projects().filter(status__in=['在研', '立项'])
    if not projects.exists():
        avg_progress = 0
    else:
        total_progress = sum(p.actual_progress for p in projects)
        avg_progress = round(total_progress / len(projects), 1)
    return JsonResponse({'value': avg_progress})

def admin_resource(request):
    """Compare recorded funding and new project volume; never invent output efficiency."""
    year = int(request.GET.get('year', '2026'))
    depts=list(Dept.objects.order_by('dept_name'))
    funds=[float(business_funds().filter(project__dept=d,year=year).aggregate(v=Sum('amount'))['v'] or 0) for d in depts]
    projects=[business_projects().filter(dept=d,start_date__year=year).count() for d in depts]
    subjects=[d.dept_name for d in depts]
    unassigned_fund=business_funds().filter(project__dept__isnull=True,year=year)
    unassigned_projects=business_projects().filter(dept__isnull=True,start_date__year=year)
    if unassigned_fund.exists() or unassigned_projects.exists():
        subjects.append('未归属系别')
        funds.append(float(unassigned_fund.aggregate(v=Sum('amount'))['v'] or 0))
        projects.append(unassigned_projects.count())
    return JsonResponse({'subjects':subjects,'input':funds,'output':projects,
        'pieData':[{'name':d,'value':v} for d,v in zip(subjects,funds) if v>0]})

def admin_risk_projects(request):
    """全院科研风险项目预警：统一使用项目进度和结题期限规则。"""
    today = date.today()
    projects = business_projects().filter(
        status__in=['在研', '立项'],
    ).select_related('leader').order_by('end_date', 'project_name')

    data = []
    for project in projects:
        risk_info = _get_project_risk_info(project, today)
        if risk_info is None:
            continue
        risk_info['leader'] = project.leader.real_name
        data.append(risk_info)

    data.sort(key=lambda item: (
        0 if item['risk_level'] == '高' else 1,
        item['days_remaining'] if item['days_remaining'] is not None else 999999,
        item['project_name'],
    ))

    return JsonResponse({
        'data': data,
        'total': len(data),
        'high_risk_count': sum(1 for item in data if item['risk_level'] == '高'),
        'medium_risk_count': sum(1 for item in data if item['risk_level'] == '中'),
        'check_date': today.strftime('%Y-%m-%d'),
    })

def _filtered_dept_scope(dept, year_param):
    projects = business_projects().filter(dept=dept)
    achievements = Achievement.objects.filter(dept=dept)
    if year_param != 'all':
        year = int(year_param)
        projects = projects.filter(start_date__year=year)
        achievements = achievements.filter(publish_year=year)
    return projects, achievements


def _keyword_counts(projects_qs, achievements_qs, mapping):
    counts = []
    for label, keywords in mapping:
        q_project = Q()
        q_achievement = Q()
        for keyword in keywords:
            q_project |= Q(project_name__icontains=keyword)
            q_achievement |= Q(title__icontains=keyword)
        counts.append(
            projects_qs.filter(q_project).count()
            + achievements_qs.filter(q_achievement).count()
        )
    return counts


def _relative_activity(values):
    if not values or max(values) <= 0:
        return [0 for _ in values]
    max_value = max(values)
    return [round(v / max_value * 100, 1) for v in values]


def _wordcloud_from_titles(projects_qs, achievements_qs, vocabulary, limit=30):
    data = []
    for word in vocabulary:
        count = (
            projects_qs.filter(project_name__icontains=word).count()
            + achievements_qs.filter(title__icontains=word).count()
        )
        if count > 0:
            data.append({'name': word, 'value': count})
    data.sort(key=lambda item: (-item['value'], item['name']))
    return data[:limit]


def _growth_rate(current, previous):
    if previous in (None, 0):
        return None
    return round((current - previous) / previous * 100, 1)



def _dept_scope(dept, year_param):
    projects = business_projects().filter(dept=dept)
    achievements = Achievement.objects.filter(dept=dept,is_demo=False)
    if year_param != 'all':
        year = int(year_param)
        projects = projects.filter(start_date__year=year)
        achievements = achievements.filter(publish_year=year)
    return projects, achievements

def _activity_percent(values, total):
    """Share of all collected records matching each direction, multi-label."""
    return [round(v/total*100,1) if total else 0 for v in values]

def _growth(current, previous):
    if not previous:
        return None
    return round((current-previous)/previous*100,1)

def _metric(value, label, unit="", detail="", signed=False):
    return {"value": value, "label": label, "unit": unit, "detail": detail, "signed": signed}

def _ratio_metric(n, d, label, fallback, detail=""):
    if d:
        return _metric(round(n/d*100,1), label, "%", f"{n} / {d}；{detail}")
    return _metric(n, fallback, "", "当前范围没有有效分母；显示实际收录数量。")

def _growth_metric(current, previous, year, label, fallback):
    # A zero or missing comparison year is not evidence of zero growth.
    if previous is not None and previous > 0 and current is not None:
        return _metric(_growth(current,previous), label, "%", f"{year}年 {current} 条 / {year-1}年 {previous} 条；按已收录记录计算。", True)
    return _metric(current or 0, fallback, "", f"{year}年收录数量；上年无有效比较基数，不计算增速。" if year else "当前范围暂无记录。")

def _project_direction_count(rows, dept_name, label):
    from .research_analysis import archive_directions
    return sum(label == p.research_direction or label in archive_directions(dept_name,
               (p.project_name or "")+" "+(p.keywords or "")) for p in rows)

def _department_cloud(archive, archive_all):
    from .research_analysis import cloud_with_context
    return cloud_with_context(archive["cloud"], archive_all["cloud"])

@department_awards("科学社会主义系")
def dept_science(request):
    year_param=request.GET.get('year','all')
    if year_param != 'all' and (not year_param.isdigit() or not 1900 <= int(year_param) <= 2100):
        return JsonResponse({'error': '年份参数无效'}, status=400)
    try: dept=Dept.objects.get(dept_name='科学社会主义系')
    except Dept.DoesNotExist: return JsonResponse({'error':'科学社会主义系不存在'},status=404)
    projects=business_projects().filter(dept=dept)
    achievements=Achievement.objects.filter(dept=dept,is_demo=False)
    scoped_p,scoped_a=_dept_scope(dept,year_param)
    archive = department_archive(dept, None if year_param == 'all' else int(year_param))
    archive_all = archive if year_param == 'all' else department_archive(dept)
    cutoff = None if year_param == 'all' else int(year_param)
    archive_years = sorted(y for y in archive_all['years'] if y is not None and (cutoff is None or y <= cutoff))[-5:]
    funds=business_funds().filter(project__dept=dept)
    teachers=User.objects.filter(dept=dept,role='teacher')

    pie=list(scoped_a.values('achievement_type').annotate(value=Count('id')).values(name=F('achievement_type'),value=F('value')))
    categories=['国家级','省部级','横向','校级']
    values=[scoped_p.filter(project_type=x).count() for x in categories]
    cloud=keyword_cloud(list(scoped_p)+list(scoped_a))

    labels=['中国特色社会主义','国家治理与现代化','党的建设与政党治理','共同富裕与社会发展','马克思主义理论']
    raw=[archive['directions'][k] for k in labels]

    last_year = int(year_param) if year_param != 'all' else (max(archive_years) if archive_years else get_latest_year())
    years=archive_years
    from .real_research_views import TYPE_LABELS
    kinds = sorted({k for y,k in archive_all['by_year_type'] if y in years})
    series=[{'name':TYPE_LABELS[k],'data':[archive_all['by_year_type'][y,k] for y in years]} for k in kinds]
    score_rows, score_demo = display_score_rows(dept=dept)
    latest = cutoff if cutoff is not None else max((r.year for r in score_rows),default=None)
    bubbles=[{'teacher_id':r.teacher_id,'name':r.teacher.real_name,'dept':dept.dept_name,'value':[float(r.research_score),float(r.teaching_score),float(r.comprehensive_score)]} for r in score_rows if r.year==latest]

    card_funds = funds if year_param == 'all' else funds.filter(year=int(year_param))

    available = sorted(set(observed_years(projects,'start_date__year',limit=None)) | set(observed_years(funds,'year',limit=None)) | {y for y in archive_all['years'] if y is not None}, reverse=True)
    return JsonResponse({'available_years':DISPLAY_YEARS,'observed_years':available,
      'stat_cards':{
        'teacher_count':teachers.count(),'project_count':scoped_p.count(),
        'total_fund':round(float(card_funds.aggregate(v=Sum('amount'))['v'] or 0),2),
        'achievement_count':archive['count'],
        'national_ratio':round(scoped_p.filter(project_type='国家级').count()/scoped_p.count()*100,1) if scoped_p.count() else 0,
        'young_output_rate':round(len(archive['teacher_ids'])/teachers.count()*100,1) if teachers.count() else 0,
      },
      'stat_card_meta':{
        'national_ratio':_ratio_metric(scoped_p.filter(project_type='国家级').count(),scoped_p.count(),'国家级项目占比','国家级项目数','筛选范围内立项'),
        'young_output_rate':_ratio_metric(len(archive['teacher_ids']),teachers.count(),'教师成果覆盖率','有成果记录教师数','按去重后的作者关联计算；年龄资料不完整，不推断青年身份'),
      },
      'pie_data':archive['structure_data'],'structure_title':archive['structure_title'],'bar_categories':categories,'bar_values':values,
      'wordcloud_data':_department_cloud(archive,archive_all),'direction_record_count':archive['count'],'radar_labels':labels,'radar_data':_activity_percent(raw, archive["count"]),
      'trend_years':years,'trend_series':series,'bubble_data':bubbles,'score_is_demo':score_demo,
      'achievements_table':archive['recent'],
      'projects_table':[{'项目名称':x.project_name,'负责人':x.leader.real_name,'级别':x.project_type,'进度':f'{x.actual_progress}%','状态':x.status} for x in scoped_p.select_related('leader').order_by('-start_date','id')[:15]],
    })

@department_awards("政治学系")
def dept_political(request):
    year_param=request.GET.get('year','all')
    if year_param != 'all' and (not year_param.isdigit() or not 1900 <= int(year_param) <= 2100):
        return JsonResponse({'error': '年份参数无效'}, status=400)
    try: dept=Dept.objects.get(dept_name='政治学系')
    except Dept.DoesNotExist: return JsonResponse({'error':'政治学系不存在'},status=404)
    projects=business_projects().filter(dept=dept); achievements=Achievement.objects.filter(dept=dept,is_demo=False); funds=business_funds().filter(project__dept=dept)
    scoped_p,scoped_a=_dept_scope(dept,year_param)
    archive = department_archive(dept, None if year_param == 'all' else int(year_param))
    archive_all = archive if year_param == 'all' else department_archive(dept)
    cutoff = None if year_param == 'all' else int(year_param)
    archive_years = sorted(y for y in archive_all['years'] if y is not None and (cutoff is None or y <= cutoff))[-5:]

    last_year = int(year_param) if year_param != 'all' else (max(archive_years) if archive_years else get_latest_year())
    years=observed_years(funds,'year',cutoff)
    fund_trend={'all':[],'national':[],'provincial':[],'school':[],'horizontal':[]}
    for y in years:
        vals={}
        for typ,key in [('国家级','national'),('省部级','provincial'),('校级','school'),('横向','horizontal')]:
            vals[key]=float(funds.filter(year=y,project__project_type=typ).aggregate(v=Sum('amount'))['v'] or 0)
            fund_trend[key].append(round(vals[key],2))
        fund_trend['all'].append(round(sum(vals.values()),2))

    bar_title='成果年度分布'
    categories=[str(y) for y in sorted(y for y in archive['years'] if y is not None)]
    values=[archive['years'][int(y)] for y in categories]

    labels=['政治思想与理论','比较政治与制度','政党政治','民主与治理','公共政策与智库']
    raw=[archive['directions'][k] for k in labels]

    y24=archive_all['by_year_type'][last_year,'paper'] if archive_all['years'][last_year] else None
    y23=archive_all['by_year_type'][last_year-1,'paper'] if archive_all['years'][last_year-1] else None
    paper_growth=_metric(sum(v for (y,k),v in archive['by_year_type'].items() if k=='paper'),'期刊论文收录量','','未有可靠核心期刊分级和完整年度覆盖，不推断核心期刊增速')

    card_funds = funds if year_param == 'all' else funds.filter(year=int(year_param))

    available = sorted(set(observed_years(projects,'start_date__year',limit=None)) | set(observed_years(funds,'year',limit=None)) | {y for y in archive_all['years'] if y is not None}, reverse=True)
    return JsonResponse({'available_years':DISPLAY_YEARS,'observed_years':available,
      'stat_cards':{
        'teacher_count':User.objects.filter(dept=dept,role='teacher').count(),
        'project_count':scoped_p.count(),'total_fund':round(float(card_funds.aggregate(v=Sum('amount'))['v'] or 0),2),
        'achievement_count':archive['count'],
        'high_level_ratio':round(scoped_p.filter(project_type__in=['国家级','省部级']).count()/scoped_p.count()*100,1) if scoped_p.count() else 0,
        'csci_growth':paper_growth['value']
      },
      'stat_card_meta':{
        'high_level_ratio':_ratio_metric(scoped_p.filter(project_type__in=['国家级','省部级']).count(),scoped_p.count(),'省部级以上占比','省部级以上项目数','筛选范围内立项'),
        'csci_growth':paper_growth,
      },
      'fund_trend':fund_trend,'fund_years':years,'ring_data':archive['structure_data'],'structure_title':archive['structure_title'],
      'bar_categories':categories,'bar_values':values,'bar_title':bar_title,
      'direction_record_count':archive['count'],'radar_labels':labels,'radar_data':_activity_percent(raw, archive["count"]),
      'wordcloud_data':_department_cloud(archive,archive_all),
      'achievements_table':archive['recent'],
      'projects_table':[{'项目名称':x.project_name,'负责人':x.leader.real_name,'项目类型':x.project_type,'进度':f'{x.actual_progress}%','状态':x.status} for x in scoped_p.select_related('leader').order_by('-start_date','id')[:15]],
    })

@department_awards("国际政治系")
def dept_international(request):
    year_param = request.GET.get('year', 'all')
    if year_param != 'all' and (not year_param.isdigit() or not 1900 <= int(year_param) <= 2100):
        return JsonResponse({'error': '年份参数无效'}, status=400)
    try:
        dept = Dept.objects.get(dept_name='国际政治系')
    except Dept.DoesNotExist:
        return JsonResponse({'error': '国际政治系不存在'}, status=404)

    projects = business_projects().filter(dept=dept)
    achievements = Achievement.objects.filter(dept=dept,is_demo=False)
    funds = business_funds().filter(project__dept=dept)
    scoped_p, scoped_a = _dept_scope(dept, year_param)
    archive = department_archive(dept, None if year_param == 'all' else int(year_param))
    archive_all = archive if year_param == 'all' else department_archive(dept)
    cutoff = None if year_param == 'all' else int(year_param)
    archive_years = sorted(y for y in archive_all['years'] if y is not None and (cutoff is None or y <= cutoff))[-5:]

    international_directions = [
        '地缘政治与区域格局',
        '大国关系与战略竞争',
        '全球治理与国际组织',
        '区域国别研究',
        '国际安全',
    ]

    project_signal = (
        (~Q(region__isnull=True) & ~Q(region='')) |
        (~Q(country_or_region__isnull=True) & ~Q(country_or_region='')) |
        Q(research_direction__in=international_directions) |
        Q(project_name__icontains='国际') |
        Q(project_name__icontains='国别') |
        Q(project_name__icontains='全球') |
        Q(project_name__icontains='中美') |
        Q(project_name__icontains='地缘') |
        Q(project_name__icontains='一带一路') |
        Q(project_name__icontains='涉外') |
        Q(project_name__icontains='海外') |
        Q(project_name__icontains='区域')
    )

    foreign_projects = projects.filter(project_signal).distinct()
    active_foreign_projects = scoped_p.filter(project_signal,status__in=['在研', '立项'])

    achievement_signal = (
        Q(is_international=True) |
        (~Q(region__isnull=True) & ~Q(region='')) |
        (~Q(country_or_region__isnull=True) & ~Q(country_or_region='')) |
        Q(research_direction__in=international_directions)
    )
    foreign_achievements = scoped_a.filter(achievement_signal).distinct()

    from .research_analysis import geo_mentions
    geo_tokens = set(archive["locations"])
    for row in scoped_p:
        text=" ".join((row.country_or_region or "",row.region or "",row.project_name or "",row.keywords or ""))
        geo_tokens.update(geo_mentions(text))
    country_coverage = len(geo_tokens)

    foreign_project_ids = foreign_projects.values_list('id', flat=True)
    total_foreign_fund = (funds if year_param == 'all' else funds.filter(year=int(year_param))).filter(project_id__in=foreign_project_ids).aggregate(
        total=Sum('amount')
    )['total'] or Decimal(0)

    national_foreign_ratio = (
        round(
            scoped_p.filter(project_signal, project_type='国家级').count()
            / scoped_p.filter(project_signal).count() * 100,
            1
        )
        if scoped_p.filter(project_signal).exists()
        else 0
    )

    latest_year = int(year_param) if year_param != 'all' else projects.aggregate(max_year=Max('start_date__year'))['max_year']
    current_count = foreign_projects.filter(start_date__year=latest_year).count() if latest_year and projects.filter(start_date__year=latest_year).exists() else None
    previous_count = foreign_projects.filter(start_date__year=latest_year-1).count() if latest_year and projects.filter(start_date__year=latest_year-1).exists() else None
    foreign_growth = _growth_metric(current_count,previous_count,latest_year,'涉外项目立项同比','当年涉外项目立项数')
    if foreign_growth['unit']!='%' and year_param=='all':
        foreign_growth=_metric(foreign_projects.count(),'涉外项目收录量','','无有效同比基数，展示全部已收录涉外项目数。')
    last_year = int(year_param) if year_param != 'all' else (max(archive_years) if archive_years else get_latest_year())
    years = observed_years(funds,'year',cutoff)
    foreign_funds, domestic_funds = [], []
    for year in years:
        total = funds.filter(year=year).aggregate(total=Sum('amount'))['total'] or Decimal(0)
        foreign = funds.filter(
            year=year,
            project_id__in=foreign_project_ids
        ).aggregate(total=Sum('amount'))['total'] or Decimal(0)
        foreign_funds.append(round(float(foreign), 2))
        domestic_funds.append(round(float(total - foreign), 2))

    direction_labels = international_directions
    direction_values = direction_counts(
        list(scoped_p) + list(scoped_a),
        direction_labels
    )

    regions, region_values = geo_counts(list(scoped_p) + list(scoped_a))

    ring_data = list(
        scoped_a.filter(achievement_signal)
        .values('achievement_type')
        .annotate(value=Count('id'))
        .values(name=F('achievement_type'), value=F('value'))
        .order_by('-value', 'name')
    )

    direction_values = [archive['directions'][k] for k in direction_labels]
    radar_values = _activity_percent(direction_values, archive["count"])
    wordcloud_data = keyword_cloud(list(scoped_p) + list(scoped_a))

    achievement_rows = (
        scoped_a.filter(achievement_signal)
        .select_related('author')
        .order_by('-publish_year', 'id')[:10]
    )
    achievements_table = [{
        '序号': idx,
        '成果名称': ach.title,
        '负责人': ach.author.real_name,
        '成果类型': ach.achievement_type,
        '发布年份': ach.publish_year,
    } for idx, ach in enumerate(achievement_rows, 1)]

    project_rows = (
        scoped_p.filter(project_signal)
        .select_related('leader')
        .order_by('-start_date', 'id')[:15]
    )
    projects_table = [{
        '项目名称': proj.project_name,
        '负责人': proj.leader.real_name,
        '项目类型': proj.project_type,
        '进度': f'{proj.actual_progress}%',
        '状态': proj.status,
    } for proj in project_rows]


    available = sorted(set(observed_years(projects,'start_date__year',limit=None)) | set(observed_years(funds,'year',limit=None)) | {y for y in archive_all['years'] if y is not None}, reverse=True)
    return JsonResponse({'available_years':DISPLAY_YEARS,'observed_years':available,
        'stat_cards': {
            'country_coverage': country_coverage,
            'international_projects': active_foreign_projects.count(),
            'total_foreign_fund': round(float(total_foreign_fund), 2),
            'international_publications': archive['count'],
            'national_foreign_ratio': national_foreign_ratio,
            'academic_exchange_growth': foreign_growth['value'],
        },
        'stat_card_meta':{
            'country_coverage':_metric(country_coverage,'已识别国别/地区数','','依据题名、关键词、项目地区字段去重；不是实际访问国家数'),
            'international_projects':_metric(active_foreign_projects.count(),'范围内在研涉外项目','','按立项年份筛选且状态为在研或立项'),
            'international_publications':_metric(archive['count'],'国际政治系成果收录量','','与成果结构图使用同一档案来源'),
            'national_foreign_ratio':_ratio_metric(scoped_p.filter(project_signal,project_type='国家级').count(),scoped_p.filter(project_signal).count(),'国家级涉外项目占比','国家级涉外项目数','筛选范围内立项'),
            'academic_exchange_growth':foreign_growth,
        },
        'fund_trend': {
            'years': years,
            'domestic': domestic_funds,
            'foreign': foreign_funds,
        },
        'continents': direction_labels,
        'continent_data': [archive['directions'][k] for k in direction_labels],
        'continent_available': any(direction_values),
        'region_labels': regions,
        'region_values': [archive['regions'][r] for r in regions],
        'identified_geo': sorted(geo_tokens),
        'ring_data': archive['structure_data'], 'structure_title':archive['structure_title'],
        'radar_labels': direction_labels,
        'radar_data': radar_values, 'direction_record_count':archive['count'],
        'wordcloud_data': _department_cloud(archive,archive_all),
        'achievements_table': archive['recent'],
        'projects_table': projects_table,
    })

@department_awards("公共管理系")
def dept_public(request):
    year_param=request.GET.get('year','all')
    if year_param != 'all' and (not year_param.isdigit() or not 1900 <= int(year_param) <= 2100):
        return JsonResponse({'error': '年份参数无效'}, status=400)
    try: dept=Dept.objects.get(dept_name='公共管理系')
    except Dept.DoesNotExist: return JsonResponse({'error':'公共管理系不存在'},status=404)
    projects=business_projects().filter(dept=dept); achievements=Achievement.objects.filter(dept=dept,is_demo=False); funds=business_funds().filter(project__dept=dept)
    scoped_p,scoped_a=_dept_scope(dept,year_param)
    archive = department_archive(dept, None if year_param == 'all' else int(year_param))
    archive_all = archive if year_param == 'all' else department_archive(dept)
    cutoff = None if year_param == 'all' else int(year_param)
    archive_years = sorted(y for y in archive_all['years'] if y is not None and (cutoff is None or y <= cutoff))[-5:]

    last_year = int(year_param) if year_param != 'all' else (max(archive_years) if archive_years else get_latest_year())
    years=observed_years(funds,'year',cutoff)
    vertical=[round(float(funds.filter(year=y,project__project_type__in=['国家级','省部级']).aggregate(v=Sum('amount'))['v'] or 0),2) for y in years]
    horizontal=[round(float(funds.filter(year=y,project__project_type='横向').aggregate(v=Sum('amount'))['v'] or 0),2) for y in years]

    labels=['数字治理','公共政策','社区与基层治理','应急与风险治理','公共服务与社会保障','政府改革与行政管理']
    raw=[archive['directions'][k] for k in labels]
    achievement_raw=direction_counts(list(scoped_a),labels)

    source_map=[('国家级课题','国家级'),('省部级课题','省部级'),('横向课题','横向'),('校级课题','校级')]
    pie=[{'name':name,'value':scoped_p.filter(project_type=typ).count()} for name,typ in source_map]
    pie=[x for x in pie if x['value']>0]

    latest=int(year_param) if year_param != 'all' else projects.aggregate(v=Max('start_date__year'))['v']
    current_community=_project_direction_count(projects.filter(start_date__year=latest),dept.dept_name,'社区与基层治理') if latest and projects.filter(start_date__year=latest).exists() else None
    previous_community=_project_direction_count(projects.filter(start_date__year=latest-1),dept.dept_name,'社区与基层治理') if latest and projects.filter(start_date__year=latest-1).exists() else None
    community_metric=_growth_metric(current_community,previous_community,latest,'社区治理项目立项同比','当年社区治理项目数')
    if community_metric['unit']!='%' and year_param=='all':
        community_metric=_metric(_project_direction_count(scoped_p,dept.dept_name,'社区与基层治理'),'社区治理项目收录量','','无有效同比基数，展示全部已收录社区治理项目数。')

    result_years=archive_years
    journal=[archive_all['by_year_type'][y,'paper'] for y in result_years]
    mono=[archive_all['by_year_type'][y,'book']+archive_all['by_year_type'][y,'translation'] for y in result_years]
    report=[archive_all["by_year_type"][y,"report"]+archive_all["by_year_type"][y,"consultation"] for y in result_years]
    ranked=sorted(zip(labels,raw),key=lambda x:(-x[1],x[0]))
    active=[x for x in ranked if x[1]>0]
    if active:
        summary=f'当前记录中，{active[0][0]}匹配的收录成果最多（{active[0][1]}条）。'
        weak=(f'已匹配方向中收录较少的是{active[-1][0]}（{active[-1][1]}条）；不能仅据此评价研究实力。' if len(active)>1 else '当前只识别出一个方向，不能据此判断其他方向的研究实力。')
        suggest=f'当前 {archive["classified_count"]} / {archive["count"]} 条成果识别到研究方向；未匹配记录不等于该方向没有研究。'
    else:
        summary='当前筛选范围暂无可用于方向分析的记录。'; weak='暂无足够数据识别相对薄弱方向。'; suggest='建议完善项目与成果的研究方向和关键词信息。'

    card_funds = funds if year_param == 'all' else funds.filter(year=int(year_param))

    available = sorted(set(observed_years(projects,'start_date__year',limit=None)) | set(observed_years(funds,'year',limit=None)) | {y for y in archive_all['years'] if y is not None}, reverse=True)
    return JsonResponse({'available_years':DISPLAY_YEARS,'observed_years':available,
      'stat_cards':{
        'gov_projects':scoped_p.filter(project_type='横向',status__in=['在研','立项']).count(),
        'horizontal_projects':scoped_p.filter(project_type='横向').count(),
        'total_fund':round(float(card_funds.aggregate(v=Sum('amount'))['v'] or 0),2),
        'core_achievements':sum(v for (y,k),v in archive['by_year_type'].items() if k=='paper'),
        'digital_gov_projects':_project_direction_count(scoped_p,dept.dept_name,'数字治理'),
        'community_growth':community_metric['value'],
        'emergency_projects':_project_direction_count(scoped_p,dept.dept_name,'应急与风险治理'),
      },
      'stat_card_meta':{
        'community_growth':community_metric,
        'core_achievements':_metric(sum(v for (y,k),v in archive['by_year_type'].items() if k=='paper'),'期刊论文收录量','','未有可靠核心期刊分级，不将普通论文当作核心论文'),
        'gov_projects':_metric(scoped_p.filter(project_type='横向',status__in=['在研','立项']).count(),'范围内在研横向项目','','按立项年份与项目状态筛选'),
      },
      'fund_trend':{'years':years,'vertical':vertical,'horizontal':horizontal},
      'directions':labels,'dir_counts':[archive['directions'][k] for k in labels],'pie_data':pie,'radar_values':_activity_percent(raw, archive["count"]),'direction_record_count':archive['count'],
      'wordcloud_data':_department_cloud(archive,archive_all),
      'result_years':result_years,'journal_counts':journal,'monograph_counts':mono,'report_counts':report,
      'achievements_table':archive['recent'],
      'projects_table':[{'项目名称':x.project_name,'负责人':x.leader.real_name,'项目类型':x.project_type,'进度':f'{x.actual_progress}%','状态':x.status} for x in scoped_p.select_related('leader').order_by('-start_date','id')[:15]],
      'analysis':{'summary':summary,'weak':weak,'suggest':suggest},
    })

def fund_project_options(request):
    """返回经费登记表可关联的项目选项。"""
    if request.method != 'GET':
        return JsonResponse({'error': '仅支持 GET 请求'}, status=405)
    projects = business_projects().select_related('leader').order_by('project_name', 'id')
    data = [{
        'id': item.id,
        'project_no': item.project_no or '',
        'project_name': item.project_name or '',
        'leader_name': item.leader.real_name if item.leader_id and item.leader else '',
    } for item in projects]
    return JsonResponse({'data': data})


def fund_details_api(request):
    """经费明细分页列表；传 id 时返回单条记录详情。"""
    if request.method != 'GET':
        return JsonResponse({'error': '仅支持 GET 请求'}, status=405)

    raw_id = request.GET.get('id', '').strip()
    queryset = business_funds().select_related('project', 'project__leader').all()
    if raw_id:
        try:
            record_id = int(raw_id)
            record = queryset.get(pk=record_id)
        except (TypeError, ValueError):
            return JsonResponse({'error': '经费明细编号无效'}, status=400)
        except FundDetail.DoesNotExist:
            return JsonResponse({'error': '未找到该经费明细'}, status=404)
        project = record.project
        return JsonResponse({'record': {
            'id': record.id,
            'project_id': record.project_id,
            'project_no': project.project_no or '',
            'project_name': project.project_name or '',
            'leader_name': project.leader.real_name if project.leader_id and project.leader else '',
            'subject': project.subject or '',
            'year': record.year,
            'amount': format(record.amount, '.2f'),
            'source_type': record.source_type,
            'usage_type': record.usage_type,
        }})

    raw_year = request.GET.get('year', '').strip()
    if raw_year:
        try:
            queryset = queryset.filter(year=int(raw_year))
        except (TypeError, ValueError):
            return JsonResponse({'error': '年份参数无效'}, status=400)

    subject = request.GET.get('subject', 'all').strip()
    if subject not in ('', 'all', '__all__'):
        queryset = queryset.filter(project__subject=subject)

    keyword = request.GET.get('keyword', '').strip()
    if keyword:
        queryset = queryset.filter(
            Q(project__project_name__icontains=keyword)
            | Q(project__project_no__icontains=keyword)
            | Q(project__leader__real_name__icontains=keyword)
            | Q(source_type__icontains=keyword)
            | Q(usage_type__icontains=keyword)
        )

    queryset = queryset.order_by('-year', 'project__project_name', '-id')
    try:
        page = max(1, int(request.GET.get('page', '1')))
        page_size = min(100, max(1, int(request.GET.get('page_size', '10'))))
    except (TypeError, ValueError):
        return JsonResponse({'error': '分页参数无效'}, status=400)

    total = queryset.count()
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, total_pages)
    start = (page - 1) * page_size
    records = queryset[start:start + page_size]
    results = []
    for record in records:
        project = record.project
        results.append({
            'id': record.id,
            'project_id': record.project_id,
            'project_no': project.project_no or '',
            'project_name': project.project_name or '',
            'leader_name': project.leader.real_name if project.leader_id and project.leader else '',
            'subject': project.subject or '',
            'year': record.year,
            'amount': float(record.amount or 0),
            'source_type': record.source_type,
            'usage_type': record.usage_type,
        })
    return JsonResponse({
        'results': results,
        'total': total,
        'page': page,
        'page_size': page_size,
        'total_pages': total_pages,
    })


@transaction.atomic
def fund_save_api(request):
    """新增或编辑经费明细。不修改 FundBudget，不自动生成预算。"""
    if request.method != 'POST':
        return JsonResponse({'error': '仅支持 POST 请求'}, status=405)
    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'error': '提交内容不是有效 JSON'}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({'error': '提交内容格式无效'}, status=400)

    try:
        project_id = int(payload.get('project_id'))
        year = int(payload.get('year'))
        amount = Decimal(str(payload.get('amount', '')).strip())
    except (TypeError, ValueError, InvalidOperation):
        return JsonResponse({'error': '项目、年度或金额格式无效'}, status=400)

    if year < 1900 or year > 2100:
        return JsonResponse({'error': '经费年度必须在 1900 至 2100 之间'}, status=400)
    if not amount.is_finite() or amount <= 0 or amount > Decimal('99999999.99'):
        return JsonResponse({'error': '经费金额必须大于 0，且不能超过字段允许范围'}, status=400)

    source_type = str(payload.get('source_type', '')).strip()
    usage_type = str(payload.get('usage_type', '')).strip()
    allowed_sources = {choice[0] for choice in FundDetail.SOURCE_CHOICES}
    allowed_usages = {choice[0] for choice in FundDetail.USAGE_CHOICES}
    if source_type not in allowed_sources:
        return JsonResponse({'error': '经费来源不在允许范围内'}, status=400)
    if usage_type not in allowed_usages:
        return JsonResponse({'error': '经费用途不在允许范围内'}, status=400)

    try:
        project = business_projects().select_for_update().get(pk=project_id)
    except Project.DoesNotExist:
        return JsonResponse({'error': '关联科研项目不存在，请重新选择'}, status=404)

    if not project.start_date.year <= year <= project.end_date.year:
        return JsonResponse({'error':'经费年度必须位于项目执行周期内'},status=400)
    if amount.as_tuple().exponent < -2:
        return JsonResponse({'error':'经费金额最多保留两位小数'},status=400)
    raw_id = payload.get('id')
    existing = business_funds().filter(project=project)
    if raw_id not in (None, ''):
        try: existing = existing.exclude(pk=int(raw_id))
        except (TypeError,ValueError): return JsonResponse({'error':'经费明细编号无效'},status=400)
    if (existing.aggregate(total=Sum('amount'))['total'] or 0)+amount > project.fund_amount:
        return JsonResponse({'error':'累计支出不得超过项目金额'},status=400)
    budget = business_budgets().filter(project=project,year=year).aggregate(total=Sum('budget_amount'))['total']
    if budget is not None and (existing.filter(year=year).aggregate(total=Sum('amount'))['total'] or 0)+amount > budget:
        return JsonResponse({'error':'累计年度支出超过已登记预算'},status=400)
    if raw_id not in (None, ''):
        try:
            record_id = int(raw_id)
            record = business_funds().get(pk=record_id)
        except (TypeError, ValueError):
            return JsonResponse({'error': '经费明细编号无效'}, status=400)
        except FundDetail.DoesNotExist:
            return JsonResponse({'error': '待编辑的经费明细不存在'}, status=404)
        record.project = project
        record.year = year
        record.amount = amount
        record.source_type = source_type
        record.usage_type = usage_type
        record.save(update_fields=['project', 'year', 'amount', 'source_type', 'usage_type'])
        message = '经费明细更新成功'
    else:
        record = FundDetail.objects.create(
            project=project,
            year=year,
            amount=amount,
            source_type=source_type,
            usage_type=usage_type,
            data_source="manual",
        )
        message = '经费明细登记成功'

    return JsonResponse({'success': True, 'message': message, 'id': record.id})

def index(request):
    return render(request, '首页.html')

@ensure_csrf_cookie
def project_page(request):
    from .models import ProjectAwardArchive
    awards = ProjectAwardArchive.objects.select_related('teacher__dept').annotate(paper_count=Count('paper_links',distinct=True))
    known = awards.filter(award_amount__isnull=False)
    return render(request, '科研项目.html', {'public_awards': awards, 'operational_count': business_projects().count(),
        'award_amount_known': known.count(), 'award_amount_total': known.aggregate(total=Sum('award_amount'))['total'],
        'award_teacher_count': awards.exclude(teacher__isnull=True).values('teacher').distinct().count()})

@ensure_csrf_cookie
def fund_page(request):
    return render(request, '科研经费.html')

@ensure_csrf_cookie
def achievement_page(request):
    return render(request, '科研成果.html', {'maintenance': request.GET.get('mode') == 'maintenance'})

def teacher_analysis_page(request):
    return render(request, '智能分析教师版.html')

def admin_analysis_page(request):
    return render(request, '智能分析管理员版.html')

# 各个学科页面
def science_socialism_page(request):
    return render(request, '科学社会主义系.html')

def political_science_page(request):
    return render(request, '政治学系.html')

def international_politics_page(request):
    return render(request, '国际政治系.html')

def public_management_page(request):
    return render(request, '公共管理系.html')


# ===================== 搜索功能 =====================


def search(request):
    """
    统一搜索接口：支持搜索项目、成果、教师
    参数: q=关键词
    返回: JSON 分组结果
    """
    q = request.GET.get('q', '').strip()
    if not q:
        return JsonResponse({'projects': [], 'achievements': [], 'teachers': []})

    # 搜索项目（按项目名称、负责人姓名、学科）
    projects = business_projects().filter(
        Q(project_name__icontains=q) |
        Q(leader__real_name__icontains=q) |
        Q(subject__icontains=q)
    ).select_related('leader').values(
        'id', 'project_name', 'leader__real_name', 'subject', 'status'
    )[:20]  # 限制结果数量

    # 搜索成果（按标题、作者姓名、类型）
    achievements = Achievement.objects.filter(
        Q(title__icontains=q) |
        Q(author__real_name__icontains=q) |
        Q(achievement_type__icontains=q)
    ).select_related('author').values(
        'id', 'title', 'author__real_name', 'achievement_type', 'publish_year'
    )[:20]

    # 搜索教师（按姓名、职称、系别）
    teachers = User.objects.filter(
        Q(real_name__icontains=q) |
        Q(title__icontains=q) |
        Q(dept__dept_name__icontains=q),
        role='teacher'
    ).select_related('dept').values(
        'id', 'real_name', 'title', 'dept__dept_name'
    )[:10]

    # 转换 QuerySet 为列表（values 已经是 dict 形式）
    project_list = list(projects)
    achievement_list = list(achievements)
    teacher_list = list(teachers)

    return JsonResponse({
        'projects': project_list,
        'achievements': achievement_list,
        'teachers': teacher_list
    })


# ==================================================
# 科研首页工作台 2.0
# 全局科研查询 + 待办 / 风险提醒
# ==================================================

def workbench_options(request):
    project_subjects = set(
        business_projects().exclude(subject__isnull=True).exclude(subject__exact='')
        .values_list('subject', flat=True)
    )
    achievement_subjects = set(
        Achievement.objects.exclude(subject__isnull=True).exclude(subject__exact='')
        .values_list('subject', flat=True)
    )
    teachers = list(
        User.objects.filter(role='teacher').select_related('dept').order_by('real_name')
        .values('id', 'real_name', 'title', 'dept__dept_name')
    )
    return JsonResponse({
        'years': DISPLAY_YEARS,
        'subjects': sorted(project_subjects | achievement_subjects),
        'teachers': teachers,
        'statuses': [{'value': v, 'label': l} for v, l in Project.STATUS_CHOICES],
    })


def _workbench_int(value, field_name):
    if value in (None, ''):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValueError(f'{field_name}格式无效')
    if parsed <= 0:
        raise ValueError(f'{field_name}格式无效')
    return parsed


def workbench_overview(request):
    keyword = str(request.GET.get('keyword', '')).strip()
    subject = str(request.GET.get('subject', '')).strip()
    status = str(request.GET.get('status', '')).strip()

    try:
        year = _workbench_int(request.GET.get('year'), '年份')
        teacher_id = _workbench_int(request.GET.get('teacher_id'), '教师编号')
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)

    if status and status not in {value for value, _ in Project.STATUS_CHOICES}:
        return JsonResponse({'error': '项目状态不在允许范围内'}, status=400)

    projects = business_projects().select_related('leader', 'dept').exclude(project_name__icontains='验收测试').exclude(project_name__icontains='保存测试')
    from .real_research_views import Snapshot
    snap = Snapshot()
    ids = {pk for pk, row in snap.records.items()
           if (not year or row['publish_year']==year)
           and (not teacher_id or teacher_id in snap.author_ids.get(pk, ()))
           and snap.matches_text(pk, keyword)
           and (not subject or snap.matches_text(pk, subject))}

    if keyword:
        projects = projects.filter(
            Q(project_name__icontains=keyword) |
            Q(project_no__icontains=keyword) |
            Q(leader__real_name__icontains=keyword) |
            Q(subject__icontains=keyword) |
            Q(dept__dept_name__icontains=keyword)
        )

    if year:
        projects = projects.filter(start_date__year=year)
    if subject:
        projects = projects.filter(subject=subject)
    if teacher_id:
        projects = projects.filter(leader_id=teacher_id)
    if status:
        projects = projects.filter(status=status)

    projects = projects.order_by('-start_date', '-id')

    teacher_ids = set(projects.values_list('leader_id', flat=True)) | set().union(*(snap.author_ids.get(pk,set()) for pk in ids))
    teachers = (
        User.objects.filter(role='teacher', id__in=teacher_ids)
        .select_related('dept')
        .annotate(
            project_count=Count('projects', filter=Q(projects__is_demo=False) & ~Q(projects__data_source='legacy_quarantined'), distinct=True),
            achievement_count=Count('achievements', distinct=True),
        )
        .order_by('real_name')
    )

    fund_qs = business_funds().filter(project__in=projects)
    if year:
        fund_qs = fund_qs.filter(year=year)
    fund_total = fund_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    project_rows = list(projects.values(
        'id', 'project_no', 'project_name', 'leader__real_name',
        'dept__dept_name', 'project_type', 'subject', 'status',
        'start_date', 'end_date', 'actual_progress'
    )[:8])
    for row in project_rows:
        row['start_date'] = row['start_date'].isoformat() if row['start_date'] else None
        row['end_date'] = row['end_date'].isoformat() if row['end_date'] else None
        row['url'] = f"/project-detail/?id={row['id']}"

    achievement_rows = []
    for pk in snap.sorted_ids(ids)[:8]:
        item = snap.item(pk)
        achievement_rows.append({'id':pk,'title':item['title'],'author__real_name':item['authors_raw'] or '、'.join(t['name'] for t in item['linked_teachers']),
            'achievement_type':item['record_type_label'],'publish_year':item['publish_year'],'url':f'/achievement/?record_id={pk}#archive-analytics'})

    teacher_rows = [{
        'id': t.id,
        'real_name': t.real_name,
        'title': t.title,
        'dept': t.dept.dept_name if t.dept else '',
        'project_count': t.project_count,
        'achievement_count': sum(t.id in tids for tids in snap.author_ids.values()),
        'url': f"/analysis/teacher/?teacher_id={t.id}",
    } for t in teachers[:8]]

    today = date.today()
    due_soon_end = today + timedelta(days=90)
    unfinished = projects.exclude(status='结题')
    overdue_qs = unfinished.filter(end_date__lt=today)
    due_soon_qs = unfinished.filter(end_date__gte=today, end_date__lte=due_soon_end)
    missing_subject_qs = projects.filter(Q(subject__isnull=True) | Q(subject__exact=''))
    existing_warning_qs = (
        business_warnings().filter(is_resolved=False, project__in=projects)
        .select_related('project', 'project__leader')
        .order_by('-warning_date', '-id')
    )

    todo_items = []
    for warning in existing_warning_qs[:6]:
        todo_items.append({
            'kind': 'risk_warning', 'level': warning.risk_level,
            'title': warning.reason,
            'detail': f"{warning.project.project_name} · {warning.project.leader.real_name}",
            'project_id': warning.project_id,
            'url': f"/project-detail/?id={warning.project_id}",
            'date': warning.warning_date.isoformat(),
            'source': '已有风险记录',
        })

    for project in overdue_qs[:6]:
        todo_items.append({
            'kind': 'overdue', 'level': '高',
            'title': '项目已到期但尚未结题',
            'detail': f"{project.project_name} · {project.leader.real_name} · 已逾期 {(today - project.end_date).days} 天",
            'project_id': project.id, 'url': f"/project-detail/?id={project.id}",
            'date': project.end_date.isoformat(), 'source': '系统规则',
        })

    for project in due_soon_qs[:6]:
        todo_items.append({
            'kind': 'due_soon', 'level': '中',
            'title': '项目将在 90 天内到期',
            'detail': f"{project.project_name} · {project.leader.real_name} · 剩余 {(project.end_date - today).days} 天",
            'project_id': project.id, 'url': f"/project-detail/?id={project.id}",
            'date': project.end_date.isoformat(), 'source': '系统规则',
        })

    for project in missing_subject_qs[:6]:
        todo_items.append({
            'kind': 'missing_subject', 'level': '低',
            'title': '项目缺少学科分类',
            'detail': f"{project.project_name} · {project.leader.real_name}",
            'project_id': project.id, 'url': f"/project-detail/?id={project.id}",
            'date': None, 'source': '数据完整性检查',
        })

    level_rank = {'高': 0, '中': 1, '低': 2}
    todo_items.sort(key=lambda item: (level_rank.get(item['level'], 9), item['date'] or '9999-12-31'))

    return JsonResponse({
        'filters': {
            'keyword': keyword, 'year': year, 'subject': subject,
            'teacher_id': teacher_id, 'status': status,
        },
        'summary': {
            'project_count': projects.count(),
            'achievement_count': len(ids),
            'teacher_count': teachers.count(),
            'fund_total': round(float(fund_total), 2),
        },
        'results': {
            'projects': project_rows,
            'achievements': achievement_rows,
            'teachers': teacher_rows,
        },
        'todo': {
            'items': todo_items[:10],
            'counts': {
                'existing_warning': existing_warning_qs.count(),
                'overdue': overdue_qs.count(),
                'due_soon': due_soon_qs.count(),
                'missing_subject': missing_subject_qs.count(),
            },
            'rule_note': '自动提醒仅基于现有字段进行规则判断；不代表审批结论或项目绩效评价。',
        },
    })


# ==================================================
# 科研综合查询结果页
# ==================================================

def research_query_page(request):
    return render(request, '科研综合查询.html')


def workbench_search_api(request):
    keyword = str(request.GET.get('keyword', '')).strip()
    subject = str(request.GET.get('subject', '')).strip()
    status = str(request.GET.get('status', '')).strip()
    result_type = str(request.GET.get('type', 'project')).strip()

    try:
        year = _workbench_int(request.GET.get('year'), '年份')
        teacher_id = _workbench_int(request.GET.get('teacher_id'), '教师编号')
        page = max(1, int(request.GET.get('page', 1)))
        page_size = min(50, max(5, int(request.GET.get('page_size', 10))))
    except (ValueError, TypeError):
        return JsonResponse({'error': '查询参数格式无效'}, status=400)

    if result_type not in {'project', 'achievement', 'teacher'}:
        return JsonResponse({'error': '结果类型无效'}, status=400)

    if status and status not in {value for value, _ in Project.STATUS_CHOICES}:
        return JsonResponse({'error': '项目状态不在允许范围内'}, status=400)

    projects = business_projects().select_related('leader', 'dept').exclude(project_name__icontains='验收测试').exclude(project_name__icontains='保存测试')
    achievements = Achievement.objects.select_related('author', 'dept').filter(is_demo=False).exclude(title__icontains='验收测试').exclude(title__icontains='保存测试')

    if keyword:
        projects = projects.filter(
            Q(project_name__icontains=keyword) |
            Q(project_no__icontains=keyword) |
            Q(leader__real_name__icontains=keyword) |
            Q(subject__icontains=keyword) |
            Q(dept__dept_name__icontains=keyword)
        )
        achievements = achievements.filter(
            Q(title__icontains=keyword) |
            Q(author__real_name__icontains=keyword) |
            Q(subject__icontains=keyword) |
            Q(dept__dept_name__icontains=keyword)
        )

    if year:
        projects = projects.filter(start_date__year=year)
        achievements = achievements.filter(publish_year=year)
    if subject:
        projects = projects.filter(subject=subject)
        achievements = achievements.filter(subject=subject)
    if teacher_id:
        projects = projects.filter(leader_id=teacher_id)
        achievements = achievements.filter(author_id=teacher_id)
    if status:
        projects = projects.filter(status=status)

    projects = projects.order_by('-start_date', '-id')
    achievements = achievements.order_by('-publish_year', '-id')

    teacher_ids = set(projects.values_list('leader_id', flat=True)) | set(
        achievements.values_list('author_id', flat=True)
    )
    teachers = (
        User.objects.filter(role='teacher', id__in=teacher_ids)
        .select_related('dept')
        .annotate(
            project_count=Count('projects', filter=Q(projects__is_demo=False) & ~Q(projects__data_source='legacy_quarantined'), distinct=True),
            achievement_count=Count('achievements', distinct=True),
        )
        .order_by('real_name')
    )

    fund_qs = business_funds().filter(project__in=projects)
    if year:
        fund_qs = fund_qs.filter(year=year)
    fund_total = fund_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    counts = {
        'project': projects.count(),
        'achievement': achievements.count(),
        'teacher': teachers.count(),
    }

    source = projects if result_type == 'project' else achievements if result_type == 'achievement' else teachers
    total = counts[result_type]
    total_pages = max(1, math.ceil(total / page_size)) if total else 1
    page = min(page, total_pages)
    start = (page - 1) * page_size
    end = start + page_size

    rows = []
    if result_type == 'project':
        for item in source[start:end]:
            rows.append({
                'id': item.id,
                'project_no': item.project_no,
                'project_name': item.project_name,
                'leader': item.leader.real_name,
                'dept': item.dept.dept_name if item.dept else '',
                'project_type': item.project_type,
                'subject': item.subject or '',
                'status': item.status,
                'start_date': item.start_date.isoformat() if item.start_date else '',
                'end_date': item.end_date.isoformat() if item.end_date else '',
                'actual_progress': item.actual_progress,
                'url': f'/project-detail/?id={item.id}',
            })
    elif result_type == 'achievement':
        for item in source[start:end]:
            rows.append({
                'id': item.id,
                'title': item.title,
                'author': item.author.real_name,
                'dept': item.dept.dept_name if item.dept else '',
                'achievement_type': item.achievement_type,
                'level': item.level or '',
                'publish_year': item.publish_year,
                'subject': item.subject or '',
                'citation_count': item.citation_count,
                'url': f'/achievement-detail/?id={item.id}',
            })
    else:
        for item in source[start:end]:
            rows.append({
                'id': item.id,
                'real_name': item.real_name,
                'title': item.title or '',
                'dept': item.dept.dept_name if item.dept else '',
                'project_count': item.project_count,
                'achievement_count': teacher_records(item).count(),
                'url': f'/analysis/teacher/?teacher_id={item.id}',
            })

    return JsonResponse({
        'filters': {
            'keyword': keyword,
            'year': year,
            'subject': subject,
            'teacher_id': teacher_id,
            'status': status,
            'type': result_type,
        },
        'summary': {
            'project_count': counts['project'],
            'achievement_count': counts['achievement'],
            'teacher_count': counts['teacher'],
            'fund_total': round(float(fund_total), 2),
        },
        'counts': counts,
        'pagination': {
            'page': page,
            'page_size': page_size,
            'total': total,
            'total_pages': total_pages,
        },
        'rows': rows,
    })


# ==================================================
# 项目综合详情页
# ==================================================

def project_overview_page(request):
    return render(request, '项目综合详情.html')


def project_overview_api(request):
    raw_id = str(request.GET.get('id', '')).strip()
    try:
        project_id = int(raw_id)
        if project_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return JsonResponse({'error': '项目编号参数无效'}, status=400)

    try:
        project = (
            business_projects()
            .select_related('leader', 'leader__dept', 'dept')
            .get(pk=project_id)
        )
    except Project.DoesNotExist:
        return JsonResponse({'error': '未找到该项目'}, status=404)

    funds = list(
        business_funds()
        .filter(project=project)
        .order_by('year', 'id')
        .values('id', 'year', 'source_type', 'usage_type', 'amount')
    )
    budgets = list(
        business_budgets()
        .filter(project=project)
        .order_by('year', 'id')
        .values('id', 'year', 'budget_amount', 'is_demo', 'data_source')
    )
    warnings = list(
        business_warnings()
        .filter(project=project)
        .order_by('-warning_date', '-id')
        .values(
            'id', 'warning_date', 'risk_level',
            'reason', 'suggested_action', 'is_resolved'
        )
    )
    cooperations = list(
        business_cooperations()
        .filter(project=project)
        .order_by('-coop_count', 'id')
        .values('id', 'source', 'target', 'coop_count')
    )

    fund_total = sum((item['amount'] or Decimal('0')) for item in funds)
    budget_total = sum((item['budget_amount'] or Decimal('0')) for item in budgets)
    formal_budget_total = sum(
        (item['budget_amount'] or Decimal('0'))
        for item in budgets if not item['is_demo']
    )
    demo_budget_total = sum(
        (item['budget_amount'] or Decimal('0'))
        for item in budgets if item['is_demo']
    )

    fund_by_year = {}
    for item in funds:
        year = int(item['year'])
        fund_by_year[year] = fund_by_year.get(year, Decimal('0')) + (item['amount'] or Decimal('0'))

    budget_by_year = {}
    for item in budgets:
        year = int(item['year'])
        budget_by_year[year] = budget_by_year.get(year, Decimal('0')) + (item['budget_amount'] or Decimal('0'))

    years = sorted(set(fund_by_year) | set(budget_by_year))
    fund_trend = [
        {
            'year': year,
            'fund': round(float(fund_by_year.get(year, Decimal('0'))), 2),
            'budget': round(float(budget_by_year.get(year, Decimal('0'))), 2),
        }
        for year in years
    ]

    leader_metrics = teacher_research_metrics(project.leader)
    leader_project_count = leader_metrics['project_count']
    leader_achievement_count = leader_metrics['achievements_count']

    active_warning_count = sum(1 for item in warnings if not item['is_resolved'])
    high_warning_count = sum(
        1 for item in warnings
        if not item['is_resolved'] and item['risk_level'] == '高'
    )

    today = date.today()
    if project.status == '结题':
        deadline_state = '已结题'
        deadline_days = None
    else:
        delta = (project.end_date - today).days
        deadline_days = delta
        if delta < 0:
            deadline_state = '已逾期'
        elif delta <= 90:
            deadline_state = '90天内到期'
        else:
            deadline_state = '正常'

    for item in funds:
        item['amount'] = round(float(item['amount'] or 0), 2)

    for item in budgets:
        item['budget_amount'] = round(float(item['budget_amount'] or 0), 2)

    for item in warnings:
        item['warning_date'] = item['warning_date'].isoformat() if item['warning_date'] else None

    return JsonResponse({
        'project': {
            'id': project.id,
            'project_no': project.project_no,
            'project_name': project.project_name,
            'project_type': project.project_type,
            'subject': project.subject or '',
            'status': project.status,
            'fund_amount': round(float(project.fund_amount or 0), 2),
            'start_date': project.start_date.isoformat(),
            'end_date': project.end_date.isoformat(),
            'actual_progress': project.actual_progress,
            'dept': project.dept.dept_name if project.dept else '',
            'deadline_state': deadline_state,
            'deadline_days': deadline_days,
        },
        'leader': {
            'id': project.leader.id,
            'real_name': project.leader.real_name,
            'title': project.leader.title or '',
            'dept': project.leader.dept.dept_name if project.leader.dept else '',
            'project_count': leader_project_count,
            'achievement_count': leader_achievement_count,
            'profile_url': f'/analysis/teacher/?teacher_id={project.leader.id}' if not showcase_active() else '',
        },
        'fund': {
            'project_fund_amount': round(float(project.fund_amount or 0), 2),
            'detail_total': round(float(fund_total), 2),
            'budget_total': round(float(budget_total), 2) if budget_total else None,
            'formal_budget_total': round(float(formal_budget_total), 2),
            'demo_budget_total': round(float(demo_budget_total), 2),
            'details': funds,
            'budgets': budgets,
            'trend': fund_trend,
        },
        'risk': {
            'active_count': active_warning_count,
            'high_count': high_warning_count,
            'warnings': warnings,
        },
        'cooperation': {
            'count': len(cooperations),
            'items': cooperations[:20],
        },
        'relation_note': (
            '当前数据模型未建立 Achievement 与 Project 的直接外键关系，'
            '因此本页不将任何成果直接标记为“本项目成果”。'
        ),
    })

# ==================================================
# 成果综合详情页
# ==================================================
def achievement_overview_page(request):
    return render(request, '成果综合详情.html')


# ==================================================
# 科研综合查询 2.0
# ==================================================

def research_query_options_v2(request):
    years = DISPLAY_YEARS
    depts = list(
        Dept.objects.values_list('dept_name', flat=True)
        .distinct().order_by('dept_name')
    )
    subjects = sorted(set(
        list(business_projects().exclude(subject__isnull=True).exclude(subject='').values_list('subject', flat=True))
        + list(Achievement.objects.exclude(subject__isnull=True).exclude(subject='').values_list('subject', flat=True))
    ))
    teachers = list(
        User.objects.filter(Q(role='teacher') | Q(pk__in=business_projects().values('leader_id')))
        .select_related('dept')
        .order_by('dept__dept_name', 'real_name')
        .values('id', 'real_name', 'title', 'dept__dept_name')
    )
    achievement_levels = list(
        Achievement.objects.exclude(level__isnull=True).exclude(level='')
        .values_list('level', flat=True).distinct().order_by('level')
    )
    return JsonResponse({
        'years': years,
        'depts': depts,
        'subjects': subjects,
        'teachers': teachers,
        'project_statuses': [{'value': v, 'label': l} for v, l in Project.STATUS_CHOICES],
        'project_types': [{'value': v, 'label': l} for v, l in Project.TYPE_CHOICES],
        'fund_sources': [{'value': v, 'label': l} for v, l in FundDetail.SOURCE_CHOICES],
        'achievement_types': [{'value': v, 'label': l} for v, l in Achievement.TYPE_CHOICES],
        'achievement_levels': achievement_levels,
        'international_options': [
            {'value': 'true', 'label': '国际发表'},
            {'value': 'false', 'label': '非国际发表'},
        ],
    })


def research_query_search_v2(request):
    keyword = str(request.GET.get('keyword', '')).strip()
    dept = str(request.GET.get('dept', '')).strip()
    subject = str(request.GET.get('subject', '')).strip()
    status = str(request.GET.get('status', '')).strip()
    project_type = str(request.GET.get('project_type', '')).strip()
    fund_source = str(request.GET.get('fund_source', '')).strip()
    achievement_type = str(request.GET.get('achievement_type', '')).strip()
    achievement_level = str(request.GET.get('achievement_level', '')).strip()
    international = str(request.GET.get('international', '')).strip().lower()
    result_type = str(request.GET.get('type', 'project')).strip()

    try:
        year = _workbench_int(request.GET.get('year'), '年份')
        fund_year = _workbench_int(request.GET.get('fund_year'), '经费年份')
        teacher_id = _workbench_int(request.GET.get('teacher_id'), '教师编号')
        page = max(1, int(request.GET.get('page', 1)))
        page_size = min(50, max(5, int(request.GET.get('page_size', 10))))
    except (ValueError, TypeError):
        return JsonResponse({'error': '查询参数格式无效'}, status=400)

    if result_type not in {'project', 'achievement', 'teacher'}:
        return JsonResponse({'error': '结果类型无效'}, status=400)
    if status and status not in {v for v, _ in Project.STATUS_CHOICES}:
        return JsonResponse({'error': '项目状态无效'}, status=400)
    if project_type and project_type not in {v for v, _ in Project.TYPE_CHOICES}:
        return JsonResponse({'error': '项目类型无效'}, status=400)
    if fund_source and fund_source not in {v for v, _ in FundDetail.SOURCE_CHOICES}:
        return JsonResponse({'error': '经费来源无效'}, status=400)
    if achievement_type and achievement_type not in {v for v, _ in Achievement.TYPE_CHOICES}:
        return JsonResponse({'error': '成果类型无效'}, status=400)
    if international not in {'', 'true', 'false'}:
        return JsonResponse({'error': '国际发表筛选值无效'}, status=400)

    projects = business_projects().select_related('leader', 'dept').exclude(project_name__icontains='验收测试').exclude(project_name__icontains='保存测试')
    achievements = Achievement.objects.select_related('author', 'dept').filter(is_demo=False).exclude(title__icontains='验收测试').exclude(title__icontains='保存测试')

    # 通用条件
    if keyword:
        projects = projects.filter(
            Q(project_name__icontains=keyword)
            | Q(project_no__icontains=keyword)
            | Q(leader__real_name__icontains=keyword)
            | Q(subject__icontains=keyword)
            | Q(dept__dept_name__icontains=keyword)
        )
        achievements = achievements.filter(
            Q(title__icontains=keyword)
            | Q(author__real_name__icontains=keyword)
            | Q(subject__icontains=keyword)
            | Q(dept__dept_name__icontains=keyword)
        )

    if dept:
        projects = projects.filter(dept__dept_name=dept)
        achievements = achievements.filter(dept__dept_name=dept)
    if subject:
        projects = projects.filter(subject=subject)
        achievements = achievements.filter(subject=subject)
    if year:
        projects = projects.filter(start_date__year=year)
        achievements = achievements.filter(publish_year=year)
    if teacher_id:
        projects = projects.filter(leader_id=teacher_id)
        achievements = achievements.filter(author_id=teacher_id)

    # 项目专属条件
    if status:
        projects = projects.filter(status=status)
    if project_type:
        projects = projects.filter(project_type=project_type)
    if fund_source or fund_year:
        selected_funds=business_funds()
        if fund_source: selected_funds=selected_funds.filter(source_type=fund_source)
        if fund_year: selected_funds=selected_funds.filter(year=fund_year)
        projects=projects.filter(pk__in=selected_funds.values('project_id'))

    # 成果专属条件
    if achievement_type:
        achievements = achievements.filter(achievement_type=achievement_type)
    if achievement_level:
        achievements = achievements.filter(level=achievement_level)
    if international == 'true':
        achievements = achievements.filter(is_international=True)
    elif international == 'false':
        achievements = achievements.filter(is_international=False)

    projects = projects.distinct().order_by('-start_date', '-id')
    achievements = achievements.distinct().order_by('-publish_year', '-id')

    # 涉及教师：以当前筛选后的项目负责人 + 成果作者为准。
    # 关键词可以命中项目/成果名称，因此不能再要求教师姓名本身也包含关键词。
    related_teacher_ids = set(projects.values_list('leader_id', flat=True))
    related_teacher_ids |= set(achievements.values_list('author_id', flat=True))

    teachers = (
        User.objects.filter(role='teacher', id__in=related_teacher_ids)
        .select_related('dept')
        .annotate(
            project_count=Count('projects', filter=Q(projects__is_demo=False) & ~Q(projects__data_source='legacy_quarantined'), distinct=True),
            achievement_count=Count('achievements', distinct=True),
        )
        .order_by('dept__dept_name', 'real_name', 'id')
    )

    if result_type == 'teacher':
        teachers = User.objects.filter(role='teacher').select_related('dept').order_by('dept__dept_name','real_name','id')
        if keyword:
            teachers = teachers.filter(Q(real_name__icontains=keyword)|Q(employee_no__icontains=keyword)|Q(title__icontains=keyword)|Q(dept__dept_name__icontains=keyword))
        if dept:
            teachers = teachers.filter(dept__dept_name=dept)
        teachers = teachers.annotate(project_count=Count('projects',filter=Q(projects__is_demo=False) & ~Q(projects__data_source='legacy_quarantined'),distinct=True),achievement_count=Count('achievements',distinct=True))
    # 当用户明确指定教师时，结果只保留该教师。
    if teacher_id:
        teachers = teachers.filter(id=teacher_id)

    # 关联经费基于当前项目集合；如指定经费年份，则按该年份汇总。
    fund_qs = business_funds().filter(project__in=projects)
    if fund_year:
        fund_qs = fund_qs.filter(year=fund_year)
    if fund_source:
        fund_qs = fund_qs.filter(source_type=fund_source)
    fund_total = fund_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    counts = {
        'project': projects.count(),
        'achievement': achievements.count(),
        'teacher': teachers.count(),
    }

    source = projects if result_type == 'project' else achievements if result_type == 'achievement' else teachers
    total = counts[result_type]
    total_pages = max(1, math.ceil(total / page_size)) if total else 1
    page = min(page, total_pages)
    start = (page - 1) * page_size
    end = start + page_size

    rows = []
    if result_type == 'project':
        for item in source[start:end]:
            rows.append({
                'id': item.id,
                'project_no': item.project_no,
                'project_name': item.project_name,
                'leader': item.leader.real_name,
                'dept': item.dept.dept_name if item.dept else '',
                'project_type': item.project_type,
                'subject': item.subject or '',
                'status': item.status,
                'start_date': item.start_date.isoformat() if item.start_date else '',
                'end_date': item.end_date.isoformat() if item.end_date else '',
                'actual_progress': item.actual_progress,
                'url': f'/project-detail/?id={item.id}',
            })
    elif result_type == 'achievement':
        for item in source[start:end]:
            rows.append({
                'id': item.id,
                'title': item.title,
                'author': item.author.real_name,
                'dept': item.dept.dept_name if item.dept else '',
                'achievement_type': item.achievement_type,
                'level': item.level or '',
                'publish_year': item.publish_year,
                'subject': item.subject or '',
                'citation_count': item.citation_count,
                'is_international': bool(item.is_international),
                'url': f'/achievement-detail/?id={item.id}',
            })
    else:
        for item in source[start:end]:
            rows.append({
                'id': item.id,
                'real_name': item.real_name,
                'title': item.title or '',
                'dept': item.dept.dept_name if item.dept else '',
                'project_count': item.project_count,
                'achievement_count': teacher_records(item).count(),
                'url': f'/analysis/teacher/?teacher_id={item.id}',
            })

    return JsonResponse({
        'filters': {
            'keyword': keyword,
            'year': year,
            'fund_year': fund_year,
            'dept': dept,
            'subject': subject,
            'teacher_id': teacher_id,
            'status': status,
            'project_type': project_type,
            'fund_source': fund_source,
            'achievement_type': achievement_type,
            'achievement_level': achievement_level,
            'international': international,
            'type': result_type,
        },
        'summary': {
            'project_count': counts['project'],
            'achievement_count': counts['achievement'],
            'teacher_count': counts['teacher'],
            'project_leader_count': projects.order_by().values('leader_id').distinct().count(),
            'fund_total': round(float(fund_total), 2),
        },
        'counts': counts,
        'pagination': {
            'page': page,
            'page_size': page_size,
            'total': total,
            'total_pages': total_pages,
        },
        'rows': rows,
    })


# 主门户科研整合只读 API；内部 is_demo/data_source 不对业务前端输出。
from django.views.decorators.http import require_GET


def _platform_teacher_payload(teacher):
    metrics = teacher_research_metrics(teacher)
    return {
        "employee_no": teacher.employee_no or "",
        "name": teacher.real_name,
        "department": teacher.dept.dept_name if teacher.dept else "未分配",
        "title": teacher.title or "",
        "project_count": metrics["project_count"],
        "ongoing_projects": metrics["ongoing_projects"],
        "achievement_count": teacher_records(teacher).count(),
        "total_citation": metrics["total_citation"],
        "h_index": metrics["h_index"],
        "fund_total": metrics["fund_total"],
        "cooperation_count": coauthor_graph(teacher.pk)["total"],
    }


@require_GET
def platform_teacher_directory(request):
    query = request.GET.get("q", "").strip()
    employee_no = request.GET.get("employee_no", "").strip()
    qs = User.objects.filter(role="teacher").select_related("dept")
    if employee_no:
        qs = qs.filter(employee_no=employee_no)
    if query:
        qs = qs.filter(Q(real_name__icontains=query) | Q(employee_no__icontains=query)
                       | Q(title__icontains=query) | Q(dept__dept_name__icontains=query))
    teachers = qs.order_by("dept__dept_name", "real_name", "id")[:200]
    items = [_platform_teacher_payload(t) for t in teachers]
    return JsonResponse({"items": items, "total": len(items)})


@require_GET
def platform_teacher_summary(request, employee_no):
    try:
        teacher = User.objects.select_related("dept").get(role="teacher", employee_no=employee_no.strip())
    except User.DoesNotExist:
        return JsonResponse({"error": "未找到对应教师"}, status=404)
    except User.MultipleObjectsReturned:
        return JsonResponse({"error": "教师工号重复，请先核查映射"}, status=409)
    return JsonResponse(_platform_teacher_payload(teacher))


@require_GET
def platform_search(request):
    query = request.GET.get("q", "").strip()
    kind = request.GET.get("type", "all").strip()
    if kind not in {"all", "teacher", "project", "achievement"}:
        return JsonResponse({"error": "type 参数无效"}, status=400)
    if not query:
        return JsonResponse({"items": [], "total": 0})
    items = []
    if kind in ("all", "teacher"):
        for t in User.objects.filter(role="teacher").filter(
            Q(real_name__icontains=query) | Q(employee_no__icontains=query)
        ).select_related("dept").order_by("real_name")[:20]:
            items.append({"id": f"teacher-{t.id}", "type": "teacher", "title": t.real_name,
                          "subtitle": t.dept.dept_name if t.dept else "",
                          "employee_no": t.employee_no or "", "source": "research",
                          "detail_url": f"/analysis/teacher/?teacher_id={t.id}"})
    if kind in ("all", "project"):
        for p in business_projects().select_related("leader", "dept").filter(
            Q(project_name__icontains=query) | Q(project_no__icontains=query)
            | Q(leader__real_name__icontains=query) | Q(leader__employee_no__icontains=query)
        ).order_by("-start_date", "-id")[:20]:
            items.append({"id": f"project-{p.id}", "type": "project", "title": p.project_name,
                          "subtitle": p.project_no or "", "employee_no": p.leader.employee_no or "",
                          "source": "research", "detail_url": f"/project-detail/?id={p.id}"})
        # Publicly announced projects are searchable even before a verified business record is available.
        from .models import ProjectAwardArchive
        awards=ProjectAwardArchive.objects.exclude(project__in=formal_projects()).filter(
            Q(title__icontains=query)|Q(official_no__icontains=query)|Q(leader_name__icontains=query)
            |Q(teacher__employee_no__icontains=query)).select_related('teacher').order_by('-announcement_year','id')[:20]
        for a in awards:
            items.append({"id":f"project-award-{a.pk}","type":"project","title":a.title,
                          "subtitle":a.official_no or a.category,"employee_no":a.teacher.employee_no or "" if a.teacher_id else "",
                          "source":"research","detail_url":f"/project/#award-{a.pk}"})
    if kind in ("all", "achievement"):
        from .real_research_views import Snapshot
        snap=Snapshot()
        for pk in snap.sorted_ids(pk for pk in snap.records if snap.matches_text(pk,query))[:20]:
            item=snap.item(pk)
            items.append({"id": f"achievement-{pk}", "type":"achievement","title":item["title"],
                          "subtitle":item["record_type_label"],"employee_no":"","source":"research",
                          "detail_url":f"/achievement/?record_id={pk}#archive-analytics"})
    items = items[:50]
    return JsonResponse({"items": items, "total": len(items)})


@require_GET
def platform_warnings(request):
    today = date.today()
    qs = business_projects().filter(status__in=["在研", "立项"]).select_related("leader").order_by("end_date", "project_name")
    items = []
    for project in qs:
        risk = _get_project_risk_info(project, today)
        if risk is None:
            continue
        items.append({
            "id": f"research-project-{project.id}", "type": "project_risk",
            "title": "科研项目风险预警", "object_id": project.id,
            "object_name": project.project_name,
            "employee_no": project.leader.employee_no or "",
            "severity": {"高": "high", "中": "medium", "低": "low"}.get(risk["risk_level"], "medium"),
            "status": "pending", "summary": risk["risk_reason"],
            "suggestion": risk["suggestion"], "end_date": risk["end_date"],
            "days_remaining": risk["days_remaining"],
            "detail_url": f"/project-detail/?id={project.id}",
        })
    items.sort(key=lambda x: (0 if x["severity"] == "high" else 1,
                              x["days_remaining"] if x["days_remaining"] is not None else 999999))
    return JsonResponse({"items": items, "total": len(items),
                         "high_risk_count": sum(x["severity"] == "high" for x in items),
                         "medium_risk_count": sum(x["severity"] == "medium" for x in items),
                         "check_date": today.isoformat()})
