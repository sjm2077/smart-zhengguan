"""Prepare review-only author candidates. Never create or update associations."""
import csv
import re
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from api.models import ResearchPaper, ResearchPaperAuthor, User
from .link_research_paper_authors import author_tokens, normal


HAN = r"[\u3400-\u9fff]"
COMPOUND = ("欧阳", "司马", "上官", "诸葛", "东方", "皇甫", "尉迟", "公孙",
            "慕容", "令狐", "司徒", "司空", "长孙", "夏侯", "端木", "百里")
# Common surname readings that differ from default character readings.
SURNAME = {"单": "shan", "解": "xie", "区": "ou", "仇": "qiu",
           "曾": "zeng", "查": "zha", "乐": "yue", "盖": "ge",
           "朴": "piao", "翟": "zhai", "尉迟": "yuchi"}
MARKED = re.compile(
    rf"^({HAN}{{2,5}})(?:等|\*+|[†‡]+|\d+|\(通讯作者\)|\(第一作者\))$"
)


def roman_words(value):
    value = unicodedata.normalize("NFKD", normal(value))
    value = "".join(c for c in value if not unicodedata.combining(c))
    if not re.fullmatch(r"[a-z .'-]+", value):
        return []
    return re.findall(r"[a-z]+", value)


def teacher_forms(name):
    """Return surname, full given-name and initial variants, not verified aliases."""
    name = normal(name)
    if re.fullmatch(HAN + r"{2,6}", name):
        from pypinyin import lazy_pinyin
        n = 2 if name.startswith(COMPOUND) else 1
        surname = name[:n]
        family = SURNAME.get(surname) or "".join(lazy_pinyin(surname))
        syllables = lazy_pinyin(name[n:])
        if not syllables:
            return None
        given = "".join(syllables)
        initials = {"".join(x[0] for x in syllables), given[0]}
        return family, given, initials, "generated_pinyin"
    words = roman_words(name)
    if len(words) >= 2:
        family, given = words[-1], "".join(words[:-1])
        initials = {"".join(x[0] for x in words[:-1]), given[0]}
        return family, given, initials, "roster_latin_name"
    return None


def parse_roman(raw):
    """Recognize a single name only; do not guess multi-author segmentation."""
    raw = normal(raw)
    # WOS abbreviation plus expanded name. Prefer expanded name; do not fall
    # back to a possibly misleading abbreviation when expansion is present.
    if "(" in raw or ")" in raw:
        match = re.fullmatch(r"([^()]+)\(([^()]+)\)", raw)
        if not match:
            return []
        raw = match.group(2).strip()
    if re.search(r"\b(?:and|et al)\b|[&/]", raw):
        return []
    if raw.count(",") == 1:
        last, first = raw.split(",")
        family, given = roman_words(last), roman_words(first)
        # Explicit surname, given name format. Multiword family is allowed.
        if family and given and len(family) <= 2 and len(given) <= 3:
            return [("".join(family), "".join(given))]
        return []
    if "," in raw:
        return []
    words = roman_words(raw)
    if not 2 <= len(words) <= 4:
        return []
    return [(words[0], "".join(words[1:])),
            (words[-1], "".join(words[:-1]))]


def candidate_matches(raw, teachers, forms):
    """All plausible roster candidates, no automatic identity decisions."""
    name = normal(raw)
    matches = {}
    marked = MARKED.fullmatch(name)
    if marked:
        for teacher in teachers:
            if normal(teacher.real_name) == marked.group(1):
                matches[teacher.pk] = "marked_chinese_exact_name"
        return matches
    variants = parse_roman(raw)
    for teacher_id, (family, given, initials, origin) in forms.items():
        if (family, given) in variants:
            matches[teacher_id] = "full_" + origin
        elif any(last == family and first in initials for last, first in variants):
            matches[teacher_id] = "initials_" + origin
    # Keep initials candidates even when a full spelling matches another
    # teacher. A single apparently stronger candidate must not hide ambiguity.
    return matches


