"""The assistant can prepare a preview, never execute a cloud request."""
import re
from time import perf_counter

from . import evidence_cards
from rest_framework import serializers
from rest_framework.response import Response
from django.utils import timezone

from . import collaboration_tasks as tasks, rag, services
from .collaboration_views import TaskBase, serialize
from apps.common.models import CollaborationTask


class Question(serializers.Serializer):
    question = serializers.CharField(max_length=600)
    mode = serializers.ChoiceField(choices=['auto', 'local'], default='auto')
    topic = serializers.ChoiceField(choices=list(tasks.TOPICS), default='comparison')
    grade = serializers.CharField(max_length=20, default='', allow_blank=True)
    major = serializers.CharField(max_length=150, default='', allow_blank=True)


def topic_for(question, default):
    hits = [key for key, pattern in (
        ('training', '培养|开题|课程|学分|逾期'),
        ('employment', '去向|就业|签约|升学'),
        ('research', '科研|实践|成果')) if re.search(pattern, question)]
    return hits[0] if len(hits) == 1 else 'comparison' if hits else default


class AssistantView(TaskBase):
    def post(self, request):
        start = perf_counter()
        form = Question(data=request.data)
        form.is_valid(raise_exception=True)
        data = dict(form.validated_data)
        mode = data.pop('mode')
        q = data['question']

        def local(text, source, actions=None, evidence=None):
            return Response({'answer': {'directAnswer': text, 'actionPlan': actions or []},
                             'source': source, 'evidence': evidence, 'audit': {'executionMode': 'local', 'cloudAttempted': False,
                             'cloudUsed': False, 'elapsedMs': round((perf_counter()-start)*1000)}})

        limit = services.evidence_limit_answer(q)
        if limit:
            return local(limit['directAnswer'], '校内证据规则', limit['actionPlan'])
        if tasks.contains_private_text(q) or re.search('该生|这名学生|个人画像|我的成绩|某位同学', q):
            return local('请在端云协同页选择有权查看的学生，使用个人解读。此处不处理可识别个人的群体查询。', '隐私保护')
        if re.search('培养|进度|完成比例', q) and re.search('落后|滞后|不达标|跟得上|正常吗|偏慢', q):
            return local('完成比例只能说明目前进展。缺少年级阶段目标和节点期限，无法判断是否落后。',
                         '校内证据规则', ['先取得对应年级的培养方案，按阶段目标和截止日期核对。'])
        if services.is_prediction_policy_question(q):
            docs = services.select_relevant_policy_knowledge(q, rag.retrieve_prediction_knowledge(q, {}))
            return local('\n'.join(f"《{r['title']}》 {r['snippet']}" for r in docs)
                         or '校内知识库没有可核对的条款，请查阅最新正式文件。', '校内资料检索 · 以正式文件为准')
        try:
            data = tasks.scope_from_question(data, request.user)
            grade, major = data['grade'], data['major']
            scope = (grade or '全部年级') + ' · ' + (major or '全部专业')
            years = set(re.findall(r'20\d{2}级', q))
            if years and years != {grade}:
                return local('请指定一个授权范围内的有效年级，或使用全部年级进行对比。', '范围确认')
            metric = None
            if re.search('落实率|就业率|待跟踪|跟踪范围', q) and not re.search('培养|科研|各专业|各年级|跨模块', q):
                metric = evidence_cards.employment
            elif '逾期' in q and not re.search('各专业|各年级|去向|科研|就业|跨模块|建议|怎么办', q):
                metric = evidence_cards.training
            elif re.search('在读|硕士|博士|档案总数|学生总数', q) and not re.search('培养|科研|去向|逾期|签约|就业|课程|奖助|学分', q):
                metric = evidence_cards.enrollment
            if metric:
                if re.search('20[0-9]{2}(年|届)|本届|去年|今年|本年|近几', q):
                    return local('当前支持按入学年级或专业查询。请确认是否改为查询入学年级，避免与毕业年份混淆。','范围确认')
                students = tasks.visible_students(request.user)
                if grade:
                    students = students.filter(grade=grade)
                if major:
                    students = students.filter(major=major)
                demo = students.filter(profile_source__startswith='demo_').count()
                answer, evidence = metric(students)
                evidence['summary'] = {
                    'kind': metric.__name__, 'grade': grade or '', 'major': major or '',
                    'capturedAt': timezone.now().isoformat(), 'demo': bool(demo),
                    'minimum': tasks.privacy.minimum_group_size(),
                }
                source = evidence['title'] + ' · ' + scope + (f' · 含 {demo:,} 份演示档案' if demo else '')
                return local(answer, source, evidence=evidence)
            if not re.search('培养|开题|课程|逾期|就业|去向|签约|科研|实践|跨模块|综合对比|学分|成果|升学', q):
                return local('请说明要查询的指标。我可以统计在读人数、汇总培养进度、比较毕业去向或检索校内规定。', '问题确认')
            data['topic'] = topic_for(q, data['topic'])
            data['title'] = '研小智 · ' + tasks.TOPICS[data['topic']]
            plan = tasks.build_plan(data, request.user, local_only=mode == 'local')
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=400)
        demo = plan['demoRecordCount']
        if demo:
            scope += f' · 含 {demo:,} 份演示档案'
        task = CollaborationTask.objects.create(user=request.user, plan=plan, **data)
        available = tasks.privacy.cloud_available()
        preview = (mode == 'auto' and plan['route'] == 'cloud_eligible'
                   and plan['edge']['recommendedMode'] == 'cloud' and available)
        return Response({'task': serialize(task), 'preview': preview, 'cloudModel': tasks.privacy.model_info()['cloudModel'],
                         'cloudAvailable': available, 'answer': tasks.local_answer(task),
                         'source': tasks.TOPICS[data['topic']] + ' · ' + scope})

