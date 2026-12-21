from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("api", "0007_merge_research_analysis_20261123")]

    operations = [
        migrations.AddField("user", "employee_no", models.CharField(blank=True, db_index=True, max_length=32, null=True, verbose_name="统一教师工号")),
        migrations.AddField("project", "is_demo", models.BooleanField(db_index=True, default=False, verbose_name="是否为演示数据")),
        migrations.AddField("project", "data_source", models.CharField(db_index=True, default="legacy", max_length=50, verbose_name="数据来源")),
        migrations.AddField("achievement", "is_demo", models.BooleanField(db_index=True, default=False, verbose_name="是否为演示数据")),
        migrations.AddField("achievement", "data_source", models.CharField(db_index=True, default="legacy", max_length=50, verbose_name="数据来源")),
        migrations.AddField("funddetail", "is_demo", models.BooleanField(db_index=True, default=False, verbose_name="是否为演示数据")),
        migrations.AddField("funddetail", "data_source", models.CharField(db_index=True, default="legacy", max_length=50, verbose_name="数据来源")),
    ]
