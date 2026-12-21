"""Quarantine the audited legacy cohort without deleting data, and link public awards."""
import hashlib
import json
import re
import unicodedata
from collections import defaultdict, Counter
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from api.models import (Project, FundDetail, FundBudget, Cooperation, ProjectAwardArchive,
                        ProjectAwardPaper, ResearchPaper, User)
from api.project_scope import QUARANTINE_SOURCE
from .govern_research_projects import candidate_grants, norm, DEMO_SOURCES

MANIFEST = Path(__file__).resolve().parents[2] / 'data' / 'local_project_quarantine_manifest.json'

def fingerprint(p):
    data={'id':p.pk,'project_no':p.project_no,'title':p.project_name,'leader':p.leader.real_name,
          'dept':p.dept.dept_name if p.dept else '', 'leader_dept':p.leader.dept.dept_name if p.leader.dept else '',
          'type':p.project_type,'source':p.data_source,'is_demo':p.is_demo,'start_date':p.start_date.isoformat(),
          'end_date':p.end_date.isoformat(),'status':p.status,'progress':p.actual_progress,
          'amount':format(p.fund_amount,'.2f'),'direction':p.research_direction,'subject':p.subject,
          'keywords':p.keywords,'region':p.region,'country_or_region':p.country_or_region}
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def is_formal(row):
    src=norm(row.data_source)
    return not row.is_demo and src not in DEMO_SOURCES and not src.startswith(('demo_','showcase_','synthetic_'))

def annual(rows, field):
    result=defaultdict(Decimal)
    for r in rows:
        if is_formal(r): result[str(r.year)]+=getattr(r,field)
    return dict(result)

def title_key(s):
    # Normalize only punctuation and Unicode width; don't silently replace words.
    return re.sub(r'[^\w\u4e00-\u9fff]', '', unicodedata.normalize('NFKC',s or '')).casefold()

def reconcile_awards(apply):
    grants=candidate_grants()
    by_code={g['official_no']:g for g in grants}
    by_title=defaultdict(set)
    for g in grants:
        for t in g['title_variants']:
            if title_key(t): by_title[title_key(t)].add(g['official_no'])
    rows=[]
    for award in ProjectAwardArchive.objects.order_by('source_key'):
        teachers=list(User.objects.filter(real_name=award.leader_name,role='teacher').values_list('pk',flat=True))
        teacher_id=teachers[0] if len(teachers)==1 else award.teacher_id
        # For a newly established number, require a unique normalized exact title.
        codes=by_title.get(title_key(award.title),set())
        code=award.official_no or (next(iter(codes)) if len(codes)==1 else '')
        grant=by_code.get(code)
        evidence=json.dumps(grant['evidence'],ensure_ascii=False) if grant else ''
        links=[]
        if grant:
            for item in grant['evidence']:
                # Verify current paper association and actual number evidence.
                source=ResearchPaper.objects.filter(source_key=item['source_key']).first()
                if not source or (source.duplicate_of_id or source.pk)!=item['paper_id']: continue
                links.append({'paper_id':item['paper_id'],'source_key':item['source_key'],'evidence_url':item['source_url']})
        if apply:
            if not award.official_no and code and evidence:
                award.official_no=code; award.number_evidence=evidence
            if teacher_id and not award.teacher_id: award.teacher_id=teacher_id
            award.save(update_fields=['official_no','number_evidence','teacher'])
            for link in links:
                ProjectAwardPaper.objects.update_or_create(award=award,paper_id=link['paper_id'],
                    defaults={'source_key':link['source_key'],'evidence_url':link['evidence_url']})
        rows.append({'award':award.source_key,'title':award.title,'official_no':code,
                     'number_from_funding':bool(code and not award.official_no) if not apply else bool(award.number_evidence),
                     'teacher_id':teacher_id,'teacher_candidates':teachers,
                     'paper_links':links,'conflicting_number_candidates':sorted(codes-{code})})
    return rows

