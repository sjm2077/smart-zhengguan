"""Read-only research source APIs, independent of legacy/demo analytics."""
import re
import csv
from collections import Counter, defaultdict
from itertools import combinations
from urllib.parse import urlsplit

from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_GET

from .models import ResearchPaper, ResearchPaperAuthor, TeacherEducation, User, Dept
from .year_scope import DISPLAY_YEARS
from .research_data import canonical_author_pairs, canonical_papers


TYPE_LABELS = {
    "unclassified": "其他科研记录", "paper": "期刊论文",
    "book": "著作", "translation": "译著", "award": "奖项",
    "project": "项目", "conflicting": "类型待核",
    "report": "研究报告", "consultation": "决策咨询", "standard": "标准",
}
_TAGS = {"论文": "paper", "著作": "book", "编著": "book",
         "译著": "translation", "奖项": "award", "项目": "project",
         "研究报告": "report", "决策咨询": "consultation", "标准": "standard"}
_TAG_RE = re.compile(r"[\[【]\s*(论文|著作|编著|译著|奖项|项目|研究报告|决策咨询|标准)\s*[\]】]")
SCOPE = "canonical_imported_records"
FIELDS = ("id", "duplicate_of_id", "title", "authors_raw", "journal",
          "publish_date", "publish_year", "keywords", "doi", "source_flags")


def roster():
    return User.objects.filter(role="teacher", employee_no__isnull=False).exclude(employee_no="")


def teacher_payload(teacher):
    return {"id": teacher.pk, "employee_no": teacher.employee_no, "name": teacher.real_name,
            "title": teacher.title, "department": teacher.dept.dept_name if teacher.dept else ""}


def record_type(sources):
    tags = {_TAGS[tag] for row in sources for field in ("authors_raw", "title")
            for tag in _TAG_RE.findall(row[field] or "")}
    if len(tags) > 1:
        return "conflicting"
    if tags:
        kind = next(iter(tags))
        if kind == "book" and any(re.search(r"著[，,、 ]*[^，,、]{2,12}译(?:$|[，,、])", r.get("authors_raw", "")) for r in sources):
            return "translation"
        return kind
    # Journal metadata or explicit paper/abstract source identifies a paper,
    # not a journal tier or a citation count.
    if any((row.get("journal") or "").strip() or "论文全文摘要表" in (row.get("source_flags") or "")
           for row in sources):
        return "paper"
    return "unclassified"


class Snapshot:
    """Load source metadata and deduplicated teacher pairs in bounded query count."""
    def __init__(self):
        self.teachers = {t.pk: t for t in roster().select_related("dept")}
        self.records = {r["id"]: r for r in canonical_papers().order_by().values(*FIELDS)}
        self.sources = defaultdict(list)
        self.root_by_id = {}
        for row in ResearchPaper.objects.order_by("id").values(*FIELDS):
            root = row["duplicate_of_id"] or row["id"]
            if root in self.records:
                self.sources[root].append(row)
                self.root_by_id[row["id"]] = root
        self.types = {pk: record_type(rows) for pk, rows in self.sources.items()}
        self.author_ids = defaultdict(set)
        for pair in canonical_author_pairs():
            pk, teacher_id = pair["canonical_paper_id"], pair["teacher_id"]
            if pk in self.records and teacher_id in self.teachers:
                self.author_ids[pk].add(teacher_id)

    def authors(self, pk):
        ids = sorted(self.author_ids.get(pk, ()), key=lambda tid: self.teachers[tid].employee_no)
        return [teacher_payload(self.teachers[tid]) for tid in ids]

    def item(self, pk):
        record = self.records[pk]
        kind = self.types.get(pk, "unclassified")
        return {**{k: record[k] for k in ("id", "title", "authors_raw", "journal",
                                         "publish_date", "publish_year", "keywords", "doi")},
                "record_type": kind, "record_type_label": TYPE_LABELS[kind],
                "source_count": len(self.sources[pk]), "linked_teachers": self.authors(pk)}

    def matches_text(self, pk, query):
        q = query.strip().casefold()
        return not q or any(q in (row[field] or "").casefold() for row in self.sources[pk]
                            for field in ("title", "authors_raw", "journal", "keywords", "doi")) or any(
            q in self.teachers[tid].real_name.casefold() or q in self.teachers[tid].employee_no.casefold()
            for tid in self.author_ids.get(pk, ()))

    def sorted_ids(self, ids):
        return sorted(ids, key=lambda pk: (-(self.records[pk]["publish_year"] or 0),
                                           self.records[pk]["title"], pk))


def response(data):
    return JsonResponse({"scope": SCOPE, **data}, json_dumps_params={"ensure_ascii": False})


def error(message, status=400):
    return JsonResponse({"error": message}, status=status, json_dumps_params={"ensure_ascii": False})


def positive_int(request, name, default, maximum):
    raw = request.GET.get(name)
    if raw is None:
        return default
    try:
        number = int(raw)
    except (ValueError, TypeError):
        raise ValueError(f"{name} 参数无效")
    if not 1 <= number <= maximum:
        raise ValueError(f"{name} 参数超出范围")
    return number


