from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[('api','0015_projectawardarchive')]
    operations=[
        migrations.AddField(model_name='projectawardarchive',name='teacher',
            field=models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,
                related_name='public_project_awards',to='api.user')),
        migrations.AddField(model_name='projectawardarchive',name='number_evidence',
            field=models.TextField(blank=True,default='')),
        migrations.CreateModel(name='ProjectAwardPaper',fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('source_key',models.CharField(max_length=64)),
            ('evidence_url',models.URLField(max_length=500)),
            ('award',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='paper_links',to='api.projectawardarchive')),
            ('paper',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='award_links',to='api.researchpaper')),
        ],options={'constraints':[models.UniqueConstraint(fields=('award','paper'),name='unique_award_paper_link')]}),
    ]
