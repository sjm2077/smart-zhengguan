from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('teaching', '0005_aiwarningcase_source_lifecycle')]
    operations = [migrations.CreateModel(
        name='TeachingEvaluationSummary',
        fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('major', models.CharField(max_length=100)),
            ('source_kind', models.CharField(max_length=10, choices=[('recorded', '登记资料'), ('demo', '合成演示')])),
            ('planned', models.PositiveIntegerField()),
            ('ratings', models.JSONField(default=dict)),
            ('source_note', models.CharField(max_length=200)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('teaching_class', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='evaluation_summaries', to='teaching.teachingclass')),
        ],
        options={'ordering': ['teaching_class_id', 'major', 'source_kind'], 'constraints': [models.UniqueConstraint(fields=('teaching_class','major','source_kind'), name='uniq_evaluation_class_major_source')]},
    )]
