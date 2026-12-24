"""Authenticated, user-owned analysis tasks with server-built aggregate snapshots."""
import hashlib
import json
import re
from time import perf_counter
from uuid import uuid4
from django.utils import timezone
from . import edge_model, edge_router, llm, privacy
from .portrait import DESTINATIONS
from .models import Student
from .services import build_cross_module_context, build_cross_module_row

TOPICS = {'training': '培养进展', 'employment': '毕业去向', 'research': '科研与实践', 'comparison': '综合对比'}


def visible_students(user):
    from .export_services import build_student_queryset
    if user.role not in ('admin', 'teacher', 'student'):
        return Student.objects.none()
    return build_student_queryset({}, user)


def scope_key(user):
    # Changes to advisor assignments invalidate previously saved statistics.
    if user.role == 'admin':
        return 'admin'
    ids = list(visible_students(user).order_by('pk').values_list('pk', flat=True))
    return digest_of([user.role, ids])


def catalog(user):
    students = visible_students(user)
    return {**privacy.model_info(), 'grades': list(students.order_by('grade').values_list('grade', flat=True).distinct()),
            'majors': list(students.order_by('major').values_list('major', flat=True).distinct()),
            'topics': [{'id': k, 'label': v} for k, v in TOPICS.items()],
            'cloudAvailable': privacy.cloud_available(), 'minimumGroupSize': privacy.minimum_group_size()}


def contains_private_text(text):
    if re.search(r'(?<!\d)\d{7,}(?!\d)|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|姓名|学号|手机号|身份证|住址|病历|心理测评', text):
        return True
    # Check across the whole database, not just the requested cohort.
    return any(value and len(value) >= 2 and value in text
               for row in Student.objects.values_list('name', 'student_id', 'advisor_name')
               for value in row)


def scope_from_question(data, user):
    options = catalog(user)
    for field, choices in [('grade', options['grades']), ('major', options['majors'])]:
        mentioned = [v for v in choices if (v in data['question'] or (field == 'grade' and v.replace('级', '') in data['question']))]
        if data.get(field) and mentioned and any(v != data[field] for v in mentioned):
            raise ValueError('任务描述与所选' + ('年级' if field == 'grade' else '专业') + '不一致；跨组比较请选择全部范围。')
        if not data.get(field) and len(mentioned) == 1:
            data[field] = mentioned[0]
        if data.get(field) and data[field] not in choices:
            raise ValueError('所选数据范围不存在，请刷新后重新选择。')
    return data


METRICS = (
    'studentCount', 'activeCount', 'graduatedCount', 'demoRecordCount',
    'snapshotCount', 'courseAverage', 'creditCompletionRate', 'trainingProgress',
    'planCount', 'overdueStudentCount', 'researchOutputCount', 'practiceHoursAverage',
    'researchTaskCompletionRate',
)


def research_candidates(groups):
    # Compute comparable figures locally. Keep ties and exclude missing coverage.
    rows = [(i, g) for i, g in enumerate(groups, 1) if g.get('snapshotCount') and
            g.get('practiceHoursAverage') is not None and g.get('researchTaskCompletionRate') is not None]
    if len(rows) < 2 or len({g['grade'] for _, g in rows}) != 1:
        return []
    facts = []
    for label, read, unit in [
        ('人均科研成果', lambda g: round(g['researchOutputCount']/g['snapshotCount'], 2), '项'),
        ('人均实践时长', lambda g: g['practiceHoursAverage'], '小时'),
        ('科研任务完成率', lambda g: g['researchTaskCompletionRate'], '%'),
    ]:
        scores = [(f'G{i}', read(g)) for i, g in rows]
        high = max(v for _, v in scores)
        low = min(v for _, v in scores)
        if high != low:
            names = lambda score: '、'.join(name for name, v in scores if v == score)
            facts.append(f'{label}：{names(high)} {high}{unit}（最高），{names(low)} {low}{unit}（最低）')
    return facts


