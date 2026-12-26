"""Verified public government/university pages and anonymous NCSS job listings."""
import json
import re
from datetime import timedelta
from urllib.parse import urlencode, urljoin, urlsplit
from django.utils import timezone
from .collectors import (CollectionError, PublicHTML, clean, canonical_url, parse_iso_date,
    classify_category, infer_province, employer_type, extract_registration, match_majors, attachments_from)
from .serializers import public_url

PUBLIC_ADAPTERS = {'hubei_public', 'dengta_public', 'ruc_public', 'bnu_public', 'ncss_public', 'bnu_companies'}


def node_class(root, name):
    return next((n for n in root.all() if name in n.attrs.get('class', '').split()), None)


def safe_link(value, base):
    try:
        return public_url(urljoin(base, value))
    except Exception:
        return None


def json_variable(html, name):
    # Decode data only; never execute source scripts.
    match = re.search(r'\bvar\s+' + re.escape(name) + r'\s*=\s*', html)
    if not match:
        raise CollectionError('未找到公开页面的数据字段：' + name)
    try:
        result, _ = json.JSONDecoder().raw_decode(html[match.end():])
    except ValueError as error:
        raise CollectionError('公开数据结构变化，停止此来源') from error
    if not isinstance(result, dict):
        raise CollectionError('公开数据格式异常')
    return result


def announcement_payload(source, listing, body, title=None, metadata=None):
    title = title or listing['title']
    text = clean(body.text()) if body else ''
    category = classify_category(title, fallback=source.category)
    if category is None:
        return None
    related, kind, reasons = match_majors(text)
    start, end = extract_registration(text)
    meta = {'entryType': 'announcement' if text else 'announcement_index',
            'publisherType': source.metadata.get('publisherType', ''), **(metadata or {})}
    summary = text[:1000] if text else '来源公开目录中的公告索引；正文及报名条件请查看原文。'
    if source.adapter in {'ruc_public', 'bnu_public'}:
        summary = '【高校公开招聘，岗位是否纳编及用工形式以原文为准】' + summary
    return {'source': source, 'canonical_url': canonical_url(listing['url']), 'title': title[:300],
        'category': category, 'employer_type': employer_type(text, category),
        'province': infer_province(title, source.province), 'employer': '',
        'published_at': listing.get('published_at'), 'registration_start': start, 'registration_end': end,
        'exam_at': None, 'summary': summary[:1500], 'requirements': text[:18000],
        'related_majors': related, 'match_kind': kind, 'match_reasons': reasons,
        'attachments': attachments_from(body, listing['url']) if body else [],
        'review_state': '待核对', 'metadata': meta}


def public_listings(html, source):
    root = PublicHTML(html).root
    if source.adapter == 'dengta_public':
        rows = [(n.attrs.get('url', ''), n.attrs.get('title', ''), n.attrs.get('time', ''))
                for n in root.all('basic-line')]
    elif source.adapter == 'hubei_public':
        container = node_class(root, 'list-t')
        if container is None:
            raise CollectionError('未找到湖北招考公告列表')
        rows = [(a.attrs.get('href', ''), a.attrs.get('title', ''), clean(a.text()))
                for a in container.all('a')]
    elif source.adapter == 'ruc_public':
        rows = [(a.attrs.get('href', ''), clean(a.text()), clean(li.text()))
                for li in root.all('li') for a in li.all('a')
                if re.search(r'/[a-f\d]{32}\.htm$', urljoin(source.url, a.attrs.get('href', '')))]
    elif source.adapter == 'bnu_public':
        rows = []
        for tr in root.all('tr'):
            anchors = [a for a in tr.all('a') if 'wuxian' in a.attrs.get('class', '').split()]
            if len(anchors) == 1:
                a = anchors[0]
                rows.append((a.attrs.get('href', ''), a.attrs.get('title') or clean(a.text()), clean(tr.text())))
    else:
        raise CollectionError('不支持的公开栏目')
    seen, result = set(), []
    for href, title, stamp in rows:
        url = safe_link(href, source.url)
        if not url or not title:
            continue
        if source.adapter == 'hubei_public' and urlsplit(url).hostname == 'rst.hubei.gov.cn':
            url = 'https:' + url[url.index(':') + 1:]
        if url in seen:
            continue
        seen.add(url)
        if source.adapter in {'ruc_public', 'bnu_public'} and urlsplit(url).hostname != urlsplit(source.url).hostname:
            continue
        if classify_category(title, fallback=source.category) is None or not re.search(r'招聘|招录|选调|引进|招考|录用', title):
            continue
        result.append({'url': url, 'title': clean(title), 'published_at': parse_iso_date(stamp)})
    if not result:
        raise CollectionError('未识别到公开招聘目录，可能为校验页或页面结构变化')
    return result


def parse_public_detail(html, listing, source):
    root = PublicHTML(html).root
    title = listing['title']
    if source.adapter == 'dengta_public':
        tick = chr(96)
        match = re.search(r'\bcontent\s*:\s*' + tick + r'((?:\\.|[^' + tick + r'])*)' + tick, html, re.S)
        if not match or chr(36) + '{' in match.group(1):
            raise CollectionError('未找到灯塔公告的静态正文')
        body = PublicHTML(match.group(1).replace('\\' + tick, tick).replace('\\\\', '\\')).root
    elif source.adapter == 'hubei_public':
        body = next((n for n in root.all() if n.attrs.get('id') == 'copyValue'), None) or node_class(root, 'article-box')
    elif source.adapter == 'ruc_public':
        body = node_class(root, 'article')
        heading = node_class(root, 'articleTitle02')
        if heading:
            title = clean(heading.text())
    else:
        heading = node_class(root, 'biaoti')
        if heading:
            title = clean(heading.text())
        candidates = [n for n in root.all('div') if n.attrs.get('align') == 'left' and len(clean(n.text())) > 80]
        body = max(candidates, key=lambda n: len(clean(n.text())), default=None)
    if body is None or len(clean(body.text())) < 60:
        raise CollectionError('未取得完整公开正文，可能需登录或结构变化')
    return announcement_payload(source, listing, body, title)


