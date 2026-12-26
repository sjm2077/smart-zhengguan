from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('api', '0014_researchpaper_duplicate_governance')]
    operations = [
        migrations.CreateModel(
            name='ProjectAwardArchive',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('source_key', models.CharField(max_length=64, unique=True)),
                ('title', models.CharField(max_length=500)),
                ('leader_name', models.CharField(max_length=100)),
                ('official_no', models.CharField(blank=True, db_index=True, default='', max_length=100)),
                ('category', models.CharField(max_length=200)),
                ('level', models.CharField(blank=True, default='', max_length=20)),
                ('award_year', models.PositiveSmallIntegerField(blank=True, db_index=True, null=True)),
                ('announcement_year', models.PositiveSmallIntegerField()),
                ('award_amount', models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True)),
                ('status_at_announcement', models.CharField(blank=True, default='', max_length=20)),
                ('source_url', models.URLField(max_length=500)),
                ('project', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name='award_evidence', to='api.project')),
            ],
            options={'ordering': ['-announcement_year','source_key']},
        )
    ]
