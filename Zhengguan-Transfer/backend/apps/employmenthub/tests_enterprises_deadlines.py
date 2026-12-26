import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch
from django.test import SimpleTestCase, TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from .registration import registration_details, enrich_registration, ZONE
from .serializers import opportunity_status, deadline_display
from .models import Opportunity
from .enterprise_sources import parse_bnu_company, bnu_query
from .public_sources import ncss_payloads


class DeadlineTests(SimpleTestCase):
    def test_date_only_is_not_converted_to_an_invented_hour(self):
        for text in ("报名截止日期：2026年11月30日。", "报名时间截止到2026年11月30日。",
                     "报名时间为2026年11月1日至11月30日。", "报名截止时间为 2026 年 11 月 3 0 日。"):
            info = registration_details(text)
            self.assertEqual(info["date"], "2026-11-30")
            self.assertIsNone(info["end"])
            self.assertEqual(info["precision"], "date")

    def test_submission_deadline_wording_and_unstated_year(self):
        for text in ("报名表接收截止时间2026年12月18日。", "招聘简历投递时间截至北京时间2026年12月18日。"):
            self.assertEqual(registration_details(text)["date"], "2026-12-18")
        info = registration_details("简历投递12月4日23:59截止。")
        self.assertIsNone(info["date"])
        self.assertIn("12月4日23:59", info["note"])
        self.assertIn("年份未明确", info["note"])

    def test_explicit_end_variants_and_midnight(self):
        info = registration_details("报名截止时间为北京时间2026年10月9日24点。")
        self.assertEqual(info["end"].isoformat(), "2026-10-10T00:00:00+08:00")
        self.assertEqual(registration_details("网申截止日期：2026-11-30 17:30。")["end"].hour, 17)

    def test_submission_date_does_not_capture_interview_notification(self):
        text = "报名方式及截止时间。应聘者将个人简历及材料于2026年11月30日（周三）前发送至邮箱。面试资格筛选后，将于2026年12月01日前电话通知应聘者。"
        self.assertEqual(registration_details(text)["date"], "2026-11-30")
        text = "应聘者将简历发送至邮箱。3.截止时间：2026年11月27日。"
        self.assertEqual(registration_details(text)["date"], "2026-11-27")

    def test_other_phase_dates_ambiguous_batches_and_missing_year_are_not_inferred(self):
        for text in ("发布日期2026年11月1日，笔试2026年12月1日。", "报名时间见附件。面试时间2026年12月1日。",
                     "简历投递，12月6日截止。", "报名截止日期：2026年2月30日。",
                     "第一批报名截止日期：2026年11月30日。第二批报名截止日期：2026年12月30日。",
                     "请提交报名表。面试截止时间：2026年11月30日。"):
            self.assertIsNone(registration_details(text)["date"], text)

    def test_rolling_recruitment_and_metadata_replacement(self):
        payload = enrich_registration({"requirements": "本岗位招满即止", "metadata": {"deadlineDate": "2020-01-01", "companyGroup": "测试"}})
        self.assertNotIn("deadlineDate", payload["metadata"])
        self.assertIn("招满即止", payload["metadata"]["deadlineNote"])
        self.assertEqual(payload["metadata"]["companyGroup"], "测试")

    def test_date_only_status_handles_cutoff_day_conservatively(self):
        row = SimpleNamespace(registration_start=None, registration_end=None, metadata={"deadlineDate": "2026-11-30"})
        self.assertEqual(opportunity_status(row, datetime(2026,11,29,12,tzinfo=ZONE)), "即将截止")
        self.assertEqual(opportunity_status(row, datetime(2026,11,30,12,tzinfo=ZONE)), "时间待核实")
        self.assertEqual(opportunity_status(row, datetime(2026,12,1,0,tzinfo=ZONE)), "已截止")
        self.assertIn("具体时刻未明确", deadline_display(row))


