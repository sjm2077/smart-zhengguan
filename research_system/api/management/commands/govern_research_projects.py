"""Import public award evidence and produce a local, non-destructive reconciliation audit."""
import json
import re
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from urllib.parse import urljoin

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from api.models import (Project, ProjectAwardArchive, FundBudget, FundDetail,
                        ResearchPaper, User)
from api.research_analysis import archive_directions, geo_mentions

DATA = Path(__file__).resolve().parents[2] / 'data' / 'verified_project_awards.json'
DEMO_SOURCES = {'showcase_only', 'simulation', 'demo', 'generated', 'synthetic'}
# Generic titles are only flags, not proof that a project is fictional.
GENERIC = re.compile(r'^(?:基于.{2,12}的)?[\u4e00-\u9fff]{2,12}(?:的)?(?:对策|评估|路径|机制|实践|治理效能|影响因素|现状与对策)研究$')
GRANT = re.compile(r'(?<![A-Za-z0-9])(?:\d{2}[A-Za-z&@][A-Za-z0-9&@-]{3,22}|[A-Za-z]{2,12}\d[A-Za-z0-9-]{3,25}|\d{8})(?![A-Za-z0-9])')
QUOTED = re.compile(r'“([^”]+)”|《([^》]+)》')

def norm(value):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', value or '')).casefold()

def num(value):
    return norm(value).upper()

def clean_text(value):
    return re.sub(r'\s+', ' ', (value or '').strip())

def serial(value):
    if isinstance(value, Decimal):
        return str(value)
    return value.isoformat() if hasattr(value, 'isoformat') else str(value)

def official_rows():
    rows = json.loads(DATA.read_text(encoding='utf-8'))
    keys = [x['source_key'] for x in rows]
    if len(keys) != len(set(keys)):
        raise CommandError('Duplicate source keys in award catalog')
    return rows

def candidate_grants():
    """Paper acknowledgements are evidence of funding, not proof of PI or university ownership."""
    groups = defaultdict(lambda: {'titles': set(), 'evidence': {}})
    for p in ResearchPaper.objects.exclude(funding='').order_by('id'):
        if 'showcase_only' in p.source_flags or not p.official_url:
            continue
        for clause in re.split(r'[；;\n]', p.funding):
            clause = unicodedata.normalize('NFKC', clause)
            codes = {num(m.group()) for m in GRANT.finditer(clause)}
            if not codes:
                continue
            titles = {a or b for a,b in QUOTED.findall(clause)}
            # Associate title only in an unambiguous single-code, single-title clause.
            for code in codes:
                g=groups[code]
                if len(codes)==len(titles)==1:
                    g['titles'].update(titles)
                root = p.duplicate_of_id or p.id
                g['evidence'].setdefault(root, {'paper_id':root, 'source_key':p.source_key,
                    'paper_title':p.title, 'source_url':urljoin('https://pspa.sdu.edu.cn/',p.official_url),
                    'funding_clause':clause.strip()})
    return [{'official_no':code, 'title_variants':sorted(g['titles']),
             'paper_count':len(g['evidence']), 'evidence':list(g['evidence'].values())}
            for code,g in sorted(groups.items())]

def is_sample(project):
    src = norm(project.data_source)
    return project.is_demo or src in DEMO_SOURCES or src.startswith(('demo_', 'showcase_', 'synthetic_'))

