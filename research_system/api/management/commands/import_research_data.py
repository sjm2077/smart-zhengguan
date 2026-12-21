"""Import staged research papers and teacher education records.

Default mode is a dry run. Use --apply to write to the database.
The command never creates or modifies User records and never overwrites imported rows.
"""
from __future__ import annotations

import csv
import hashlib
import json
import unicodedata
from collections import defaultdict
from pathlib import Path
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from api.models import ResearchPaper, TeacherEducation, User


ENCODINGS = ("utf-8-sig", "gb18030", "gbk", "utf-16")


def read_csv_rows(path: Path):
    if not path.exists():
        raise CommandError(f"找不到数据文件：{path}")
    last_error = None
    for encoding in ENCODINGS:
        try:
            with path.open("r", encoding=encoding, newline="") as handle:
                reader = csv.DictReader(handle)
                if not reader.fieldnames:
                    raise CommandError(f"CSV没有表头：{path}")
                rows = list(reader)
                return rows, encoding, reader.fieldnames
        except UnicodeDecodeError as exc:
            last_error = exc
    raise CommandError(f"无法识别文件编码：{path}；最后错误：{last_error}")


def clean(value):
    if value is None:
        return ""
    return str(value).strip().replace("\ufeff", "")


def normalized_name(value):
    value = unicodedata.normalize("NFKC", clean(value))
    return "".join(ch for ch in value if not ch.isspace())


def stable_key(*parts):
    payload = "\x1f".join(
        unicodedata.normalize("NFKC", clean(part)) for part in parts
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def optional_int(value, label, row_number):
    value = clean(value)
    if not value:
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        raise CommandError(f"第{row_number}行的{label}不是有效整数：{value!r}")


def optional_decimal(value, label, row_number):
    value = clean(value)
    if not value:
        return None
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError):
        raise CommandError(f"第{row_number}行的{label}不是有效数字：{value!r}")


def concrete_field_names(model):
    return {
        field.name
        for field in model._meta.get_fields()
        if getattr(field, "concrete", False)
    }


