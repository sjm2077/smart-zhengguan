from django.db import models


class TeachingEvaluationSummary(models.Model):
    """One aggregate evaluation plan/result per teaching class and verified undergraduate major."""
    teaching_class = models.ForeignKey('teaching.TeachingClass', on_delete=models.PROTECT, related_name='evaluation_summaries')
    major = models.CharField(max_length=100)
    source_kind = models.CharField(max_length=10, choices=[('recorded', '登记资料'), ('demo', '合成演示')])
    planned = models.PositiveIntegerField()
    ratings = models.JSONField(default=dict)
    source_note = models.CharField(max_length=200)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['teaching_class', 'major', 'source_kind'], name='uniq_evaluation_class_major_source')]
        ordering = ['teaching_class_id', 'major', 'source_kind']
