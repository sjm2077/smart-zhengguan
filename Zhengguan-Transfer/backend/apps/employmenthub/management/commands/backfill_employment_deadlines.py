"""Reparse saved public announcements without network requests or teacher overwrites."""
import re
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.employmenthub.models import Opportunity
from apps.employmenthub.registration import enrich_registration


class Command(BaseCommand):
    help = "Preview deadline corrections from stored public text; --apply writes audited changes."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        changed = identified = protected = 0
        with transaction.atomic():
            for row in Opportunity.objects.select_for_update().exclude(source_id=None):
                if row.review_state == "已核对" or any(
                    isinstance(v, dict) and (v.get("type") == "老师更正" or "sourceCandidate" in v)
                    for v in (row.revisions or [])
                ):
                    protected += 1
                    continue
                metadata = dict(row.metadata or {})
                # Legacy SDU rows kept the list's date only in their summary.
                if row.source.adapter == "sdu_recruitment":
                    match = re.search(r"校就业网标注截止日期\s*(\d{4}-\d{2}-\d{2})", row.summary)
                    if match:
                        metadata["sourceListedDeadlineDate"] = match.group(1)
                value = enrich_registration({"requirements": row.requirements,
                    "registration_start": row.registration_start, "registration_end": row.registration_end,
                    "metadata": metadata})
                fields = ("registration_start", "registration_end", "metadata")
                updates = {key: value.get(key) for key in fields if getattr(row, key) != value.get(key)}
                if not updates:
                    continue
                changed += 1
                if not row.registration_end and not row.metadata.get("deadlineDate") and (
                        value.get("registration_end") or value["metadata"].get("deadlineDate")):
                    identified += 1
                if options["apply"]:
                    previous = {"end": row.registration_end.isoformat() if row.registration_end else None,
                                "date": row.metadata.get("deadlineDate")}
                    for key, content in updates.items():
                        setattr(row, key, content)
                    row.revisions = (row.revisions + [{"at": timezone.now().isoformat(),
                        "kind": "deadline_reparsed", "previousDeadline": previous,
                        "note": "从已保存的公开正文重新识别截止日期，保留原文精度"}])[-20:]
                    # Keep the source hash; the next real sync establishes its new parser output.
                    row.save(update_fields=[*updates, "revisions", "updated_at"])
        self.stdout.write(f'{"Applied" if options["apply"] else "Preview"}: changed={changed}, newly_identified={identified}, protected={protected}')
