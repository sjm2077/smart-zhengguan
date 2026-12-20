from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0012_researchpaper_teachereducation"),
    ]

    operations = [
        migrations.CreateModel(
            name="ResearchPaperAuthor",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                          serialize=False, verbose_name="ID")),
                ("raw_author_name", models.TextField()),
                ("author_order", models.PositiveIntegerField()),
                ("match_method", models.CharField(max_length=32)),
                ("evidence", models.TextField(blank=True, default="")),
                ("paper", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                            related_name="author_links", to="api.researchpaper")),
                ("teacher", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                              related_name="paper_author_links", to="api.user")),
            ],
            options={"ordering": ["paper_id", "author_order", "id"]},
        ),
        migrations.AddConstraint(
            model_name="researchpaperauthor",
            constraint=models.UniqueConstraint(fields=("paper", "teacher"),
                                               name="uniq_researchpaper_teacher"),
        ),
        migrations.AddField(
            model_name="researchpaper",
            name="authors",
            field=models.ManyToManyField(blank=True, related_name="research_papers",
                                         through="api.ResearchPaperAuthor", to="api.user"),
        ),
    ]
