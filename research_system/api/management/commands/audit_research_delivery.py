"""Read-only delivery verification, independent of the export/repair commands."""
import json
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Sum
from django.test import RequestFactory

from api import views, real_research_views
from api.models import Project, FundDetail, FundBudget, ProjectAwardArchive
from api.project_scope import SHOWCASE_SOURCE, display_read, formal_projects
from api.year_scope import DISPLAY_YEARS


def money(value):
    return Decimal(str(value or 0)).quantize(Decimal('.01'))


def audit():
    checks = []
    coverage = {}
    factory = RequestFactory()

    def read(view, mode, params=None, scoped=True):
        request = factory.get('/', params or {})
        request.COOKIES['research_project_mode'] = mode
        response = (display_read(view,scope=mode) if scoped else view)(request)
        if response.status_code != 200:
            raise CommandError(f'{view.__name__}: HTTP {response.status_code}')
        return json.loads(response.content)

    def check(mode, scope, name, actual, expected):
        checks.append(dict(mode=mode,scope=scope,check=name,actual=actual,
                           expected=expected,passed=actual==expected))

    for mode in ('formal','showcase'):
        if mode=='showcase':
            projects=Project.objects.filter(is_demo=True,data_source=SHOWCASE_SOURCE)
            if not projects.exists():
                continue
            funds=FundDetail.objects.filter(project__in=projects,is_demo=True,data_source=SHOWCASE_SOURCE)
            budgets=FundBudget.objects.filter(project__in=projects,is_demo=True,data_source=SHOWCASE_SOURCE)
        else:
            projects=formal_projects()
            funds=FundDetail.objects.filter(project__in=projects,is_demo=False).exclude(data_source='legacy_quarantined')
            budgets=FundBudget.objects.filter(project__in=projects,is_demo=False).exclude(data_source='legacy_quarantined')
        coverage[mode]={'projects':projects.count(),'fund_records':funds.count(),'budget_records':budgets.count(),'years':[]}
        read_mode=mode
        for year in ['all',*DISPLAY_YEARS]:
            selected=projects if year=='all' else projects.filter(start_date__year=year)
            params={'year':year}
            count=selected.count()
            check(mode,year,'project_list',read(views.project_list_api,read_mode,params)['total'],count)
            check(mode,year,'project_status',read(views.project_status_pie,read_mode,params)['total'],count)
            check(mode,year,'project_subject_year',read(views.project_subject_year_counts,read_mode,params)['total'],count)
            qparams={'type':'project'}
            if year!='all': qparams['year']=year
            query=read(views.research_query_search_v2,read_mode,qparams)
            check(mode,year,'project_query',query['pagination']['total'],count)
            if year=='all':
                continue
            selected_funds=funds.filter(year=year)
            amount=money(selected_funds.aggregate(v=Sum('amount'))['v'])
            budget=money(budgets.filter(year=year).aggregate(v=Sum('budget_amount'))['v'])
            overview=read(views.fund_overview,read_mode,params)
            gauge=read(views.fund_gauge,read_mode,params)
            bar=read(views.fund_expense_bar,read_mode,params)
            ring=read(views.fund_dept_ring,read_mode,params)
            sankey=read(views.fund_sankey,read_mode,params)
            admin=read(views.admin_resource,read_mode,params)
            source_ids={n['name'] for n in sankey['nodes'] if n['depth']==0}
            subject_ids={n['name'] for n in sankey['nodes'] if n['depth']==1}
            check(mode,year,'fund_records',read(views.fund_details_api,read_mode,params)['total'],selected_funds.count())
            check(mode,year,'fund_overview',money(overview['total_amount']),amount)
            check(mode,year,'fund_source_distribution',sum((money(x['value']) for x in overview['source_totals']),Decimal(0)),amount)
            check(mode,year,'fund_budget',money(gauge['budget_total']),budget)
            check(mode,year,'fund_gauge_actual',money(gauge['actual_total']),amount)
            check(mode,year,'fund_expense_bar',money(sum(bar[k][-1] for k in ('device','business','labor','other'))),amount)
            check(mode,year,'fund_subject_ring',sum((money(x['value']) for x in ring['data']),Decimal(0)),amount)
            for name, ids in [('sankey_source',source_ids),('sankey_subject',subject_ids)]:
                check(mode,year,name,sum((money(x['value']) for x in sankey['links'] if x['source'] in ids),Decimal(0)),amount)
            check(mode,year,'admin_resource_fund',money(sum(admin['input'])),amount)
            check(mode,year,'admin_resource_projects',sum(admin['output']),count)
            coverage[mode]['years'].append(dict(year=year,projects=count,fund_rows=selected_funds.count(),fund_amount=amount,budget=budget))
    # The public archive is deliberately independent from both project modes.
    archive=read(real_research_views.overview,'formal',scoped=False)
    archive_list=read(real_research_views.records,'formal',scoped=False)
    check('archive','all','archive_list',archive_list['total'],archive['canonical_records'])
    check('archive','all','archive_years',sum(x['count'] for x in archive['by_year']),archive['canonical_records'])
    check('archive','all','archive_types',sum(x['count'] for x in archive['by_type']),archive['canonical_records'])
    coverage['archive']={'canonical_records':archive['canonical_records'],'public_project_awards':ProjectAwardArchive.objects.count(),'years':archive['by_year']}
    return {'coverage':coverage,'checks':checks,'passed':sum(x['passed'] for x in checks),
            'failed':sum(not x['passed'] for x in checks)}


class Command(BaseCommand):
    help='Read-only reconciliation of chart totals, ledgers and query counts for both data modes.'
    def add_arguments(self,parser):
        parser.add_argument('--output',default='research_delivery_audit.json')
    def handle(self,*args,**options):
        data=audit()
        out=Path(options['output'])
        out.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
        self.stdout.write(f"Checks passed: {data['passed']}; failed: {data['failed']}; report: {out.resolve()}")
        if data['failed']:
            raise CommandError('Some chart/ledger totals differ; review the failed checks in the report.')
