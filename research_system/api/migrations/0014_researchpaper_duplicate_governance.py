import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("api", "0013_researchpaperauthor")]
    operations = [
        migrations.AddField(
            model_name="researchpaper", name="duplicate_of",
            field=models.ForeignKey(blank=True, null=True,
                                    on_delete=django.db.models.deletion.PROTECT,
                                    related_name="duplicate_records", to="api.researchpaper"),
        ),
        migrations.AddField(
            model_name="researchpaper", name="duplicate_evidence",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddConstraint(
            model_name="researchpaper",
            constraint=models.CheckConstraint(
                condition=~models.Q(id=models.F("duplicate_of")),
                name="paper_not_own_duplicate"),
        ),
    ]
