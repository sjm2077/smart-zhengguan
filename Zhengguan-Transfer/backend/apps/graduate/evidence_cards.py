"""Read-only evidence for the global assistant, always over the caller's scope."""
from collections import Counter
from django.db.models import Count, Q
from .models import EmploymentRecord, PredictionSnapshot
from .portrait import destination_state, latest_destinations, RESOLVED, DESTINATIONS


def card(title, total, rows, notes):
    assert total >= 0 and sum(n for _, n in rows) == total
    return dict(title=title, total=total, notes=notes,
                rows=[dict(label=key, count=n, percent=round(n*100/total, 1) if total else None)
                      for key, n in rows])


def enrollment(students):
    v = students.aggregate(total=Count('pk'), active=Count('pk', filter=Q(current_status='active')),
        master=Count('pk', filter=Q(current_status='active', degree_type__in=['academic_master', 'professional_master'])),
        doctor=Count('pk', filter=Q(current_status='active', degree_type='doctoral')))
    n, m, d = v['active'], v['master'], v['doctor']
    diff = f"硕士比博士{'多' if m > d else '少'} {abs(m-d):,} 人" if m != d else '硕博人数相同'
    rows = [('硕士', m), ('博士', d)]
    if n > m+d:
        rows.append(('学位类型待核实', n-m-d))
    answer = (f"在读硕士 {m:,} 人，占 {m/n:.1%}。{diff}。" if n else '没有在读记录，无法计算硕博占比。')
    return answer, card('在读学生构成', n, rows, [
        f"授权范围内共有 {v['total']:,} 份档案，分母只计当前在读学生。",
        "硕士含学术型与专业型。国际学生按学位类型统计，不重复计入。"])


def employment(students):
    records = EmploymentRecord.objects.filter(student__in=students).select_related('student')
    latest = latest_destinations(records)
    counts = Counter(destination_state(r.student, r) for r in latest.values())
    n = len(latest)-counts['inactive']-counts['in_study']
    resolved = sum(counts[key] for key in RESOLVED)
    desc = (f'跟踪范围落实率为 {resolved/n:.1%}，还有 {n-resolved:,} 人待跟踪。'
            if n else '没有纳入跟踪的记录，无法计算落实率。')
    rows = [('已落实', resolved), ('待跟踪', n-resolved)]
    notes = [f"按每人最新年度记录统计，排除在读 {counts['in_study']:,} 人、学籍异动 {counts['inactive']:,} 人。",
             f"另有 {students.count()-len(latest):,} 人没有去向记录，未计入分母。"]
    for label, states in [('已落实', RESOLVED), ('待跟踪', {'unknown','verify','unresolved','civil_service'})]:
        parts = [f'{v} {counts[k]:,} 人' for k,v in DESTINATIONS.items() if k in states and counts[k]]
        if parts:
            notes.append(label+'包括'+'、'.join(parts)+'。')
    notes.append('考公单列跟踪，未知去向需核实，不能据此判定未就业。')
    return desc, card('毕业去向跟踪', n, rows, notes)


def training(students):
    active = students.filter(current_status='active')
    snapshots = PredictionSnapshot.objects.filter(student__in=active).order_by(
        'student_id','-captured_at','-updated_at','-pk').values_list('student_id','overdue_tasks_count')
    latest = {}
    for sid, count in snapshots:
        latest.setdefault(sid, count)
    n = len(latest)
    overdue = sum(v > 0 for v in latest.values())
    missing = active.count()-n
    desc = (f'有快照的在读学生中，{overdue:,} 人有逾期任务，占 {overdue/n:.1%}。'
            if n else '在读学生没有可用的培养快照，无法计算逾期比例。')
    return desc, card('在读学生培养快照', n, [('有逾期任务',overdue),('未见逾期',n-overdue)], [
        f'每名在读学生仅计最新快照。缺少快照的 {missing:,} 人不计入分母。',
        '按人数去重，一人多项逾期也只计一次。请核对截止日期和补交记录。'])
