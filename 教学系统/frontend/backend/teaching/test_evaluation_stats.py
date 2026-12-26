import unittest
from .evaluation_stats import KEYS, validate, summarize, group_by_major


def record(cid, course, major, planned, counts):
    return {'class_id':cid,'course_id':course,'major':major,'planned':planned,'ratings':{k:list(counts) for k in KEYS}}


class EvaluationStatsTests(unittest.TestCase):
    def test_empty(self):
        s=summarize([]);self.assertIsNone(s['score']);self.assertIsNone(s['response_rate']);self.assertIsNone(s['class_coverage'])
    def test_plan_only(self):
        s=summarize([record(1,1,'行政管理',20,[0,0,0,0])]);self.assertEqual(s['response_rate'],0);self.assertEqual(s['class_coverage'],0);self.assertIsNone(s['score'])
    def test_weighted_aggregation(self):
        s=summarize([record(1,1,'行政管理',12,[10,0,0,0]),record(2,1,'国际政治',3,[0,0,0,2])]);self.assertEqual(s['score'],87.5);self.assertEqual(s['satisfaction'],83.33);self.assertEqual(s['response_rate'],80);self.assertEqual(s['courses'],1)
    def test_distinct_coverage(self):
        s=summarize([record(1,1,'行政管理',12,[10,0,0,0]),record(1,1,'国际政治',3,[0,0,0,0]),record(2,2,'国际政治',3,[0,0,0,0])]);self.assertEqual((s['groups'],s['classes'],s['courses'],s['covered_classes'],s['covered_courses']),(3,2,2,1,1));self.assertEqual(s['class_coverage'],50)
    def test_validation(self):
        r=record(1,1,'行政管理',10,[2,2,1,0]);self.assertEqual(validate(r['planned'],r['ratings']),5)
        for invalid in ([-1,3,3,0],[True,2,2,0],[0,0,0,11],[1,1,1,1],[1,2,2]):
            with self.subTest(invalid=invalid):
                ratings={**r['ratings'],'content':invalid}
                with self.assertRaises(ValueError):validate(10,ratings)
    def test_major_groups(self):
        g=group_by_major([record(1,1,'行政管理',10,[5,0,0,0]),record(2,2,'国际政治',10,[0,0,5,0])]);self.assertEqual([(x['major'],x['score']) for x in g],[('行政管理',100),('国际政治',50)])
    def test_score_not_satisfaction(self):
        r=record(1,1,'行政管理',10,[5,0,0,0]);r['ratings']['overall']=[0,0,5,0];s=summarize([r]);self.assertEqual(s['score'],100);self.assertEqual(s['satisfaction'],0)
