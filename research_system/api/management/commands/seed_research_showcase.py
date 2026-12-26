"""Populate a NEW, separate showcase SQLite DB; never use an operational DB."""
from datetime import date
from decimal import Decimal
from pathlib import Path
import hashlib

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.contrib.auth.hashers import make_password
from api.models import Dept, User, Project, FundDetail, FundBudget, Achievement, ResearchPaper, ResearchPaperAuthor, TeacherScore

# Original hypothetical projects and outcomes, no attribution to actual faculty or institutions.
TOPICS = {
"公共管理系": [
("老旧小区加装电梯的多方协商成本与社区治理","从邻里协调到持续维护：老旧小区加梯治理的案例比较","社区与基层治理"),
("县域政务热线工单流转与基层行政负担","热线转派规则与基层响应效率的关系","政府改革与行政管理"),
("沿海城市台风预警信息触达与社区应急响应","沿海社区应急预警的分层传播方案","应急与风险治理"),
("县域养老服务设施空间可及性及供需错配","县域养老服务设施布局评估报告","公共服务与社会保障"),
("跨部门政务数据共享中的授权机制与责任配置","公共数据共享授权和责任清单建议","数字治理"),
("社区嵌入式服务设施的运营可持续性","社区嵌入式公共服务的运营机制","公共政策"),
("基层应急值守中的算法辅助与人工决策衔接","基层应急决策辅助工具使用规范研究","应急与风险治理")],
"政治学系": [
("县级人大代表联系群众机制的组织条件","代表联系群众的制度逻辑与地方差异","民主与治理"),
("地方议事协商制度中的参与机制与公共价值","协商议事如何连接居民需求与公共决策","比较政治与制度"),
("近代中国政治思想中的公共性概念演变","公共性概念在近代中国的思想史考察","政治思想与理论"),
("城市基层党组织的跨界资源整合机制","基层组织协同与社区公共事务","政党政治"),
("青年公共参与意愿与社区议题设置","青年公共参与渠道的评估与改进建议","民主与治理"),
("地方公共政策咨询程序与公众意见反馈机制","政策咨询程序与意见回应研究报告","公共政策与智库"),
("地方政治制度创新的经验传播和制度化路径","地方制度创新何以走向常态化","比较政治与制度")],
"国际政治系": [
("东南亚城市群港口合作中的区域协调机制","区域港口合作与跨境政策协调","地缘政治与区域格局"),
("多边开发银行的气候融资标准与成员国参与","多边气候融资治理的制度比较","全球治理与国际组织"),
("东北亚能源供应风险与区域合作制度","东北亚能源安全合作的政策选项","国际安全"),
("欧盟绿色产业政策的跨境协调效应","欧洲绿色产业合作与政策执行","区域国别研究"),
("新兴经济体在国际数字规则制定中的参与机制","数字贸易规则谈判的多边参与研究报告","全球治理与国际组织"),
("大国科技竞争背景下的跨境科研合作韧性","科研合作机制的制度韧性及改进建议","大国关系与战略竞争"),
("亚太基础设施合作中的环境风险治理","亚太基础设施合作的环境治理机制","地缘政治与区域格局")],
"科学社会主义系": [
("城市社区党建引领公共事务协同的组织机制","社区党建与公共事务协同","党的建设与政党治理"),
("共同富裕背景下县域公共服务均衡化机制","县域公共服务与共同富裕","共同富裕与社会发展"),
("社会主义思想史中的劳动与社会公平观念","劳动与公平：社会主义思想的历史考察","马克思主义理论"),
("中国式现代化进程中的基层治理能力建设","基层治理能力建设的实践评估","国家治理与现代化"),
("新就业形态劳动者的社会保障融入机制","新就业群体社会保障融入建议","共同富裕与社会发展"),
("新时代区域协调发展中的制度优势与政策协同","区域协调发展的制度条件研究报告","中国特色社会主义"),
("基层党建引领共建共治共享的长效机制","党建引领基层治理的组织韧性","党的建设与政党治理")]
}
TYPES=["期刊论文","学术著作","期刊论文","研究报告","决策咨询","研究报告","期刊论文"]
TAGS={"期刊论文":"论文","学术著作":"著作","研究报告":"研究报告","决策咨询":"决策咨询"}
LEVELS=["省部级","国家级","省部级","横向","横向","省部级","国家级"]
SOURCES={"国家级":"国家社科","省部级":"省级项目","横向":"政府委托","校级":"校级项目"}

