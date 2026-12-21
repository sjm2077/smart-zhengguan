import csv
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from api.models import ResearchPaper, ResearchPaperAuthor, User
from api.research_data import canonical_author_pairs, canonical_papers
from api.management.commands.deduplicate_research_papers import REVIEW_FIELDS


class DeduplicationTests(TestCase):
    def setUp(self):
        self.root = ResearchPaper.objects.create(source_key="root", title="A complete paper title",
                                                 doi="10.1234/example")
        self.dup = ResearchPaper.objects.create(source_key="dup", title="A complete…",
                                                doi="10.1234/example")
        self.conflict = ResearchPaper.objects.create(source_key="conflict", title="Different paper",
                                                     doi="10.1234/example")
        for n, paper in enumerate([self.root, self.dup, self.dup]):
            t, _ = User.objects.get_or_create(username=f"teacher-{n//2}", defaults={
                "real_name": f"teacher-{n//2}", "password": "unused",
                "role": "teacher", "employee_no": f"t-{n//2}"})
            ResearchPaperAuthor.objects.create(paper=paper, teacher=t, raw_author_name=t.real_name,
                                               author_order=n+1, match_method="manual_review")

    def review(self, folder, pair):
        a, b = pair
        path = folder / "review.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=REVIEW_FIELDS)
            writer.writeheader()
            writer.writerow({"duplicate_source_key": a.source_key, "canonical_source_key": b.source_key,
                             "duplicate_title": a.title, "canonical_title": b.title,
                             "evidence": "test fixture"})
        return path

    def test_review_preview_apply_repeat_and_union(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            review = self.review(folder, (self.dup, self.root))
            call_command("deduplicate_research_papers", review_csv=review,
                         report=folder/"preview.csv", stdout=StringIO())
            self.assertEqual(canonical_papers().count(), 3)
            for n in range(2):
                call_command("deduplicate_research_papers", review_csv=review, apply=True,
                             report=folder/f"apply-{n}.csv", stdout=StringIO())
            self.dup.refresh_from_db()
            self.assertEqual(self.dup.duplicate_of_id, self.root.pk)
            self.assertEqual(ResearchPaper.objects.count(), 3)
            self.assertEqual(ResearchPaperAuthor.objects.count(), 3)
            self.assertEqual(canonical_papers().count(), 2)
            self.assertEqual(canonical_author_pairs().count(), 2)

    def test_conflict_is_rejected_without_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            review = self.review(folder, (self.conflict, self.root))
            with self.assertRaises(CommandError):
                call_command("deduplicate_research_papers", review_csv=review, apply=True,
                             report=folder/"apply.csv", stdout=StringIO())
            self.assertEqual(canonical_papers().count(), 3)
            self.assertEqual(ResearchPaperAuthor.objects.count(), 3)


    def test_explicit_review_required(self):
        with self.assertRaises(CommandError):
            call_command("deduplicate_research_papers", apply=True, stdout=StringIO())
