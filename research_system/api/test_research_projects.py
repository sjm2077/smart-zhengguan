from datetime import date
from decimal import Decimal
from django.test import TestCase
from api.models import (Dept, User, Project, ProjectAwardArchive, FundBudget,
                        FundDetail, ResearchPaper)
from api.management.commands.govern_research_projects import build_audit, candidate_grants

class ProjectGovernanceTests(TestCase):
    def setUp(self):
        self.dept=Dept.objects.create(dept_name='公共管理系')
        self.teacher=User.objects.create(username='t',real_name='王佃利',password='!',role='teacher',dept=self.dept)

    def project(self, **kwargs):
        props=dict(project_no='P-2023-1',project_name='增强公共服务均衡性和可及性研究',
                   leader=self.teacher,dept=self.dept,project_type='国家级',fund_amount=Decimal('60'),
                   start_date=date(2023,1,1),end_date=date(2025,12,31),status='在研',actual_progress=30)
        return Project.objects.create(**{**props,**kwargs})

    def test_preview_no_mutation_apply_idempotent(self):
        p=self.project()
        a=build_audit(False)
        self.assertEqual(a['summary']['linked_awards'],1)
        self.assertEqual(ProjectAwardArchive.objects.count(),0)
        self.assertIsNone(Project.objects.get(pk=p.pk).subject)
        build_audit(True); build_audit(True)
        self.assertEqual(ProjectAwardArchive.objects.count(),48)
        self.assertEqual(Project.objects.count(),1)
        award=ProjectAwardArchive.objects.get(source_key='sdu-15795-01')
        self.assertEqual(award.project_id,p.pk)
        self.assertEqual(award.award_amount,Decimal('60'))
        self.assertEqual(FundDetail.objects.count(),0)
        self.assertEqual(FundBudget.objects.count(),0)
        p.refresh_from_db()
        self.assertEqual(p.subject,'公共管理')
        self.assertEqual(p.fund_amount,Decimal('60'))

    def test_duplicate_project_not_linked(self):
        self.project(); self.project(project_no='P-2023-2')
        r=build_audit(True)
        self.assertIsNone(ProjectAwardArchive.objects.get(source_key='sdu-15795-01').project_id)
        self.assertEqual(r['summary']['issues']['same_leader_repeated_title'],2)
        self.assertEqual(Project.objects.count(),2)

    def test_sample_and_wrong_year_not_linked(self):
        self.project(is_demo=True)
        self.project(project_no='other',start_date=date(2024,1,1))
        r=build_audit(True)
        self.assertEqual(r['summary']['linked_awards'],0)

    def test_funding_provenance_and_duplicates(self):
        p=self.project(project_no='23ZDA095')
        paper=ResearchPaper.objects.create(source_key='p1',title='成果',official_url='/info/1030/1.htm',
             funding='国家社科基金重大项目“增强公共服务均衡性和可及性研究”（23ZDA095）')
        ResearchPaper.objects.create(source_key='p2',title='成果',official_url='/info/1030/2.htm',
             funding=paper.funding,duplicate_of=paper)
        grants=candidate_grants()
        self.assertEqual(len(grants),1)
        self.assertEqual(grants[0]['paper_count'],1)
        self.assertEqual(grants[0]['title_variants'],[p.project_name])
        self.assertEqual(build_audit()['funding_candidates'][0]['matching_project_ids'],[p.pk])

    def test_money_anomalies_preserved(self):
        p=self.project(fund_amount=Decimal('10'))
        FundBudget.objects.create(project=p,year=2023,budget_amount=Decimal('5'))
        for _ in range(2):
            FundDetail.objects.create(project=p,year=2023,amount=Decimal('6'),source_type='国家社科',usage_type='业务费')
        r=build_audit(True)
        flags=r['project_review'][0]['flags']
        self.assertIn('possible_duplicate_expense',flags)
        self.assertIn('annual_expense_over_budget',flags)
        self.assertIn('expense_over_project_amount',flags)
        self.assertEqual(FundDetail.objects.count(),2)

    def test_no_unpublished_money_or_dates(self):
        build_audit(True)
        award=ProjectAwardArchive.objects.get(source_key='sdu-17308')
        self.assertIsNone(award.award_year)
        self.assertIsNone(award.award_amount)
        self.assertEqual(award.status_at_announcement,'结题')

    def test_reconciliation_snapshot_gate_and_replay(self):
        from api.management.commands.reconcile_local_projects import reconcile, fingerprint
        from api.project_scope import business_projects, business_funds, business_budgets
        p=self.project(project_no='IMP-2024-000001')
        FundDetail.objects.create(project=p,year=2023,amount=Decimal('6'),source_type='国家社科',usage_type='业务费')
        FundBudget.objects.create(project=p,year=2023,budget_amount=Decimal('8'))
        p.refresh_from_db()
        row={'id':p.pk,'project_no':p.project_no,'fingerprint':fingerprint(p),'expense_count':1,
             'budget_count':1,'expense_by_year':{'2023':'6.00'},'budget_by_year':{'2023':'8.00'}}
        self.assertEqual(reconcile([row],False)['summary']['ready'],1)
        self.assertEqual(business_projects().count(),1)
        wrong={**row,'fingerprint':'different'}
        self.assertEqual(reconcile([wrong],True)['summary']['conflicts'],1)
        self.assertEqual(business_projects().count(),1)
        self.assertEqual(reconcile([row],True)['summary']['quarantined_now'],1)
        self.assertEqual(business_projects().count(),0)
        self.assertEqual(business_funds().count(),0)
        self.assertEqual(business_budgets().count(),0)
        self.assertEqual(Project.objects.count(),1)
        self.assertEqual(FundDetail.objects.count(),1)
        self.assertEqual(FundBudget.objects.count(),1)
        self.assertEqual(reconcile([row],True)['summary']['already_quarantined'],1)

    def test_award_number_and_paper_link(self):
        from api.management.commands.reconcile_local_projects import reconcile_awards
        from api.models import ProjectAwardPaper
        p=ResearchPaper.objects.create(source_key='p1',title='成果',official_url='/info/1030/1.htm',
             funding='国家社科基金重大项目“增强公共服务均衡性和可及性研究”（23ZDA095）')
        build_audit(True)
        reconcile_awards(True); reconcile_awards(True)
        award=ProjectAwardArchive.objects.get(source_key='sdu-15795-01')
        self.assertEqual(award.teacher_id,self.teacher.id)
        self.assertEqual(award.official_no,'23ZDA095')
        self.assertEqual(ProjectAwardPaper.objects.filter(award=award,paper=p).count(),1)