class EnterpriseTests(SimpleTestCase):
    def test_bnu_does_not_confuse_broad_ownership_or_listing_expiry(self):
        row = {"id": "abc", "title": "企业校园招聘", "corporationName": "某有限公司",
               "corporationNatureValue": "其他企业(含民营企业等)", "startTime": "2026-11-24 10:00:00",
               "endTime": "2027-05-01 00:00:00", "content": "<p>招聘行政管理专业硕士，报名截止日期：2026年11月30日。</p>",
               "recruitmentPositionList": [{"positionName": "行政", "majorName": "行政管理", "studentType": "硕士", "cityName": "北京市"}]}
        p = parse_bnu_company({"recruitmentinfo": row}, {"id": "abc"}, SimpleNamespace())
        self.assertEqual(p["employer_type"], "未说明")
        self.assertIsNone(p["registration_end"])
        self.assertEqual(enrich_registration(p)["metadata"]["deadlineDate"], "2026-11-30")
        self.assertNotIn("2027-05-01", p["requirements"])
        row["corporationNatureValue"] = "国有企业"
        self.assertEqual(parse_bnu_company({"recruitmentinfo": row}, {"id": "abc"}, SimpleNamespace())["employer_type"], "国企")

    def test_bnu_stops_on_login_and_mismatched_detail(self):
        f = Mock()
        f.get.return_value = json.dumps({"state":0, "msg":"请登录"})
        with self.assertRaises(Exception):
            bnu_query(f, "ajax_show", {"recruitmentId":"abc"})
        with self.assertRaises(Exception):
            parse_bnu_company({"recruitmentinfo":{"id":"other","title":"职位"}}, {"id":"abc"}, SimpleNamespace())

    def test_ncss_spreads_budget_across_employers(self):
        f = Mock()
        rows = [{"jobId":str(i), "corpName":"同一家" if i<8 else "其他"+str(i)} for i in range(10)]
        f.get_json.return_value = {"flag":True, "data":{"list":rows,"pagenation":{"total":1}}}
        with patch("apps.employmenthub.public_sources.parse_ncss_detail", side_effect=lambda html,job,source:job):
            result = list(ncss_payloads(SimpleNamespace(), f))
        self.assertEqual(len(result), 4)
        self.assertEqual(sum(v["corpName"]=="同一家" for v in result), 2)


class DeadlineApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        user = get_user_model().objects.create_user(username="deadline_teacher", password="Strong-test-845!", role="teacher")
        self.client.force_authenticate(user)
        self.row = Opportunity.objects.create(canonical_url="https://example.org/deadline", title="日期已明确的招聘",
            category="企业招聘", metadata={"deadlineDate":"2026-11-30", "deadlinePrecision":"date"})

    def test_calendar_list_and_digest_preserve_date_precision(self):
        root = "/api/v1/employment-hub/"
        item = self.client.get(root).data["items"][0]
        self.assertEqual(item["registrationEndDate"], "2026-11-30")
        self.assertIsNone(item["registrationEnd"])
        calendar = self.client.get(root+"calendar/", {"month":"2026-11"})
        self.assertEqual(calendar.data["count"], 1)
        digest = self.client.post(root+"digest/", {"ids":[self.row.id]}, format="json")
        self.assertIn("2026-11-30（具体时刻未明确）", digest.data["text"])

    def test_teacher_exact_time_replaces_date_only_metadata(self):
        result = self.client.patch("/api/v1/employment-hub/"+str(self.row.pk)+"/",
            {"registrationEnd":"2026-12-01T17:00:00+08:00"}, format="json")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["registrationEndDate"], "2026-12-01")
        self.assertNotIn("deadlineDate", result.data["metadata"])

class DeadlineBackfillTests(TestCase):
    def test_backfill_is_idempotent_and_preserves_teacher_corrections(self):
        from io import StringIO
        from django.core.management import call_command
        from .models import EmploymentSource
        source = EmploymentSource.objects.create(key="backfill-test", name="test", adapter="bnu_public")
        plain = Opportunity.objects.create(source=source, canonical_url="https://example.org/plain",
            title="公开招聘", requirements="报名截止日期：2026年11月30日。")
        reviewed = Opportunity.objects.create(source=source, canonical_url="https://example.org/reviewed",
            title="已核对", requirements=plain.requirements, review_state="已核对")
        call_command("backfill_employment_deadlines", stdout=StringIO())
        plain.refresh_from_db()
        self.assertNotIn("deadlineDate", plain.metadata)
        call_command("backfill_employment_deadlines", apply=True, stdout=StringIO())
        plain.refresh_from_db(); reviewed.refresh_from_db()
        self.assertEqual(plain.metadata["deadlineDate"], "2026-11-30")
        self.assertEqual(reviewed.metadata, {})
        before = plain.revisions
        call_command("backfill_employment_deadlines", apply=True, stdout=StringIO())
        plain.refresh_from_db()
        self.assertEqual(plain.revisions, before)
