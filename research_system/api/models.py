from django.db import models
from pathlib import Path

# Create your models here.

class Dept(models.Model):
    dept_name = models.CharField(max_length=50, verbose_name="系别名称")

    class Meta:
        db_table = 'api_dept'

class User(models.Model):
    ROLE_CHOICES = [('admin', '管理员'), ('teacher', '教师'), ('showcase', '展示负责人')]
    username = models.CharField(max_length=50, unique=True)
    password = models.CharField(max_length=255)  # 实际开发应加密
    real_name = models.CharField(max_length=50)
    # 跨系统统一教师标识；待人事工号表到位后映射。
    employee_no = models.CharField(max_length=32, null=True, blank=True, db_index=True,unique=True,verbose_name="统一教师工号")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    title = models.CharField(max_length=50, blank=True)
    dept = models.ForeignKey(Dept, on_delete=models.SET_NULL, null=True)

class Project(models.Model):
    TYPE_CHOICES = [('国家级','国家级'),('省部级','省部级'),('横向','横向'),('校级','校级')]
    STATUS_CHOICES = [('在研','在研'),('结题','结题'),('立项','立项'),('审核中','审核中')]
    project_no = models.CharField(max_length=50)
    # 内部数据治理字段，不在正常业务页面展示。
    is_demo = models.BooleanField(default=False, db_index=True, verbose_name="是否为演示数据")
    data_source = models.CharField(max_length=50, default="legacy", db_index=True, verbose_name="数据来源")
    project_name = models.CharField(max_length=200)
    leader = models.ForeignKey(User, on_delete=models.CASCADE, related_name='projects')
    dept = models.ForeignKey(Dept, on_delete=models.SET_NULL, null=True)
    project_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    fund_amount = models.DecimalField(max_digits=10, decimal_places=2)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    actual_progress = models.IntegerField(default=0)
    subject = models.CharField(max_length=50, blank=True, null=True, verbose_name="学科分类")

    research_direction = models.CharField(max_length=100, blank=True, null=True, verbose_name="研究方向")
    region = models.CharField(max_length=50, blank=True, null=True, verbose_name="研究区域")
    country_or_region = models.CharField(max_length=100, blank=True, null=True, verbose_name="国家或地区")
    keywords = models.CharField(max_length=500, blank=True, null=True, verbose_name="分析关键词")


class FundDetail(models.Model):
    SOURCE_CHOICES = [('国家社科','国家社科'),('教育部','教育部'),('省级项目','省级项目'),('横向课题','横向课题'),('政府委托','政府委托'),('校级项目','校级项目')]
    USAGE_CHOICES = [('设备费','设备费'),('业务费','业务费'),('劳务费','劳务费'),('会议费','会议费'),('出版费','出版费'),('其他','其他')]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='funds')
    source_type = models.CharField(max_length=20, choices=SOURCE_CHOICES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    year = models.IntegerField()
    usage_type = models.CharField(max_length=20, choices=USAGE_CHOICES)
    is_demo = models.BooleanField(default=False, db_index=True, verbose_name="是否为演示数据")
    data_source = models.CharField(max_length=50, default="legacy", db_index=True, verbose_name="数据来源")


class FundBudget(models.Model):
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='budgets'
    )
    year = models.IntegerField()
    budget_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    # 是否为演示预算
    is_demo = models.BooleanField(
        default=False
    )

    # 数据来源：
    # manual = 人工/真实预算
    # DEMO_BUDGET_V1 = 系统演示预算
    data_source = models.CharField(
        max_length=50,
        default='manual'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['project', 'year'],
                name='unique_project_year_budget'
            )
        ]
        ordering = [
            'year',
            'project_id'
        ]

    def __str__(self):
        source_label = (
            '演示'
            if self.is_demo
            else '正式'
        )

        return (
            f'{self.project.project_name} - '
            f'{self.year}年度预算'
            f'（{source_label}）'
        )
    def __str__(self):
        return f'{self.project.project_name} - {self.year}年度预算'

