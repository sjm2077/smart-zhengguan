from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import College, Semester, Course, Teacher, TeachingClass, TeachingEvaluationSummary
from .evaluation_stats import KEYS


class EvaluationIntegrationTests(TestCase):
    def setUp(self):
        self.col=College.objects.create(name='政治学与公共管理学院',code='SPPA')
        self.other=College.objects.create(name='其他学院',code='OTHER')
        self.term=Semester.objects.create(name='TEST-A',is_current=True)
        self.demo=Teacher.objects.create(name='演示教师01',teacher_no='DEMO01',college=self.col)
        self.real=Teacher.objects.create(name='测试教师',teacher_no='DIR-TEST',college=self.col)
        self.course=Course.objects.create(name='行政管理学',code='SPPA201',college=self.col,semester=self.term)
        self.c=TeachingClass.objects.create(course=self.course,semester=self.term,teacher=self.demo,class_name='测试教学班A',enrolled_count=30)
        self.real_c=TeachingClass.objects.create(course=self.course,semester=self.term,teacher=self.real,class_name='测试教学班B',enrolled_count=30)
        bad_course=Course.objects.create(name='研究生测试课程',code='GRAD01',college=self.col,semester=self.term)
        self.bad=TeachingClass.objects.create(course=bad_course,semester=self.term,teacher=self.real,class_name='非范围教学班')
        self.admin=get_user_model().objects.create_user(username='eval_admin',is_staff=True)
        self.viewer=get_user_model().objects.create_user(username='eval_unassigned')
        self.client=APIClient();self.client.force_authenticate(self.admin)
        self.url='/api/analysis/evaluation/'
    def body(self,**kwargs):
        return {**dict(class_id=self.c.pk,major='行政管理',source_kind='demo',planned=20,ratings={k:[10,3,2,0] for k in KEYS},source_note='合成演示',undergraduate_confirmed=True),**kwargs}
    def test_create_get_update_delete(self):
        r=self.client.post(self.url,self.body(),format='json');self.assertEqual(r.status_code,201,r.data);pk=r.data['id']
        a=self.client.get(self.url,{'source_kind':'demo'});self.assertEqual(a.status_code,200,a.data);self.assertEqual(a.data['summary']['responses'],15)
        self.assertEqual(self.client.get(self.url).data['summary']['responses'],0)
        self.assertEqual(self.client.get(self.url,{'source_kind':'demo','major':'国际政治'}).data['summary']['responses'],0)
        r=self.client.patch(self.url+f'{pk}/',self.body(planned=25),format='json');self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(self.client.delete(self.url+f'{pk}/').status_code,204);self.assertFalse(TeachingEvaluationSummary.objects.exists())
    def test_scope_and_confirmation(self):
        for changes in ({'undergraduate_confirmed':False},{'major':'研究生'},{'class_id':self.bad.pk},{'class_id':self.real_c.pk},{'source_kind':'recorded'}):
            with self.subTest(changes=changes):self.assertEqual(self.client.post(self.url,self.body(**changes),format='json').status_code,400)
        self.assertFalse(TeachingEvaluationSummary.objects.exists())
    def test_duplicates_capacity_and_permissions(self):
        r=self.client.post(self.url,self.body(),format='json');self.assertEqual(r.status_code,201,r.data);pk=r.data['id']
        self.assertEqual(self.client.post(self.url,self.body(),format='json').status_code,400)
        self.assertEqual(self.client.post(self.url,self.body(major='国际政治'),format='json').status_code,400)
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.assertEqual(self.client.post(self.url,self.body(),format='json').status_code,403)
        self.assertEqual(self.client.patch(self.url+f'{pk}/',self.body(),format='json').status_code,403)
        self.assertEqual(self.client.delete(self.url+f'{pk}/').status_code,403)
    def test_recorded_separation(self):
        r=self.client.post(self.url,self.body(class_id=self.real_c.pk,source_kind='recorded',source_note='测试汇总来源'),format='json');self.assertEqual(r.status_code,201,r.data)
        self.assertEqual(self.client.get(self.url).data['summary']['responses'],15)
        self.assertEqual(self.client.get(self.url,{'source_kind':'demo'}).data['summary']['responses'],0)
