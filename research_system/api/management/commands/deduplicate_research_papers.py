"""Review-only candidate discovery and explicit non-destructive duplicate marking."""
import csv
import re
import unicodedata
from collections import Counter
from datetime import datetime
from itertools import combinations
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from api.models import ResearchPaper, ResearchPaperAuthor
from api.research_data import canonical_papers, canonical_author_pairs


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value or "").casefold()
                   if c.isalnum())


def doi_key(value):
    match = re.search(r"10\.\d{4,9}/\S+", value or "", re.I)
    return match.group().casefold().rstrip(".,;") if match else ""


def title_compatible(a, b):
    x, y = normalized(a), normalized(b)
    if not x or not y:
        return False
    if x == y:
        return True
    return (("…" in a or "..." in a) and y.startswith(x)
            or ("…" in b or "..." in b) and x.startswith(y))


def candidate_reason(a, b):
    ta, tb = normalized(a.title), normalized(b.title)
    da, db = doi_key(a.doi), doi_key(b.doi)
    if da and da == db:
        return "same_doi_title_compatible" if title_compatible(a.title, b.title) else "same_doi_conflict"
    if ta == tb and len(ta) >= 12:
        return "exact_title_candidate"
    if (min(len(ta), len(tb)) >= 5 and title_compatible(a.title, b.title)
            and normalized(a.authors_raw).removesuffix("等")
            and normalized(a.authors_raw).removesuffix("等")
            == normalized(b.authors_raw).removesuffix("等")):
        return "truncated_title_candidate"
    return ""


REVIEW_FIELDS = ["duplicate_source_key", "canonical_source_key",
                 "duplicate_title", "canonical_title", "evidence"]
REPORT_FIELDS = REVIEW_FIELDS + ["duplicate_id", "canonical_id",
                                 "duplicate_doi", "canonical_doi",
                                 "duplicate_year", "canonical_year", "status"]


def read_review(path):
    if not path:
        return []
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not set(REVIEW_FIELDS).issubset(reader.fieldnames or []):
                raise ValueError("Missing required review columns")
            rows = list(reader)
            if any(not all(row.get(k) and row[k].strip() for k in REVIEW_FIELDS)
                   for row in rows):
                raise ValueError("Empty review fields")
            return rows
    except (OSError, ValueError, TypeError) as exc:
        raise CommandError(f"Invalid duplicate review CSV: {exc}") from exc


def report_row(a, b, status, evidence=""):
    return {
        "duplicate_source_key": a.source_key, "canonical_source_key": b.source_key,
        "duplicate_title": a.title, "canonical_title": b.title, "evidence": evidence,
        "duplicate_id": a.pk, "canonical_id": b.pk, "duplicate_doi": a.doi,
        "canonical_doi": b.doi, "duplicate_year": a.publish_year,
        "canonical_year": b.publish_year, "status": status,
    }


class Command(BaseCommand):
    help = "Preview duplicate candidates or mark explicitly reviewed source rows."

    def add_arguments(self, parser):
        parser.add_argument("--review-csv", type=Path)
        parser.add_argument("--report", type=Path)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        if options["apply"] and not options["review_csv"]:
            raise CommandError("--apply requires an explicit --review-csv")
        with transaction.atomic():
            self.run_governance(options)

    def run_governance(self, options):
        papers = list(ResearchPaper.objects.select_for_update().order_by("id"))
        by_key = {p.source_key: p for p in papers}
        existing = {p.pk: p.duplicate_of_id for p in papers if p.duplicate_of_id}
        mapped = dict(existing)
        reviewed = {}
        for row in read_review(options["review_csv"]):
            a = by_key.get(row["duplicate_source_key"])
            b = by_key.get(row["canonical_source_key"])
            if not a or not b or a.pk == b.pk:
                raise CommandError("Unknown or self-referencing duplicate source key")
            if a.title != row["duplicate_title"] or b.title != row["canonical_title"]:
                raise CommandError(f"Source title changed; review again: {a.pk}, {b.pk}")
            if a.pk in reviewed:
                raise CommandError(f"Repeated duplicate row: {a.pk}")
            if not title_compatible(a.title, b.title):
                raise CommandError(f"Incompatible titles; refusing to mark: {a.pk}, {b.pk}")
            da, db = doi_key(a.doi), doi_key(b.doi)
            if da and db and da != db:
                raise CommandError(f"Conflicting nonempty DOIs: {a.pk}, {b.pk}")
            if a.pk in mapped and mapped[a.pk] != b.pk:
                raise CommandError(f"Cannot change previously reviewed root: {a.pk}")
            mapped[a.pk] = b.pk
            reviewed[a.pk] = (a, b, row["evidence"].strip())
        if any(src == root or root in mapped for src, root in mapped.items()):
            raise CommandError("Duplicate chains or cycles are not allowed.")

        report = []
        for a, b, evidence in reviewed.values():
            report.append(report_row(a, b, "already_marked" if a.pk in existing
                                     else "approved_to_mark", evidence))
        stats = Counter()
        for a, b in combinations(papers, 2):
            if mapped.get(a.pk, a.pk) == mapped.get(b.pk, b.pk):
                continue
            reason = candidate_reason(a, b)
            if reason:
                report.append(report_row(a, b, reason))
                stats[reason] += 1

        path = options["report"] or (
            Path(settings.BASE_DIR) / "data_import/import_reports" /
            ("paper_duplicate_report_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".csv"))
        if options["review_csv"] and path.resolve() == options["review_csv"].resolve():
            raise CommandError("Report cannot overwrite review CSV")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=REPORT_FIELDS)
                writer.writeheader()
                writer.writerows(report)
        except OSError as exc:
            raise CommandError(f"Cannot create report: {exc}") from exc

        links = list(ResearchPaperAuthor.objects.values_list("paper_id", "teacher_id"))
        pairs = {(mapped.get(p, p), t) for p, t in links}
        if options["apply"]:
            for a, b, evidence in reviewed.values():
                if a.pk not in existing:
                    ResearchPaper.objects.filter(pk=a.pk).update(
                        duplicate_of_id=b.pk, duplicate_evidence=evidence)
        self.stdout.write(f"Raw source records: {len(papers)}")
        self.stdout.write(f"Previously marked duplicates: {len(existing)}")
        self.stdout.write(f"New approved duplicate marks: {len(set(mapped)-set(existing))}")
        self.stdout.write(f"Projected canonical records: {len(papers)-len(mapped)}")
        self.stdout.write(f"Original author links (preserved): {len(links)}")
        self.stdout.write(f"Projected distinct canonical author pairs: {len(pairs)}")
        self.stdout.write(f"Projected canonical records with authors: {len({p for p,t in pairs})}")
        self.stdout.write(f"Teachers with links: {len({t for p,t in pairs})}")
        for key in sorted(stats):
            self.stdout.write(f"Unresolved {key}: {stats[key]}")
        self.stdout.write(f"Audit report: {path}")
        if options["apply"]:
            self.stdout.write(f"Applied. Canonical records: {canonical_papers().count()}; "
                              f"canonical author pairs: {canonical_author_pairs().count()}")
        else:
            self.stdout.write("Preview only; database unchanged.")
