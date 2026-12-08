"""Course catalogue and major-summary extraction (uses the files in data/, no API key)."""

import unittest

from src.catalog import Catalog
from src.summary import completion_credits, required_courses
from src.tools import load_official_documents


class TestCatalog(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog()

    def test_loads_ai_major(self):
        self.assertIn("AI전공", self.catalog.majors)
        self.assertEqual(len(self.catalog.for_major("AI전공")), 29)

    def test_search_by_course_name(self):
        hit = self.catalog.search("대형언어모델")[0]
        self.assertEqual((hit["code"], hit["professor"], hit["credits"]), ("AI6001430", "조준수", "3"))

    def test_search_by_professor(self):
        names = {h["name"] for h in self.catalog.search("이도훈")}
        self.assertEqual(names, {"비전데이터딥러닝(AA)", "논문연구"})

    def test_not_offered(self):
        self.assertEqual(self.catalog.search("자연어처리"), [])


class TestSummaryExtraction(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.docs = load_official_documents(offline=True)

    def test_completion_credits(self):
        rows = {r["degree"]: r for r in completion_credits(self.docs)["rows"]}
        self.assertEqual((rows["석사과정"]["major"], rows["석사과정"]["thesis"], rows["석사과정"]["total"]), ("18", "6", "24"))
        self.assertEqual(rows["박사과정"]["total"], "36")
        self.assertEqual(rows["석·박사통합과정"]["total"], "57")

    def test_required_courses(self):
        req = required_courses(self.docs, "AI전공")
        self.assertEqual({c["code"] for c in req["courses"]}, {"RD7300601", "RS6002399"})
        self.assertTrue(req["major_note"]["deleted"])


if __name__ == "__main__":
    unittest.main()