class Achievement(models.Model):
    TYPE_CHOICES = [('期刊论文','期刊论文'),('学术著作','学术著作'),('研究报告','研究报告'),('专利','专利'),('获奖','获奖'),('决策咨询','决策咨询')]
    title = models.CharField(max_length=200)
    # 内部数据治理字段，不在正常业务页面展示。
    is_demo = models.BooleanField(default=False, db_index=True, verbose_name="是否为演示数据")
    data_source = models.CharField(max_length=50, default="legacy", db_index=True, verbose_name="数据来源")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='achievements')
    dept = models.ForeignKey(Dept, on_delete=models.SET_NULL, null=True)
    achievement_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    level = models.CharField(max_length=50, blank=True)
    publish_year = models.IntegerField()
    citation_count = models.IntegerField(default=0)
    is_international = models.BooleanField(default=False)
    subject = models.CharField(max_length=50, blank=True, null=True, verbose_name="学科分类")

    research_direction = models.CharField(max_length=100, blank=True, null=True, verbose_name="研究方向")
    region = models.CharField(max_length=50, blank=True, null=True, verbose_name="研究区域")
    country_or_region = models.CharField(max_length=100, blank=True, null=True, verbose_name="国家或地区")
    keywords = models.CharField(max_length=500, blank=True, null=True, verbose_name="分析关键词")


class TeacherScore(models.Model):
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='scores')
    year = models.IntegerField()
    research_score = models.DecimalField(max_digits=5, decimal_places=2)
    teaching_score = models.DecimalField(max_digits=5, decimal_places=2)
    service_score = models.DecimalField(max_digits=5, decimal_places=2)
    comprehensive_score = models.DecimalField(max_digits=5, decimal_places=2)
    
    # 是否为演示数据：原有记录默认不是演示数据
    is_demo = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="是否为演示数据"
    )

    # 数据来源：原有记录默认为 existing
    data_source = models.CharField(
        max_length=50,
        default="existing",
        db_index=True,
        verbose_name="数据来源"
    )


class Cooperation(models.Model):
    source = models.CharField(max_length=100)   # 可为教师名或外部机构名
    target = models.CharField(max_length=100)
    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    coop_count = models.IntegerField(default=1)
    
    # 是否为演示数据：原有记录默认不是演示数据
    is_demo = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="是否为演示数据"
    )

    # 数据来源：原有记录默认为 existing
    data_source = models.CharField(
        max_length=50,
        default="existing",
        db_index=True,
        verbose_name="数据来源"
    )


class DeptResource(models.Model):
    dept = models.ForeignKey(Dept, on_delete=models.CASCADE)
    year = models.IntegerField()
    input_amount = models.DecimalField(max_digits=10, decimal_places=2)
    output_amount = models.DecimalField(max_digits=10, decimal_places=2)
    lab_count = models.IntegerField(default=0)

class RiskWarning(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    warning_date = models.DateField()
    risk_level = models.CharField(max_length=10, choices=[('低','低'),('中','中'),('高','高')])
    reason = models.CharField(max_length=255)
    suggested_action = models.TextField()
    is_resolved = models.BooleanField(default=False)
class ResearchPaper(models.Model):
    """科研论文资料"""

    source_key = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        verbose_name="来源记录键"
    )

    title = models.CharField(
        max_length=500,
        verbose_name="论文标题"
    )

    authors_raw = models.TextField(blank=True, default="")
    authors = models.ManyToManyField(
        User, through="ResearchPaperAuthor",
        related_name="research_papers", blank=True
    )
    journal = models.CharField(max_length=300, blank=True, default="")
    publish_date = models.CharField(max_length=100, blank=True, default="")

    publish_year = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        db_index=True
    )

    abstract = models.TextField(blank=True, default="")
    keywords = models.TextField(blank=True, default="")
    funding = models.TextField(blank=True, default="")

    doi = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True
    )

    cnki_url = models.TextField(blank=True, default="")
    official_url = models.TextField(blank=True, default="")
    source_flags = models.CharField(max_length=255, blank=True, default="")
    source_line = models.CharField(max_length=100, blank=True, default="")

    imported_at = models.DateTimeField(auto_now=True)

    # Preserve the imported source row; confirmed duplicate points to a root.
    duplicate_of = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True,
        related_name="duplicate_records"
    )
    duplicate_evidence = models.TextField(blank=True, default="")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(id=models.F("duplicate_of")),
                name="paper_not_own_duplicate"
            )
        ]
        ordering = ["-publish_year", "title"]
        verbose_name = "科研论文"
        verbose_name_plural = "科研论文"

        indexes = [
            models.Index(
                fields=["publish_year", "journal"],
                name="paper_year_journal_idx"
            )
        ]

    def __str__(self):
        return self.title


