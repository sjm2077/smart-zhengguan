"""Display public award facts without treating award amounts as expenditure."""
from functools import wraps
import json
from django.http import JsonResponse
from .models import Dept
from .project_scope import business_projects, public_awards_for
from .research_analysis import archive_directions

def department_awards(dept_name):
    """Fallback for pages without a verified operational project in the selected scope."""
    def decorate(view):
        @wraps(view)
        def wrapped(request,*args,**kwargs):
            response=view(request,*args,**kwargs)
            if response.status_code!=200: return response
            dept=Dept.objects.get(dept_name=dept_name)
            year=request.GET.get('year','all')
            awards=list(public_awards_for(dept=dept,year=year))
            scoped=business_projects().filter(dept=dept)
            if year!='all': scoped=scoped.filter(start_date__year=int(year))
            data=json.loads(response.content)
            data['public_award_count']=len(awards)
            if scoped.exists(): return JsonResponse(data)
            cards=data['stat_cards']; meta=data['stat_card_meta']
            def put(key,value,label,unit='',detail='按已收录公开项目档案统计；未知立项年度按公告年度呈现。'):
                cards[key]=value
                meta[key]={'value':value,'label':label,'unit':unit,'detail':detail,'signed':False}
            known=[a.award_amount for a in awards if a.award_amount is not None]
            amount=round(float(sum(known)),2)
            n=len(awards); nat=sum(a.level=='国家级' for a in awards)
            level_known=[a for a in awards if a.level]
            high=sum(a.level in ('国家级','省部级') for a in awards)
            detail=f'{len(known)} / {n} 项公开了获批金额；不等于实收或支出。'
            # Never present missing financial amounts as zero confirmed funding.
            def funds(key):
                if known: put(key,amount,'已公开资助额（万元）','',detail)
                else: put(key,n,'公开项目数','','本范围未披露资助金额；显示项目档案数量。')
            def ratio(key, count, label):
                if level_known: put(key,round(100*count/len(level_known),1),label,'%',f'{count}/{len(level_known)} 项已知级别；仅为收录档案。')
                else: put(key,count,'已知级别项目数')
            def direction_count(label):
                return sum(label in archive_directions(dept_name,a.title) for a in awards)
            if dept_name=='国际政治系':
                put('international_projects',n,'公开项目收录量')
                funds('total_foreign_fund')
                ratio('national_foreign_ratio',nat,'国家级项目占比')
                put('academic_exchange_growth',sum(a.status_at_announcement=='结题' for a in awards),'公告结题项目数')
            elif dept_name=='公共管理系':
                put('gov_projects',n,'公开项目收录量')
                put('horizontal_projects',sum(a.level=='横向' for a in awards),'已收录横向项目数')
                funds('total_fund')
                put('digital_gov_projects',direction_count('数字治理'),'数字治理项目数')
                put('community_growth',direction_count('社区与基层治理'),'社区治理项目数')
                put('emergency_projects',direction_count('应急与风险治理'),'应急治理项目数')
                categories=['国家级','省部级','横向','校级','级别待核']
                data['pie_data']=[{'name':x,'value':sum((a.level or '级别待核')==x for a in awards)} for x in categories]
            else:
                put('project_count',n,'公开项目收录量')
                funds('total_fund')
                if dept_name=='科学社会主义系':
                    ratio('national_ratio',nat,'国家级项目占比')
                    data['bar_values']=[sum(a.level==x for a in awards) for x in data['bar_categories']]
                else:
                    ratio('high_level_ratio',high,'省部级以上占比')
            data['projects_table']=[{'项目名称':a.title,'负责人':a.leader_name,'项目类型':a.level or a.category,
                '级别':a.level or a.category,'进度':'未披露',
                '状态':f'{a.announcement_year}年公告{a.status_at_announcement or "收录"}',
                'source_url':a.source_url} for a in awards[:20]]
            data['public_award_fallback']=True
            return JsonResponse(data)
        return wrapped
    return decorate