def matched_education():
    return TeacherEducation.objects.filter(match_status="matched", teacher_id__in=roster().values("pk"))


def distribution(snapshot, ids):
    years = Counter(snapshot.records[pk]["publish_year"] for pk in ids)
    types = Counter(snapshot.types.get(pk, "unclassified") for pk in ids)
    return {"by_year": [{"year": y, "count": n} for y, n in sorted(years.items(), key=lambda item: item[0] or 0)],
            "by_type": [{"type": key, "label": TYPE_LABELS[key], "count": types[key]}
                        for key in TYPE_LABELS if types[key]]}


@require_GET
def overview(request):
    snap = Snapshot()
    education = matched_education()
    raw_count = ResearchPaper.objects.count()
    total_education = TeacherEducation.objects.count()
    matched_count = education.count()
    teachers_with_records = set().union(*snap.author_ids.values())
    return response({
        "available_years": DISPLAY_YEARS,
        "departments": list(Dept.objects.order_by("dept_name").values_list("dept_name",flat=True)),
        "record_types": [{"type":k,"label":v} for k,v in TYPE_LABELS.items()],
        "raw_records": raw_count, "canonical_records": len(snap.records),
        "marked_duplicates": ResearchPaper.objects.filter(duplicate_of__isnull=False).count(),
        "raw_author_links": ResearchPaperAuthor.objects.count(),
        "canonical_author_pairs": sum(map(len, snap.author_ids.values())),
        "records_with_linked_teachers": len(snap.author_ids),
        "roster_teachers": len(snap.teachers),
        "teachers_with_records": len(teachers_with_records),
        "education_records": total_education, "matched_education_records": matched_count,
        "education_records_not_matched_to_roster": total_education - matched_count,
        "teachers_with_education": education.order_by().values("teacher_id").distinct().count(),
        **distribution(snap, snap.records),
    })


@require_GET
def records(request):
    try:
        page = positive_int(request, "page", 1, 1000000)
        page_size = positive_int(request, "page_size", 20, 100)
        year = positive_int(request, "year", None, 9999)
    except ValueError as exc:
        return error(str(exc))
    kind = request.GET.get("record_type", "").strip()
    if kind and kind not in TYPE_LABELS:
        return error("record_type 参数无效")
    q = request.GET.get("q", "").strip().casefold()
    if len(q) > 300:
        return error("q 参数过长")
    employee_no = request.GET.get("employee_no", "").strip()
    dept = request.GET.get("dept", "").strip()
    try:
        teacher_id = positive_int(request, "teacher_id", None, 2147483647)
    except ValueError as exc:
        return error(str(exc))
    snap = Snapshot()
    ids = set(snap.records)
    if request.GET.get("record_scope") == "achievement":
        ids = {pk for pk in ids if snap.types[pk] != "project"}
    if dept or teacher_id is not None:
        teacher_ids = {pk for pk,t in snap.teachers.items()
                       if (not dept or (t.dept and t.dept.dept_name == dept))
                       and (teacher_id is None or pk == teacher_id)}
        ids = {pk for pk in ids if snap.author_ids.get(pk,set()) & teacher_ids}
    if employee_no:
        teacher_ids = {pk for pk, t in snap.teachers.items() if t.employee_no == employee_no}
        if not teacher_ids:
            return error("未找到对应教师", 404)
        ids = {pk for pk in ids if snap.author_ids.get(pk, set()) & teacher_ids}
    if year is not None:
        ids = {pk for pk in ids if snap.records[pk]["publish_year"] == year}
    if kind:
        ids = {pk for pk in ids if snap.types.get(pk, "unclassified") == kind}
    if q:
        ids = {pk for pk in ids if snap.matches_text(pk, q)}
    ranked = snap.sorted_ids(ids)
    if request.GET.get("format") == "csv":
        result = HttpResponse(content_type="text/csv; charset=utf-8")
        result["Content-Disposition"] = 'attachment; filename="research-achievements.csv"'
        result.write("\ufeff")
        writer = csv.writer(result)
        def safe(value):
            value = "" if value is None else str(value)
            return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t","\r","\n")) else value
        writer.writerow(["成果名称","作者","所属系别","成果类型","发表年份","期刊/来源","关键词","DOI"])
        for pk in ranked:
            item = snap.item(pk)
            teachers = item["linked_teachers"]
            writer.writerow([safe(v) for v in (item["title"],item["authors_raw"] or "、".join(t["name"] for t in teachers),
                "、".join(sorted({t["department"] for t in teachers if t["department"]})),
                item["record_type_label"],item["publish_year"],item["journal"],item["keywords"],item["doi"])])
        return result
    start = (page - 1) * page_size
    return response({"total": len(ranked), "page": page, "page_size": page_size,
                     "matched_teachers": len(set().union(*(snap.author_ids.get(pk,set()) for pk in ranked))),
                     "author_pairs": sum(len(snap.author_ids.get(pk,())) for pk in ranked),
                     **distribution(snap, ranked),
                     "items": [snap.item(pk) for pk in ranked[start:start+page_size]]})


