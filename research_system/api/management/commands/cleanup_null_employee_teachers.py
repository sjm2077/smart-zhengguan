from pathlib import Path

import json
from django.core import serializers
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from api.models import (
    Achievement,
    Cooperation,
    FundBudget,
    FundDetail,
    Project,
    RiskWarning,
    TeacherScore,
    User,
)


class Command(BaseCommand):
    help = (
        "Remove teacher accounts with no employee_no and their dependent research records. "
        "Dry-run by default; requires --apply and an explicit confirmation."
    )

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Apply the cleanup.")
        parser.add_argument("--expected-count", type=int, default=22)
        parser.add_argument("--confirm", type=str, default="")
        parser.add_argument("--backup", type=str, default="",
                            help="Required JSON backup path when --apply is supplied.")

    def handle(self, *args, **options):
        targets = User.objects.filter(role="teacher").filter(
            Q(employee_no__isnull=True) | Q(employee_no__exact="")
        ).order_by("pk")
        target_ids = list(targets.values_list("pk", flat=True))
        target_names = list(targets.values_list("real_name", flat=True))
        retained_names = set(
            User.objects.filter(role="teacher")
            .exclude(pk__in=target_ids)
            .values_list("real_name", flat=True)
        )
        unambiguous_removed_names = sorted(set(target_names) - retained_names)
        projects = Project.objects.filter(leader_id__in=target_ids)
        name_only_cooperations = Cooperation.objects.filter(
            Q(source__in=unambiguous_removed_names) | Q(target__in=unambiguous_removed_names)
        ).exclude(project__leader_id__in=target_ids)

        counts = {
            "teachers_without_employee_no": len(target_ids),
            "projects_led": projects.count(),
            "fund_details": FundDetail.objects.filter(project__leader_id__in=target_ids).count(),
            "fund_budgets": FundBudget.objects.filter(project__leader_id__in=target_ids).count(),
            "risk_warnings": RiskWarning.objects.filter(project__leader_id__in=target_ids).count(),
            "project_cooperations": Cooperation.objects.filter(project__leader_id__in=target_ids).count(),
            "name_only_cooperations_for_removed_teachers": name_only_cooperations.count(),
            "ambiguous_teacher_names_not_auto_matched": len(set(target_names) & retained_names),
            "achievements": Achievement.objects.filter(author_id__in=target_ids).count(),
            "teacher_scores": TeacherScore.objects.filter(teacher_id__in=target_ids).count(),
        }
        self.stdout.write("Cleanup preview:")
        for label, count in counts.items():
            self.stdout.write(f"  {label}: {count}")

        real_count = User.objects.filter(role="teacher").exclude(
            Q(employee_no__isnull=True) | Q(employee_no__exact="")
        ).count()
        self.stdout.write(f"Teachers with employee_no retained: {real_count}")

        if not options["apply"]:
            self.stdout.write(self.style.WARNING(
                "Dry run only. No data changed. Review the counts, then rerun with --apply "
                "--confirm DELETE_NULL_EMPLOYEE_TEACHERS --backup <path>."
            ))
            return

        if options["confirm"] != "DELETE_NULL_EMPLOYEE_TEACHERS":
            raise CommandError("Missing exact confirmation: --confirm DELETE_NULL_EMPLOYEE_TEACHERS")
        if len(target_ids) != options["expected_count"]:
            raise CommandError(
                f"Expected {options['expected_count']} target teachers, found {len(target_ids)}. "
                "No data was changed; inspect the preview and adjust --expected-count only after verification."
            )
        if real_count != 82:
            raise CommandError(
                f"Expected 82 retained teachers with employee_no, found {real_count}. "
                "No data was changed."
            )
        if not options["backup"]:
            raise CommandError("--backup is required for an applied cleanup.")
        backup_path = Path(options["backup"]).expanduser().resolve()
        backup_path.parent.mkdir(parents=True, exist_ok=True)

        # Export affected and dependent tables before mutation.
        backup_models = [
            User.objects.filter(pk__in=target_ids),
            Project.objects.filter(leader_id__in=target_ids),
            FundDetail.objects.filter(project__leader_id__in=target_ids),
            FundBudget.objects.filter(project__leader_id__in=target_ids),
            Achievement.objects.filter(author_id__in=target_ids),
            TeacherScore.objects.filter(teacher_id__in=target_ids),
            Cooperation.objects.filter(project__leader_id__in=target_ids),
            name_only_cooperations,
            RiskWarning.objects.filter(project__leader_id__in=target_ids),
        ]
        backup_rows = []
        for queryset in backup_models:
            backup_rows.extend(json.loads(serializers.serialize("json", queryset)))
        with backup_path.open("w", encoding="utf-8") as backup_file:
            json.dump(backup_rows, backup_file, ensure_ascii=False, indent=2)

        with transaction.atomic():
            # Project deletion cascades only to that project's funds, budgets,
            # warnings and cooperation rows. It cannot delete unrelated projects.
            name_only_cooperations.delete()
            projects.delete()
            Achievement.objects.filter(author_id__in=target_ids).delete()
            TeacherScore.objects.filter(teacher_id__in=target_ids).delete()
            User.objects.filter(pk__in=target_ids, role="teacher").delete()

        self.stdout.write(self.style.SUCCESS(
            f"Cleanup completed. Backup written to: {backup_path}"
        ))
        self.stdout.write("All teachers with employee_no and all admin accounts were retained.")
