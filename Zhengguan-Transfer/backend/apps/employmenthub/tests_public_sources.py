import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, TestCase
from .catalog import seed_sources
from .collectors import CollectionError, collect_source, upsert_opportunity
from .models import EmploymentSource, Opportunity, SyncRun
from .public_sources import (public_listings, parse_public_detail, announcement_payload,
    parse_ncss_detail, ncss_payloads, json_variable)


def source(adapter='hubei_public', **values):
    return SimpleNamespace(adapter=adapter, url='https://rst.hubei.gov.cn/list/', category='事业单位',
                           province='湖北', metadata={}, **values)


def ncss_html(**overrides):
    job = {'jobId': 'job-1', 'jobName': '行政管理岗', 'description': '<p>行政管理专业硕士，负责综合行政事务。</p>',
           'degreeName': '硕士', 'areaName': '北京市海淀区', 'publishStatus': 'online',
           'sourcesUrl': 'https://employer.example/apply'}
    job.update(overrides)
    return '<nav>应急管理</nav><script>var data = ' + json.dumps({
        'job': job, 'company': {'corpName': '测试有限公司', 'organizationType': '民营企业'}}) + ';</script>'


class PublicParserTests(SimpleTestCase):
    def test_hubei_list_keeps_external_indexes_and_rejects_in_service_selection(self):
        html = '<ul class="list-t"><li><a title="公开招聘工作人员公告" href="./202611/a.shtml">公告<span>2026/11/01</span></a></li><li><a title="人才引进公告" href="https://other.gov.cn/a">公告<span>2026/11/02</span></a></li><li><a title="公务员公开遴选公告" href="/b">公告<span>2026/11/03</span></a></li></ul>'
        rows = public_listings(html, source())
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['published_at'], date(2026, 11, 1))
        payload = announcement_payload(source(), rows[1], None, metadata={'externalNotice': True})
        self.assertEqual(payload['metadata']['entryType'], 'announcement_index')
        self.assertEqual(payload['requirements'], '')
        self.assertEqual(payload['related_majors'], [])
        self.assertIsNone(payload['registration_end'])

    def test_hubei_body_excludes_navigation_and_retains_attachments(self):
        html = '<nav>应急管理</nav><div id="copyValue"><p>' + '招聘行政管理专业硕士。' * 10 + '</p><a href="./jobs.xlsx">岗位表</a></div>'
        p = parse_public_detail(html, {'title': '事业单位公开招聘公告', 'url': 'https://rst.hubei.gov.cn/a/'}, source())
        self.assertEqual(p['related_majors'], ['行政管理'])
        self.assertEqual(p['attachments'][0]['url'], 'https://rst.hubei.gov.cn/a/jobs.xlsx')
        self.assertNotIn('应急管理', p['requirements'])

    def test_hubei_department_template_retains_body_without_copy_id(self):
        html = '<nav>应急管理</nav><div class="article-box">' + '高校辅导员招聘，政治学理论专业。' * 8 + '<a href="/jobs.xlsx">岗位表</a></div>'
        p = parse_public_detail(html, {'title': '事业单位公开招聘公告', 'url': 'https://rst.hubei.gov.cn/a/'}, source())
        self.assertNotIn('应急管理', p['requirements'])
        self.assertEqual(len(p['attachments']), 1)

    def test_dengta_component_listing_and_embedded_body_are_data_only(self):
        s = source('dengta_public')
        s.url = 'https://www.dtdjzx.gov.cn/web/dtdjzx/lyxdszkgg.html'
        listing = public_listings('<basic-line title="选调生公告" url="/web/dtdjzx/lyxdszkgg/1.html" time="2026-11-01"></basic-line>', s)[0]
        html = '<script>content: ' + chr(96) + '<p>' + '选调生报名条件及安排。' * 10 + '</p>' + chr(96) + ', next: 1</script>'
        self.assertEqual(parse_public_detail(html, listing, s)['category'], '选调生')
        with self.assertRaises(CollectionError):
            parse_public_detail('<script>content: ' + chr(96) + chr(36) + '{execute()}' + chr(96) + '</script>', listing, s)

    def test_ruc_public_article_preserves_non_establishment_terms(self):
        s = source('ruc_public')
        s.url = 'https://hr.ruc.edu.cn/zpxx/'
        html = '<li><a href="../notice/' + 'a' * 32 + '.htm">继续教育学院招聘启事</a><span>2026.11.23</span></li>'
        row = public_listings(html, s)[0]
        p = parse_public_detail('<div class="articleTitle02">继续教育学院招聘启事</div><div class="article">' + '非事业编制，劳务派遣，招聘行政管理专业硕士。' * 6 + '</div>', row, s)
        self.assertEqual(p['published_at'], date(2026, 11, 23))
        self.assertIn('劳务派遣', p['requirements'])
        self.assertIn('用工形式以原文为准', p['summary'])

    def test_bnu_nested_table_keeps_each_announcement_date(self):
        s = source('bnu_public')
        s.url = 'https://hr.bnu.edu.cn/jobs/'
        html = '<table><tr><td><table><tr><td><a class="wuxian" href="a.htm">行政秘书招聘</a></td><td>2026-11-19</td></tr><tr><td><a class="wuxian" href="b.htm">科研助理招聘</a></td><td>2026-11-12</td></tr></table></td></tr></table>'
        rows = public_listings(html, s)
        self.assertEqual([v['published_at'] for v in rows], [date(2026, 11, 19), date(2026, 11, 12)])

    def test_challenge_or_login_page_is_not_a_successful_list(self):
        for adapter in ['hubei_public', 'ruc_public', 'bnu_public', 'dengta_public']:
            with self.assertRaises(CollectionError):
                public_listings('<html><script>challenge()</script>请登录</html>', source(adapter))

    def test_ncss_public_data_preserves_ownership_update_date_and_apply_link(self):
        p = parse_ncss_detail(ncss_html(), {'jobId': 'job-1', 'updateDate': '2026-11-23', 'recruitType': '0'}, source('ncss_public'))
        self.assertEqual(p['employer_type'], '民企')
        self.assertEqual(p['metadata']['entryType'], 'platform_position')
        self.assertEqual(p['province'], '北京')
        self.assertIsNone(p['published_at'])
        self.assertEqual(p['metadata']['sourceUpdatedAt'], '2026-11-23')
        self.assertEqual(p['metadata']['applyUrl'], 'https://employer.example/apply')
        self.assertEqual(p['related_majors'], ['行政管理'])
        self.assertNotIn('应急管理', p['requirements'])
        self.assertIsNone(p['registration_end'])

    def test_ncss_rejects_mismatched_job_and_ignores_offline_jobs(self):
        with self.assertRaises(CollectionError):
            parse_ncss_detail(ncss_html(), {'jobId': 'other'}, source('ncss_public'))
        self.assertIsNone(parse_ncss_detail(ncss_html(publishStatus='offline'), {'jobId': 'job-1'}, source('ncss_public')))
        with self.assertRaises(CollectionError):
            json_variable('<script>var data = execute()</script>', 'data')

    def test_ncss_deduplicates_keyword_results_and_stops_on_access_error(self):
        f = Mock()
        f.get_json.return_value = {'flag': True, 'data': {'list': [{'jobId': 'job-1'}, {'jobId': '../private'}]}}
        f.get.return_value = ncss_html()
        rows = list(ncss_payloads(source('ncss_public'), f))
        self.assertEqual(len(rows), 1)
        self.assertEqual(f.get.call_count, 1)
        f.get_json.return_value = {'flag': False, 'global': [{'des': '请登录后查看'}]}
        f.get.reset_mock()
        with self.assertRaises(CollectionError):
            list(ncss_payloads(source('ncss_public'), f))
        f.get.assert_not_called()