class Command(BaseCommand):
    help = "导入论文资料和教师教育背景；默认只预览，追加 --apply 才写入数据库。"

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply", action="store_true", help="确认后写入数据库"
        )
        parser.add_argument(
            "--papers",
            default=str(
                Path(settings.BASE_DIR)
                / "data_import"
                / "research_papers_staging.csv"
            ),
        )
        parser.add_argument(
            "--education",
            default=str(
                Path(settings.BASE_DIR)
                / "data_import"
                / "teacher_education_staging.csv"
            ),
        )
        parser.add_argument(
            "--report-dir",
            default=str(
                Path(settings.BASE_DIR) / "data_import" / "import_reports"
            ),
        )

    def handle(self, *args, **options):
        paper_path = Path(options["papers"])
        education_path = Path(options["education"])
        report_dir = Path(options["report_dir"])

        paper_rows, paper_encoding, paper_headers = read_csv_rows(paper_path)
        edu_rows, edu_encoding, edu_headers = read_csv_rows(education_path)

        required_paper = {
            "source_key", "title", "authors_raw", "journal", "publish_date",
            "publish_year", "abstract", "keywords", "funding", "doi",
            "cnki_url", "official_url", "source_flags", "source_line",
        }
        required_edu = {
            "teacher_name_raw", "degree_stage", "institution_name",
            "longitude", "latitude", "source_file", "source_note",
        }

        missing_paper = required_paper - set(paper_headers)
        missing_edu = required_edu - set(edu_headers)
        if missing_paper:
            raise CommandError(f"论文CSV缺少字段：{sorted(missing_paper)}")
        if missing_edu:
            raise CommandError(f"教育背景CSV缺少字段：{sorted(missing_edu)}")

        paper_fields = concrete_field_names(ResearchPaper)
        edu_fields = concrete_field_names(TeacherEducation)
        for name in required_paper:
            if name not in paper_fields:
                raise CommandError(f"ResearchPaper模型缺少字段：{name}")
        for name in required_edu | {"source_key", "match_status", "teacher"}:
            if name not in edu_fields:
                raise CommandError(f"TeacherEducation模型缺少字段：{name}")

        # 论文：以 staging 文件已有 source_key 幂等去重。
        paper_by_key = {}
        paper_invalid = []
        for line_no, row in enumerate(paper_rows, 2):
            source_key = clean(row.get("source_key"))
            title = clean(row.get("title"))
            if not source_key or not title:
                paper_invalid.append({
                    "line": line_no,
                    "reason": "source_key或title为空",
                })
                continue
            if source_key in paper_by_key:
                continue

            data = {
                "source_key": source_key,
                "title": title,
                "authors_raw": clean(row.get("authors_raw")),
                "journal": clean(row.get("journal")),
                "publish_date": clean(row.get("publish_date")),
                "publish_year": optional_int(
                    row.get("publish_year"), "publish_year", line_no
                ),
                "abstract": clean(row.get("abstract")),
                "keywords": clean(row.get("keywords")),
                "funding": clean(row.get("funding")),
                "doi": clean(row.get("doi")),
                "cnki_url": clean(row.get("cnki_url")),
                "official_url": clean(row.get("official_url")),
                "source_flags": clean(row.get("source_flags")),
                "source_line": clean(row.get("source_line")),
            }
            if "data_source" in paper_fields:
                data["data_source"] = "research_staging_import"
            if "is_demo" in paper_fields:
                data["is_demo"] = False
            paper_by_key[source_key] = ResearchPaper(**data)

        existing_paper_keys = set(
            ResearchPaper.objects.filter(
                source_key__in=list(paper_by_key)
            ).values_list("source_key", flat=True)
        )
        new_papers = [
            obj for key, obj in paper_by_key.items()
            if key not in existing_paper_keys
        ]

        # 教育背景：只对现有且有工号的82位教师做姓名精确匹配。
        teacher_index = defaultdict(list)
        teachers = User.objects.filter(
            role="teacher", employee_no__isnull=False
        ).only("id", "real_name", "employee_no")
        for teacher in teachers:
            if clean(teacher.employee_no):
                teacher_index[normalized_name(teacher.real_name)].append(teacher)

        edu_by_key = {}
        unmatched = []
        ambiguous = []
        edu_invalid = []
        matched_rows = 0
        matched_teacher_ids = set()
        seen_edu_keys = set()

        teacher_field = TeacherEducation._meta.get_field("teacher")
        teacher_nullable = teacher_field.null

        for line_no, row in enumerate(edu_rows, 2):
            teacher_name = clean(row.get("teacher_name_raw"))
            stage = clean(row.get("degree_stage"))
            institution = clean(row.get("institution_name"))
            if not teacher_name or not stage or not institution:
                edu_invalid.append({
                    "line": line_no,
                    "reason": "教师姓名、学历阶段或学校名称为空",
                    "row": row,
                })
                continue

            source_key = stable_key(
                teacher_name, stage, institution,
                row.get("longitude"), row.get("latitude"),
                row.get("source_file"), row.get("source_note"),
            )
            if source_key in seen_edu_keys:
                continue
            seen_edu_keys.add(source_key)

            matches = teacher_index.get(normalized_name(teacher_name), [])
            teacher = matches[0] if len(matches) == 1 else None

            if len(matches) > 1:
                ambiguous.append({
                    "source_key": source_key,
                    "teacher_name_raw": teacher_name,
                    "degree_stage": stage,
                    "institution_name": institution,
                    "reason": "同名教师不止一位，未自动关联",
                })
            elif not matches:
                unmatched.append({
                    "source_key": source_key,
                    "teacher_name_raw": teacher_name,
                    "degree_stage": stage,
                    "institution_name": institution,
                    "reason": "未匹配到具有有效工号的现有教师",
                })
            else:
                matched_rows += 1
                matched_teacher_ids.add(teacher.id)

            # 若数据库 teacher 外键不允许NULL，未匹配行保存在报告中，
            # 不创建虚假教师，也不丢弃原始行。
            if teacher is None and not teacher_nullable:
                continue

            edu_by_key[source_key] = TeacherEducation(
                source_key=source_key,
                teacher_name_raw=teacher_name,
                degree_stage=stage,
                institution_name=institution,
                longitude=optional_decimal(
                    row.get("longitude"), "longitude", line_no
                ),
                latitude=optional_decimal(
                    row.get("latitude"), "latitude", line_no
                ),
                source_file=clean(row.get("source_file")),
                source_note=clean(row.get("source_note")),
                match_status=(
                    "matched" if teacher else
                    "ambiguous" if len(matches) > 1 else
                    "unmatched"
                ),
                teacher=teacher,
            )

        existing_edu_keys = set(
            TeacherEducation.objects.filter(
                source_key__in=list(edu_by_key)
            ).values_list("source_key", flat=True)
        )
        new_education = [
            obj for key, obj in edu_by_key.items()
            if key not in existing_edu_keys
        ]

        self.stdout.write("========== 导入预览 ==========")
        self.stdout.write(
            f"论文文件：{paper_path}（{paper_encoding}），原始行数：{len(paper_rows)}"
        )
        self.stdout.write(
            f"论文有效去重后：{len(paper_by_key)}；数据库已有："
            f"{len(existing_paper_keys)}；待新增：{len(new_papers)}"
        )
        self.stdout.write(f"论文无效行：{len(paper_invalid)}")
        self.stdout.write(
            f"教育背景文件：{education_path}（{edu_encoding}），"
            f"原始行数：{len(edu_rows)}"
        )
        self.stdout.write(
            f"教育背景有效去重后：{len(seen_edu_keys)}；"
            f"数据库已有：{len(existing_edu_keys)}；待新增：{len(new_education)}"
        )
        self.stdout.write(
            f"教育背景匹配成功记录：{matched_rows}；"
            f"匹配到的不同教师：{len(matched_teacher_ids)}；"
            f"未匹配记录：{len(unmatched)}；"
            f"同名歧义：{len(ambiguous)}；无效行：{len(edu_invalid)}"
        )
        if unmatched:
            self.stdout.write("未匹配教师背景（暂不关联教师账户）：")
            for item in unmatched:
                self.stdout.write(
                    f"  {item['teacher_name_raw']} | {item['degree_stage']} | "
                    f"{item['institution_name']}"
                )
        teacher_count = (
            User.objects.filter(role="teacher", employee_no__isnull=False)
            .exclude(employee_no="")
            .count()
        )
        self.stdout.write(f"当前有工号的教师账户：{teacher_count}")
        self.stdout.write(
            "教师外键允许NULL：" + ("是" if teacher_nullable else "否")
        )

        if not options["apply"]:
            self.stdout.write(
                self.style.WARNING("预览模式：数据库未修改。统计无误后追加 --apply。")
            )
            return

        report_dir.mkdir(parents=True, exist_ok=True)
        with transaction.atomic():
            ResearchPaper.objects.bulk_create(new_papers, batch_size=500)
            TeacherEducation.objects.bulk_create(
                new_education, batch_size=500
            )

        report = {
            "paper_file": str(paper_path),
            "education_file": str(education_path),
            "paper_rows_read": len(paper_rows),
            "papers_inserted": len(new_papers),
            "paper_existing_skipped": len(existing_paper_keys),
            "paper_invalid_rows": paper_invalid,
            "education_rows_read": len(edu_rows),
            "education_unique_valid_rows": len(seen_edu_keys),
            "education_inserted": len(new_education),
            "education_existing_skipped": len(existing_edu_keys),
            "education_matched_rows": matched_rows,
            "education_matched_distinct_teachers": len(matched_teacher_ids),
            "education_unmatched": unmatched,
            "education_ambiguous": ambiguous,
            "education_invalid_rows": edu_invalid,
            "teacher_fk_nullable": teacher_nullable,
        }
        report_path = report_dir / "research_import_report.json"
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        self.stdout.write(self.style.SUCCESS("导入完成。"))
        self.stdout.write(f"导入报告：{report_path}")
        self.stdout.write(
            f"数据库论文总数：{ResearchPaper.objects.count()}；"
            f"教育背景总数：{TeacherEducation.objects.count()}"
        )
