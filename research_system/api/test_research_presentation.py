import json
from datetime import date

from django.test import RequestFactory, TestCase
from .models import Dept, User, Project, FundDetail, ResearchPaper, ResearchPaperAuthor, Achievement
from . import views


class PresentationRegressionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.dept = Dept.objects.create(dept_name="国际政治系")
        cls.a = User.objects.create(username="pres-a", password="unused", real_name="测试甲",
                                    employee_no="PRES-A", role="teacher", dept=cls.dept)
        cls.b = User.objects.create(username="pres-b", password="unused", real_name="测试乙",
                                    employee_no="PRES-B", role="teacher", dept=cls.dept)
        p = ResearchPaper.objects.create(source_key="pres-paper", title="全球治理研究", publish_year=2024)
        d = ResearchPaper.objects.create(source_key="pres-duplicate", title="全球治理研究", duplicate_of=p, publish_year=2024)
        for paper, teacher in [(p, cls.a), (p, cls.b), (d, cls.a), (d, cls.b)]:
            ResearchPaperAuthor.objects.create(paper=paper, teacher=teacher, author_order=1,
                                               raw_author_name=teacher.real_name, match_method="test")
        cls.project = Project.objects.create(project_no="pres-001",project_name="项目测试",leader=cls.a,dept=cls.dept,
                                             project_type="国家级",fund_amount=20,start_date=date(2024,1,1),end_date=date(2027,1,1),status="在研")
        FundDetail.objects.create(project=cls.project,source_type="国家社科",amount=5,year=2024,usage_type="其他")

    def call(self, fn, **params):
        r=fn(RequestFactory().get("/",params))
        self.assertEqual(r.status_code,200,r.content)
        return json.loads(r.content)

    def test_canonical_network(self):
        data=self.call(views.cooperation_network,year=2024)
        self.assertEqual(len(data["links"]),1)
        self.assertEqual(data["links"][0]["value"],1)
        self.assertEqual(self.call(views.cooperation_network,year=2023)["links"],[])

    def test_teacher_archive(self):
        info=self.call(views.teacher_info,teacher_id=self.a.pk)
        self.assertEqual(info["achievements_count"],1)
        self.assertEqual(info["cooperation_count"],1)
        self.assertEqual(self.call(views.teacher_achievement_types,teacher_id=self.a.pk,year=2024)["total"],1)
        self.assertEqual(self.call(views.teacher_achievement_types,teacher_id=self.a.pk,year=2023)["total"],0)

    def test_department_year(self):
        a=self.call(views.dept_international,year=2024)
        b=self.call(views.dept_international,year=2023)
        self.assertEqual(sum(x["value"] for x in a["ring_data"]),1)
        self.assertEqual(b["ring_data"],[])
        self.assertEqual(len(a["achievements_table"]),1)
        self.assertEqual(b["achievements_table"],[])

    def test_fund_fallback(self):
        data=self.call(views.fund_overview,year=2024)
        self.assertFalse(data["budget_available"])
        self.assertEqual(data["fund_record_count"],1)
        self.assertEqual(data["fund_project_count"],1)
        gauge=self.call(views.fund_gauge,year=2024)
        self.assertFalse(gauge["budget_available"])
        self.assertEqual(len(gauge["source_totals"]),1)

    def test_other_departments_year(self):
        for name, handler in [("科学社会主义系", views.dept_science),
                              ("政治学系", views.dept_political),
                              ("公共管理系", views.dept_public)]:
            Dept.objects.create(dept_name=name)
            self.call(handler,year=2024)
            self.call(handler,year=2023)
            self.assertEqual(handler(RequestFactory().get("/",{"year":"bad"})).status_code,400)

    def test_achievement_edit_json(self):
        item=Achievement.objects.create(title="测试成果",author=self.a,dept=self.dept,
                                      achievement_type="期刊论文",publish_year=2024)
        payload={"id":item.pk,"title":"编辑后成果","author_id":self.a.pk,"dept_id":self.dept.pk,
                 "achievement_type":"期刊论文","publish_year":2024,"citation_count":0}
        request=RequestFactory().put("/",json.dumps(payload),content_type="application/json")
        response=views.achievement_save_api(request)
        self.assertEqual(response.status_code,200,response.content)
        item.refresh_from_db()
        self.assertEqual(item.title,"编辑后成果")

    def test_missing_year_is_not_zero(self):
        self.assertEqual(self.call(views.trend_fund_total, years='2024,2026')['values'], [5.0,None])
        self.assertEqual(self.call(views.trend_achievement_count, years='2024,2026')['values'], [1,None])
        data=self.call(views.dept_international)
        self.assertEqual(data['fund_trend']['years'],[2024])
        self.assertTrue(any(data['radar_data']))

    def test_keyword_tokenization(self):
        from types import SimpleNamespace
        from .research_analysis import keyword_cloud
        values=keyword_cloud([SimpleNamespace(keywords='全球治理;国际组织；国际安全;全球治理',title='完整论文标题')])
        self.assertEqual({r['name']:r['value'] for r in values},{'全球治理':1,'国际组织':1,'国际安全':1})

    def test_classification_with_evidence(self):
        from .real_research_views import record_type
        self.assertEqual(record_type([{'title':'Example','authors_raw':'A','journal':'Journal'}]),'paper')
        self.assertEqual(record_type([{'title':'【著作】Example','authors_raw':'A','journal':'Journal'}]),'book')
        self.assertEqual(record_type([{'title':'Example','authors_raw':'A'}]),'unclassified')

    def test_score_scenario_no_writes_and_real_precedence(self):
        from .models import TeacherScore
        before=TeacherScore.objects.count()
        demo=self.call(views.admin_perf_bubble,year=2024)
        self.assertTrue(demo['is_demo'])
        self.assertTrue(demo['data'])
        self.assertEqual(TeacherScore.objects.count(),before)
        score=self.call(views.teacher_ability,teacher_id=self.a.pk,year=2024)
        self.assertTrue(score['is_demo'])
        self.assertEqual(len(score['data']),3)
        TeacherScore.objects.create(teacher=self.a,year=2024,research_score=79,teaching_score=82,service_score=80,comprehensive_score=80)
        real=self.call(views.admin_perf_bubble,year=2024)
        self.assertFalse(real['is_demo'])
        self.assertEqual(len(real['data']),1)
        self.assertEqual(real['data'][0]['value'],[79,82,80])

    def test_heat_matrix_and_saved_samples(self):
        from .models import TeacherScore
        TeacherScore.objects.create(teacher=self.a,year=2025,research_score=91,teaching_score=91,service_score=91,comprehensive_score=91,is_demo=True)
        heat=self.call(views.admin_heat,year=2025)
        self.assertTrue(heat['is_demo'])
        self.assertEqual(heat['xAxis'],['科研','教学','服务','综合'])
        self.assertEqual(len(heat['data']),4*len(heat['yAxis']))
        self.assertEqual(len(heat['yAxis']),2)
        self.assertEqual(TeacherScore.objects.count(),1)
        self.assertEqual(heat,self.call(views.admin_heat,year=2025))

    def test_archive_query_filters_and_teacher_directory(self):
        from .real_research_views import records
        self.assertEqual(self.call(records,dept='国际政治系',teacher_id=self.a.pk,q='全球治理')['total'],1)
        self.assertEqual(self.call(records,dept='政治学系',teacher_id=self.a.pk)['total'],0)
        self.assertEqual(self.call(records,teacher_id=self.a.pk,year=2023)['total'],0)
        empty=User.objects.create(username='pres-empty',password='unused',real_name='无档案教师',employee_no='EMPTY',role='teacher',dept=self.dept)
        query=self.call(views.research_query_search_v2,type='teacher',keyword='无档案教师')
        self.assertEqual(query['pagination']['total'],1)
        self.assertEqual(query['rows'][0]['id'],empty.pk)
        self.assertEqual(query['rows'][0]['achievement_count'],0)
        self.assertIn(2024,self.call(views.research_query_options_v2)['years'])

    def test_direction_multi_match_and_structure(self):
        from .research_analysis import archive_directions
        from .presentation_data import department_archive
        got=archive_directions('国际政治系','Global governance and international security')
        self.assertIn('全球治理与国际组织',got)
        self.assertIn('国际安全',got)
        paper=ResearchPaper.objects.get(source_key='pres-paper')
        paper.journal='Journal A';paper.save()
        second=ResearchPaper.objects.create(source_key='pres-paper-b',title='国际安全',journal='Journal B',publish_year=2024)
        ResearchPaperAuthor.objects.create(paper=second,teacher=self.a,author_order=1,raw_author_name=self.a.real_name,match_method='test')
        d=department_archive(self.dept,2024)
        self.assertEqual(d['structure_title'],'科研成果类型占比')
        self.assertEqual(sum(x['value'] for x in d['structure_data']),2)
        self.assertEqual({x['name']:x['value'] for x in d['structure_data']}['期刊论文'],2)
        self.assertIn({'name':'研究报告','value':0},d['structure_data'])
        self.assertEqual(sum(x['value'] for x in d['structure_data']),2)
        self.assertEqual(d['types'],[{'name':'期刊论文','value':2}])


    def test_uniform_year_options_and_csv(self):
        from .real_research_views import records, overview
        from .year_scope import DISPLAY_YEARS
        for scope in ('project','fund','achievement','all'):
            result = self.call(views.available_years, scope=scope)
            self.assertEqual(result['years'], DISPLAY_YEARS)
            self.assertNotEqual(result['latest_year'], 2026)
        self.assertEqual(self.call(views.workbench_options)['years'],DISPLAY_YEARS)
        self.assertEqual(self.call(views.research_query_options_v2)['years'],DISPLAY_YEARS)
        self.assertEqual(self.call(views.dept_international,year=2026)['available_years'],DISPLAY_YEARS)
        self.assertEqual(self.call(overview)['available_years'],DISPLAY_YEARS)
        self.assertEqual(self.call(records,year=2026)['total'],0)
        from django.test import RequestFactory
        result=records(RequestFactory().get('/',{'year':2024,'format':'csv','dept':'国际政治系'}))
        self.assertEqual(result.status_code,200)
        self.assertIn('全球治理研究',result.content.decode('utf-8-sig'))
        self.assertEqual(len(result.content.decode('utf-8-sig').splitlines()),2)

    def test_dept_kpis_have_valid_values_and_correct_meanings(self):
        # Real paper records, not the disconnected legacy Achievement table.
        p=ResearchPaper.objects.get(source_key="pres-paper")
        p.title="中美战略竞争与德国清洁能源外交"
        p.journal="Journal A"
        p.save()
        self.project.project_name="中美战略竞争"
        self.project.save()
        d=self.call(views.dept_international,year=2024)
        self.assertEqual(d["stat_cards"]["international_publications"],1)
        self.assertEqual(d["stat_cards"]["international_projects"],1)
        self.assertEqual(d["stat_cards"]["country_coverage"],2)
        self.assertEqual(d["stat_card_meta"]["academic_exchange_growth"]["unit"],"")
        self.assertEqual(d["stat_card_meta"]["academic_exchange_growth"]["value"],1)
        self.assertEqual(d["stat_card_meta"]["national_foreign_ratio"]["value"],100)
        empty=self.call(views.dept_international,year=2026)
        self.assertEqual(empty["stat_cards"]["international_projects"],0)
        self.assertEqual(empty["stat_card_meta"]["national_foreign_ratio"]["unit"],"")
        for name,handler in [("科学社会主义系",views.dept_science),("政治学系",views.dept_political),("公共管理系",views.dept_public)]:
            dept=Dept.objects.create(dept_name=name)
            User.objects.filter(pk=self.a.pk).update(dept=dept)
            result=self.call(handler,year=2024)
            self.assertTrue(all(v is not None for v in result["stat_cards"].values()))
            if name=="科学社会主义系":
                self.assertEqual(result["stat_card_meta"]["young_output_rate"]["value"],100)
                self.assertEqual(result["stat_card_meta"]["young_output_rate"]["label"],"教师成果覆盖率")
            elif name=="政治学系":
                self.assertEqual(result["stat_card_meta"]["csci_growth"]["value"],1)
            else:
                self.assertEqual(result["stat_cards"]["core_achievements"],1)

    def test_cloud_history_is_distinct_not_fabricated(self):
        from .research_analysis import geo_mentions, keyword_cloud, cloud_with_context
        from types import SimpleNamespace
        locations=geo_mentions("American and US policy in Germany; 印度尼西亚与中日韩合作")
        self.assertEqual(set(locations),{"美国","德国","印度尼西亚","日本","韩国"})
        current=keyword_cloud([SimpleNamespace(title="Global governance and energy transition",keywords="能源正义")],department="国际政治系")
        self.assertIn("全球治理",{x["name"] for x in current})
        self.assertIn("能源转型",{x["name"] for x in current})
        history=[{"name":"能源正义","value":9},{"name":"地缘政治","value":7}]
        mixed=cloud_with_context(current,history)
        self.assertEqual(sum(x["name"]=="能源正义" for x in mixed),1)
        self.assertEqual(next(x for x in mixed if x["name"]=="地缘政治")["scope"],"historical")

    def test_growth_no_missing_baseline_or_missing_current(self):
        self.assertEqual(views._growth_metric(3,None,2026,"同比","收录量")["value"],3)
        self.assertEqual(views._growth_metric(None,4,2026,"同比","收录量")["unit"],"")
        self.assertEqual(views._growth_metric(0,4,2026,"同比","收录量")["value"],-100)