def source_url(value):
    value = (value or "").strip()
    if not value or any(ord(ch) < 32 for ch in value):
        return ""
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() in {"http", "https"} and parsed.hostname and not parsed.username and not parsed.password:
            return value
    except ValueError:
        pass
    # The original relative URL is retained separately but isn't made clickable.
    return ""


@require_GET
def record_detail(request, record_id):
    snap = Snapshot()
    pk = snap.root_by_id.get(record_id)
    if pk is None:
        return error("未找到科研记录", 404)
    source_rows = ResearchPaper.objects.filter(pk__in=[r["id"] for r in snap.sources[pk]]).order_by("pk")
    sources = []
    root = None
    for row in source_rows:
        if row.pk == pk:
            root = row
        sources.append({"id": row.pk, "title": row.title, "authors_raw": row.authors_raw,
                        "journal": row.journal, "publish_year": row.publish_year,
                        "abstract": row.abstract, "keywords": row.keywords, "funding": row.funding,
                        "doi": row.doi, "source_flags": row.source_flags,
                        "cnki_url": source_url(row.cnki_url),
                        "official_url": source_url(row.official_url),
                        "official_url_raw": row.official_url})
    if root is None:
        return error("未找到科研记录", 404)
    return response({**snap.item(pk), "requested_id": record_id, "canonical_id": pk,
                     "abstract": root.abstract, "funding": root.funding, "sources": sources})


def coordinates(row):
    if row.longitude is None or row.latitude is None:
        return None
    if not (-180 <= row.longitude <= 180 and -90 <= row.latitude <= 90):
        return None
    if row.longitude == 0 and row.latitude == 0:
        return None
    return float(row.longitude), float(row.latitude)


@require_GET
def teachers(request):
    items = [teacher_payload(t) for t in roster().select_related("dept").order_by("real_name", "pk")]
    return response({"total": len(items), "items": items})


@require_GET
def teacher_detail(request, employee_no):
    snap = Snapshot()
    teacher = next((t for t in snap.teachers.values() if t.employee_no == employee_no), None)
    if teacher is None:
        return error("未找到对应教师", 404)
    ids = snap.sorted_ids(pk for pk, tids in snap.author_ids.items() if teacher.pk in tids)
    education = []
    for row in matched_education().filter(teacher=teacher).order_by("degree_stage", "institution_name", "id"):
        coords = coordinates(row)
        education.append({"degree_stage": row.degree_stage, "institution_name": row.institution_name,
                          "longitude": coords[0] if coords else None, "latitude": coords[1] if coords else None})
    return response({"teacher": teacher_payload(teacher), "record_count": len(ids),
                     **distribution(snap, ids), "recent_records": [snap.item(pk) for pk in ids[:10]],
                     "education_records": education})


@require_GET
def cooperation(request):
    try:
        year = positive_int(request, "year", None, 9999)
    except ValueError as exc:
        return error(str(exc))
    snap = Snapshot()
    edges = Counter()
    works = Counter()
    for pk, tids in snap.author_ids.items():
        if snap.types.get(pk) not in {"unclassified", "paper", "book", "translation"}:
            continue
        if year is not None and snap.records[pk]["publish_year"] != year:
            continue
        works.update(tids)
        edges.update(combinations(sorted(tids), 2))
    return response({
        "relationship": "shared_authorship_of_imported_records",
        "excluded_types": ["award", "project", "conflicting"],
        "nodes": [{"id": snap.teachers[tid].employee_no, **teacher_payload(snap.teachers[tid]),
                   "record_count": count} for tid, count in sorted(works.items())],
        "edges": [{"source": snap.teachers[a].employee_no, "target": snap.teachers[b].employee_no,
                   "weight": count} for (a, b), count in sorted(edges.items(), key=lambda item: (-item[1], item[0]))],
    })


@require_GET
def education_map(request):
    groups = defaultdict(lambda: {"count": 0, "teachers": set(), "degree_stages": Counter()})
    unmappable = 0
    total = 0
    for row in matched_education().order_by("id"):
        total += 1
        coords = coordinates(row)
        institution = row.institution_name.strip()
        if coords is None or not institution:
            unmappable += 1
            continue
        data = groups[(institution, *coords)]
        data["count"] += 1
        data["teachers"].add(row.teacher_id)
        data["degree_stages"][row.degree_stage or "未标记"] += 1
    items = [{"institution_name": name, "longitude": lon, "latitude": lat,
              "record_count": data["count"], "teacher_count": len(data["teachers"]),
              "degree_stages": dict(data["degree_stages"])}
             for (name, lon, lat), data in sorted(groups.items())]
    return response({"matched_records": total, "mapped_records": total - unmappable,
                     "unmappable_records": unmappable, "items": items})