def reconcile(manifest, apply=False):
    if len({x['id'] for x in manifest})!=len(manifest): raise CommandError('Duplicate IDs in manifest')
    prepared=[]; already=[]; conflicts=[]
    for row in manifest:
        p=Project.objects.select_for_update().select_related('leader','dept','leader__dept').filter(pk=row['id']).first()
        if not p or p.project_no!=row['project_no']:
            conflicts.append({'id':row['id'],'reason':'missing_or_changed_id'}); continue
        if p.data_source==QUARANTINE_SOURCE and p.is_demo:
            already.append(p.pk); continue
        f=list(FundDetail.objects.filter(project=p)); b=list(FundBudget.objects.filter(project=p))
        co=list(Cooperation.objects.filter(project=p))
        if (fingerprint(p)!=row['fingerprint'] or len(f)!=row['expense_count'] or len(b)!=row['budget_count']
            or annual(f,'amount')!={k:Decimal(v) for k,v in row['expense_by_year'].items()}
            or annual(b,'budget_amount')!={k:Decimal(v) for k,v in row['budget_by_year'].items()}):
            conflicts.append({'id':p.pk,'project_no':p.project_no,'reason':'changed_since_audit'}); continue
        prepared.append((p,f,b,co))
    # Entire cohort is validated before any writes. New non-manifest projects are never modified.
    changes=[{'id':p.pk,'project_no':p.project_no,'source':p.data_source,'is_demo':p.is_demo,
              'children':{k:[{'id':x.pk,'source':x.data_source,'is_demo':x.is_demo} for x in items]
                         for k,items in [('funds',f),('budgets',b),('cooperations',co)]}}
             for p,f,b,co in prepared]
    if apply and not conflicts:
        for p,f,b,co in prepared:
            Project.objects.filter(pk=p.pk).update(data_source=QUARANTINE_SOURCE,is_demo=True)
            for model,items in [(FundDetail,f),(FundBudget,b),(Cooperation,co)]:
                model.objects.filter(pk__in=[x.pk for x in items]).update(data_source=QUARANTINE_SOURCE,is_demo=True)
    awards=reconcile_awards(apply and not conflicts)
    return {'mode':'apply' if apply and not conflicts else 'preview',
        'summary':{'manifest':len(manifest),'ready':len(prepared),'already_quarantined':len(already),
                   'conflicts':len(conflicts),'quarantined_now':len(prepared) if apply and not conflicts else 0,
                   'fund_rows':sum(len(f) for p,f,b,co in prepared),'budget_rows':sum(len(b) for p,f,b,co in prepared),
                   'cooperation_rows':sum(len(co) for p,f,b,co in prepared),
                   'award_count':len(awards),'teacher_matches':sum(bool(x['teacher_id']) for x in awards),
                   'award_number_count':sum(bool(x['official_no']) for x in awards),
                   'award_paper_links':sum(len(x['paper_links']) for x in awards)},
        'conflicts':conflicts,'original_flags':changes,'award_links':awards}

class Command(BaseCommand):
    help='Quarantine exact audited legacy records and link verified awards with papers; preview by default.'
    def add_arguments(self, parser):
        parser.add_argument('--apply',action='store_true')
        parser.add_argument('--audit',required=True)
    def handle(self,*args,**opts):
        path=Path(opts['audit'])
        if path.suffix.lower()!='.json': raise CommandError('Audit filename must end in .json')
        # Prevent accidentally overwriting the original provenance/rollback report on rerun.
        if path.exists(): raise CommandError('Audit path already exists; choose a new filename')
        manifest=json.loads(MANIFEST.read_text(encoding='utf-8'))
        with transaction.atomic():
            report=reconcile(manifest,opts['apply'])
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        self.stdout.write(json.dumps(report['summary'],ensure_ascii=False))
        if report['conflicts']: raise CommandError('Snapshot conflicts: no records were written; send the audit for review.')
