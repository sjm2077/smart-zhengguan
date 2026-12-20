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
