"""Create a read-only fictional project/fund cohort, never change archived records."""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.contrib.auth.hashers import make_password
from api.models import Dept, User, Project, FundBudget, FundDetail, Cooperation
from api.project_scope import SHOWCASE_SOURCE
from .seed_research_showcase import TOPICS

EXTRAS = {
'行政管理': [
'县级行政审批事项下放后的部门协同与责任边界','乡镇综合行政执法改革中的人员配置与案件移交',
'跨层级政策执行中的基层裁量权及其规范','公共部门绩效反馈机制与干部工作负担的关系',
'一网通办改革中线下窗口的功能转型与服务质量','县域政务服务中心组织重构与办事流程优化','行政检查统筹改革对基层营商环境的影响'],
'公共政策': [
'城市公共交通票价补贴的公平性及财政可持续性','县域产业扶持政策的执行偏差与企业响应',
'农村生活污水治理项目的政策工具组合与运维困境','灵活就业人员职业伤害保障政策的实施评价',
'低碳社区试点政策对居民绿色出行选择的影响','基层公共卫生服务购买机制与监管成本','青年就业扶持政策的受益群体识别与精准匹配'],
'社会保障': [
'跨地区就业人员社会保险关系接续的制度障碍','失能老年人长期照护需求评估与服务供给匹配',
'城乡居民基本养老保险待遇差异及其调节机制','新就业形态劳动者工伤保障的制度衔接',
'县域儿童福利服务的转介机制与家庭支持网络','多层次医疗保障中的困难群体费用负担研究','社区居家养老服务券制度的执行效果与改进路径']
}
ADDITIONAL={
 "公共管理系":[(2022,"城市社区议事协商中的代表性与议题形成机制","社区与基层治理"),(2024,"基层政务平台重复填报负担的评估与数据共享治理","数字治理"),(2025,"县域公共服务采购中的合同绩效与监管机制","公共政策"),(2026,"极端降雨情景下城市社区避险设施布局与联动响应","应急与风险治理")],
 "政治学系":[(2021,"近代中国地方自治思想的制度实践及历史变迁","政治思想与理论"),(2024,"地方议事规则中的意见汇集与政策回应机制","民主与治理"),(2026,"基层政党组织联系新就业群体的制度路径","政党政治")],
 "国际政治系":[(2023,"东盟跨境电商治理规则的协调机制与国内执行","全球治理与国际组织"),(2025,"东北亚供应链重组中的中小经济体政策选择","地缘政治与区域格局"),(2026,"南亚沿海城市气候适应合作的多边治理机制","区域国别研究")],
 "科学社会主义系":[(2022,"社会主义发展理论中的社会再生产问题及其当代意义","马克思主义理论"),(2025,"中国式现代化视域下区域公共服务协同机制","国家治理与现代化")]
}
DIRECTIONS={'行政管理':'政府改革与行政管理','公共政策':'公共政策','社会保障':'公共服务与社会保障'}
BASE={'公共管理系':'公共管理','政治学系':'政治学理论','国际政治系':'国际关系','科学社会主义系':'科学社会主义'}
REGIONS=['东南亚','欧洲','东北亚','欧洲','全球','北美','亚太']
COUNTRIES=['印度尼西亚','德国','日本','法国','巴西','美国','澳大利亚']
class Command(BaseCommand):
    help='Create an isolated presentation cohort (fictional teams, original topics, matched budgets/expenses).'
    @transaction.atomic
    def handle(self,*args,**opts):
        defaults={'is_demo':True,'data_source':SHOWCASE_SOURCE}
        groups=[(d,BASE[d],[(t[0],t[2]) for t in topics]) for d,topics in TOPICS.items()]
        groups += [('公共管理系',s,[(t,DIRECTIONS[s]) for t in topics]) for s,topics in EXTRAS.items()]
        for gi,(dept_name,subject,topics) in enumerate(groups):
            dept=Dept.objects.get(dept_name=dept_name)
            leads=[]
            for j in range(3):
                username=f'project_showcase_v2_{gi+1}_{j+1}'
                lead,_=User.objects.get_or_create(username=username,defaults={'real_name':f'研展{gi+1:02d}-{j+1:02d}','role':'showcase','title':'项目负责人','dept':dept,'password':make_password(None)})
                if lead.role!='showcase': raise CommandError('Showcase identity collision')
                leads.append(lead)
            for i,(year,title,direction) in enumerate([(2020+i,t,d) for i,(t,d) in enumerate(topics)]+(ADDITIONAL.get(dept_name,[]) if gi<4 else [])):
                no=f'CASE-{gi+1:02d}-{year}-{i+1:02d}'
                if Project.objects.filter(project_no=no).exclude(data_source=SHOWCASE_SOURCE,is_demo=True).exists(): raise CommandError('Project number collision')
                typ=['国家级','省部级','横向','校级'][(gi+i)%4]
                source={'国家级':'国家社科','省部级':'省级项目','横向':('政府委托' if gi%2 else '横向课题'),'校级':'校级项目'}[typ]
                # One/two/three-year cycles, positive spending below the corresponding budget.
                span=1+(i+gi)%3
                end=year+span-1
                amount=Decimal({'国家级':40,'省部级':18,'横向':27,'校级':8}[typ]+(gi*5+i*3)%15)
                progress=100 if end<2026 else min(92,35+((gi*13+i*7)%56))
                status='结题' if end<2026 else ('立项' if year==2026 and progress<45 else '在研')
                if status=='立项': progress=15
                project,_=Project.objects.update_or_create(project_no=no,defaults={**defaults,'project_name':title,'leader':leads[0 if (i+gi)%5<2 else (i+gi)%3],'dept':dept,'project_type':typ,'fund_amount':amount,'start_date':date(year,1+(gi%3),1),'end_date':date(end,12,31),'status':status,'actual_progress':progress,'subject':subject,'research_direction':direction,'keywords':direction,'region':REGIONS[year-2020] if gi==2 else None,'country_or_region':COUNTRIES[year-2020] if gi==2 else None})
                # Do not overwrite non-showcase child data even if an operator manually attached it.
                for model in (FundBudget,FundDetail,Cooperation):
                    if model.objects.filter(project=project).exclude(**defaults).exists(): raise CommandError('Non-showcase child collision')
                    model.objects.filter(project=project,**defaults).delete()
                remaining=amount
                for k in range(span):
                    y=year+k
                    budget=(amount/Decimal(span)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP) if k<span-1 else remaining
                    remaining-=budget
                    FundBudget.objects.create(project=project,year=y,budget_amount=budget,**defaults)
                    if y>2026: continue
                    rate=Decimal(76+(gi*7+i*3+k*5)%20)/100 if y<2026 else Decimal(52+(gi*5+i*7+k*3)%37)/100
                    spend=(budget*rate).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
                    split=[('设备费',Decimal('.20')),('业务费',Decimal('.46')),('劳务费',Decimal('.34'))]
                    left=spend
                    for n,(usage,fraction) in enumerate(split):
                        value=(spend*fraction).quantize(Decimal('.01'),rounding=ROUND_HALF_UP) if n<2 else left
                        left-=value
                        FundDetail.objects.create(project=project,year=y,amount=value,source_type=source,usage_type=usage,**defaults)
                Cooperation.objects.create(project=project,source=project.leader.real_name,target=f'协作研究组{(gi+1)%7+1:02d}',coop_count=1+i%3,**defaults)
        self.stdout.write(f'展示项目 {Project.objects.filter(**defaults).count()}；经费明细 {FundDetail.objects.filter(**defaults).count()}；预算 {FundBudget.objects.filter(**defaults).count()}')
