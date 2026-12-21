import csv
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from api.models import User


class Command(BaseCommand):
    help = "Preview/apply verified personnel employee_no mapping for existing teacher accounts."

    required_columns = {
        "user_id", "username", "current_real_name",
        "personnel_real_name", "employee_no",
    }

    def add_arguments(self, parser):
        parser.add_argument("csv_file")
        parser.add_argument("--apply", action="store_true",
                            help="Write changes. Without this flag, only preview.")

    def handle(self, *args, **options):
        rows = []
        seen_user_ids, seen_usernames, seen_numbers = set(), set(), set()

        with open(options["csv_file"], newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            missing = self.required_columns - set(reader.fieldnames or [])
            if missing:
                raise CommandError("CSV缺少字段: " + ", ".join(sorted(missing)))

            for line, row in enumerate(reader, start=2):
                user_id = (row.get("user_id") or "").strip()
                username = (row.get("username") or "").strip()
                current_name = (row.get("current_real_name") or "").strip()
                target_name = (row.get("personnel_real_name") or "").strip()
                employee_no = (row.get("employee_no") or "").strip()

                if not all([user_id, username, current_name, target_name, employee_no]):
                    raise CommandError(f"CSV第{line}行存在空字段")
                if user_id in seen_user_ids or username in seen_usernames:
                    raise CommandError(f"CSV第{line}行出现重复用户")
                if employee_no in seen_numbers:
                    raise CommandError(f"CSV第{line}行出现重复工号: {employee_no}")

                seen_user_ids.add(user_id)
                seen_usernames.add(username)
                seen_numbers.add(employee_no)

                try:
                    user = User.objects.get(pk=int(user_id), username=username, role="teacher")
                except (User.DoesNotExist, ValueError):
                    raise CommandError(f"CSV第{line}行用户身份不匹配: id={user_id}, username={username}")

                if user.real_name != current_name:
                    raise CommandError(
                        f"{username} 当前姓名已变化：数据库={user.real_name}，CSV预期={current_name}；停止导入"
                    )
                if user.employee_no and user.employee_no != employee_no:
                    raise CommandError(
                        f"{username} 已有不同工号 {user.employee_no}，拒绝覆盖"
                    )
                conflict = User.objects.filter(
                    role="teacher", employee_no=employee_no
                ).exclude(pk=user.pk).first()
                if conflict:
                    raise CommandError(
                        f"工号 {employee_no} 已被其他账号 {conflict.username} 使用"
                    )

                rows.append((user, target_name, employee_no))

        self.stdout.write(f"通过全部校验的教师映射：{len(rows)}")
        for user, target_name, employee_no in rows:
            name_note = f"；姓名 {user.real_name} -> {target_name}" if user.real_name != target_name else ""
            self.stdout.write(f"ID {user.pk} | {user.username} | {employee_no}{name_note}")

        if not options["apply"]:
            self.stdout.write(self.style.WARNING("预览模式：数据库未修改。确认后追加 --apply。"))
            return

        with transaction.atomic():
            # Recheck conflicts inside the transaction before writing.
            for user, target_name, employee_no in rows:
                if User.objects.filter(role="teacher", employee_no=employee_no).exclude(pk=user.pk).exists():
                    raise CommandError(f"写入前发现工号冲突：{employee_no}")
            for user, target_name, employee_no in rows:
                user.real_name = target_name
                user.employee_no = employee_no
                user.save(update_fields=["real_name", "employee_no"])

        self.stdout.write(self.style.SUCCESS(f"完成：已更新 {len(rows)} 名教师的姓名/工号映射。"))
