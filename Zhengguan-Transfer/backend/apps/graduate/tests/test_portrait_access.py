from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from apps.graduate.models import Student


class PortraitAccessTests(APITestCase):
    def setUp(self):
        for sid, advisor in [('S1','teacher1'), ('S2','teacher2')]:
            Student.objects.create(student_id=sid, name='测试', gender='女', grade='2024级',
                major='国际关系', degree_type='academic_master', advisor_name=advisor, current_status='active')

    def test_scoped_comparison_and_focus(self):
        for name,role,n in [('teacher1','teacher',1), ('S1','student',1), ('admin1','admin',2), ('teacher3','teacher',0)]:
            user=get_user_model().objects.create(username=name,role=role)
            self.client.force_authenticate(user)
            for major in ['','国际关系']:
                result=self.client.get('/api/v1/cross-module-query/',{'grade':'2024级','major':major})
                self.assertEqual(result.status_code,200)
                data=result.json()
                rows=[data['focusRow']] if data['focusRow'] else data['comparisonRows']
                self.assertEqual(sum(r['totalStudents'] for r in rows),n)

    def test_plan_status_counts_only_latest_visible_plan(self):
        from apps.graduate.models import TrainingPlan
        for sid,status in [('S1','pending'),('S1','approved'),('S2','rejected')]:
            student=Student.objects.get(student_id=sid)
            TrainingPlan.objects.create(student=student, student_name='测试',grade=student.grade,
                major=student.major,degree_type=student.degree_type,stage='开题',status=status)
        for name,role,expected in [('teacher1','teacher',{'approved':1}),('admin1','admin',{'approved':1,'rejected':1})]:
            self.client.force_authenticate(get_user_model().objects.create(username=name,role=role))
            data=self.client.get('/api/v1/cross-module-query/',{'grade':'2024级'}).json()
            self.assertEqual(data['comparisonRows'][0]['planStatuses'],expected)
