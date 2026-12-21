from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0009_align_research_models"),
    ]

    operations = [
        # The physical table names already equal Django's default app_label_model names
        # (api_achievement, api_cooperation, etc.). These operations only align
        # migration state with models.py; schema_editor should emit no table rename SQL.
        migrations.AlterModelTable(name="achievement", table=None),
        migrations.AlterModelTable(name="cooperation", table=None),
        migrations.AlterModelTable(name="deptresource", table=None),
        migrations.AlterModelTable(name="funddetail", table=None),
        migrations.AlterModelTable(name="project", table=None),
        migrations.AlterModelTable(name="riskwarning", table=None),
        migrations.AlterModelTable(name="teacherscore", table=None),
        migrations.AlterModelTable(name="user", table=None),
    ]