class Command(BaseCommand):
    help="Seed research_showcase.sqlite3 only. All entries are fictional and isolated."
    def handle(self,*args,**opts):
        cfg=settings.DATABASES["default"]
        if cfg["ENGINE"]!="django.db.backends.sqlite3" or Path(str(cfg["NAME"])).name!="research_showcase.sqlite3":
            raise CommandError("Refusing to write: use a new research_showcase.sqlite3 database, never your operational database.")
        if any(m.objects.exists() for m in (User,Project,Achievement,ResearchPaper,FundDetail,FundBudget,TeacherScore)):
            raise CommandError("Showcase DB must be empty. Use a fresh database.")
        with transaction.atomic():
            for di,(name,topics) in enumerate(TOPICS.items()):
                dept,_=Dept.objects.get_or_create(dept_name=name)
                teachers=[]
                for j in range(3):
                    ident=f"S{di+1}{j+1}"
                    teachers.append(User.objects.create(username="showcase_"+ident,real_name="展研"+ "甲乙丙丁"[di]+"一二三"[j],employee_no=ident,
                        role="teacher",title=["教授","副教授","讲师"][j],dept=dept,password=make_password(None)))
                for i,(title,output,direction) in enumerate(topics):
                    year=2020+i
                    teacher=teachers[i%3]
                    amount=Decimal([8,35,18,22,24,16,40][i]+di*2)
                    typ=LEVELS[i]
                    no=f"SHOW-{di+1}-{year}"
                    project=Project.objects.create(project_no=no,project_name=title,leader=teacher,dept=dept,project_type=typ,
                        fund_amount=amount,start_date=date(year,1,1),end_date=date(year,12,31),
                        status="结题" if year<2026 else "在研",actual_progress=100 if year<2026 else 75,
                        subject=name.removesuffix("系"),research_direction=direction,keywords=direction,
                        data_source="showcase_only")
                    # Same project, year and total budget; expenditures never exceed the budget.
                    FundBudget.objects.create(project=project,year=year,budget_amount=amount,data_source="showcase_only")
                    FundDetail.objects.create(project=project,year=year,source_type=SOURCES[typ],usage_type="业务费",amount=amount*Decimal("0.45"),data_source="showcase_only")
                    FundDetail.objects.create(project=project,year=year,source_type=SOURCES[typ],usage_type="劳务费",amount=amount*Decimal("0.35"),data_source="showcase_only")
                    kind=TYPES[i]
                    Achievement.objects.create(title=output,author=teacher,dept=dept,achievement_type=kind,
                        publish_year=year,subject=name.removesuffix("系"),research_direction=direction,keywords=direction,data_source="showcase_only")
                    paper=ResearchPaper.objects.create(source_key=hashlib.sha256(no.encode()).hexdigest(),title=output,
                        authors_raw="["+TAGS[kind]+"]"+teacher.real_name,keywords=direction,publish_year=year,source_flags="showcase_only")
                    ResearchPaperAuthor.objects.create(paper=paper,teacher=teacher,author_order=1,raw_author_name=teacher.real_name,match_method="showcase_only")
                    if year == 2026:
                        award_title = "《"+topics[3][1]+"》获校内优秀科研成果奖"
                        award_teacher=teachers[0]
                        Achievement.objects.create(title=award_title,author=award_teacher,dept=dept,achievement_type="获奖",publish_year=year,subject=name.removesuffix("系"),research_direction=topics[3][2],data_source="showcase_only")
                        award=ResearchPaper.objects.create(source_key=hashlib.sha256((no+"-award").encode()).hexdigest(),title=award_title,authors_raw="[奖项]"+award_teacher.real_name,publish_year=year,keywords=topics[3][2],source_flags="showcase_only")
                        ResearchPaperAuthor.objects.create(paper=award,teacher=award_teacher,author_order=1,raw_author_name=award_teacher.real_name,match_method="showcase_only")
                    for j,t in enumerate(teachers):
                        research=Decimal(60+(i*9+di*7+j*13)%35)
                        teaching=Decimal(70+(i*4+di*6+j*7)%25)
                        service=Decimal(64+(i*6+di*3+j*11)%31)
                        TeacherScore.objects.create(teacher=t,year=year,research_score=research,teaching_score=teaching,service_score=service,
                            comprehensive_score=(research*Decimal(".5")+teaching*Decimal(".3")+service*Decimal(".2")),data_source="showcase_only")
        self.stdout.write("Isolated showcase created: 12 fictional teachers, 28 projects, 32 achievements, 56 expenditure records, 84 scores.")
