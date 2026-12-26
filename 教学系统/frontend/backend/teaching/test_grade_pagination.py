from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import College, Course, Grade, Semester, Student


class GradePaginationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user("grade-pages", is_staff=True)
        college = College.objects.create(name="测试学院")
        term = Semester.objects.create(name="测试学期")
        course = Course.objects.create(code="P001", name="测试课程", college=college)
        # 学号与插入次序相反，第 100 条和第 101 条属于同一名学生的同一门课。
        grades = []
        for i in reversed(range(35)):
            student = Student.objects.create(
                student_no=f"S{i:03d}", name=f"学生{i}", college=college,
                major="测试专业", grade="2025级", enrollment_year=2025,
            )
            for kind in ("平时", "期中", "期末"):
                grades.append(Grade(
                    student=student, course=course, semester=term,
                    exam_type=kind, score=80 + i % 2, is_published=True,
                ))
        Grade.objects.bulk_create(grades)

    def setUp(self):
        self.client.force_authenticate(user=self.staff)

    def get_page(self, path="/api/grades/", **params):
        response = self.client.get(path, params)
        self.assertEqual(response.status_code, 200)
        return response.data

    def test_default_size_and_unrelated_endpoints(self):
        self.assertEqual(len(self.get_page()["results"]), 10)
        students = self.get_page("/api/students/", page_size=100)
        self.assertEqual(students["count"], 35)
        self.assertEqual(len(students["results"]), 10)

    def test_page_size_is_configurable_and_capped(self):
        for size, expected in [(25, 25), (100, 100), (500, 100), (0, 10), ("bad", 10)]:
            with self.subTest(size=size):
                page = self.get_page(page_size=size)
                self.assertEqual(page["count"], 105)
                self.assertEqual(len(page["results"]), expected)

    def test_tied_rows_across_pages_preserve_default_and_requested_order(self):
        for params, order in [
            ({}, ("student__student_no", "course__code", "pk")),
            ({"ordering": "-score"}, ("-score", "pk")),
        ]:
            with self.subTest(params=params):
                first = self.get_page(page_size=100, **params)
                last = self.get_page(page_size=100, page=2, **params)
                self.assertIsNotNone(first["next"])
                self.assertIsNone(last["next"])
                self.assertEqual(len(last["results"]), 5)
                ids = [row["id"] for row in first["results"] + last["results"]]
                expected = Grade.objects.order_by(*order).values_list("pk", flat=True)
                self.assertEqual(ids, list(expected))

    def test_search_is_applied_before_pagination(self):
        result = self.get_page(search="S007", page_size=100)
        self.assertEqual(result["count"], 3)
        self.assertIsNone(result["next"])
        self.assertEqual({row["student_id"] for row in result["results"]}, {"S007"})