def public_payloads(source, fetcher):
    listings = public_listings(fetcher.get(source.url), source)
    cutoff = timezone.localdate() - timedelta(days=180)
    recent = [v for v in listings if not v['published_at'] or v['published_at'] >= cutoff][:20]
    for listing in recent:
        try:
            if urlsplit(listing['url']).hostname not in fetcher.allowed_hosts:
                # External links are explicit indexes; never fetch arbitrary hosts.
                yield announcement_payload(source, listing, None, metadata={'externalNotice': True})
                continue
            payload = parse_public_detail(fetcher.get(listing['url']), listing, source)
            if payload:
                yield payload
        except Exception as error:
            yield CollectionError(listing['title'][:60] + '：' + str(error)[:180])


def parse_ncss_detail(html, listing, source):
    data = json_variable(html, 'data')
    job, company = data.get('job') or {}, data.get('company') or {}
    if str(job.get('jobId', '')) != str(listing.get('jobId', '')) or not job.get('jobName'):
        raise CollectionError('职位详情与列表标识不一致')
    if job.get('publishStatus') not in {None, '', 'online'}:
        return None
    body = PublicHTML(job.get('description') or '').root
    text = clean(body.text())
    if not text:
        raise CollectionError('职位正文为空或需要登录')
    identity = company.get('organizationType') or listing.get('property') or ''
    fallback = '事业单位' if identity == '机关/事业单位/非营利机构' else '企业招聘'
    category = classify_category(job['jobName'], fallback=fallback)
    if category is None:
        return None
    text = '学历要求：' + (job.get('degreeName') or listing.get('degreeName') or '未说明') + '；专业要求：' + (job.get('major') or listing.get('major') or '请查看正文及岗位表') + '。 ' + text
    related, kind, reasons = match_majors(text)
    start, end = extract_registration(text)
    ownership = {'国有企业': '国企', '民营企业': '民企', '私营企业': '民企'}.get(identity, '未说明')
    url = 'https://24365.ncss.cn/student/m/jobs/' + str(job['jobId']) + '/detail.html'
    location = job.get('areaName') or listing.get('areaName') or ''
    apply_url = safe_link(job.get('sourcesUrl') or url, url)
    return {'source': source, 'canonical_url': canonical_url(url), 'title': job['jobName'][:300],
        'category': category, 'employer_type': ownership if category == '企业招聘' else '不适用',
        'province': infer_province(location), 'employer': (company.get('corpName') or listing.get('corpName') or '')[:200],
        'published_at': None, 'registration_start': start, 'registration_end': end, 'exam_at': None,
        'summary': text[:1000], 'requirements': text[:18000], 'related_majors': related, 'match_kind': kind,
        'match_reasons': reasons, 'attachments': attachments_from(body, url), 'review_state': '待核对',
        'metadata': {'entryType': 'announcement' if listing.get('recruitType') == '1' else 'platform_position',
            'publisherType': '公共就业服务平台', 'sourceUpdatedAt': listing.get('updateDate'),
            'locationText': location, 'sourcePublisher': job.get('sourcesNameCh') or '国家大学生就业服务平台',
            'applyUrl': apply_url, 'sourceJobId': str(job['jobId']), 'organizationType': identity}}


NCSS_KEYWORDS = ('', '行政', '人力资源', '公共事务', '管培生', '党务', '文秘', '国际业务', '市场', '运营')


def ncss_payloads(source, fetcher):
    # The public page increments offset by one per page. Two pages per direction,
    # then round-robin by keyword and cap one employer to two jobs per run.
    from collections import Counter
    groups = []
    for keyword in NCSS_KEYWORDS:
        group = []
        for page in (1, 2):
            params = urlencode({'offset': page, 'limit': 10, 'jobName': keyword})
            result = fetcher.get_json('https://24365.ncss.cn/student/m/api/jobs/jobslist?' + params)
            if not isinstance(result, dict) or result.get('flag') is not True or not isinstance((result.get('data') or {}).get('list'), list):
                raise CollectionError('公开职位查询未获允许或返回结构变化，未继续请求')
            rows = result['data']['list']
            group.extend(rows[:10])
            total = (result['data'].get('pagenation') or {}).get('total')
            if not rows or (isinstance(total, int) and page >= total):
                break
        groups.append(group)
    listings, seen, companies = [], set(), Counter()
    for index in range(20):
        for group in groups:
            if index >= len(group):
                continue
            job = group[index]
            job_id = str(job.get('jobId') or '')
            company = job.get('corpName') or job_id
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', job_id) or job_id in seen or companies[company] >= 2:
                continue
            seen.add(job_id)
            companies[company] += 1
            listings.append(job)
    for job in listings[:50]:
        try:
            url = 'https://24365.ncss.cn/student/m/jobs/' + str(job['jobId']) + '/detail.html'
            payload = parse_ncss_detail(fetcher.get(url), job, source)
            if payload:
                yield payload
        except Exception as error:
            yield CollectionError(str(job.get('jobName', '职位'))[:60] + '：' + str(error)[:180])
