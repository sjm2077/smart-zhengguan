import tempfile
from pathlib import Path

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.graduate.models import ImportBatch, Student
from apps.graduate import upload_pipeline, upload_services


class AdvisorStaffIdentityImportTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.override = override_settings(BASE_DIR=Path(self.tmp.name))
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.batch = ImportBatch.objects.create(batch_id='advisor-id-test', file_name='advisor.csv', file_hash='advisor-id-test')
        root = Path(self.tmp.name) / 'tmp' / 'uploads'
        root.mkdir(parents=True)
        (root / 'advisor-id-test_advisor.csv').write_text(
            '学号,姓名,年级,专业,性别,导师姓名,导师工号\nS-EMP-1,测试学生,2024级,行政管理,女,演示导师,EMP-042\n',
            encoding='utf-8-sig',
        )
        self.client = APIClient()
        self.client.force_authenticate(User.objects.create_user(username='advisor-id-admin', role='admin'))

    def test_advisor_staff_id_is_explicitly_imported_and_reversible(self):
        plan = upload_pipeline.load_plan(self.batch)
        self.assertEqual(plan['sheets'][0]['mapping']['导师工号'], 'student.advisor_employee_no')
        preview = self.client.post('/api/v1/upload/validate-preview/', {'batch_id': self.batch.batch_id, 'strategy': 'create_only'}, format='json')
        self.assertEqual(preview.status_code, 200, preview.data)
        confirm = self.client.post('/api/v1/upload/confirm/', {'batch_id': self.batch.batch_id, 'strategy': 'create_only'}, format='json')
        self.assertEqual(confirm.status_code, 200, confirm.data)
        student = Student.objects.get(student_id='S-EMP-1')
        self.assertEqual((student.advisor_name, student.advisor_employee_no), ('演示导师', 'EMP-042'))
        result = upload_services.revert_batch(self.batch.batch_id)
        self.assertEqual(result['reverted_count'], 1)
        self.assertFalse(Student.objects.filter(student_id='S-EMP-1').exists())
