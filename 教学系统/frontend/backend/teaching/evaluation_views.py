import re
from django.db import transaction
from django.db.models import Sum
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied, NotFound
from .models import College, Semester, TeachingClass, TeachingEvaluationSummary
from .permissions import get_teaching_role
from .ai_checks import current_semester
from .evaluation_stats import MAJORS, COURSES, SCOPE, validate, summarize, group_by_major


def guard(request):
    if get_teaching_role(request.user) not in {'admin','academic'}:
        raise PermissionDenied('仅系统管理员与教务管理人员可管理评教汇总。')


def scope():
    ids=list(College.objects.filter(code='SPPA',name='政治学与公共管理学院',is_active=True).values_list('id',flat=True)[:2])
    if len(ids)!=1: raise ValidationError('未找到唯一SPPA学院，已停止评教查询。')
    return TeachingClass.objects.filter(course__college_id=ids[0],course__code__in=COURSES).select_related('course','semester','teacher')


def is_demo(c):
    return bool(re.fullmatch(r'演示教师\d+',c.teacher.name)) and not c.teacher.teacher_no.startswith('DIR-')


def allowed(c,mode):
    return c.course.code in COURSES and ((mode=='demo') == is_demo(c))


def class_label(c):
    return {'id':c.pk,'course_id':c.course_id,'course':c.course.name,'code':c.course.code,'class_name':c.class_name,'teacher':c.teacher.name,'enrolled':c.enrolled_count,'semester_id':c.semester_id}


def row(r):
    c=r.teaching_class
    return {'id':r.pk,'class_id':c.pk,'course_id':c.course_id,'course':c.course.name,'class_name':c.class_name,'teacher':c.teacher.name,'semester_id':c.semester_id,'major':r.major,'planned':r.planned,'ratings':r.ratings,'source_kind':r.source_kind,'source_note':r.source_note,'updated_at':r.updated_at.isoformat()}


def mode_value(v):
    if v not in ('recorded','demo'):raise ValidationError('数据来源无效。')
    return v


def payload(data):
    if not isinstance(data,dict):raise ValidationError('请求格式无效。')
    if data.get('undergraduate_confirmed') is not True:raise ValidationError('须人工确认评价组属于本科教学。')
    if data.get('major') not in MAJORS:raise ValidationError('仅允许已定义的本科专业。')
    mode=mode_value(data.get('source_kind'))
    note=data.get('source_note')
    if not isinstance(note,str) or not 1<=len(note.strip())<=200:raise ValidationError('请填写1至200字的资料来源，不含个人信息。')
    try:validate(data.get('planned'),data.get('ratings'))
    except ValueError as e:raise ValidationError(str(e))
    return dict(major=data['major'],source_kind=mode,planned=data['planned'],ratings=data['ratings'],source_note='合成演示数据（非真实评教）' if mode=='demo' else note.strip())


def enforce_capacity(c, values, exclude=None):
    if not allowed(c,values['source_kind']):raise ValidationError('合成演示只能关联原有演示教师的教学班；演示教学班不得登记为真实评教。')
    if c.status in ('停开','已停开','已取消','取消'):raise ValidationError('已取消教学班不可录入评教。')
    q=TeachingEvaluationSummary.objects.filter(teaching_class=c,source_kind=values['source_kind'])
    if exclude:q=q.exclude(pk=exclude)
    if q.filter(major=values['major']).exists():raise ValidationError('该教学班、专业及来源已有记录，请编辑原记录。')
    other=q.aggregate(s=Sum('planned'))['s'] or 0
    if c.enrolled_count and other+values['planned']>c.enrolled_count:raise ValidationError('该教学班各专业应评人数合计超过已登记选课人数。请核实，不自动修改教学班。')


class EvaluationView(APIView):
    permission_classes=[IsAuthenticated]
    def get(self,request):
        guard(request); mode=mode_value(request.query_params.get('source_kind','recorded')); major=request.query_params.get('major','')
        if major and major not in MAJORS:raise ValidationError('本科专业筛选无效。')
        classes=scope(); terms=list(Semester.objects.order_by('-start_date','-id').values('id','name'))
        term_id=request.query_params.get('semester_id')
        if term_id:
            try: term=Semester.objects.get(pk=int(term_id))
            except (ValueError,OverflowError,Semester.DoesNotExist):raise ValidationError('学期无效。')
        else:term=current_semester()
        eligible={c.pk:c for c in classes if allowed(c,mode)}
        catalog=[class_label(c) for c in eligible.values() if term and c.semester_id==term.pk and c.status not in ('停开','已停开','已取消','取消')]
        all_rows=[]
        for r in TeachingEvaluationSummary.objects.filter(teaching_class_id__in=eligible,source_kind=mode,major__in=MAJORS).select_related('teaching_class__course','teaching_class__teacher'):
            if r.major in MAJORS and (not major or r.major==major):
                try: validate(r.planned,r.ratings)
                except ValueError: raise ValidationError('已存评价记录不符合当前统一口径，请核实数据。')
                all_rows.append(row(r))
        selected=[r for r in all_rows if term and r['semester_id']==term.pk]
        history=[]
        for t in reversed(terms):
            subset=[r for r in all_rows if r['semester_id']==t['id']]
            if subset:history.append({'semester':t['name'],**summarize(subset)})
        return Response({'semester':{'id':term.pk,'name':term.name} if term else None,'semesters':terms,'majors':MAJORS,'scope':SCOPE,'source_kind':mode,'catalog':catalog,'summary':summarize(selected),'major_rows':group_by_major(selected),'history':history,'records':selected})

    @transaction.atomic
    def post(self,request):
        guard(request); values=payload(request.data)
        ident=request.data.get('class_id')
        if type(ident) is not int or ident<1:raise ValidationError('教学班编号无效。')
        # Lock the parent class to serialize competing writes to different major groups.
        try:c=scope().select_for_update().get(pk=ident)
        except TeachingClass.DoesNotExist:raise ValidationError('教学班不在已知本科演示课程范围。')
        enforce_capacity(c,values)
        return Response(row(TeachingEvaluationSummary.objects.create(teaching_class=c,**values)),status=201)


class EvaluationDetailView(APIView):
    permission_classes=[IsAuthenticated]
    @transaction.atomic
    def patch(self,request,pk):
        guard(request); values=payload(request.data)
        try:
            ref=TeachingEvaluationSummary.objects.get(pk=pk)
            c=scope().select_for_update().get(pk=ref.teaching_class_id)
            r=TeachingEvaluationSummary.objects.select_for_update().get(pk=pk,teaching_class=c)
        except (TeachingEvaluationSummary.DoesNotExist,TeachingClass.DoesNotExist):raise NotFound('记录不存在或不在本科范围。')
        if r.major!=values['major'] or r.source_kind!=values['source_kind'] or request.data.get('class_id')!=c.pk:raise ValidationError('编辑不能改变教学班、专业或资料来源。')
        enforce_capacity(c,values,r.pk)
        for key,value in values.items():setattr(r,key,value)
        r.save();return Response(row(r))

    @transaction.atomic
    def delete(self,request,pk):
        guard(request)
        try:
            ref=TeachingEvaluationSummary.objects.get(pk=pk)
            c=scope().select_for_update().get(pk=ref.teaching_class_id)
            r=TeachingEvaluationSummary.objects.select_for_update().get(pk=pk,teaching_class=c)
        except (TeachingEvaluationSummary.DoesNotExist,TeachingClass.DoesNotExist):raise NotFound('记录不存在或不在本科范围。')
        if not allowed(c,r.source_kind):raise ValidationError('记录来源不符合当前范围。')
        r.delete();return Response(status=204)
