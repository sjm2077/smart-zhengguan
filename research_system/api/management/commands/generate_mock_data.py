import random
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from api.models import (
    Achievement,
    Cooperation,
    Dept,
    FundBudget,
    FundDetail,
    Project,
    RiskWarning,
    TeacherScore,
    User,
)

SOURCE = "demo_seed_v2"
SEED = 20261220

# 题目为完整、可读的模拟课题名称，不通过随机拼词生成。
RESEARCH_CATALOG = {
    "公共管理系": [
        {
            "subject": "行政管理",
            "direction": "基层治理与公共服务",
            "region": "山东省",
            "keywords": "基层治理,公共服务,政府协同",
            "titles": [
                "数字化转型背景下基层政府跨部门协同治理机制研究",
                "人口老龄化背景下城市社区养老服务供给优化研究",
                "县域基本公共服务均等化的实现路径与政策评估",
                "城市更新过程中社区居民参与和利益协调机制研究",
                "公共数据开放对地方政府治理效能的影响研究",
                "基层应急管理体系建设及其运行效能评估",
                "长期护理保险试点中的政府责任与服务供给研究",
                "地方政府购买公共服务的绩效评价与改进机制研究",
            ],
        },
        {
            "subject": "公共政策",
            "direction": "政策执行与政策评估",
            "region": "中国",
            "keywords": "公共政策,政策执行,政策评估",
            "titles": [
                "地方产业政策执行偏差的形成机制与纠正路径研究",
                "公共政策试点的扩散机制及其地方适应性研究",
                "数字政府建设政策的实施效果与影响因素研究",
                "促进高校毕业生就业政策的协同执行机制研究",
                "生态环境治理政策的基层执行与公众响应研究",
                "地方政府政策创新的制度条件与绩效差异研究",
            ],
        },
    ],
    "政治学系": [
        {
            "subject": "政治学理论",
            "direction": "国家治理与政治发展",
            "region": "中国",
            "keywords": "国家治理,制度建设,政治发展",
            "titles": [
                "国家治理现代化进程中的制度协同与治理能力建设研究",
                "全过程人民民主在基层治理中的实践机制研究",
                "基层党组织引领社区治理的组织基础与运行机制研究",
                "地方治理创新的制度逻辑及其可持续性研究",
                "数字技术应用对基层权力运行与监督机制的影响研究",
                "中国式现代化进程中的基层治理结构转型研究",
            ],
        },
        {
            "subject": "科学社会主义",
            "direction": "中国特色社会主义理论与实践",
            "region": "中国",
            "keywords": "中国式现代化,理论创新,社会发展",
            "titles": [
                "中国式现代化进程中共同富裕的制度保障与实践路径研究",
                "新时代社会主要矛盾变化与公共政策调整机制研究",
                "中国特色社会主义制度优势转化为治理效能的实现机制研究",
                "新时代基层社会治理共同体建设的理论与实践研究",
                "中国式现代化与社会政策体系完善研究",
            ],
        },
    ],
    "科学社会主义系": [
        {
            "subject": "科学社会主义",
            "direction": "社会主义理论与社会发展",
            "region": "中国",
            "keywords": "科学社会主义,社会发展,制度建设",
            "titles": [
                "中国式现代化进程中社会建设的重点领域与政策协同研究",
                "新时代中国特色社会主义社会治理理论创新研究",
                "共同富裕目标下公共资源配置的制度机制研究",
                "新时代社会组织参与基层治理的制度环境研究",
                "社会结构变迁背景下公共政策体系的适应性研究",
            ],
        },
    ],
    "国际政治系": [
        {
            "subject": "国际关系",
            "direction": "全球治理与国际关系",
            "region": "全球",
            "keywords": "全球治理,国际组织,国际合作",
            "titles": [
                "全球治理体系变革背景下国际组织参与机制研究",
                "大国关系调整对全球公共产品供给的影响研究",
                "国际气候治理中的国家利益协调与合作机制研究",
                "区域合作机制中的制度建设与政策协调研究",
                "国际发展合作中的多边机制与中国参与研究",
                "全球数字治理规则演进及其国际政治影响研究",
                "国际组织改革议程中的发展中国家代表性研究",
                "亚太区域安全合作的制度基础与运行困境研究",
            ],
        },
        {
            "subject": "国际政治",
            "direction": "国际安全与区域研究",
            "region": "亚太地区",
            "keywords": "国际安全,区域秩序,外交政策",
            "titles": [
                "亚太地区安全秩序演变与区域合作机制研究",
                "国际供应链调整背景下经济安全政策协调研究",
                "新兴技术发展对国际安全治理规则的影响研究",
                "全球公共卫生治理中的国际合作与制度协调研究",
            ],
        },
    ],
}

