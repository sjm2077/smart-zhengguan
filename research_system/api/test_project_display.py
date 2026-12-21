import json
from django.core.management import call_command
from django.test import TestCase, RequestFactory
from api import views
from api.models import Dept, User, Project, FundBudget, FundDetail
from api.project_scope import display_read, SHOWCASE_SOURCE, business_projects

class ProjectDisplayTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name in ['公共管理系','政治学系','国际政治系','科学社会主义系']:
            Dept.objects.create(dept_name=name)
        call_command('seed_project_display')
    def read(self,view,params=None,mode='showcase'):
        request=RequestFactory().get('/',params or {})
        request.COOKIES['research_project_mode']=mode
        response=display_read(view,scope=mode)(request)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response['X-Research-Project-Mode'],mode)
        return json.loads(response.content)
    def test_separation_idempotence_and_constraints(self):
        self.assertEqual(business_projects().count(),0)
        self.assertEqual(User.objects.filter(role='teacher').count(),0)
        self.assertEqual(Project.objects.filter(data_source=SHOWCASE_SOURCE).count(),61)
        call_command('seed_project_display')
        self.assertEqual(Project.objects.filter(data_source=SHOWCASE_SOURCE).count(),61)
        for p in Project.objects.filter(data_source=SHOWCASE_SOURCE):
            b={v.year:v.budget_amount for v in FundBudget.objects.filter(project=p)}
            self.assertEqual(sum(b.values()),p.fund_amount)
            for year,amount in b.items():
                self.assertTrue(p.start_date.year<=year<=p.end_date.year)
                self.assertLessEqual(sum(f.amount for f in FundDetail.objects.filter(project=p,year=year)),amount)
        self.assertEqual(self.read(views.project_list_api,mode='formal')['total'],0)
        p=Project.objects.filter(data_source=SHOWCASE_SOURCE).first()
        request=RequestFactory().put('/',data=json.dumps({'id':p.pk}),content_type='application/json')
        request.COOKIES['research_project_mode']='showcase'
        self.assertEqual(views.project_save_api(request).status_code,404)
    def test_all_years_have_chart_data_and_consistent_totals(self):
        self.assertEqual(self.read(views.project_list_api)['total'],61)
        self.assertEqual(self.read(views.project_status_pie)['total'],61)
        self.assertEqual(self.read(views.project_subject_year_counts)['total'],61)
        trend=self.read(views.trend_project_fund)
        self.assertEqual(len(trend['years']),5)
        self.assertTrue(all(x>0 for x in trend['fund']))
        self.assertTrue(all(x>0 for x in trend['project']))
        self.assertEqual(len(self.read(views.teacher_top_projects)['values']),10)
        for y in range(2020,2027):
            p={'year':y}
            self.assertGreater(self.read(views.project_status_pie,p)['total'],0)
            f=self.read(views.fund_overview,p)
            self.assertGreater(f['total_amount'],0)
            self.assertTrue(f['budget_available'])
            self.assertGreater(f['execution_rate'],0)
            self.assertLessEqual(f['execution_rate'],100)
            self.assertAlmostEqual(sum(x['value'] for x in f['source_totals']),f['total_amount'],places=2)
            self.assertGreater(self.read(views.fund_details_api,p)['total'],0)
            self.assertGreater(len(self.read(views.fund_sankey,p)['links']),0)
            self.assertEqual(len(self.read(views.admin_resource,p)['pieData']),4)
            for view in (views.dept_science,views.dept_political,views.dept_international,views.dept_public):
                self.assertTrue(self.read(view,p)['projects_table'])
        q=self.read(views.research_query_search_v2,{'type':'project','year':2026})
        self.assertGreater(q['pagination']['total'],0)
        self.assertTrue(q['rows'])

    def test_single_entry_and_read_only_api(self):
        self.client.cookies['research_project_mode']='formal'
        self.assertEqual(self.client.get('/api/project/list').json()['total'],61)
        response=self.client.get('/api/project-data-mode?mode=formal')
        self.assertEqual(response.status_code,302)
        self.assertEqual(response.cookies['research_project_mode'].value,'')
        self.assertEqual(self.client.get('/api/project-data-mode').json()['mode'],'showcase')
        self.assertEqual(self.client.post('/api/project/save',{},content_type='application/json').status_code,403)
        self.assertEqual(self.client.post('/api/fund/save',{},content_type='application/json').status_code,403)

    def test_delivery_audit(self):
        from api.management.commands.audit_research_delivery import audit
        result=audit()
        self.assertEqual(result['failed'],0,[x for x in result['checks'] if not x['passed']])
        self.assertGreater(result['passed'],100)

    def test_formal_missing_metadata_and_nonstandard_expenses(self):
        from datetime import date
        from decimal import Decimal
        from api.management.commands.audit_research_delivery import audit
        leader=User.objects.create(username='audit-teacher',real_name='国家社科',password='!',role='teacher')
        for i,(year,subject,usage) in enumerate([(2019,'公共管理','设备费'),(2026,None,'会议费'),(2026,'','出版费'),(2026,'国家社科','其他')]):
            project=Project.objects.create(project_no=f'AUD-{i}',project_name=f'审计用项目{i}',leader=leader,
                project_type='国家级',fund_amount=Decimal(10),start_date=date(year,1,1),
                end_date=date(year,12,31),status='结题',subject=subject)
            FundBudget.objects.create(project=project,year=year,budget_amount=Decimal(10))
            FundDetail.objects.create(project=project,year=year,source_type='国家社科',usage_type=usage,amount=Decimal(5))
        chart=self.read(views.project_subject_year_counts,mode='formal')
        self.assertIn(2019,chart['years'])
        self.assertEqual(chart['total'],4)
        bar=self.read(views.fund_expense_bar,{'year':2026},mode='formal')
        self.assertEqual(bar['other'][-1],15)
        result=audit()
        self.assertEqual(result['failed'],0,[x for x in result['checks'] if not x['passed']])

    def test_teacher_reference_separate_and_platform_contract(self):
        from datetime import date
        from decimal import Decimal
        dept=Dept.objects.get(dept_name='公共管理系')
        teacher=User.objects.create(username='real-teacher',real_name='真实教师测试',employee_no='PORTAL123',password='!',role='teacher',dept=dept)
        url=f'?teacher_id={teacher.pk}'
        info=self.client.get('/api/teacher/info'+url).json()
        self.assertEqual(info['fund_total'],0)
        self.assertEqual(info['ongoing_projects'],0)
        self.assertFalse(self.client.get('/api/teacher/fund-usage'+url).json()['has_data'])
        reference=self.client.get('/api/teacher/project-reference'+url).json()
        self.assertEqual(reference['scope'],'department_showcase')
        self.assertTrue(reference['has_data'])
        self.assertTrue(reference['status'])
        self.assertTrue(reference['year_totals'])
        other=Project.objects.filter(is_demo=True).exclude(dept=dept).first()
        self.assertEqual(self.client.get('/api/teacher/project-reference'+url+f'&project_id={other.pk}').status_code,404)
        project=Project.objects.create(project_no='PORTAL-PROJECT-1',project_name='真实项目测试',leader=teacher,dept=dept,
            project_type='国家级',fund_amount=Decimal(50),start_date=date(2026,1,1),end_date=date(2027,12,31),status='在研')
        FundDetail.objects.create(project=project,year=2026,source_type='国家社科',usage_type='业务费',amount=Decimal(5))
        info=self.client.get('/api/teacher/info'+url).json()
        self.assertEqual(info['fund_total'],5)
        self.assertEqual(info['ongoing_projects'],1)
        self.assertTrue(self.client.get('/api/teacher/fund-usage'+url).json()['has_data'])
        summary=self.client.get('/api/platform/teachers/PORTAL123/summary/').json()
        self.assertEqual(summary['fund_total'],5)
        self.assertEqual(summary['project_count'],1)
        self.client.cookies['research_project_mode']='formal'
        self.assertEqual(self.client.get('/api/project/list').json()['total'],61)
        result=self.client.get('/api/platform/search/',{'q':'真实项目测试','type':'project'}).json()
        self.assertEqual(result['total'],1)
        self.assertEqual(self.client.get('/api/project/overview',{'id':project.pk}).json()['fund']['detail_total'],5)
        self.assertEqual(self.client.get('/api/project/detail',{'id':project.pk}).status_code,200)
        self.assertEqual(self.client.get('/api/platform/search/',{'q':'CASE-','type':'project'}).json()['total'],0)
        from api.models import ProjectAwardArchive
        award=ProjectAwardArchive.objects.create(source_key='test-award',title='公开项目测试',leader_name=teacher.real_name,category='国家级',
            award_year=2025,announcement_year=2025,award_amount=Decimal(30),source_url='https://example.org/project',teacher=teacher)
        result=self.client.get('/api/platform/search/',{'q':'公开项目测试','type':'project'}).json()
        self.assertEqual(result['items'][0]['detail_url'],f'/project/#award-{award.pk}')
        info=self.client.get('/api/teacher/info'+url).json()
        self.assertEqual(info['public_award_amount'],30)
        self.assertEqual(info['fund_total'],5)
        self.assertEqual(info['public_award_count'],1)
