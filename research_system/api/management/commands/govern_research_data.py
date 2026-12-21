"""Idempotent, reviewable public-source enrichment; never fabricate missing records."""
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count
from api.models import ResearchPaper, ResearchPaperAuthor, Project, Achievement
from api.real_research_views import roster, record_type, Snapshot

DATA = Path(__file__).resolve().parents[2] / "data" / "verified_research_2025_2026.json"
TAGS = {"paper": "论文", "book": "著作", "translation": "译著", "award": "奖项",
        "project": "项目", "report": "研究报告", "consultation": "决策咨询", "standard": "标准"}

def key(text):
    return re.sub(r"[^\w\u4e00-\u9fff]", "", unicodedata.normalize("NFKC", text or "").casefold())

def names(text):
    text = re.sub(r"\[[^\]]+\]|【[^】]+】", "", text or "")
    result = []
    for token in re.split(r"[、，,；;\s]+", text):
        token = re.sub(r"(老师|教授|等|译|著)+$", "", token.strip())
        if re.fullmatch(r"[\u4e00-\u9fff]{2,4}", token):
            result.append(token)
    return list(dict.fromkeys(result))

def is_truncated(title):
    return bool(re.search(r"(?:…|\.\.\.)\s*[》”]?$", title or ""))

class Command(BaseCommand):
    help = "Audit, enrich and link public research records (dry-run unless --apply)."
    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--audit", default="research_governance_audit.json")

    def handle(self, *args, **opts):
        with transaction.atomic():
            before = Snapshot()
            teachers = defaultdict(list)
            for teacher in roster():
                teachers[teacher.real_name].append(teacher)
            canonical = list(ResearchPaper.objects.filter(duplicate_of__isnull=True))
            exact = defaultdict(list)
            for row in canonical:
                exact[key(row.title)].append(row)
            changes = Counter()
            review = []
            for item in json.loads(DATA.read_text(encoding="utf-8")):
                # Distinct source publications may mention the same research work.
                source_key = hashlib.sha256(("public-governance-v1|" + item["url"] + "|" + key(item["title"])).encode()).hexdigest()
                if ResearchPaper.objects.filter(source_key=source_key).exists():
                    continue
                author_names = set(names(item["authors"]))
                candidates = [r for r in exact[key(item["title"])]
                              if r.publish_year == item["year"] and author_names.intersection(names(r.authors_raw))]
                if not candidates:
                    candidates = [r for r in canonical if is_truncated(r.title)
                                  and len(key(r.title)) >= 12 and key(item["title"]).startswith(key(r.title))
                                  and r.publish_year == item["year"]
                                  and author_names.intersection(names(r.authors_raw))]
                if len(candidates) > 1:
                    review.append({"title":item["title"], "reason":"multiple canonical matches", "ids":[r.pk for r in candidates]})
                    continue
                if not candidates and exact[key(item["title"])]:
                    review.append({"title":item["title"], "reason":"exact title but different year or author; review before import", "ids":[r.pk for r in exact[key(item["title"])] ]})
                    continue
                root = candidates[0] if candidates else None
                raw = ResearchPaper.objects.create(source_key=source_key, title=item["title"],
                    authors_raw="["+TAGS[item["type"]]+"]"+item["authors"],
                    journal=item["journal"], publish_date=item["date"], publish_year=item["year"],
                    keywords=item.get("keywords",""), official_url=item["url"],
                    source_flags="学院官网公开成果", duplicate_of=root,
                    duplicate_evidence="官网完整题名、作者与年份一致" if root else "")
                if root:
                    changes["source_rows_added"] += 1
                    if is_truncated(root.title):
                        old_title = root.title
                        root.title = item["title"]
                        root.save(update_fields=["title"])
                        review.append({"id":root.pk,"previous_title":old_title,"verified_title":root.title,"source":item["url"]})
                        changes["titles_repaired"] += 1
                else:
                    canonical.append(raw)
                    exact[key(raw.title)].append(raw)
                    changes["new_canonical"] += 1
            # Link non-paper archive entries using their explicit, unique roster names.
            # Preserve ambiguous names, collective announcements and existing author links.
            snap = Snapshot()
            for pk, rows in snap.sources.items():
                kind = snap.types[pk]
                official = any("学院官网公开成果" in r["source_flags"] for r in rows)
                if kind == "paper" and not official:
                    continue
                if kind not in {"paper","book","translation","award","project","report","consultation","standard"}:
                    continue
                for row in rows:
                    raw = row["authors_raw"]
                    if kind == "paper" and "学院官网公开成果" not in row["source_flags"]:
                        continue
                    for order, name in enumerate(names(raw),1):
                        if len(teachers[name]) != 1:
                            review.append({"id":pk,"author":name,"reason":"name absent or ambiguous in roster"})
                            continue
                        _, created = ResearchPaperAuthor.objects.get_or_create(
                            paper_id=pk, teacher=teachers[name][0],
                            defaults={"raw_author_name":name,"author_order":order,
                                      "match_method":"public_explicit_name",
                                      "evidence":"来源明确署名与学院唯一教师姓名一致；保留原始来源记录"})
                        changes["author_links"] += int(created)
            after = Snapshot()
            for pk, row in after.records.items():
                if is_truncated(row["title"]):
                    review.append({"id":pk,"title":row["title"],"reason":"incomplete title, no confirmed full source"})
            from api.presentation_data import department_archive
            from api.models import Dept
            report = {"mode":"apply" if opts["apply"] else "dry-run",
                      "before":dict(Counter(before.types.values())),
                      "after":dict(Counter(after.types.values())),
                      "changes":dict(changes),
                      "year_types": [{"year":y,"type":k,"count":v} for (y,k),v in
                                     sorted(Counter((after.records[pk]["publish_year"],k) for pk,k in after.types.items()).items(),key=lambda x:(x[0][0] or 0,x[0][1]))],
                      "departments":{dept.dept_name:{str(y):department_archive(dept,y)["types"] for y in (2025,2026)} for dept in Dept.objects.all()},
                      "legacy_projects": list(Project.objects.values("is_demo","data_source").annotate(count=Count("id"))),
                      "legacy_achievements": list(Achievement.objects.values("is_demo","data_source").annotate(count=Count("id"))),
                      "review": review}
            for model, field in ((Project,"project_name"), (Achievement,"title")):
                for group in model.objects.values(field,"data_source","is_demo").annotate(n=Count("pk")).filter(n__gt=1):
                    review.append({"model":model.__name__,"reason":"repeated title; check provenance",**group})
            Path(opts["audit"]).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
            if not opts["apply"]:
                transaction.set_rollback(True)
        self.stdout.write(json.dumps({k:report[k] for k in ("mode","before","after","changes")},ensure_ascii=False))
        self.stdout.write("Audit: "+opts["audit"])