ACHIEVEMENT_TITLES = {
    "公共管理系": [
        "数字政府建设中的跨部门数据共享：制度障碍与改进路径",
        "社区养老服务可及性的区域差异及其影响因素",
        "地方政府购买公共服务的绩效评价框架研究",
        "基层应急管理中的多主体协同及其运行条件",
        "公共政策执行中的街头官僚行为与组织约束",
        "人口结构变化与城市基本公共服务资源配置",
        "公共数据开放、政府回应与公众满意度",
    ],
    "政治学系": [
        "全过程人民民主的基层实践及其制度条件",
        "基层党组织引领社区治理的组织机制分析",
        "地方治理创新的制度逻辑与实践边界",
        "国家治理现代化视域下基层权力运行机制研究",
        "中国式现代化进程中的社会治理结构转型",
    ],
    "科学社会主义系": [
        "共同富裕目标下公共资源配置的制度逻辑",
        "新时代社会建设理论的实践发展与政策意涵",
        "中国式现代化进程中的社会政策体系完善",
        "中国特色社会主义制度优势与基层治理效能",
    ],
    "国际政治系": [
        "全球数字治理规则演进及其国际政治影响",
        "国际组织改革中的代表性问题与制度协调",
        "区域安全合作机制的制度基础与现实约束",
        "全球气候治理中的国家利益协调机制",
        "国际发展合作的多边制度与政策实践",
    ],
}

EXTERNAL_PARTNERS = {
    "公共管理系": ["山东省社会科学院", "山东省政府研究室", "中国人民大学公共管理学院", "南京大学政府管理学院"],
    "政治学系": ["中国社会科学院政治学研究所", "复旦大学国际关系与公共事务学院", "北京大学政府管理学院"],
    "科学社会主义系": ["中国社会科学院马克思主义研究院", "山东大学马克思主义学院", "北京师范大学马克思主义学院"],
    "国际政治系": ["中国现代国际关系研究院", "中国社会科学院世界经济与政治研究所", "外交学院"],
}

FUND_USAGES = ["业务费", "劳务费", "会议费", "出版费", "设备费", "其他"]
FUND_SOURCES = {
    "国家级": ["国家社科", "教育部"],
    "省部级": ["省级项目", "教育部"],
    "横向": ["横向课题", "政府委托"],
    "校级": ["省级项目", "政府委托"],
}


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def split_amount(total, count, rng):
    """Split a total into positive parts whose sum is exactly total."""
    total = money(total)
    if count <= 1:
        return [total]
    cents = int(total * 100)
    weights = [rng.uniform(0.6, 1.4) for _ in range(count)]
    remaining = cents
    parts = []
    for index in range(count - 1):
        part = int(cents * weights[index] / sum(weights))
        part = max(1, min(part, remaining - (count - index - 1)))
        parts.append(part)
        remaining -= part
    parts.append(remaining)
    return [money(part / 100) for part in parts]


