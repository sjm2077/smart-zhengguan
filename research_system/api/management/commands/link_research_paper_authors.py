"""Link imported papers to identified teachers without inventing identities."""
import csv
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from api.models import ResearchPaper, ResearchPaperAuthor, User


def normal(value):
    return " ".join(unicodedata.normalize("NFKC", value or "").split()).casefold()


def author_tokens(raw):
    """Split explicit delimiters; English commas may be surname separators."""
    raw = unicodedata.normalize("NFKC", raw or "").strip()
    if not raw:
        return []
    # These rows can be awards, books, translations or projects, not papers.
    # Also reject contaminated author lists containing a title after a pipe.
    if raw.startswith("[") or "|" in raw:
        return [(raw, False)]
    result = []
    for part in re.split(r"[;；、\n]+", raw):
        part = part.strip()
        if not part:
            continue
        if re.fullmatch(r"[\u3400-\u9fff\s,，]+", part):
            for name in re.split(r"[\s,，]+", part):
                if name and name != "等":
                    result.append((name, True))
        else:
            result.append((part, True))
    return result


def name_keys(raw):
    # Full name only. Do not expand initials or transliterate Chinese names.
    name = normal(raw)
    keys = {name}
    for candidate in [name] + re.findall(r"\(([^()]+)\)", name):
        keys.add(candidate.strip())
        if candidate.count(",") == 1:
            last, first = (s.strip() for s in candidate.split(","))
            if re.fullmatch(r"[a-z][a-z'-]+", last) and re.fullmatch(
                r"[a-z][a-z'-]+(?: [a-z][a-z'-]+)*", first
            ):
                keys.add(first + " " + last)
    return keys - {""}


def find_candidates(raw, index):
    return set().union(*(index.get(key, set()) for key in name_keys(raw)))


def review_rows(path):
    if not path:
        return {}
    fields = {"source_key", "author_order", "raw_author_name",
              "employee_no", "evidence"}
    result = {}
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not fields.issubset(reader.fieldnames or []):
                raise ValueError("review CSV missing required columns")
            for row in reader:
                employee = row["employee_no"].strip()
                if not employee:
                    continue
                key = (row["source_key"], int(row["author_order"]))
                if key in result or not row["evidence"].strip():
                    raise ValueError("duplicate review row or missing evidence")
                result[key] = row
    except (OSError, ValueError, KeyError) as exc:
        raise CommandError(f"Invalid review CSV: {exc}") from exc
    return result


