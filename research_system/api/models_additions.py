# 将以下模型追加到 research_system/api/models.py
class ResearchPaper(models.Model):
    source_key = models.CharField(max_length=64, unique=True, db_index=True)
    title = models.CharField(max_length=512)
    authors_raw = models.TextField(blank=True)
    journal = models.CharField(max_length=255, blank=True)
    publish_date = models.CharField(max_length=32, blank=True)
    publish_year = models.IntegerField(null=True, blank=True, db_index=True)
    abstract = models.TextField(blank=True)
    keywords = models.TextField(blank=True)
    funding = models.TextField(blank=True)
    doi = models.CharField(max_length=128, blank=True, db_index=True)
    cnki_url = models.CharField(max_length=1000, blank=True)
    official_url = models.CharField(max_length=1000, blank=True)
    source_flags = models.CharField(max_length=200, blank=True)
    data_source = models.CharField(max_length=50, default="legacy_import", db_index=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    authors = models.ManyToManyField(
        User, through="ResearchPaperAuthor", related_name="research_papers", blank=True
    )

    class Meta:
        db_table = "api_researchpaper"
        ordering = ["-publish_year", "title"]


class ResearchPaperAuthor(models.Model):
    paper = models.ForeignKey(ResearchPaper, on_delete=models.CASCADE, related_name="author_links")
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name="paper_author_links")
    raw_author_name = models.CharField(max_length=150, blank=True)
    author_order = models.PositiveSmallIntegerField(default=0)
    match_method = models.CharField(max_length=30, default="exact_normalized_name")

    class Meta:
        db_table = "api_researchpaperauthor"
        constraints = [
            models.UniqueConstraint(fields=["paper", "teacher"], name="uniq_researchpaper_teacher")
        ]


class TeacherEducation(models.Model):
    STAGE_CHOICES = [
        ("本科", "本科"), ("硕士", "硕士"), ("博士", "博士"), ("其他经历", "其他经历")
    ]
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name="education_records")
    degree_stage = models.CharField(max_length=20, choices=STAGE_CHOICES)
    institution_name = models.CharField(max_length=255)
    longitude = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)
    source_file = models.CharField(max_length=100, blank=True)
    source_note = models.TextField(blank=True)

    class Meta:
        db_table = "api_teachereducation"
        constraints = [
            models.UniqueConstraint(
                fields=["teacher", "degree_stage", "institution_name"],
                name="uniq_teacher_education_stage_institution"
            )
        ]
        ordering = ["teacher_id", "degree_stage", "id"]