class Command(BaseCommand):
    help = "Generate coherent, clearly marked demo research data for existing real teachers only."

    def add_arguments(self, parser):
        parser.add_argument("--seed", type=int, default=SEED)
        parser.add_argument("--replace-generated", action="store_true",
                            help="Replace only records created by this command (data_source=demo_seed_v2).")
        parser.add_argument("--projects-per-dept-year", type=int, default=2)

    def handle(self, *args, **options):
        rng = random.Random(options["seed"])
        teachers = list(
            User.objects.filter(role="teacher")
            .exclude(employee_no__isnull=True)
            .exclude(employee_no__exact="")
            .select_related("dept")
            .order_by("employee_no")
        )
        if len(teachers) != 82:
            raise CommandError(
                f"Expected 82 real teachers with employee_no, found {len(teachers)}. "
                "No data was changed. Verify the HR-to-research identity mapping first."
            )

        departments = {dept.dept_name: dept for dept in Dept.objects.all()}
        missing = sorted({t.dept.dept_name for t in teachers if t.dept_id and t.dept.dept_name not in RESEARCH_CATALOG})
        if missing:
            raise CommandError(f"Research catalog missing departments: {', '.join(missing)}")
        missing_departments = sorted(set(RESEARCH_CATALOG) - set(departments))
        if missing_departments:
            raise CommandError(
                f"Required departments missing from the database: {', '.join(missing_departments)}. "
                "This command will not create or replace departments."
            )

        if options["projects_per_dept_year"] < 1 or options["projects_per_dept_year"] > 8:
            raise CommandError("--projects-per-dept-year must be between 1 and 8.")

        self.stdout.write(f"Found {len(teachers)} existing real teachers.")
        self.stdout.write("This command will not create/delete users or departments.")
        if options["replace_generated"]:
            self.stdout.write(f"Only rows tagged is_demo=True and data_source={SOURCE!r} will be replaced.")

        with transaction.atomic():
            if options["replace_generated"]:
                # Deleting generated projects cascades only through their own funds, budgets,
                # warnings and cooperation rows. Existing/legacy projects remain untouched.
                Project.objects.filter(is_demo=True, data_source=SOURCE).delete()
                Achievement.objects.filter(is_demo=True, data_source=SOURCE).delete()
                TeacherScore.objects.filter(is_demo=True, data_source=SOURCE).delete()

            created_projects = []
            project_counter = 0
            current_date = date.today()

            for dept_name, dept in departments.items():
                eligible = [teacher for teacher in teachers if teacher.dept_id == dept.id]
                if not eligible or dept_name not in RESEARCH_CATALOG:
                    continue
                catalog = RESEARCH_CATALOG[dept_name]
                for year in range(2022, 2027):
                    used_titles = set()
                    for _ in range(options["projects_per_dept_year"]):
                        leader = rng.choice(eligible)
                        profile = rng.choice(catalog)
                        available_titles = [item for item in profile["titles"] if item not in used_titles]
                        if not available_titles:
                            available_titles = profile["titles"]
                        title = rng.choice(available_titles)
                        used_titles.add(title)
                        start_year = year
                        start_month = rng.randint(1, 12)
                        start_day = rng.randint(1, 26)
                        start_date = date(start_year, start_month, start_day)
                        duration = rng.choice([2, 2, 3, 3, 4])
                        end_year = start_year + duration
                        end_month = rng.randint(1, 12)
                        end_day = rng.randint(1, 26)
                        end_date = date(end_year, end_month, end_day)

                        if end_date < current_date:
                            status, progress = "结题", 100
                        elif start_date > current_date:
                            status, progress = "立项", 0
                        else:
                            status = "在研"
                            elapsed = max(0, (current_date - start_date).days)
                            total = max(1, (end_date - start_date).days)
                            expected = min(95, int(elapsed * 100 / total))
                            progress = max(5, min(95, expected + rng.randint(-8, 8)))

                        project_type = rng.choices(
                            ["国家级", "省部级", "横向", "校级"],
                            weights=[8, 32, 25, 35],
                            k=1,
                        )[0]
                        fund_range = {
                            "国家级": (40, 120),
                            "省部级": (15, 60),
                            "横向": (20, 100),
                            "校级": (3, 15),
                        }[project_type]
                        total_fund = money(rng.uniform(*fund_range))
                        project_counter += 1
                        project = Project.objects.create(
                            project_no=f"DEMO{year}{dept.id:02d}{project_counter:04d}",
                            is_demo=True,
                            data_source=SOURCE,
                            project_name=title,
                            leader=leader,
                            dept=dept,
                            project_type=project_type,
                            fund_amount=total_fund,
                            start_date=start_date,
                            end_date=end_date,
                            status=status,
                            actual_progress=progress,
                            subject=profile["subject"],
                            research_direction=profile["direction"],
                            region=profile["region"],
                            keywords=profile["keywords"],
                        )
                        created_projects.append(project)

                        active_years = list(range(start_year, min(end_year, 2026) + 1))
                        annual_amounts = split_amount(total_fund, len(active_years), rng)
                        for fund_year, annual_amount in zip(active_years, annual_amounts):
                            FundBudget.objects.create(
                                project=project,
                                year=fund_year,
                                budget_amount=annual_amount,
                                is_demo=True,
                                data_source=SOURCE,
                            )
                            # Detail rows sum to the annual budget exactly.
                            usages = rng.sample(FUND_USAGES, k=3)
                            details = split_amount(annual_amount, len(usages), rng)
                            source_type = rng.choice(FUND_SOURCES[project_type])
                            for usage, amount in zip(usages, details):
                                FundDetail.objects.create(
                                    project=project,
                                    source_type=source_type,
                                    amount=amount,
                                    year=fund_year,
                                    usage_type=usage,
                                    is_demo=True,
                                    data_source=SOURCE,
                                )

                        if status == "在研" and progress < 35:
                            RiskWarning.objects.create(
                                project=project,
                                warning_date=current_date,
                                risk_level="高" if progress < 20 else "中",
                                reason="项目阶段进度低于同周期预期，需核实任务安排与阶段成果。",
                                suggested_action="建议负责人提交阶段进展说明，并由科研管理人员核对里程碑计划。",
                                is_resolved=False,
                            )

                        collaborators = [t for t in eligible if t.pk != leader.pk]
                        if collaborators and rng.random() < 0.62:
                            partner = rng.choice(collaborators)
                            Cooperation.objects.create(
                                source=leader.real_name,
                                target=partner.real_name,
                                project=project,
                                coop_count=rng.randint(1, 3),
                                is_demo=True,
                                data_source=SOURCE,
                            )
                        elif rng.random() < 0.38:
                            partner_name = rng.choice(EXTERNAL_PARTNERS[dept_name])
                            Cooperation.objects.create(
                                source=leader.real_name,
                                target=partner_name,
                                project=project,
                                coop_count=rng.randint(1, 3),
                                is_demo=True,
                                data_source=SOURCE,
                            )

            # Demo achievements are labelled internally and do not claim to be verified publications.
            achievement_count = 0
            for teacher in teachers:
                dept_name = teacher.dept.dept_name if teacher.dept_id else ""
                titles = ACHIEVEMENT_TITLES.get(dept_name)
                if not titles:
                    continue
                for year in range(2022, 2027):
                    item_count = rng.choices([0, 1, 2], weights=[15, 65, 20], k=1)[0]
                    for title in rng.sample(titles, k=min(item_count, len(titles))):
                        achievement_type = rng.choices(
                            ["期刊论文", "学术著作", "研究报告", "决策咨询", "获奖"],
                            weights=[68, 8, 12, 8, 4],
                            k=1,
                        )[0]
                        if achievement_type == "期刊论文":
                            level = rng.choices(["CSSCI", "SSCI", "核心期刊"], [65, 10, 25], k=1)[0]
                            citations = rng.choices([0, 1, 2, 3, 5, 8, 12, 20], [20, 20, 18, 15, 12, 8, 5, 2], k=1)[0]
                        elif achievement_type == "学术著作":
                            level, citations = "国家级出版社", 0
                        elif achievement_type == "决策咨询":
                            level, citations = "决策咨询报告", 0
                        elif achievement_type == "获奖":
                            level, citations = rng.choice(["省部级", "校级"]), 0
                        else:
                            level, citations = "", 0

                        profile = rng.choice(RESEARCH_CATALOG[dept_name])
                        Achievement.objects.create(
                            title=title,
                            is_demo=True,
                            data_source=SOURCE,
                            author=teacher,
                            dept=teacher.dept,
                            achievement_type=achievement_type,
                            level=level,
                            publish_year=year,
                            citation_count=citations,
                            is_international=(dept_name == "国际政治系" and rng.random() < 0.3),
                            subject=profile["subject"],
                            research_direction=profile["direction"],
                            region=profile["region"],
                            keywords=profile["keywords"],
                        )
                        achievement_count += 1

            # Scores are explicitly demo indicators, not formal personnel assessments.
            score_count = 0
            skipped_existing_scores = 0
            for teacher in teachers:
                for year in range(2022, 2027):
                    # Never overwrite an existing score row whose provenance is unknown or formal.
                    if TeacherScore.objects.filter(teacher=teacher, year=year).exists():
                        skipped_existing_scores += 1
                        continue
                    career_adjustment = {"教授": 5, "副教授": 2, "讲师": -2}.get(teacher.title, 0)
                    base = max(60, min(94, 76 + (year - 2022) * 1.2 + career_adjustment + rng.gauss(0, 4)))
                    research = round(max(55, min(98, base + rng.gauss(0, 3))), 2)
                    teaching = round(max(55, min(98, base + rng.gauss(0, 4))), 2)
                    service = round(max(55, min(98, base + rng.gauss(0, 5))), 2)
                    comprehensive = round(research * 0.5 + teaching * 0.3 + service * 0.2, 2)
                    TeacherScore.objects.update_or_create(
                        teacher=teacher,
                        year=year,
                        data_source=SOURCE,
                        defaults={
                            "research_score": research,
                            "teaching_score": teaching,
                            "service_score": service,
                            "comprehensive_score": comprehensive,
                            "is_demo": True,
                        },
                    )
                    score_count += 1

        self.stdout.write(self.style.SUCCESS(
            f"Generated {len(created_projects)} projects, {achievement_count} achievements, "
            f"{score_count} demo score rows for {len(teachers)} existing teachers; "
            f"skipped {skipped_existing_scores} existing teacher-year score rows."
        ))
        self.stdout.write("No user, department, or untagged business row was deleted.")