class TeacherEducation(models.Model):
    """教师教育背景"""

    MATCH_STATUS_CHOICES = [
        ("matched", "已匹配"),
        ("unmatched", "未匹配"),
        ("ambiguous", "同名待核"),
    ]

    source_key = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        verbose_name="来源记录键"
    )

    teacher_name_raw = models.CharField(
        max_length=150,
        db_index=True,
        verbose_name="教师原始姓名"
    )

    degree_stage = models.CharField(
        max_length=50,
        blank=True,
        default="",
        verbose_name="学历阶段"
    )

    institution_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name="学校/机构"
    )

    longitude = models.DecimalField(
        max_digits=10,
        decimal_places=6,
        null=True,
        blank=True
    )

    latitude = models.DecimalField(
        max_digits=10,
        decimal_places=6,
        null=True,
        blank=True
    )

    source_file = models.CharField(
        max_length=255,
        blank=True,
        default=""
    )

    source_note = models.TextField(blank=True, default="")

    match_status = models.CharField(
        max_length=12,
        choices=MATCH_STATUS_CHOICES,
        default="unmatched",
        db_index=True
    )

    imported_at = models.DateTimeField(auto_now=True)

    teacher = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="education_records"
    )

    class Meta:
        ordering = [
            "teacher_name_raw",
            "degree_stage",
            "institution_name"
        ]

        verbose_name = "教师教育背景"
        verbose_name_plural = "教师教育背景"

        indexes = [
            models.Index(
                fields=["match_status", "teacher_name_raw"],
                name="edu_match_name_idx"
            )
        ]

    def __str__(self):
        return (
            f"{self.teacher_name_raw} - "
            f"{self.degree_stage} - "
            f"{self.institution_name}"
        )


class ResearchPaperAuthor(models.Model):
    """Paper-to-teacher association; an exact name is not identity proof."""
    paper = models.ForeignKey(ResearchPaper, on_delete=models.CASCADE,
                              related_name="author_links")
    teacher = models.ForeignKey(User, on_delete=models.CASCADE,
                                related_name="paper_author_links")
    raw_author_name = models.TextField()
    author_order = models.PositiveIntegerField()
    match_method = models.CharField(max_length=32)
    evidence = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["paper_id", "author_order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["paper", "teacher"],
                                    name="uniq_researchpaper_teacher")
        ]


class ProjectAwardArchive(models.Model):
    """Public funding announcement facts; never substitute for an executed contract."""
    source_key = models.CharField(max_length=64, unique=True)
    title = models.CharField(max_length=500)
    leader_name = models.CharField(max_length=100)
    official_no = models.CharField(max_length=100, blank=True, default='', db_index=True)
    category = models.CharField(max_length=200)
    level = models.CharField(max_length=20, blank=True, default='')
    award_year = models.PositiveSmallIntegerField(null=True, blank=True, db_index=True)
    announcement_year = models.PositiveSmallIntegerField()
    award_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    status_at_announcement = models.CharField(max_length=20, blank=True, default='')
    source_url = models.URLField(max_length=500)
    # A source can be recorded even when the operational project lacks required dates.
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='award_evidence')
    teacher = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='public_project_awards')
    number_evidence = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-announcement_year', 'source_key']


class ProjectAwardPaper(models.Model):
    """A paper acknowledges an award number, not necessarily author ownership."""
    award = models.ForeignKey(ProjectAwardArchive, on_delete=models.CASCADE, related_name='paper_links')
    paper = models.ForeignKey(ResearchPaper, on_delete=models.CASCADE, related_name='award_links')
    source_key = models.CharField(max_length=64)
    evidence_url = models.URLField(max_length=500)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['award','paper'], name='unique_award_paper_link')]
