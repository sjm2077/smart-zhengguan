class ResearchPaper(models.Model):
    """科研论文原始资料；保留来源字段，不强行推断作者与教师关系。"""
    source_key = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="来源记录键")
    title = models.CharField(max_length=500, verbose_name="论文标题")
    authors_raw = models.TextField(blank=True, default="", verbose_name="作者原始文本")
    journal = models.CharField(max_length=300, blank=True, default="", verbose_name="期刊/出版物")
    publish_date = models.CharField(max_length=100, blank=True, default="", verbose_name="发表日期原文")
    publish_year = models.PositiveSmallIntegerField(null=True, blank=True, db_index=True, verbose_name="发表年份")
    abstract = models.TextField(blank=True, default="", verbose_name="摘要")
    keywords = models.TextField(blank=True, default="", verbose_name="关键词")
    funding = models.TextField(blank=True, default="", verbose_name="基金项目")
    doi = models.CharField(max_length=255, blank=True, default="", db_index=True, verbose_name="DOI")
    cnki_url = models.TextField(blank=True, default="", verbose_name="知网链接")
    official_url = models.TextField(blank=True, default="", verbose_name="官网链接")
    source_flags = models.CharField(max_length=255, blank=True, default="", verbose_name="来源标记")
    source_line = models.CharField(max_length=100, blank=True, default="", verbose_name="原始行号")
    imported_at = models.DateTimeField(auto_now=True, verbose_name="最近导入时间")

    class Meta:
        ordering = ["-publish_year", "title"]
        indexes = [
            models.Index(fields=["publish_year", "journal"], name="paper_year_journal_idx"),
        ]
        verbose_name = "科研论文"
        verbose_name_plural = "科研论文"

    def __str__(self):
        return f"{self.title} ({self.publish_year or '年份待核'})"


class TeacherEducation(models.Model):
    """教师教育经历；未能唯一匹配教师时保留原始姓名和待核状态。"""
    MATCH_CHOICES = [
        ("matched", "已匹配"),
        ("unmatched", "未匹配"),
        ("ambiguous", "同名待核"),
    ]
    source_key = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="来源记录键")
    teacher = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="education_records", verbose_name="关联教师"
    )
    teacher_name_raw = models.CharField(max_length=150, db_index=True, verbose_name="教师原始姓名")
    degree_stage = models.CharField(max_length=50, blank=True, default="", verbose_name="学历阶段")
    institution_name = models.CharField(max_length=255, blank=True, default="", verbose_name="学校/机构")
    longitude = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True, verbose_name="经度")
    latitude = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True, verbose_name="纬度")
    source_file = models.CharField(max_length=255, blank=True, default="", verbose_name="来源文件")
    source_note = models.TextField(blank=True, default="", verbose_name="来源备注")
    match_status = models.CharField(
        max_length=12, choices=MATCH_CHOICES, default="unmatched",
        db_index=True, verbose_name="教师匹配状态"
    )
    imported_at = models.DateTimeField(auto_now=True, verbose_name="最近导入时间")

    class Meta:
        ordering = ["teacher_name_raw", "degree_stage", "institution_name"]
        indexes = [
            models.Index(fields=["match_status", "teacher_name_raw"], name="edu_match_name_idx"),
        ]
        verbose_name = "教师教育背景"
        verbose_name_plural = "教师教育背景"

    def __str__(self):
        return f"{self.teacher_name_raw} - {self.degree_stage} - {self.institution_name}"