class PublicCollectionTests(TestCase):
    def test_new_sources_have_verified_adapters_and_old_blocked_sources_stay_disabled(self):
        seed_sources(update_existing=True)
        for key in ['shandong-selection', 'hubei-institutions', 'ncss-jobs', 'ruc-public-recruitment', 'bnu-public-recruitment']:
            self.assertTrue(EmploymentSource.objects.get(key=key).enabled)
        for key in ['sasac-recruitment', 'central-institutions', 'national-civil-service']:
            self.assertFalse(EmploymentSource.objects.get(key=key).enabled)

    def test_repeated_ncss_import_does_not_duplicate_and_preserves_teacher_corrections(self):
        s = EmploymentSource.objects.create(key='ncss-test', name='测试', adapter='ncss_public', enabled=True)
        p = parse_ncss_detail(ncss_html(), {'jobId': 'job-1'}, s)
        self.assertEqual(upsert_opportunity(p), 'created')
        self.assertEqual(upsert_opportunity(p), 'unchanged')
        item = Opportunity.objects.get()
        item.title, item.review_state = '教师更正标题', '已核对'
        item.save()
        self.assertEqual(upsert_opportunity({**p, 'title': '来源更新标题'}), 'updated')
        item.refresh_from_db()
        self.assertEqual(item.title, '教师更正标题')
        self.assertEqual(Opportunity.objects.count(), 1)

    def test_valid_public_list_without_recent_announcements_is_healthy(self):
        s = EmploymentSource.objects.create(key='hubei-test', name='测试', adapter='hubei_public', enabled=True,
            url='https://rst.hubei.gov.cn/list/', category='事业单位')
        f = Mock(allowed_hosts={'rst.hubei.gov.cn'}, requests=2)
        f.get.return_value = '<ul class="list-t"><a title="招聘公告" href="/old.shtml">2020/01/01</a></ul>'
        run = SyncRun.objects.create(source=s)
        with patch('apps.employmenthub.collectors.PublicFetcher', return_value=f):
            counts, errors = collect_source(s, run)
        self.assertEqual(counts['created'], 0)
        self.assertEqual(errors, [])
        s.refresh_from_db()
        self.assertEqual(s.status, 'success')
