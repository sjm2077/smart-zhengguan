# Align the historical migration state with the current api.models definitions.
# This migration preserves existing business rows; it only reconciles schema metadata.
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0008_research_integration_fields"),
    ]

    operations = [
        # These legacy import/staging models are no longer part of api.models.
        # In the current database inventory, their tables do not exist.
        migrations.DeleteModel(name="CnkiPaper"),
        migrations.DeleteModel(name="GuanwangNews"),
        migrations.DeleteModel(name="RealtTeacherScore"),
        migrations.DeleteModel(name="TeacherAward"),
        migrations.DeleteModel(name="TeacherPaper"),
        migrations.DeleteModel(name="TeacherResearch"),

        # Match current TeacherScore field definitions.
        migrations.AlterField(
            model_name="teacherscore",
            name="teacher",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="scores",
                to="api.user",
            ),
        ),
        migrations.AlterField(
            model_name="teacherscore",
            name="research_score",
            field=models.DecimalField(decimal_places=2, max_digits=5),
        ),
        migrations.AlterField(
            model_name="teacherscore",
            name="teaching_score",
            field=models.DecimalField(decimal_places=2, max_digits=5),
        ),
        migrations.AlterField(
            model_name="teacherscore",
            name="service_score",
            field=models.DecimalField(decimal_places=2, max_digits=5),
        ),
        migrations.AlterField(
            model_name="teacherscore",
            name="comprehensive_score",
            field=models.DecimalField(decimal_places=2, max_digits=5),
        ),

        # The live database and current model both use api_dept.
        migrations.AlterModelTable(
            name="dept",
            table="api_dept",
        ),
    ]
