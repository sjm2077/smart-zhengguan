from django.core.management.base import BaseCommand
from django.db.models import Count
from api.models import User, Project, Achievement, FundDetail


class Command(BaseCommand):
    help = "只读核查科研数据，不修改数据库"

    def handle(self, *args, **options):
        teachers = User.objects.filter(role="teacher")
        missing = teachers.filter(employee_no__isnull=True).count() + teachers.filter(employee_no="").count()
        duplicates = list(teachers.exclude(employee_no__isnull=True).exclude(employee_no="")
                          .values("employee_no").annotate(n=Count("id")).filter(n__gt=1))
        project_dups = list(Project.objects.exclude(project_no__isnull=True).exclude(project_no="")
                            .values("project_no").annotate(n=Count("id")).filter(n__gt=1))
        self.stdout.write(f"教师总数：{teachers.count()}；工号缺失：{missing}；重复工号：{duplicates}")
        self.stdout.write(f"项目总数：{Project.objects.count()}；空编号：{Project.objects.filter(project_no__isnull=True).count() + Project.objects.filter(project_no='').count()}；重复编号：{project_dups}")
        for label, qs in [("项目", Project.objects.all()), ("成果", Achievement.objects.all()), ("经费", FundDetail.objects.all())]:
            self.stdout.write(f"{label}演示记录：{qs.filter(is_demo=True).count()}")
            self.stdout.write(f"{label}来源分布：{list(qs.values('data_source').annotate(n=Count('id')).order_by('data_source'))}")
