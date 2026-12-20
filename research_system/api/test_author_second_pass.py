import csv
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from api.models import ResearchPaper, ResearchPaperAuthor, User
from api.management.commands.prepare_author_second_pass import (
    candidate_matches, parse_roman, teacher_forms,
)


class SecondPassTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create(username="t", password="unused",
                                           real_name="费立国", role="teacher",
                                           employee_no="test-001")
        self.other = User.objects.create(username="t2", password="unused",
                                         real_name="王佃利", role="teacher",
                                         employee_no="test-002")
        self.paper = ResearchPaper.objects.create(
            source_key="test-paper", title="test", authors_raw="Fei, LG (Fei, Liguo); 王佃利")
        self.link = ResearchPaperAuthor.objects.create(
            paper=self.paper, teacher=self.other, raw_author_name="王佃利",
            author_order=2, match_method="exact_normalized_name")
        self.special = ResearchPaper.objects.create(
            source_key="special", title="test", authors_raw="王佃利等")
        self.complex = ResearchPaper.objects.create(
            source_key="complex", title="test", authors_raw="Fei, Liguo, Wang, Dianli")

    def test_full_initials_special_and_ambiguous(self):
        teachers = [self.teacher, self.other]
        forms = {t.pk: teacher_forms(t.real_name) for t in teachers}
        for value in ("Fei, LG (Fei, Liguo)", "Liguo Fei", "Fei, Li-guo"):
            self.assertEqual(candidate_matches(value, teachers, forms),
                             {self.teacher.pk: "full_generated_pinyin"})
        self.assertEqual(candidate_matches("Fei, LG", teachers, forms),
                         {self.teacher.pk: "initials_generated_pinyin"})
        # The fully expanded inconsistent name must not fall back to initials.
        self.assertEqual(candidate_matches("Fei, LG (Fei, Lingang)", teachers, forms), {})
        self.assertEqual(candidate_matches("王佃利等", teachers, forms),
                         {self.other.pk: "marked_chinese_exact_name"})
        self.assertEqual(parse_roman("Fei, Liguo, Wang, Dianli"), [])
        duplicate = User.objects.create(username="dup", password="unused",
                                        real_name="费立国", role="teacher", employee_no="test-003")
        teachers.append(duplicate)
        forms[duplicate.pk] = teacher_forms(duplicate.real_name)
        self.assertEqual(set(candidate_matches("Liguo Fei", teachers, forms)),
                         {self.teacher.pk, duplicate.pk})

    def test_review_report_and_existing_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "candidate"
            call_command("prepare_author_second_pass", output_dir=folder, stdout=StringIO())
            self.assertEqual(ResearchPaperAuthor.objects.count(), 1)
            candidate = folder / "author_candidates.csv"
            with candidate.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                rows, fields = list(reader), reader.fieldnames
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(not r["employee_no"] and not r["evidence"] for r in rows))
            self.assertEqual({r["status"] for r in rows},
                             {"full_name_candidate", "special_name_candidate"})
            with self.assertRaises(CommandError):
                call_command("prepare_author_second_pass", output_dir=folder, stdout=StringIO())
            selected = next(r for r in rows if r["source_key"] == self.paper.source_key)
            selected["employee_no"] = self.teacher.employee_no
            selected["evidence"] = "TEST ONLY: verified fixture publication"
            with candidate.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            report = Path(tmp) / "import-report.csv"
            call_command("link_research_paper_authors", review_csv=candidate,
                         report=report, apply=True, stdout=StringIO())
            call_command("link_research_paper_authors", review_csv=candidate,
                         report=report, apply=True, stdout=StringIO())
            self.assertEqual(ResearchPaperAuthor.objects.count(), 2)
            self.assertEqual(self.paper.author_links.get(teacher=self.teacher).match_method,
                             "manual_review")
            self.assertEqual(self.paper.author_links.get(teacher=self.other).pk, self.link.pk)
            self.assertFalse(self.special.author_links.exists())