class Command(BaseCommand):
    help = "Preview or apply exact-name author links. Optional reviewed identities CSV."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--review-csv", type=Path)
        parser.add_argument("--report", type=Path, default=Path(
            settings.BASE_DIR) / "data_import/import_reports/paper_author_review.csv")

    def handle(self, *args, **options):
        with transaction.atomic():
            self.run_linking(options)

    def run_linking(self, options):
        teachers = list(User.objects.filter(role="teacher", employee_no__isnull=False)
                        .exclude(employee_no="").order_by("id"))
        if not teachers:
            raise CommandError("No teachers with employee_no; refusing to link.")
        if any(not t.employee_no.strip() for t in teachers):
            raise CommandError("Teacher employee_no contains whitespace-only values.")
        index = defaultdict(set)
        by_id = {t.pk: t for t in teachers}
        by_employee = {t.employee_no: t for t in teachers}
        for t in teachers:
            index[normal(t.real_name)].add(t.pk)
        reviews = review_rows(options["review_csv"])
        used_reviews = set()
        existing = {(x.paper_id, x.teacher_id): x for x in ResearchPaperAuthor.objects.all()}
        existing_slots = {(x.paper_id, x.author_order): x.teacher_id for x in existing.values()}
        report = []
        planned = {}
        counts = Counter()
        papers = list(ResearchPaper.objects.order_by("id"))
        for p in papers:
            tokens = author_tokens(p.authors_raw)
            if not tokens:
                counts["empty_papers"] += 1
            for order, (raw, usable) in enumerate(tokens, 1):
                key = (p.source_key, order)
                employee = ""
                evidence = ""
                teacher = None
                method = ""
                if key in reviews:
                    review = reviews[key]
                    used_reviews.add(key)
                    if review["raw_author_name"] != raw or not usable:
                        raise CommandError(f"Review does not match source author: {key}")
                    teacher = by_employee.get(review["employee_no"].strip())
                    if teacher is None:
                        raise CommandError(f"Review teacher not in identified roster: {key}")
                    method = "manual_review"
                    evidence = review["evidence"].strip()
                elif usable:
                    candidates = find_candidates(raw, index)
                    if len(candidates) == 1:
                        teacher = by_id[next(iter(candidates))]
                        method = "exact_normalized_name"
                    else:
                        status = "ambiguous" if candidates else "unmatched"
                else:
                    status = "source_needs_review"

                if teacher is not None:
                    employee = teacher.employee_no
                    pair = (p.pk, teacher.pk)
                    occupied = existing_slots.get((p.pk, order))
                    if occupied is not None and occupied != teacher.pk:
                        status = "conflicting_existing_link"
                        if method == "manual_review":
                            raise CommandError(f"Review conflicts with existing link: {key}")
                    elif pair in planned:
                        status = "duplicate_teacher_in_paper"
                    elif pair in existing:
                        old = existing[pair]
                        status = "already_linked"
                        if method == "manual_review" and old.author_order == order:
                            planned[pair] = (p, teacher, raw, order, method, evidence)
                            status = "review_existing"
                    else:
                        status = "new_link"
                        planned[pair] = (p, teacher, raw, order, method, evidence)
                counts[status] += 1
                report.append({
                    "source_key": p.source_key, "paper_id": p.pk, "title": p.title,
                    "author_order": order, "raw_author_name": raw,
                    "status": status, "teacher_name": teacher.real_name if teacher else "",
                    "candidate_employee_no": employee, "employee_no": "",
                    "evidence": "", "match_method": method,
                })

        if set(reviews) != used_reviews:
            raise CommandError("Review CSV contains unknown paper/author rows.")
        path = options["report"]
        if options["review_csv"] and path.resolve() == options["review_csv"].resolve():
            raise CommandError("Report must not overwrite the review input.")
        fields = ["source_key", "paper_id", "title", "author_order",
                  "raw_author_name", "status", "teacher_name",
                  "candidate_employee_no", "employee_no", "evidence", "match_method"]
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                writer.writerows(report)
        except OSError as exc:
            raise CommandError(f"Cannot write review report: {exc}") from exc

        if options["apply"]:
            for pair, (p, teacher, raw, order, method, evidence) in planned.items():
                if pair in existing:
                    ResearchPaperAuthor.objects.filter(pk=existing[pair].pk).update(
                        match_method=method, evidence=evidence)
                else:
                    ResearchPaperAuthor.objects.get_or_create(
                        paper=p, teacher=teacher, defaults={
                            "raw_author_name": raw, "author_order": order,
                            "match_method": method, "evidence": evidence,
                        })
        projected = set(existing) | set(planned)
        planned_papers = {p for p, t in projected}
        planned_teachers = {t for p, t in projected} & set(by_id)
        self.stdout.write(f"Teachers in scope: {len(teachers)}")
        self.stdout.write(f"Papers: {len(papers)}; with source authors: "
                          f"{sum(bool(p.authors_raw.strip()) for p in papers)}")
        for k in ("new_link", "already_linked", "review_existing", "unmatched",
                  "ambiguous", "source_needs_review", "duplicate_teacher_in_paper",
                  "conflicting_existing_link", "empty_papers"):
            self.stdout.write(f"{k}: {counts[k]}")
        self.stdout.write(f"Projected links: {len(projected)}; "
                          f"linked papers: {len(planned_papers)}; "
                          f"linked roster teachers: {len(planned_teachers)}")
        self.stdout.write(f"Review report: {path}")
        if options["apply"]:
            self.stdout.write(f"Applied; database links: {ResearchPaperAuthor.objects.count()}")
        else:
            self.stdout.write("Preview only; database unchanged. Use --apply to write.")
