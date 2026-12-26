import os, secrets, threading, random, sys, json, webbrowser
from datetime import date,datetime
from pathlib import Path
from wsgiref.simple_server import make_server, WSGIServer, WSGIRequestHandler
from socketserver import ThreadingMixIn
root=Path(__file__).resolve().parent
os.chdir(root)
os.environ.setdefault('SPPA_RUNTIME',str(Path.home() / '.sppa_show_v3'))
os.environ['DJANGO_SETTINGS_MODULE']='show_settings'
os.environ['PYTHON_DOTENV_DISABLED']='1'
os.environ['TEACHING_UG_RELEASE']=''
os.environ['DEEPSEEK_API_KEY']=''
from django.core.wsgi import get_wsgi_application
app=get_wsgi_application()
from django.db import transaction
from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.utils import timezone
from teaching.models import College, Semester, Course, Teacher, Student, TeachingClass, Exam, Grade, TeachingEvaluationSummary, UserProfile, Notice
from teaching.evaluation_stats import KEYS,MAJORS,COURSES,validate
from teaching.platform_data import directory

@transaction.atomic
def prepare(pwd):
    User=get_user_model()
    if not College.objects.exists():
        college=College.objects.create(code='SPPA',name='政治学与公共管理学院')
        u=User.objects.create_user('sppa_demo',password=pwd)
        UserProfile.objects.create(user=u,college=college,role='admin')
        public=directory()
        for item in public['notices']:
            n=Notice.objects.create(title=item['title'],content=item['description']+' '+item['url'],publisher=u)
            Notice.objects.filter(pk=n.pk).update(created_at=timezone.make_aware(datetime.fromisoformat(item['time']+'T09:00:00')))
        staff=[Teacher.objects.create(teacher_no='DEMO%02d'%i,name='演示教师%02d'%i,college=college,title='讲师') for i in range(1,11)]
        names='政治学原理 公共管理学 行政管理学 国际政治学概论 社会调查研究方法 中国政府与政治 公共政策分析 比较政治学 行政法与行政诉讼法 数字政府与治理'.split()
        terms=[]
        for y,m in [(2025,9),(2026,2),(2026,9)]:
            year=str(y if m==9 else y-1)+'-'+str(y+1 if m==9 else y)
            terms.append(Semester.objects.create(name=year+(' 第一学期' if m==9 else ' 第二学期'),academic_year=year,term='first' if m==9 else 'second',start_date=date(y,m,1),end_date=date(y+1,1,25) if m==9 else date(y,7,10),is_current=y==2026 and m==9))
        courses=[Course.objects.create(name=n,code=k,semester=terms[-1],credit=cr,hours=cr*16,college=college,course_type='必修' if j<7 else '选修',description='政管学院本科模拟课程') for j,(n,k,cr) in enumerate(zip(names,COURSES,[4,4,3,5,4,3,4,3,2,3]))]
        students=[]
        for i in range(139):
            y=2023+(i>=52)+(i>=94)
            students.append(Student.objects.create(student_no='DEMO-UG-%03d'%(i+1),name='模拟学生%03d'%(i+1),grade=str(y)+'级',enrollment_year=y,major=MAJORS[i%4],class_name='本科%d班'%(1+i%2),college=college))
        rng=random.Random(20261221)
        for ti,t in enumerate(terms):
            for j,c in enumerate(courses):
                group=rng.sample(students,96+(ti*7+j*3)%35)
                cl=TeachingClass.objects.create(semester=t,teacher=staff[j],course=c,class_name=c.name+'本科教学班',capacity=150,enrolled_count=len(group),classroom='模拟教室%02d'%(j+1),schedule='周'+'一二三四五'[j%5]+(' 1-2节' if j<5 else ' 3-4节'))
                for major in MAJORS[:4]:
                    n=sum(x.major==major for x in group)
                    k=round(n*rng.uniform(.73,.97))
                    ratings={}
                    for dim in KEYS:
                        samples=rng.choices(range(4),weights=[rng.randint(35,65),32,11,3],k=k)
                        ratings[dim]=[samples.count(a) for a in range(4)]
                    validate(n,ratings)
                    TeachingEvaluationSummary.objects.create(teaching_class=cl,major=major,planned=n,ratings=ratings,source_kind='demo',source_note='独立本科教学演示库，合成评价')
                for kind,month in [('平时',10),('期中',11),('期末',12)]:
                    dt=datetime(t.start_date.year,month if ti!=1 else month-6,5+j,9)
                    exam=None
                    if kind!='平时':
                        exam=Exam.objects.create(name='模拟'+c.name+kind,semester=t,course=c,exam_type=kind+'考试',exam_date=timezone.make_aware(dt),location=cl.classroom,status='已结束')
                    rows=[]
                    for student in group:
                        sc=min(100,max(20,round(rng.gauss(77+ti,12))))
                        rows.append(Grade(student=student,semester=t,course=c,exam=exam,exam_type=kind,exam_date=dt.date(),score=sc,grade_point=min(4,max(0,(sc-50)/10)) if sc>=60 else 0,remark='[DEMO] 政管学院本科合成数据',is_published=True))
                    Grade.objects.bulk_create(rows)
    else:
        u=User.objects.get(username='sppa_demo')
        u.set_password(pwd)
        u.save(update_fields=['password'])

assets={'/'+p.relative_to(root.parent/'dist').as_posix():p for p in (root.parent/'dist/assets').iterdir() if p.is_file()}
def page(env,start):
    path=env['PATH_INFO']
    if path.startswith('/api/'): return app(env,start)
    if env.get('HTTP_HOST','').split(':')[0] not in ['127.0.0.1','localhost']:
        start('400 Bad Request',[]);return [b'']
    f=assets.get(path,root.parent/'dist/index.html')
    data=f.read_bytes()
    if f.suffix=='.html':
        data=data.replace(b'<body>',b'<body><div style="position:fixed;right:6px;bottom:3px;z-index:9999;background:white;color:#315896;font-size:11px;pointer-events:none">'+ '政管学院本科 · 独立模拟库'.encode()+b'</div>')
    start('200 OK',[('Content-Type',{'.js':'application/javascript','.css':'text/css','.html':'text/html; charset=utf-8'}[f.suffix]),('Content-Length',str(len(data)))])
    return [data]
class Server(ThreadingMixIn,WSGIServer):
    daemon_threads=True
    allow_reuse_address=False
class Quiet(WSGIRequestHandler):
    def log_message(self,*args):pass
if __name__=='__main__':
    with make_server('127.0.0.1',8000,app,Server,Quiet) as backend, make_server('127.0.0.1',5174,page,Server,Quiet) as front:
        call_command('migrate',interactive=False,verbosity=0)
        pwd=secrets.token_hex(6)
        prepare(pwd)
        print('教学演示专用，关闭窗口即停止。账号 sppa_demo  本次密码',pwd,flush=True)
        threading.Thread(target=backend.serve_forever,daemon=True).start()
        threading.Thread(target=front.serve_forever,daemon=True).start()
        import check_teaching as check
        if check.run(8000)!=check.run(5174):raise RuntimeError('接口不一致')
        print('READY http://127.0.0.1:5174/',flush=True)
        if '--test' not in sys.argv:webbrowser.open('http://127.0.0.1:5174/')
        threading.Event().wait()
