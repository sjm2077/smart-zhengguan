"""Read helpers for analytics: never substitute raw row counts for works."""
from django.db.models.functions import Coalesce
from api.models import ResearchPaper, ResearchPaperAuthor


def canonical_papers():
    return ResearchPaper.objects.filter(duplicate_of__isnull=True)


def canonical_author_pairs():
    # Keep the union of verified authors across source rows. A teacher writing
    # one work counts once even if the teacher is linked to multiple sources.
    return (ResearchPaperAuthor.objects.order_by()
            .annotate(canonical_paper_id=Coalesce("paper__duplicate_of_id", "paper_id"))
            .values("canonical_paper_id", "teacher_id").distinct())
