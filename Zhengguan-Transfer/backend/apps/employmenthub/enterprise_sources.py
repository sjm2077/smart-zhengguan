"""Anonymous corporate recruitment published on university career sites."""
from collections import Counter
from datetime import timedelta
from urllib.parse import urlencode
import json
import re

from django.utils import timezone
from .collectors import CollectionError, PublicHTML, clean, parse_iso_date, attachments_from
from .expanded_collectors import base_payload
from .public_sources import safe_link

BNU_ORIGIN = "https://career.bnu.edu.cn"


def bnu_query(fetcher, action, data):
    raw = fetcher.get(BNU_ORIGIN + "/f/recruitmentinfo/" + action,
        data=urlencode(data).encode(), content_type="application/x-www-form-urlencoded", json_response=True)
    try:
        result = json.loads(raw)
    except (ValueError, TypeError) as error:
        raise CollectionError("北师大公开查询返回格式变化") from error
    if not isinstance(result, dict) or result.get("state") != 1 or not isinstance(result.get("object"), dict):
        raise CollectionError("北师大公开查询未获允许，停止此来源")
    return result["object"]


def parse_bnu_company(data, listing, source):
    row = data.get("recruitmentinfo") or {}
    if str(row.get("id", "")) != str(listing.get("id", "")) or not row.get("title"):
        raise CollectionError("企业招聘详情与目录不一致")
    if str(row.get("isFrontShow", "1")) != "1":
        return None
    company = row.get("corporationinfo") or {}
    identity = row.get("corporationNatureValue") or company.get("corporationNatureValue") or ""
    if identity not in {"国有企业", "外商投资企业", "其他企业(含民营企业等)", "民营企业", "私营企业", "个体工商户"}:
        return None
    body = PublicHTML(row.get("content") or "").root
    description = clean(body.text())
    positions = row.get("recruitmentPositionList") or []
    lines, locations = [], []
    for position in positions[:40]:
        fields = [("职位", "positionName"), ("学历", "studentType"), ("专业", "majorName"), ("工作地点", "cityName"), ("职位描述", "positionDescription")]
        lines.append("；".join(label + "：" + clean(PublicHTML(str(position.get(key) or "")).root.text())
                              for label, key in fields if position.get(key)))
        if position.get("cityName"):
            locations.append(position["cityName"])
    text = description + "\n" + "\n".join(lines)
    if len(clean(text)) < 40:
        raise CollectionError("未取得企业招聘正文，保留错误供核查")
    url = BNU_ORIGIN + "/frontpage/bnu/html/recruitmentinfoForm.html?" + urlencode({"positionDetailId": row["id"]})
    payload = base_payload(source, url, clean(row["title"]),
        row.get("corporationName") or company.get("name") or "", text,
        "、".join(dict.fromkeys(locations)), parse_iso_date(row.get("startTime") or listing.get("startTime") or ""))
    # "其他企业(含民营企业等)" is a broad category, not evidence of private ownership.
    nature = {"国有企业": "国企", "民营企业": "民企", "私营企业": "民企"}.get(identity)
    if nature:
        payload["employer_type"] = nature
    payload["metadata"].update(publisherType="高校就业中心", organizationType=identity,
        sourceRecordId=str(row["id"]), sourceListingExpiry=row.get("endTime"),
        employerTypeEvidence="来源公开单位性质：" + identity if nature else "")
    apply_url = safe_link(row.get("onlineApplicationUrl") or "", url) if row.get("onlineApplicationUrl") else None
    if apply_url:
        payload["metadata"]["applyUrl"] = apply_url
    payload["attachments"] = attachments_from(body, url)
    return payload


def bnu_company_payloads(source, fetcher):
    # Values are discovered from the site's public filter response, not private APIs.
    options = bnu_query(fetcher, "ajax_search", {"positionType": "1"})
    natures = options.get("corporationNature")
    if not isinstance(natures, list):
        raise CollectionError("企业性质公开筛选结构变化")
    selected = [v["value"] for v in natures if v.get("label") in {"国有企业", "外商投资企业", "其他企业(含民营企业等)"}]
    if len(selected) != 3:
        raise CollectionError("企业性质公开筛选项变化")
    groups = []
    cutoff = timezone.localdate() - timedelta(days=180)
    for nature in selected:
        group = []
        for page in (1, 2):
            result = bnu_query(fetcher, "ajax_frontRecruitinfo", {"pageNo": page, "pageSize": 15,
                "positionType": "1", "city": "", "title": "", "corporationNature": nature, "corporationinfo.industry": ""})
            if not isinstance(result.get("list"), list):
                raise CollectionError("企业招聘列表结构变化")
            for row in result["list"]:
                published = parse_iso_date(row.get("startTime") or "")
                if published and published < cutoff:
                    continue
                if re.fullmatch(r"[a-fA-F0-9]{32}", str(row.get("id", ""))):
                    group.append(row)
            if result.get("lastPage") or not result["list"]:
                break
        groups.append(group)
    seen, companies, selected_rows = set(), Counter(), []
    for index in range(max((len(group) for group in groups), default=0)):
        for group in groups:
            if index >= len(group):
                continue
            row = group[index]
            company = row.get("corporationName") or (row.get("corporationinfo") or {}).get("name") or row["id"]
            if row["id"] in seen or companies[company] >= 2:
                continue
            seen.add(row["id"])
            companies[company] += 1
            selected_rows.append(row)
    for row in selected_rows[:45]:
        try:
            data = bnu_query(fetcher, "ajax_show", {"recruitmentId": row["id"]})
            payload = parse_bnu_company(data, row, source)
            if payload:
                yield payload
        except Exception as error:
            yield CollectionError(str(row.get("title", ""))[:50] + "：" + str(error)[:180])
