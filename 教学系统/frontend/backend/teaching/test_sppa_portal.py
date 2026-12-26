from django.test import SimpleTestCase,override_settings
from unittest.mock import patch
import os

@override_settings(ALLOWED_HOSTS=['testserver'])
@patch.dict(os.environ,{'TEACHING_UG_RELEASE':''})
class Portal(SimpleTestCase):
    def setUp(self):
        fake={"as_of":"2026-01-01","teachers":[],"courses":[{"name":"公共行政学","group":"公共管理"}],
              "program":"接口自测","course_source":"https://pspa.sdu.edu.cn/",
              "notices":[{"id":str(i),"time":"2026-01-01","title":"测试通知",
                          "url":"https://pspa.sdu.edu.cn/"} for i in range(5)]}
        mock=patch('teaching.platform_views.directory',return_value=fake)
        self.directory=mock.start()
        self.addCleanup(mock.stop)
    def test_missing_snapshot(self):
        self.directory.side_effect=FileNotFoundError()
        r=self.get('overview/')
        self.assertFalse(r['available'])
        self.assertIsNone(r['faculty_directory'])
        for path in ('search/?q=课程','notices/','warnings/','directory/'):
            r=self.get(path)
            self.assertIsNone(r['count'])
            self.assertFalse(r['meta']['available'])
            self.assertEqual(r['items'],[])
    def get(self,path):
        r=self.client.get('/api/platform/'+path)
        self.assertEqual(r.status_code,200)
        return r.json()
    def test_public(self):
        self.assertEqual(self.get('overview/')['notice_count'],5)
        rows=self.get('directory/?limit=150')['items']
        self.assertEqual(len(rows),6)
        for r in rows:
            self.assertIn(r['type'],['teacher','course','notice'])
            self.assertTrue(r['sourceUrl'].startswith('https://pspa.sdu.edu.cn/'))
            self.assertFalse(set(r)&{'phone','student_no','email','teacher_no','score','employee_no'})
    def test_search(self):
        self.assertTrue(self.get('search/?q=公共行政学')['items'])
        self.assertEqual(self.get('search/?q=演示教师')['count'],0)
        self.assertEqual(self.client.get('/api/platform/search/').status_code,400)
    def test_readonly(self):
        self.assertEqual(self.client.post('/api/platform/notices/').status_code,405)
        self.assertEqual(len(self.get('notices/?limit=2')['items']),2)
    def test_unavailable(self):
        self.assertIsNone(self.get('warnings/')['count'])
        self.assertEqual(self.client.get('/api/platform/teachers/DIR-123/summary/').status_code,404)
    def test_private(self):
        for path in ('students','grades','teachers'):
            self.assertIn(self.client.get('/api/'+path+'/').status_code,(401,403))