FIELDS = [
    "source_key", "paper_id", "title", "publish_year", "doi", "official_url",
    "cnki_url", "source_flags", "author_order", "raw_author_name", "status",
    "candidate_names", "candidate_employee_no", "candidate_reasons",
    "already_linked_candidates", "employee_no", "evidence",
]


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class Command(BaseCommand):
    help = "Export second-pass author identity candidates; database is read-only."

    def add_arguments(self, parser):
        parser.add_argument("--output-dir", type=Path)

    def handle(self, *args, **options):
        try:
            import pypinyin  # noqa: F401
        except ImportError as exc:
            raise CommandError("Install: python -m pip install -r requirements-author-review.txt") from exc

        teachers = list(User.objects.filter(role="teacher", employee_no__isnull=False)
                        .exclude(employee_no="").order_by("id"))
        if not teachers:
            raise CommandError("No identified teachers found.")
        by_id = {t.pk: t for t in teachers}
        forms = {t.pk: f for t in teachers if (f := teacher_forms(t.real_name))}
        papers = list(ResearchPaper.objects.order_by("id"))
        links = list(ResearchPaperAuthor.objects.all())
        occupied = {(link.paper_id, link.author_order) for link in links}
        linked = {(link.paper_id, link.teacher_id) for link in links}
        candidate_rows, remaining_rows = [], []
        counts = Counter()
        potential_pairs = set()
        candidate_papers = set()
        candidate_teachers = set()
        for paper in papers:
            for order, (raw, usable) in enumerate(author_tokens(paper.authors_raw), 1):
                if (paper.pk, order) in occupied:
                    counts["already_linked_slots"] += 1
                    continue
                matches = candidate_matches(raw, teachers, forms) if usable else {}
                ids = sorted(matches)
                already = [tid for tid in ids if (paper.pk, tid) in linked]
                if not usable:
                    status = "source_needs_review"
                elif ids and len(already) == len(ids):
                    status = "already_linked_candidate"
                elif len(ids) > 1:
                    status = "ambiguous_candidates"
                elif ids:
                    reason = matches[ids[0]]
                    status = ("initials_candidate" if reason.startswith("initials_")
                              else "special_name_candidate" if reason.startswith("marked_")
                              else "full_name_candidate")
                elif re.search(r"[a-zA-Z]", raw) and not parse_roman(raw):
                    status = "complex_english_segment"
                else:
                    status = "no_candidate"
                counts[status] += 1
                row = {
                    "source_key": paper.source_key, "paper_id": paper.pk,
                    "title": paper.title, "publish_year": paper.publish_year,
                    "doi": paper.doi, "official_url": paper.official_url,
                    "cnki_url": paper.cnki_url, "source_flags": paper.source_flags,
                    "author_order": order, "raw_author_name": raw, "status": status,
                    "candidate_names": " | ".join(by_id[x].real_name for x in ids),
                    "candidate_employee_no": " | ".join(by_id[x].employee_no for x in ids),
                    "candidate_reasons": " | ".join(matches[x] for x in ids),
                    "already_linked_candidates": " | ".join(by_id[x].real_name for x in already),
                    # Only a human may fill these after checking the publication.
                    "employee_no": "", "evidence": "",
                }
                if ids and len(already) < len(ids):
                    candidate_rows.append(row)
                    for tid in ids:
                        if tid not in already:
                            potential_pairs.add((paper.pk, tid))
                            candidate_papers.add(paper.pk)
                            candidate_teachers.add(tid)
                else:
                    remaining_rows.append(row)

        output_dir = options["output_dir"] or (
            Path(settings.BASE_DIR) / "data_import/import_reports" /
            ("author_second_pass_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
        )
        try:
            # Exclusive directory creation avoids overwriting reviewed evidence.
            output_dir.mkdir(parents=True, exist_ok=False)
            write_csv(output_dir / "author_candidates.csv", FIELDS, candidate_rows)
            write_csv(output_dir / "unresolved_authors.csv", FIELDS, remaining_rows)
            alias_fields = ["teacher_name", "employee_no", "surname", "given_name",
                            "initials", "origin"]
            aliases = [{"teacher_name": by_id[tid].real_name,
                        "employee_no": by_id[tid].employee_no, "surname": family,
                        "given_name": given, "initials": " | ".join(sorted(initials)),
                        "origin": origin}
                       for tid, (family, given, initials, origin) in forms.items()]
            write_csv(output_dir / "teacher_romanization_candidates.csv", alias_fields, aliases)
        except OSError as exc:
            raise CommandError(f"Could not create new report directory: {exc}") from exc

        self.stdout.write(f"Teachers in scope: {len(teachers)}; papers: {len(papers)}")
        self.stdout.write(f"Existing database links: {len(links)}")
        for status in ("already_linked_slots", "full_name_candidate", "initials_candidate",
                       "special_name_candidate", "ambiguous_candidates",
                       "already_linked_candidate", "complex_english_segment",
                       "source_needs_review", "no_candidate"):
            self.stdout.write(f"{status}: {counts[status]}")
        self.stdout.write(f"Candidate rows for review: {len(candidate_rows)}")
        self.stdout.write(f"Possible new paper-teacher pairs (NOT verified): {len(potential_pairs)}")
        self.stdout.write(f"Candidate papers: {len(candidate_papers)}; candidate teachers: {len(candidate_teachers)}")
        self.stdout.write(f"Reports: {output_dir}")
        self.stdout.write("Read-only. No author links added or modified.")
