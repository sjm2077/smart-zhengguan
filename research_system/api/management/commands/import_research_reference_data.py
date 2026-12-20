# -*- coding: utf-8 -*-
import csv
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from api.models import User, ResearchPaper, ResearchPaperAuthor, TeacherEducation


def normalize_name(value):
    value = (value or "").casefold()
    return re.sub(r"[\s\u3000\u00a0，,。；;：:、.（）()\-]+", "", value)


def author_tokens(raw):
    raw = (raw or "").strip()
    if not raw:
        return []
    # 中文作者通常以空格/分号/顿号分隔；英文作者保持原文，只有完全匹配才会关联。
    parts = re.split(r"[;；、，,]|\s+", raw)
    return [p.strip() for p in parts if p.strip()]


def read_rows(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class Command(BaseCommand):
    help = "导入经人工可审查的论文和教师教育背景 staging CSV；默认 dry-run。"

    def add_arguments(self, parser):
        parser.add_argument("--papers", default="research_system/data_import/research_papers_staging.csv")
        parser.add_argument("--education", default="research_system/data_import/teacher_education_staging.csv")
        parser.add_argument("--dataset", choices=["all", "papers", "education"], default="all")
        parser.add_argument("--apply", action="store_true", help="确认后实际写入；不传时只预览")
        parser.add_argument("--update-existing", action="store_true", help="显式允许更新已存在记录")

    def handle(self, *args, **opts):
        paper_path = Path(opts["papers"])
        education_path = Path(opts["education"])
        if opts["dataset"] in ("all", "papers") and not paper_path.exists():
            raise CommandError(f"论文 CSV 不存在：{paper_path}")
        if opts["dataset"] in ("all", "education") and not education_path.exists():
            raise CommandError(f"教育背景 CSV 不存在：{education_path}")

        teachers = list(User.objects.filter(role="teacher").only("id", "real_name"))
        teacher_map = {}
        for teacher in teachers:
            teacher_map.setdefault(normalize_name(teacher.real_name), []).append(teacher)

        totals = {"paper_new": 0, "paper_existing": 0, "paper_authors_linked": 0,
                  "paper_authors_unmatched": 0, "education_new": 0,
                  "education_existing": 0, "teacher_unmatched": 0, "teacher_ambiguous": 0}
        apply_changes = opts["apply"]

        with transaction.atomic():
            if opts["dataset"] in ("all", "papers"):
                for row in read_rows(paper_path):
                    title = (row.get("title") or "").strip()
                    source_key = (row.get("source_key") or "").strip()
                    if not title or not source_key:
                        continue
                    paper = ResearchPaper.objects.filter(source_key=source_key).first()
                    is_new = paper is None
                    if is_new:
                        totals["paper_new"] += 1
                        if not apply_changes:
                            continue
                        paper = ResearchPaper(source_key=source_key)
                    else:
                        totals["paper_existing"] += 1
                        if not opts["update_existing"]:
                            continue

                    if apply_changes:
                        year_raw = (row.get("publish_year") or "").strip()
                        paper.title = title
                        paper.authors_raw = row.get("authors_raw") or ""
                        paper.journal = row.get("journal") or ""
                        paper.publish_date = row.get("publish_date") or ""
                        paper.publish_year = int(year_raw) if year_raw.isdigit() else None
                        paper.abstract = row.get("abstract") or ""
                        paper.keywords = row.get("keywords") or ""
                        paper.funding = row.get("funding") or ""
                        paper.doi = row.get("doi") or ""
                        paper.cnki_url = row.get("cnki_url") or ""
                        paper.official_url = row.get("official_url") or ""
                        paper.source_flags = row.get("source_flags") or ""
                        paper.data_source = "legacy_research_sources"
                        paper.is_demo = False
                        paper.save()

                    if apply_changes and paper.pk:
                        tokens = author_tokens(row.get("authors_raw") or "")
                        for order, token in enumerate(tokens):
                            candidates = teacher_map.get(normalize_name(token), [])
                            if len(candidates) == 1:
                                ResearchPaperAuthor.objects.get_or_create(
                                    paper=paper, teacher=candidates[0],
                                    defaults={"raw_author_name": token, "author_order": order,
                                              "match_method": "exact_normalized_name"}
                                )
                                totals["paper_authors_linked"] += 1
                            elif len(candidates) == 0:
                                totals["paper_authors_unmatched"] += 1
                            else:
                                totals["teacher_ambiguous"] += 1

            if opts["dataset"] in ("all", "education"):
                for row in read_rows(education_path):
                    raw_name = row.get("teacher_name_raw") or ""
                    candidates = teacher_map.get(normalize_name(raw_name), [])
                    if not candidates:
                        totals["teacher_unmatched"] += 1
                        continue
                    if len(candidates) > 1:
                        totals["teacher_ambiguous"] += 1
                        continue
                    teacher = candidates[0]
                    stage = (row.get("degree_stage") or "").strip()
                    institution = (row.get("institution_name") or "").strip()
                    if not stage or not institution:
                        continue
                    existing = TeacherEducation.objects.filter(
                        teacher=teacher, degree_stage=stage, institution_name=institution
                    ).first()
                    if existing:
                        totals["education_existing"] += 1
                        if not opts["update_existing"]:
                            continue
                        record = existing
                    else:
                        totals["education_new"] += 1
                        if not apply_changes:
                            continue
                        record = TeacherEducation(teacher=teacher, degree_stage=stage,
                                                  institution_name=institution)
                    if apply_changes:
                        try:
                            record.longitude = Decimal(row["longitude"]) if row.get("longitude") else None
                            record.latitude = Decimal(row["latitude"]) if row.get("latitude") else None
                        except InvalidOperation:
                            raise CommandError(f"经纬度格式错误：{raw_name} / {institution}")
                        record.source_file = row.get("source_file") or ""
                        record.source_note = row.get("source_note") or ""
                        record.save()

            if not apply_changes:
                # dry-run 必须保证没有任何数据库写入。
                transaction.set_rollback(True)

        mode = "实际导入" if apply_changes else "DRY-RUN 预览（未写入）"
        self.stdout.write(self.style.SUCCESS(f"{mode}完成"))
        for key, value in totals.items():
            self.stdout.write(f"{key}: {value}")
        if not apply_changes:
            self.stdout.write("确认备份数据库并完成 CSV 抽样核验后，再添加 --apply。")
