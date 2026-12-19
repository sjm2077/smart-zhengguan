import unittest

from scripts.integrate_data import plan_person_matches


class PersonMatchingTests(unittest.TestCase):
    def test_same_name_within_one_source_stays_separate(self):
        people = [
            {"source": "research_sqlite", "record_id": "10", "name": "张三"},
            {"source": "research_sqlite", "record_id": "11", "name": "张三"},
            {"source": "teaching_sqlite", "record_id": "T10", "name": "张三"},
        ]

        groups, record_keys, issues = plan_person_matches(people)

        self.assertEqual(len(groups), 3)
        self.assertEqual(len(set(record_keys.values())), 3)
        self.assertEqual(issues[0]["issue_type"], "ambiguous_same_name")

    def test_unique_name_across_sources_is_a_reviewable_candidate(self):
        people = [
            {"source": "research_sqlite", "record_id": "10", "name": "李四"},
            {"source": "teaching_sqlite", "record_id": "T10", "name": "李四"},
        ]

        groups, record_keys, issues = plan_person_matches(people)

        self.assertEqual(len(groups), 1)
        self.assertEqual(len(set(record_keys.values())), 1)
        self.assertEqual(issues[0]["issue_type"], "exact_name_match_pending_confirmation")


if __name__ == "__main__":
    unittest.main()
