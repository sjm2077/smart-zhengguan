"""Conservative registration dates with explicit precision and source evidence."""
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Asia/Shanghai")
STAMP = re.compile(
    r"(?:(?P<year>20\d{2})[年./-])?(?P<month>\d{1,2})[月./-](?P<day>\d{1,2})日?"
    r"(?:[（(](?:周|星期)[一二三四五六日天][）)])?"
    r"(?:(?P<period>上午|下午|晚上|中午)?(?P<hour>\d{1,2})[:：时点](?:(?P<minute>\d{1,2})分?)?)?"
)
STOP = r"[。；;\n]|另行通知|待定|笔试|面试|缴费|资格审查|资格复审|体检|公示|准考证"
RANGE_CUE = r"报名时间|报名日期|报名期限|(?:网上|网络)报名[。：:]?|简历投递时间|网申时间|申请时间|报名为|报名。"
END_CUE = r"报名表接收截止(?:时间|日期)?|招聘截止(?:时间|日期)?|(?:招聘)?简历投递时间(?:截至|截止)|报名截止(?:时间|日期|之日|日)?|报名时间截止(?:到|至)?|(?:简历)?投递截止(?:时间|日期)?|网申截止(?:时间|日期)?|申请截止(?:时间|日期)?"
PREFIX = r"(?:为|是|到|至)?[:：]?(?:北京时间)?[（(]?"


def decode(match, year=None):
    values = match.groupdict()
    actual_year = values["year"] or year
    if not actual_year:
        return None
    try:
        day = date(int(actual_year), int(values["month"]), int(values["day"]))
        stamp = None
        if values["hour"] is not None:
            hour, minute = int(values["hour"]), int(values["minute"] or 0)
            if values["period"] in {"下午", "晚上", "中午"} and 1 <= hour < 12:
                hour += 12
            if hour == 24 and minute == 0 and not values["period"]:
                stamp = datetime.combine(day + timedelta(days=1), datetime.min.time(), ZONE)
            else:
                stamp = datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZONE)
        return day, stamp
    except ValueError:
        return None


def registration_details(text):
    compact = re.sub(r"\s+", "", text or "")
    candidates, undated = [], []
    def add(match, evidence, year=None, start=None):
        value = decode(match, year)
        if not value and not match.group("year") and not year:
            undated.append(evidence[:180])
        if value:
            candidates.append({"date": value[0], "end": value[1], "start": start, "evidence": evidence[:220]})

    # A range must follow a registration cue and may not cross into another phase.
    for cue in re.finditer(RANGE_CUE, compact):
        segment = re.split(STOP, compact[cue.end():cue.end() + 200], maxsplit=1)[0]
        matches = list(STAMP.finditer(segment))
        if len(matches) >= 2:
            first, last = matches[:2]
            if re.fullmatch(r"(?:至|到|—|–|~|～|-)", segment[first.end():last.start()]):
                start = decode(first)
                finish = decode(last, first.group("year"))
                if start and finish and finish[0] >= start[0] and not (
                        start[1] and finish[1] and finish[1] < start[1]):
                    add(last, compact[cue.start():cue.end()] + segment[:last.end()],
                        first.group("year"), start[1])
        elif len(matches) == 1:
            match = matches[0]
            prefix = segment[:match.start()]
            if re.fullmatch(r"[:：]?(?:自)?(?:即日起|公告发布之日起|本公告发布之日起|发布之日起)(?:至|到)", prefix):
                add(match, compact[cue.start():cue.end()] + segment[:match.end()])

    for cue in re.finditer(END_CUE, compact):
        tail = compact[cue.end():cue.end() + 90]
        prefix = re.match(PREFIX, tail)
        match = STAMP.match(tail, prefix.end())
        if match:
            add(match, compact[cue.start():cue.end()] + tail[:match.end()])

    for cue in re.finditer(r"简历投递|网申|网上申请", compact):
        tail = compact[cue.end():cue.end()+65].lstrip("：:，,")
        match = STAMP.match(tail)
        if match and tail[match.end():].startswith("截止"):
            add(match, compact[cue.start():cue.end()] + tail[:match.end()] + "截止")

    # Standalone "截止时间" is accepted only inside a recruitment/application context.
    for cue in re.finditer(r"截止时间[:：]", compact):
        context = compact[max(0, cue.start()-250):cue.start()]
        if not re.search(r"报名|应聘|简历|网申", context) or re.search(r"面试|笔试|缴费|公示|体检|资格审查|报送", context[-35:]):
            continue
        tail = compact[cue.end():cue.end()+70]
        match = STAMP.match(tail)
        if match:
            add(match, context[-45:] + "截止时间：" + tail[:match.end()])

    # Explicit submission instructions: "...简历...于YYYY年MM月DD日前发送...".
    for match in STAMP.finditer(compact):
        before = compact[max(0, match.start()-150):match.start()]
        after = compact[match.end():match.end()+25]
        if before.endswith("于") and re.search(r"简历|报名表|应聘信息|应聘材料", before) and re.match(r"前(?:将.{0,12})?(?:发送|提交|投递|寄送|报送)", after):
            add(match, before[-80:] + compact[match.start():match.end()] + after)

    days = {v["date"] for v in candidates}
    precise = {v["end"] for v in candidates if v["end"]}
    if len(days) == 1 and len(precise) <= 1:
        chosen = next((v for v in candidates if v["end"]), candidates[0])
        starts = {v["start"] for v in candidates if v["start"]}
        return {"start": next(iter(starts)) if len(starts) == 1 else None,
                "end": chosen["end"], "date": chosen["date"].isoformat(),
                "precision": "minute" if chosen["end"] else "date",
                "note": "" if chosen["end"] else "仅公布日期，具体时刻请查看原文",
                "evidence": chosen["evidence"]}
    note = "多批次或多岗位截止时间不同，请查看原文" if candidates else (
        "招满即止 / 长期招聘，以原文为准" if re.search(r"招满即止|额满为止|长期招聘|长期有效", compact)
        else ("原文时间：" + undated[0] + "（年份未明确，请核对原文）" if undated else "未识别到明确报名截止日期，请查看原文及附件"))
    return {"start": None, "end": None, "date": None, "precision": "unknown",
            "note": note, "evidence": ""}


def enrich_registration(payload):
    value = dict(payload)
    info = registration_details(value.get("requirements", ""))
    metadata = dict(value.get("metadata") or {})
    for key in ("deadlineDate", "deadlinePrecision", "deadlineNote", "deadlineEvidence"):
        metadata.pop(key, None)
    # Adapters and manual corrections may already provide a verified exact timestamp.
    end = value.get("registration_end") or info["end"]
    if end:
        value["registration_end"] = end
        metadata.update(deadlinePrecision="minute", deadlineEvidence=info["evidence"])
    elif info["date"]:
        metadata.update(deadlineDate=info["date"], deadlinePrecision="date",
                        deadlineNote=info["note"], deadlineEvidence=info["evidence"])
    else:
        metadata.update(deadlinePrecision="unknown", deadlineNote=info["note"])
        # A platform expiry date is not necessarily the employer's application deadline.
        # Keep it visible as a separate reference, not a countdown.
    if not value.get("registration_start") and info["start"]:
        value["registration_start"] = info["start"]
    value["metadata"] = metadata
    return value
