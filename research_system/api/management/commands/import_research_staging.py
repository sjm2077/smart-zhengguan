import csv
import hashlib
import io
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from api.models import User, ResearchPaper, TeacherEducation


def clean(value):
    if value is None:
        return ""
    value = str(value).strip()
    if value.lower() in {"nan", "none", "null"}:
        return ""
    return value


def normalize_name(value):
    value = unicodedata.normalize("NFKC", clean(value))
    return re.sub(r"\s+", "", value)


def read_csv_rows(path):
    path = Path(path)
    if not path.exists():
        raise CommandError(f"找不到文件：{path}")
    raw = path.read_bytes()
    text = None
    used_encoding = None
    for encoding in ("utf-8-sig", "gb18030", "gbk", "utf-16"):
        try:
            text = raw.decode(encoding)
            used_encoding = encoding
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise CommandError(f"无法识别 CSV 编码：{path}")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames:
        raise CommandError(f"CSV 缺少表头：{path}")
    return list(reader), used_encoding


def stable_key(*parts):
    payload = "\x1f".join(clean(x) for x in parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def nullable_int(value):
    value = clean(value)
    if not value:
        return None
    try:
        number = int(float(value))
        return number if 1000 <= number <= 2100 else None
    except (TypeError, ValueError):
        return None


def nullable_decimal(value):
    value = clean(value)
    if not value:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


class Command(BaseCommand):
    help = "导入科研论文和教师教育背景 staging CSV；默认先 dry-run"

    def add_arguments(self, parser):
        parser.add_argument("--papers", required=True, help="research_papers_staging.csv 路径")
        parser.add_argument("--education", required=True, help="teacher_education_staging.csv 路径")
        parser.add_argument("--apply", action="store_true", help="实际写入数据库；不加此参数只预览")
        parser.add_argument("--report", default="research_import_result.json", help="JSON 导入报告输出路径")

    def handle(self, *args, **options):
        paper_rows, paper_encoding = read_csv_rows(options["papers"])
        edu_rows, edu_encoding = read_csv_rows(options["education"])

        required_paper = {"source_key", "title"}
        required_edu = {"teacher_name_raw", "degree_stage", "institution_name"}
        if not required_paper.issubset(set(paper_rows[0].keys())):
            raise CommandError(f"论文 CSV 缺少必要列：{required_paper}")
        if not required_edu.issubset(set(edu_rows[0].keys())):
            raise CommandError(f"教育背景 CSV 缺少必要列：{required_edu}")

        teachers_by_name = {}
        for teacher in User.objects.filter(role="teacher").only("id", "real_name"):
            teachers_by_name.setdefault(normalize_name(teacher.real_name), []).append(teacher)

        paper_payloads = []
        for row in paper_rows:
            title = clean(row.get("title"))
            source_key = clean(row.get("source_key"))
            if not source_key or not title:
                continue
            paper_payloads.append({
                "source_key": source_key,
                "title": title[:500],
                "authors_raw": clean(row.get("authors_raw")),
                "journal": clean(row.get("journal"))[:300],
                "publish_date": clean(row.get("publish_date"))[:100],
                "publish_year": nullable_int(row.get("publish_year")),
                "abstract": clean(row.get("abstract")),
                "keywords": clean(row.get("keywords")),
                "funding": clean(row.get("funding")),
                "doi": clean(row.get("doi"))[:255],
                "cnki_url": clean(row.get("cnki_url")),
                "official_url": clean(row.get("official_url")),
                "source_flags": clean(row.get("source_flags"))[:255],
                "source_line": clean(row.get("source_line"))[:100],
            })

        edu_payloads = []
        for row in edu_rows:
            name = clean(row.get("teacher_name_raw"))
            stage = clean(row.get("degree_stage"))
            institution = clean(row.get("institution_name"))
            if not name:
                continue
            source_key = stable_key(
                normalize_name(name), stage, institution,
                clean(row.get("source_file")), clean(row.get("source_note")),
                clean(row.get("longitude")), clean(row.get("latitude")),
            )
            matches = teachers_by_name.get(normalize_name(name), [])
            if len(matches) == 1:
                teacher, status = matches[0], "matched"
            elif len(matches) > 1:
                teacher, status = None, "ambiguous"
            else:
                teacher, status = None, "unmatched"
            edu_payloads.append({
                "source_key": source_key,
                "teacher": teacher,
                "teacher_name_raw": name[:150],
                "degree_stage": stage[:50],
                "institution_name": institution[:255],
                "longitude": nullable_decimal(row.get("longitude")),
                "latitude": nullable_decimal(row.get("latitude")),
                "source_file": clean(row.get("source_file"))[:255],
                "source_note": clean(row.get("source_note")),
                "match_status": status,
            })

        paper_existing = ResearchPaper.objects.filter(
            source_key__in=[x["source_key"] for x in paper_payloads]
        ).count()
        edu_existing = TeacherEducation.objects.filter(
            source_key__in=[x["source_key"] for x in edu_payloads]
        ).count()
        match_counts = {
            "matched": sum(x["match_status"] == "matched" for x in edu_payloads),
            "unmatched": sum(x["match_status"] == "unmatched" for x in edu_payloads),
            "ambiguous": sum(x["match_status"] == "ambiguous" for x in edu_payloads),
        }

        report = {
            "mode": "apply" if options["apply"] else "dry_run",
            "paper_csv_encoding": paper_encoding,
            "education_csv_encoding": edu_encoding,
            "paper_rows_valid": len(paper_payloads),
            "paper_rows_already_imported": paper_existing,
            "paper_rows_to_create_or_update": len(paper_payloads),
            "education_rows_valid": len(edu_payloads),
            "education_rows_already_imported": edu_existing,
            "education_match_status": match_counts,
            "doi_duplicates_in_csv": self.find_duplicate_dois(paper_payloads),
            "database_written": False,
        }

        if options["apply"]:
            with transaction.atomic():
                for payload in paper_payloads:
                    key = payload.pop("source_key")
                    ResearchPaper.objects.update_or_create(source_key=key, defaults=payload)
                for payload in edu_payloads:
                    key = payload.pop("source_key")
                    TeacherEducation.objects.update_or_create(source_key=key, defaults=payload)
            report["database_written"] = True
            report["paper_total_after"] = ResearchPaper.objects.count()
            report["education_total_after"] = TeacherEducation.objects.count()

        report_path = Path(options["report"])
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
        self.stdout.write(self.style.SUCCESS(
            "导入完成。" if options["apply"] else "预检查完成：尚未写入数据库。确认报告后添加 --apply 执行导入。"
        ))

    @staticmethod
    def find_duplicate_dois(rows):
        by_doi = {}
        for row in rows:
            doi = clean(row.get("doi")).lower()
            if doi:
                by_doi.setdefault(doi, []).append(row["title"])
        return [
            {"doi": doi, "titles": titles}
            for doi, titles in by_doi.items()
            if len(titles) > 1
        ]