def outbound(snapshot, edge):
    # Preserve group order so the local UI can resolve aliases. Never copy
    # free-form titles, questions, major names or database labels into a prompt.
    groups = []
    for index, row in enumerate(snapshot['groups'], 1):
        item = {'group': f'G{index}'}
        for key in METRICS:
            if key in row and type(row[key]) in (int, float):
                item[key] = row[key]
        if 'destinations' in row:
            item['destinations'] = {DESTINATIONS[d['key']]: d['count'] for d in row['destinations']
                                    if d['key'] in DESTINATIONS and type(d['count']) is int}
        groups.append(item)
    return {'topic': snapshot['topic'], 'instruction': edge['instruction'],
            'groups': groups, 'analysisLimits': snapshot['analysisLimits']}


def digest_of(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def build_plan(data, user, *, local_only=False):
    context = build_cross_module_context(visible_students(user))
    groups = []
    sensitive_counts = []
    for key in context['keys']:
        if (data.get('grade') and key[0] != data['grade']) or (data.get('major') and key[1] != data['major']):
            continue
        # Ignore aggregate-only legacy rows: tasks operate on individual records.
        if not context['students_by_pair'].get(key):
            continue
        row = build_cross_module_row(key, context)
        total = len(context['students_by_pair'][key])
        item = {'grade': row['grade'], 'major': row['major'], 'studentCount': total,
                'graduatedCount': row['graduatedCount'], 'activeCount': row['activeCount'],
                'demoRecordCount': row['demoProfileCount']}
        sensitive_counts.extend([total, item['graduatedCount'], total-item['graduatedCount'], item['activeCount'], total-item['activeCount'], item['demoRecordCount'], total-item['demoRecordCount']])
        sensitive_counts.append(total - item['activeCount'] - item['graduatedCount'])
        if data['topic'] in ('training', 'comparison'):
            plan_count = len({p.student_id for p in context['training_by_pair'].get(key, []) if p.student_id})
            sensitive_counts.extend([plan_count, total - plan_count, row['snapshotCount'] - row['overdueStudentCount']])
            item.update(courseAverage=row['courseAverage'], creditCompletionRate=row['creditCompletionRate'],
                        planCount=plan_count, trainingProgress=row['trainingObservedAverage'], overdueStudentCount=row['overdueStudentCount'],
                        snapshotCount=row['snapshotCount'],
                        activeSnapshotCount=len({s.student_id for s in context['snapshots_by_pair'].get(key, [])
                                                 if s.student.current_status=='active'}))
            sensitive_counts.extend([row['overdueStudentCount'], max(0, row['activeCount']-row['overdueStudentCount']), row['snapshotCount'], total-row['snapshotCount']])
        if data['topic'] in ('employment', 'comparison'):
            item['destinations'] = row['destinations']
            for d in row['destinations']:
                sensitive_counts.extend([d['count'], total-d['count']])
        if data['topic'] in ('research', 'comparison'):
            item.update(researchOutputCount=row['researchOutputCount'], practiceHoursAverage=row['practiceHoursAverage'],
                        researchTaskCompletionRate=row['researchTaskCompletionRate'], snapshotCount=row['snapshotCount'])
            sensitive_counts.extend([row['snapshotCount'], total-row['snapshotCount']])
        groups.append(item)
    if not groups:
        raise ValueError('当前范围没有学生档案，无法创建分析任务。')
    minimum = privacy.minimum_group_size()
    private = contains_private_text(data['question'])
    small = any(n != 0 and n < minimum for n in sensitive_counts)
    allowed = not private and not small and not local_only
    reason = ('已选择仅校内，不能从记录中转为云端任务。' if local_only else
              '任务描述可能包含个人信息，整项任务留在本地。' if private else
              f'存在不足{minimum}人的统计分组或互补分组，整项任务留在本地。' if small else
              '仅发送分组编号、主题统计和标准分析要求。问题原文、年级和专业名称留在校内。')
    snapshot = {'question': data['question'], 'topic': TOPICS[data['topic']],
                'scope': {'grade': data.get('grade') or '全部年级', 'major': data.get('major') or '全部专业'},
                'dataSource': '当前数据库；demoRecordCount 表示其中的演示记录人数',
                'analysisLimits': ['培养进度是当前已完成比例，不是是否按期的判定；没有年级阶段目标，不能判定整体滞后、进度偏低或需要预警。',
                    'overdueStudentCount仅表示存在逾期培养任务的人数，不等于延期毕业、学分不足或选课异常。',
                    '只有群体平均值，不能推断某位学生低于某阈值。未提供选课、学分转换等原因数据，不得断言瓶颈或因果。',
                    '科研成果为累计值，跨年级差异受培养年限影响。建议需由导师结合培养方案和本地明细复核。'],
                'capturedAt': timezone.now().isoformat(), 'groups': groups}
    edge = edge_router.route(data['question'], allowed, data['topic'])
    if edge['workshop']:
        facts = research_candidates(groups)
        if facts:
            edge['instruction'] += '校内核算：' + '；'.join(facts) + '。'
    if allowed and edge['recommendedMode'] == 'local':
        allowed = False
        reason = edge['routingReason'] + '，不生成外发内容。'
    payload = outbound(snapshot, edge) if allowed else None
    digest = digest_of(payload or snapshot)
    return {'scopeKey': scope_key(user), 'edge': edge, 'snapshot': snapshot, 'cloudPayload': payload, 'route': 'cloud_eligible' if allowed else 'local',
            'reason': reason, 'payloadDigest': digest, 'minimumGroupSize': minimum,
            'studentCount': sum(r['studentCount'] for r in groups),
            'demoRecordCount': sum(r['demoRecordCount'] for r in groups)}


def local_answer(task):
    groups = task.plan['snapshot']['groups']
    facts = []
    for r in groups:
        text = f"{r['grade']}·{r['major']}：{r['studentCount']}人，在读{r['activeCount']}人，毕业{r['graduatedCount']}人"
        if 'courseAverage' in r:
            text += f"；课程均分{r['courseAverage']}，逾期{r['overdueStudentCount']}人" if r['snapshotCount'] else "；暂无课程与逾期快照"
            text += f"，培养进度{r['trainingProgress']}%" if r.get('planCount') else "，培养计划覆盖情况待核实"
        if 'destinations' in r:
            text += '；' + '、'.join(f"{d['label']}{d['count']}人" for d in r['destinations'] if d['count'])
        if 'researchOutputCount' in r:
            text += (f"；科研成果{r['researchOutputCount']}项，人均{r['researchOutputCount']/r['snapshotCount']:.2f}项，"
                     f"人均实践{r['practiceHoursAverage']}小时，科研任务完成率{r['researchTaskCompletionRate']}%") if r['snapshotCount'] else "；暂无科研与实践快照"
        facts.append(text + '。')
    advice = {'training': ['按年级和培养阶段核对课程、学分及逾期事项。', '导师在校内查看个体记录，安排下一次进度复核。'],
              'employment': ['毕业生按就业、考公和未知分别跟进，在读学生单列。', '未知去向保留事实状态，通过毕业去向台账核实。'],
              'research': ['按在读年限比较人均成果与实践，避免仅用成果总数排名。', '结合培养计划安排学术交流与实践支持。'],
              'comparison': ['分开解读毕业归档数据和在读培养进度。', '根据各组具体阶段制定支持安排，不用跨年级综合分数排名。']}
    summary = (f"共{task.plan['studentCount']}人，覆盖{len(groups)}个年级专业组合。"
               f"在读{sum(r['activeCount'] for r in groups)}人，已毕业{sum(r['graduatedCount'] for r in groups)}人。")
    if task.topic in ('training', 'comparison'):
        summary += (f"已取得{sum(r['snapshotCount'] for r in groups)}人的培养快照，"
                    f"其中{sum(r['overdueStudentCount'] for r in groups)}人有逾期事项。"
                    if any(r['snapshotCount'] for r in groups) else "暂无培养快照，无法判断逾期情况。")
    if task.topic in ('research','comparison'):
        covered = sum(r['snapshotCount'] for r in groups)
        if covered:
            hours = sum((r['practiceHoursAverage'] or 0)*r['snapshotCount'] for r in groups)
            outputs = sum(r['researchOutputCount'] for r in groups)
            summary += f"有效快照{covered}人，科研成果共{outputs}项，人均{outputs/covered:.2f}项，人均实践约{hours/covered:.1f}小时。"
        else:
            summary += '暂无科研与实践快照。'
    if not task.plan.get('edge', {}).get('complex', True):
        advice[task.topic] = []
        q = task.question
        if '逾期' in q and task.topic in ('training','comparison') and all('activeSnapshotCount' in g for g in groups):
            n = sum(g['activeSnapshotCount'] for g in groups)
            overdue = sum(g['overdueStudentCount'] for g in groups)
            summary = (f'有快照的在读学生共{n}人，其中{overdue}人有逾期任务，占{overdue/n:.1%}。'
                       if n else '暂无在读学生的培养快照，无法计算逾期人数。')
        elif re.search('在读|学生总数|总人数', q) and not re.search('成绩|课程|科研|学分|实践|培养|逾期|就业|去向|签约|毕业|硕士|博士', q):
            summary = f"在读学生共{sum(g['activeCount'] for g in groups)}人。" if '在读' in q else f"学生共{task.plan['studentCount']}人。"
            key = 'activeCount' if '在读' in q else 'studentCount'
            ordered = sorted(groups, key=lambda g: g[key], reverse=True)
            facts = [f"{g['grade']} · {g['major']}：{g[key]}人。" for g in ordered]
            if len(ordered)>1 and re.search('最多|最少|排名|排序|相差', q):
                summary += f"各组最多{ordered[0][key]}人，最少{ordered[-1][key]}人，相差{ordered[0][key]-ordered[-1][key]}人。"
        elif task.topic == 'research' and re.search('最多|最少|最高|最低|排名|排序|相差|差多少', q):
            by_group = research_candidates(groups)
            if by_group:
                summary = '；'.join(by_group) + '。'
                facts = [f'G{i} · {line}' for i, line in enumerate(facts, 1)]
    return {'directAnswer': summary,
            'reasoning': facts, 'actionPlan': advice[task.topic], 'citations': []}


def unsupported_judgment(answer):
    text = json.dumps(answer, ensure_ascii=False)
    for outcome in edge_model.UNSUPPORTED_OUTCOME.finditer(text):
        prefix = text[max(0, outcome.start()-24):outcome.start()]
        if not re.search(r'不能|不应|无法|不可|不足以|不等于|不代表|尚不能|尚不足以', prefix):
            return True
    # There are no phase targets or causal evidence in this task's allowed snapshot.
    for match in re.finditer(r'整体滞后|进度偏低|学分完成率偏低|主要瓶颈|直接因素|发起选课预警|发出.{0,8}预警|整体偏低', text):
        prefix = text[max(0, match.start()-12):match.start()]
        if not re.search(r'不能|不应|无法|不可|不足以|不等于|不代表', prefix):
            return True
    return False


def execute(task, mode):
    started = perf_counter()
    fallback = local_answer(task)
    answer, used, attempted, fallback_reason = fallback, False, False, ''
    if mode == 'cloud' and task.plan['route'] == 'cloud_eligible':
        if not privacy.cloud_available():
            raise ValueError('云端服务尚未启用，请选择本地统计。')
        fresh = build_plan({'question': task.question, 'grade': task.grade, 'major': task.major, 'topic': task.topic}, task.user)
        if (fresh['route'] != 'cloud_eligible' or fresh['payloadDigest'] != task.plan['payloadDigest']
                or task.plan.get('cloudPayload') != fresh['cloudPayload']
                or fresh['snapshot']['groups'] != task.plan['snapshot']['groups']):
            raise ValueError('统计数据或隐私策略已变化，请复制为新任务并重新检查。')
        attempted = True
        prompt = {'messages': [
            {'role': 'system', 'content': '你是研究生管理分析助手。执行用户提出的分析任务，仅依据所给统计快照。demoRecordCount是演示记录，必须如实说明；不编造身份、因果、政策或结果。毕业与在读分开比较，考公不等于已就业。给出有数字依据的结论和具体行动，缺少依据要说明。回答控制在600字内。优先遵守analysisLimits；按demoRecordCount说明演示记录人数。用G1、G2等编号引用各组，缺失指标不代表零。不得使用自设70%等阈值发出预警。建议只能是依据可观测统计的核对、沟通、支持安排，不得从专业均值推断个体学分不足，不得推测选课或学分转换瓶颈。不要推测组名、专业或年级。'},
            {'role': 'user', 'content': '请按标准分析要求解读以下群体统计。'}], 'structuredInput': fresh['cloudPayload']}
        if fresh['edge'].get('workshop'):
            prompt['messages'][0]['content'] += ('按校内核算选组，禁止重新排序。directAnswer用两行分别写清两场具体主题和组号，'
                '每场都写明谁分享、谁参与。reasoning解释两个组为何互补，只引用已核算的指标。'
                'actionPlan给出两场各自的练习成果及核查方式。差距小，不将排名解释为能力或需求。')
        try:
            result = llm.invoke_prediction_chat_completion(prompt, runtime_options={'timeoutSeconds': 45, 'thinkingType': 'disabled'})
            candidate = result.get('answer')
            if result.get('used') and isinstance(candidate, dict) and candidate.get('directAnswer'):
                normalized = llm.normalize_prediction_chat_answer(candidate, fallback)
                if unsupported_judgment(normalized):
                    fallback_reason = '云端解释包含缺少阶段标准或因果依据的判断，已采用本地统计，请结合培养方案复核。'
                elif contains_private_text(json.dumps(normalized, ensure_ascii=False)):
                    fallback_reason = '云端结果未通过文本隐私复核，已保留本地统计。'
                else:
                    answer, used = normalized, True
            else:
                fallback_reason = '云端未返回可用结果，已保留本地统计。'
        except Exception:
            fallback_reason = '云端调用失败，已保留本地统计。'
    generation_model = ''
    if not used and mode == 'local' and task.plan.get('edge') and task.topic != 'employment' and task.plan['edge']['intent'] == 'advice':
        generation_model, advice = edge_model.suggest(
            fallback['directAnswer'] + '；' + '；'.join(fallback['reasoning'][:3]),
            task.plan['edge']['instruction'])
        if advice:
            answer = {**fallback, 'actionPlan': [advice, *fallback['actionPlan']]}
    actual = 'cloud' if used else 'fallback' if attempted else 'local'
    return {'answer': answer, 'fallbackReason': fallback_reason,
            'audit': {'requestId': uuid4().hex, 'createdAt': timezone.now().isoformat(),
                      'generationModel': generation_model,
                      'edgeModel': task.plan.get('edge', {}).get('model', ''),
                      'intent': task.plan.get('edge', {}).get('intent', ''),
                      'cloudModel': privacy.model_info()['cloudModel'] if attempted else '',
                      'transportPolicy': 'HTTPS · TLS 1.2+' if attempted else '',
                      'executionMode': actual, 'requestedMode': mode, 'cloudAttempted': attempted, 'cloudUsed': used,
                      'payloadDigest': task.plan['payloadDigest'] if attempted else '',
                      'elapsedMs': round((perf_counter()-started)*1000), 'taskId': task.pk}}
