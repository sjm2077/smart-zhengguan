from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ResearchPaper, ResearchPaperAuthor, TeacherEducation, User


@override_settings(ROOT_URLCONF="api.real_research_urls")
class RealResearchApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = User.objects.create(username="a", password="unused", real_name="甲老师", role="teacher", employee_no="T1")
        cls.b = User.objects.create(username="b", password="unused", real_name="乙老师", role="teacher", employee_no="T2")
        cls.outside = User.objects.create(username="outside", password="unused", real_name="未标识教师", role="teacher")
        cls.root = ResearchPaper.objects.create(source_key="r", title="Paper", publish_year=2024, authors_raw="甲老师")
        cls.dup = ResearchPaper.objects.create(source_key="d", title="Variant title", duplicate_of=cls.root, authors_raw="乙老师")
        cls.award = ResearchPaper.objects.create(source_key="a", title="Award", authors_raw="[奖项] 甲老师", publish_year=2024)
        cls.book = ResearchPaper.objects.create(source_key="b", title="[编著] Book")
        for paper, teacher in [(cls.root, cls.a), (cls.dup, cls.a), (cls.dup, cls.b),
                               (cls.award, cls.a), (cls.award, cls.b), (cls.root, cls.outside)]:
            ResearchPaperAuthor.objects.create(paper=paper, teacher=teacher, raw_author_name=teacher.real_name,
                                               author_order=1, match_method="exact_normalized_name")
        TeacherEducation.objects.create(source_key="e1", teacher=cls.a, teacher_name_raw="甲老师", degree_stage="博士",
                                        institution_name="University", latitude=35, longitude=117, match_status="matched")
        TeacherEducation.objects.create(source_key="e2", teacher=cls.a, teacher_name_raw="甲老师", degree_stage="本科",
                                        institution_name="Unknown", match_status="matched")
        TeacherEducation.objects.create(source_key="e3", teacher_name_raw="未匹配", institution_name="Other",
                                        latitude=35, longitude=117, match_status="unmatched")

    def get(self, name, args=None, data=None, status=200):
        response = self.client.get(reverse(name, args=args), data=data or {})
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def test_overview_canonical_and_roster_counts(self):
        data = self.get("real_research_overview")
        self.assertEqual((data["raw_records"], data["canonical_records"], data["marked_duplicates"]), (4, 3, 1))
        self.assertEqual((data["raw_author_links"], data["canonical_author_pairs"], data["records_with_linked_teachers"]), (6, 4, 2))
        self.assertEqual((data["roster_teachers"], data["teachers_with_records"]), (2, 2))
        self.assertEqual((data["education_records"], data["matched_education_records"], data["teachers_with_education"]), (3, 2, 1))
        self.assertEqual({row["type"]: row["count"] for row in data["by_type"]},
                         {"unclassified": 1, "award": 1, "book": 1})

    def test_search_duplicates_and_teacher_filters(self):
        data = self.get("real_research_records", data={"q": "variant", "employee_no": "T2"})
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["id"], self.root.pk)
        self.assertEqual(len(data["items"][0]["linked_teachers"]), 2)
        self.assertEqual(self.get("real_research_records", data={"record_type": "award"})["total"], 1)
        self.assertEqual(self.get("real_research_records", data={"year": 2024, "page_size": 1})["total"], 2)
        self.get("real_research_records", data={"page": "bad"}, status=400)
        self.get("real_research_records", data={"page_size": 101}, status=400)
        self.get("real_research_records", data={"employee_no": "missing"}, status=404)

    def test_duplicate_detail_and_source_links(self):
        self.dup.official_url = "javascript:alert(1)"
        self.dup.save(update_fields=["official_url"])
        data = self.get("real_research_record_detail", [self.dup.pk])
        self.assertEqual(data["canonical_id"], self.root.pk)
        self.assertEqual(data["source_count"], 2)
        self.assertEqual(data["sources"][1]["official_url"], "")
        self.get("real_research_record_detail", [99999], status=404)

    def test_teacher_directory(self):
        data = self.get("real_research_teachers")
        self.assertEqual(data["total"], 2)
        self.assertEqual({t["employee_no"] for t in data["items"]}, {"T1", "T2"})
        self.assertTrue(all("password" not in t for t in data["items"]))

    def test_teacher_network_and_map(self):
        data = self.get("real_research_teacher", ["T2"])
        self.assertEqual(data["record_count"], 2)
        self.assertNotIn("password", data["teacher"])
        self.get("real_research_teacher", ["missing"], status=404)
        data = self.get("real_research_cooperation")
        self.assertEqual(data["edges"], [{"source": "T1", "target": "T2", "weight": 1}])
        self.assertEqual(self.get("real_research_cooperation", data={"year": 2023})["edges"], [])
        data = self.get("real_research_education_map")
        self.assertEqual((data["matched_records"], data["mapped_records"], data["unmappable_records"]), (2, 1, 1))
        self.assertEqual(data["items"][0]["teacher_count"], 1)

    def test_read_only(self):
        response = self.client.post(reverse("real_research_records"), {})
        self.assertEqual(response.status_code, 405)
        self.assertEqual(ResearchPaper.objects.count(), 4)