def build_audit(apply=False):
    projects=list(Project.objects.select_related('leader','dept','leader__dept').order_by('id'))
    by_no=defaultdict(list); by_title=defaultdict(list); by_owner_title=defaultdict(list)
    for p in projects:
        if num(p.project_no): by_no[num(p.project_no)].append(p)
        if norm(p.project_name):
            by_title[norm(p.project_name)].append(p)
            by_owner_title[(p.leader_id,norm(p.project_name))].append(p)
    budgets=defaultdict(list); details=defaultdict(list)
    for b in FundBudget.objects.all().order_by('id'): budgets[b.project_id].append(b)
    for f in FundDetail.objects.all().order_by('id'): details[f.project_id].append(f)
    issues=Counter(); project_rows=[]; safe_changes=[]
    matched=set(); awards=[]
    for row in official_rows():
        matches=[]
        if row['official_no']:
            # Exact official number plus exact PI and title; don't adopt conflicting IDs.
            matches=[p for p in by_no[num(row['official_no'])] if norm(p.leader.real_name)==norm(row['leader_name'])
                     and norm(p.project_name)==norm(row['title']) and not is_sample(p)]
        if not matches:
            matches=[p for p in by_title[norm(row['title'])] if norm(p.leader.real_name)==norm(row['leader_name'])
                     and row['award_year'] is not None and p.start_date.year==row['award_year']
                     and not is_sample(p) and (not row['official_no'] or num(p.project_no)==num(row['official_no']))]
        # Reject duplicates and any conflicting official number.
        p=matches[0] if len(matches)==1 and len(by_no[num(matches[0].project_no)])==1 else None
        if p and p.pk in matched: p=None
        if p: matched.add(p.pk)
        old=ProjectAwardArchive.objects.filter(source_key=row['source_key']).first()
        # Retain previously verified manual links when the current source cannot resolve.
        link=p.pk if p else (old.project_id if old else None)
        differences=[]
        if p:
            if row['level'] and p.project_type!=row['level']: differences.append('项目级别与公告不一致')
            if row['award_amount'] is not None and p.fund_amount!=Decimal(row['award_amount']): differences.append('立项资助额与当前项目经费不同，核对合同调整')
            if row['status_at_announcement']=='结题' and p.status!='结题': differences.append('公告已结题，核对台账状态')
            # Only infer a missing direction for a verified project with exactly one matching topic.
            directions=archive_directions(p.dept.dept_name if p.dept else '',p.project_name)
            changes={}
            if not p.research_direction and len(directions)==1: changes['research_direction']=directions[0]
            if p.dept and not p.subject: changes['subject']=p.dept.dept_name.removesuffix('系')
            if changes:
                safe_changes.append({'project_id':p.pk,'before':{k:getattr(p,k) for k in changes},'after':changes})
                if apply: Project.objects.filter(pk=p.pk).update(**changes)
        if apply:
            ProjectAwardArchive.objects.update_or_create(source_key=row['source_key'],
                defaults={**{k:v for k,v in row.items() if k!='source_key'},
                          'official_no':row['official_no'] or (old.official_no if old and old.number_evidence else ''),
                          'project_id':link})
        awards.append({**row,'project_id':link,'matches':[x.pk for x in matches],
                       'review':differences,'match_status':'matched' if p else ('retained_link' if link else 'unlinked')})
    all_grants=candidate_grants()
    for grant in all_grants:
        matching=by_no.get(grant['official_no'],[])
        grant['matching_project_ids']=[p.pk for p in matching]
        grant['match_status']='unique_number_candidate' if len(matching)==1 and not is_sample(matching[0]) else ('ambiguous_or_sample' if matching else 'unmatched')
    for p in projects:
        flags=[]
        if is_sample(p): flags.append('explicit_sample_source')
        elif norm(p.data_source) in ('legacy','existing','import',''): flags.append('source_unverified')
        if not p.project_no.strip(): flags.append('missing_project_no')
        if len(by_no[num(p.project_no)])>1: flags.append('duplicate_project_no')
        if len(by_title[norm(p.project_name)])>1: flags.append('repeated_title')
        if len(by_owner_title[p.leader_id,norm(p.project_name)])>1: flags.append('same_leader_repeated_title')
        if GENERIC.fullmatch(norm(p.project_name)): flags.append('generic_title_review')
        if p.project_type not in dict(Project.TYPE_CHOICES): flags.append('invalid_type')
        if p.status not in dict(Project.STATUS_CHOICES): flags.append('invalid_status')
        if p.leader.role!='teacher': flags.append('leader_not_teacher')
        if not p.dept: flags.append('missing_department')
        elif p.leader.dept_id and p.dept_id!=p.leader.dept_id: flags.append('leader_department_differs')
        if p.end_date<p.start_date: flags.append('invalid_date_range')
        if not 0<=p.actual_progress<=100: flags.append('invalid_progress')
        if p.status=='结题' and p.actual_progress!=100: flags.append('completed_progress_review')
        if p.fund_amount<0: flags.append('negative_award_amount')
        if not p.research_direction: flags.append('missing_direction')
        if not p.subject: flags.append('missing_subject')
        b_rows=budgets[p.pk]; f_rows=details[p.pk]
        # Separate formal entries from explicitly marked examples, and never remove either.
        formal_b=[b for b in b_rows if not b.is_demo and norm(b.data_source) not in DEMO_SOURCES and not norm(b.data_source).startswith(('demo_','showcase_','synthetic_'))]
        formal_f=[f for f in f_rows if not f.is_demo and norm(f.data_source) not in DEMO_SOURCES and not norm(f.data_source).startswith(('demo_','showcase_','synthetic_'))]
        b_by_year=defaultdict(Decimal); f_by_year=defaultdict(Decimal); repeats=Counter()
        for b in formal_b:
            b_by_year[b.year]+=b.budget_amount
            if b.budget_amount<0: flags.append('negative_budget')
            if not p.start_date.year<=b.year<=p.end_date.year: flags.append('budget_outside_project_years')
        for f in formal_f:
            f_by_year[f.year]+=f.amount
            repeats[(f.year,f.source_type,f.usage_type,f.amount)]+=1
            if f.amount<0: flags.append('negative_expense')
            if not p.start_date.year<=f.year<=p.end_date.year: flags.append('expense_outside_project_years')
        if any(v>1 for v in repeats.values()): flags.append('possible_duplicate_expense')
        if any(a>b_by_year[y] for y,a in f_by_year.items() if y in b_by_year): flags.append('annual_expense_over_budget')
        if any(y not in b_by_year for y in f_by_year): flags.append('expense_without_annual_budget')
        if sum(b_by_year.values())>p.fund_amount: flags.append('budget_over_project_amount')
        if sum(f_by_year.values())>p.fund_amount: flags.append('expense_over_project_amount')
        flags=sorted(set(flags)); issues.update(flags)
        project_rows.append({'id':p.pk,'project_no':p.project_no,'title':p.project_name,
          'leader':p.leader.real_name,'dept':p.dept.dept_name if p.dept else '',
          'leader_dept':p.leader.dept.dept_name if p.leader.dept else '',
          'type':p.project_type,'source':p.data_source,'is_demo':p.is_demo,
          'start_date':p.start_date,'end_date':p.end_date,'status':p.status,
          'progress':p.actual_progress,'amount':p.fund_amount,'direction':p.research_direction,
          'subject':p.subject,'keywords':p.keywords,'region':p.region,'country_or_region':p.country_or_region,
          'budget_by_year':dict(b_by_year),'expense_by_year':dict(f_by_year),
          'budget_count':len(b_rows),'expense_count':len(f_rows),'flags':flags})
    return {'mode':'apply' if apply else 'preview','summary':{
        'projects':len(projects),'project_sources':[{'source':k[0],'is_demo':k[1],'count':v} for k,v in Counter((p.data_source,p.is_demo) for p in projects).items()],
        'award_records':len(awards),'linked_awards':sum(a['project_id'] is not None for a in awards),
        'award_amount_known':sum(a['award_amount'] is not None for a in awards),
        'funding_number_candidates':len(all_grants),'safe_project_enrichments':len(safe_changes),
        'issues':dict(issues)},'project_review':project_rows,'official_awards':awards,
        'funding_candidates':all_grants,'safe_changes':safe_changes}

class Command(BaseCommand):
    help='Preview or import verified project awards and audit operational projects, budgets and funding links.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--audit', required=True)

    def handle(self,*args,**opts):
        path=Path(opts['audit'])
        # Do not overwrite databases or other unexpected files.
        if path.suffix.lower()!='.json':
            raise CommandError('Audit filename must end in .json')
        path.parent.mkdir(parents=True,exist_ok=True)
        with transaction.atomic():
            report=build_audit(opts['apply'])
            path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=serial)+'\n',encoding='utf-8')
        self.stdout.write(json.dumps(report['summary'],ensure_ascii=False))
        self.stdout.write('Audit saved: '+str(path))
