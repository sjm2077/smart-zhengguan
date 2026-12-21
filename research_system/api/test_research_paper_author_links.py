import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from api.models import ResearchPaper, ResearchPaperAuthor, User


class ResearchPaperAuthorTests(TestCase):
    def test_preview_apply_and_repeat(self):
        teacher = User.objects.create(username="teacher", password="unused",
                                      real_name="测试教师", role="teacher",
                                      employee_no="test-1")
        User.objects.create(username="admin", password="unused",
                            real_name="外部作者", role="admin", employee_no="test-2")
        paper = ResearchPaper.objects.create(source_key="test-paper", title="test",
                                             authors_raw="测试教师 外部作者")
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "review.csv"
            call_command("link_research_paper_authors", report=report)
            self.assertEqual(ResearchPaperAuthor.objects.count(), 0)
            call_command("link_research_paper_authors", report=report, apply=True)
            call_command("link_research_paper_authors", report=report, apply=True)
            self.assertEqual(ResearchPaperAuthor.objects.count(), 1)
            self.assertEqual(list(paper.authors.all()), [teacher])
            self.assertEqual(paper.author_links.get().author_order, 1)

    def test_ambiguous_and_foreign_initials_do_not_link(self):
        for n, name in enumerate(["同名教师", "同名教师", "Yunsoo Lee"]):
            User.objects.create(username=f"test-{n}", password="unused",
                                real_name=name, role="teacher", employee_no=f"t-{n}")
        ResearchPaper.objects.create(source_key="amb", title="test",
                                      authors_raw="同名教师")
        ResearchPaper.objects.create(source_key="initial", title="test",
                                      authors_raw="Lee, Y")
        with tempfile.TemporaryDirectory() as tmp:
            call_command("link_research_paper_authors", report=Path(tmp) / "review.csv",
                         apply=True)
        self.assertEqual(ResearchPaperAuthor.objects.count(), 0)
