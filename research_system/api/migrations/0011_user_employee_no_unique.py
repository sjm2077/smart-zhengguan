from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0010_align_default_table_state"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="employee_no",
            field=models.CharField(
                max_length=32,
                null=True,
                blank=True,
                db_index=True,
                unique=True,
                verbose_name="统一教师工号",
            ),
        ),
    ]
