"""Presentation statistics: published aggregates and imported records stay separate."""
from collections import Counter
from itertools import combinations

from .models import ResearchPaper, User
from .research_data import canonical_author_pairs


# Published annual figures, not inferred project rows or grant budgets.
PUBLIC_2024 = {
    "year": 2024, "national": 7, "provincial": 18, "horizontal": 20,
    "cssci": 81, "monograph": 10, "vertical": 37,
    "source_url": "https://pspa.sdu.edu.cn/info/1081/17019.htm",
}


def teacher_records(teacher):
    pairs = canonical_author_pairs().filter(teacher_id=teacher.pk)
    from django.db.models import Q
    return ResearchPaper.objects.filter(pk__in=pairs.values("canonical_paper_id"),
                                        duplicate_of__isnull=True).exclude(Q(authors_raw__contains="[项目]") | Q(title__contains="[项目]"))


def coauthor_graph(teacher_id=None, year=None):
    """Count each canonical work once per pair. Do not infer project collaboration."""
    from .real_research_views import Snapshot
    snap = Snapshot()
    weights = Counter()
    for pk, ids in snap.author_ids.items():
        if snap.types.get(pk) not in {"unclassified", "paper", "book", "translation"}:
            continue
        if year is not None and snap.records[pk]["publish_year"] != year:
            continue
        for a, b in combinations(sorted(ids), 2):
            if teacher_id is None or teacher_id in (a, b):
                weights[(a, b)] += 1
    ids = {tid for pair in weights for tid in pair}
    nodes = [{"id": str(tid), "name": snap.teachers[tid].real_name,
              "category": 0, "symbolSize": 22} for tid in sorted(ids)]
    links = [{"source": str(a), "target": str(b), "value": n,
              "source_name": snap.teachers[a].real_name, "target_name": snap.teachers[b].real_name,
              "is_demo": False, "lineStyle": {"width": min(5, 1+n), "opacity": .85}}
             for (a, b), n in sorted(weights.items())]
    return {"nodes": nodes, "links": links, "total": len(links),
            "summary": {"existing_records": len(links), "demo_records": 0},
            "has_demo_data": False, "relationship": "shared_authorship"}


def real_record_distribution(teacher=None, year=None):
    """Separate canonical research archive by year/type; no legacy mock rows."""
    from .real_research_views import Snapshot, TYPE_LABELS
    snap = Snapshot()
    ids = [pk for pk in snap.records
           if snap.types[pk] != "project" and (teacher is None or teacher.pk in snap.author_ids.get(pk, ()))
           and (year is None or snap.records[pk]["publish_year"] == year)]
    count = Counter(snap.types[pk] for pk in ids)
    return [{"name": TYPE_LABELS[k], "value": v} for k, v in count.most_common()]


def department_archive(dept, year=None):
    from .real_research_views import Snapshot, TYPE_LABELS
    from .research_analysis import archive_directions, keyword_cloud, geo_mentions
    from types import SimpleNamespace
    snap = Snapshot()
    ids = [pk for pk, tids in snap.author_ids.items()
           if any(snap.teachers[tid].dept_id == dept.pk for tid in tids)
           and (year is None or snap.records[pk]["publish_year"] == year)]
    ids = snap.sorted_ids([pk for pk in ids if snap.types[pk] != "project"])
    rows = [snap.records[pk] for pk in ids]
    kinds = Counter(snap.types[pk] for pk in ids)
    years = Counter(r["publish_year"] for r in rows)
    # Count each canonical work once per matching direction, including richer duplicate source metadata.
    direction_by_id = {pk: archive_directions(dept.dept_name, " ".join(" ".join((r.get("title") or "", r.get("keywords") or "")) for r in snap.sources[pk])) for pk in ids}
    directions = Counter(label for labels in direction_by_id.values() for label in labels)
    by_year_type = Counter((snap.records[pk]["publish_year"], snap.types[pk]) for pk in ids)
    structure_data = [{"name": TYPE_LABELS[k], "value": kinds[k]} for k in ("paper", "book", "translation", "report", "consultation", "award", "standard", "unclassified", "conflicting") if kinds[k] or k not in {"unclassified", "conflicting"}]
    if not ids:
        structure_data = []
    structure_title = "科研成果类型占比"
    # Merge keywords from source rows once per canonical work.
    enriched_rows = [SimpleNamespace(title=snap.records[pk]["title"],
                      keywords="；".join(dict.fromkeys(r.get("keywords") or "" for r in snap.sources[pk])))
                     for pk in ids]
    geo_by_id = {pk: geo_mentions(" ".join((r.get("title") or "")+" "+(r.get("keywords") or "") for r in snap.sources[pk])) for pk in ids}
    locations = set(name for matches in geo_by_id.values() for name in matches)
    regions = Counter(region for matches in geo_by_id.values() for region in set(matches.values()) if region)
    teacher_ids = {tid for pk in ids for tid in snap.author_ids[pk] if snap.teachers[tid].dept_id == dept.pk}
    return {
        "by_year_type": by_year_type,
        "regions": regions, "locations": sorted(locations), "teacher_ids":teacher_ids,
        "count": len(ids),
        "types": [{"name": TYPE_LABELS[k], "value": v} for k, v in kinds.most_common()],
        "directions": directions, "classified_count": sum(bool(v) for v in direction_by_id.values()),
        "structure_data": structure_data, "structure_title": structure_title,
        "years": years,
        "cloud": keyword_cloud(enriched_rows, department=dept.dept_name),
        "recent": [{"序号":i, "成果名称":snap.records[pk]["title"],
                    "负责人":"、".join(t["name"] for t in snap.authors(pk)),
                    "成果类型":TYPE_LABELS[snap.types[pk]], "类型":TYPE_LABELS[snap.types[pk]],
                    "年份":snap.records[pk]["publish_year"], "年度":snap.records[pk]["publish_year"],
                    "发布年份":snap.records[pk]["publish_year"]}
                   for i, pk in enumerate(ids[:10],1)]
    }
