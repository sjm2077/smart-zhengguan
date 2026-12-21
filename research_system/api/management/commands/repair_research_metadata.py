"""Repair incomplete canonical titles from pre-verified official detail pages."""
import json
import re
from pathlib import Path
from collections import Counter
from django.core.management.base import BaseCommand
from django.db import transaction
from api.models import ResearchPaper
from api.management.commands.govern_research_data import key, is_truncated

DATA=Path(__file__).resolve().parents[2]/"data"/"verified_title_repairs.json"

def source_path(value):
    match=re.search(r"/info/\d+/\d+\.htm",value or "")
    return match.group() if match else ""

class Command(BaseCommand):
    help="Preview or apply verified title and source-keyword repairs. No new records or authors."
    def add_arguments(self, parser):
        parser.add_argument("--apply",action="store_true")
        parser.add_argument("--audit",default="research_metadata_repair_audit.json")

    def handle(self,*args,**opts):
        changes=Counter()
        review=[]
        edits=[]
        with transaction.atomic():
            roots=list(ResearchPaper.objects.filter(duplicate_of__isnull=True))
            by_source={r.source_key:r for r in roots}
            before=sum(is_truncated(r.title) for r in roots)
            for item in json.loads(DATA.read_text(encoding="utf-8")):
                r=by_source.get(item["source_key"])
                if not r:
                    review.append({"source_key":item["source_key"],"reason":"canonical source key not found"})
                    continue
                if r.title==item["title"]:
                    changes["already_repaired"]+=1
                    continue
                if item.get("doi") and item["doi"].casefold() not in (r.doi or "").casefold():
                    review.append({"id":r.pk,"reason":"DOI mismatch"});continue
                if r.title!=item["old_title"] or r.publish_year!=item["year"] or source_path(r.official_url)!=source_path(item["url"]) or not is_truncated(r.title) or not key(item["title"]).startswith(key(r.title)):
                    review.append({"id":r.pk,"reason":"source/title/year changed; no overwrite","current_title":r.title})
                    continue
                other=[x.pk for x in roots if x.pk!=r.pk and key(x.title)==key(item["title"])]
                if other:
                    review.append({"id":r.pk,"reason":"full title already exists; review duplicate evidence","other_ids":other,"title":item["title"]})
                    continue
                edits.append({"id":r.pk,"source":item.get("evidence_url",item["url"]),"old_title":r.title,"title":item["title"],"old_keywords":r.keywords})
                r.title=item["title"]
                fields=["title"]
                if not (r.keywords or "").strip() and item.get("keywords"):
                    r.keywords=item["keywords"]
                    fields.append("keywords")
                    changes["keywords_from_official"]+=1
                r.save(update_fields=fields)
                changes["titles_repaired"]+=1

            # Copy explicit keywords from confirmed duplicate sources, not inferred terms.
            for r in roots:
                if (r.keywords or "").strip():
                    continue
                raw=list(ResearchPaper.objects.filter(duplicate_of=r).exclude(keywords="").values_list("keywords",flat=True))
                unique={value.strip() for value in raw if value and value.strip()}
                if len(unique)==1:
                    value=unique.pop()
                    edits.append({"id":r.pk,"old_keywords":r.keywords,"keywords":value,"reason":"confirmed duplicate source metadata"})
                    r.keywords=value
                    r.save(update_fields=["keywords"])
                    changes["keywords_from_duplicates"]+=1
                elif len(unique)>1:
                    review.append({"id":r.pk,"reason":"multiple different source keyword sets; review"})
            for r in roots:
                if is_truncated(r.title):
                    review.append({"id":r.pk,"reason":"unresolved truncated title","title":r.title,"source":r.official_url})
            report={"mode":"apply" if opts["apply"] else "dry-run","before_truncated":before,
                    "after_truncated":sum(is_truncated(r.title) for r in roots),
                    "canonical_count":len(roots),"changes":dict(changes),"edits":edits,"review":review}
            Path(opts["audit"]).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
            if not opts["apply"]:
                transaction.set_rollback(True)
        self.stdout.write(json.dumps({k:v for k,v in report.items() if k not in {"edits","review"}},ensure_ascii=False))
        self.stdout.write("Audit: "+opts["audit"])
