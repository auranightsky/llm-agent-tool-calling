import unittest

from src.retrieval import KeywordIndex, chunk_pages, tokenize

PAGES = [
    "교육과정\nAI7500822 Principles of Machine Learning (B) 3\nAI7500823 Deep Learning (AB) 3",
    "수강신청 안내\n석사과정 학기당 최대 수강신청 학점은 9학점입니다.\n논문연구 AI6800485 3",
]


class TestRetrieval(unittest.TestCase):

    def setUp(self):
        self.chunks = chunk_pages(PAGES, "doc", "테스트 문서", "https://example.com/doc.pdf")
        self.index = KeywordIndex(self.chunks)

    def test_tokenize_korean_bigrams(self):
        tokens = tokenize("정보융합공학과")
        self.assertIn("정보융합공학과", tokens)
        self.assertIn("융합", tokens)

    def test_course_code_is_one_token(self):
        self.assertIn("ai7500822", tokenize("AI7500822"))

    def test_chunks_keep_page_numbers(self):
        self.assertEqual({c["page"] for c in self.chunks}, {1, 2})

    def test_chunks_respect_max_size(self):
        long_page = "\n".join(f"줄 {i} " + "가" * 50 for i in range(100))
        chunks = chunk_pages([long_page], "d", "t", "u", max_chars=300, overlap=50)
        self.assertTrue(all(len(c["text"]) <= 360 for c in chunks))
        self.assertGreater(len(chunks), 5)

    def test_search_by_code(self):
        hits = self.index.search("AI7500823")
        self.assertEqual(hits[0]["page"], 1)

    def test_search_korean(self):
        hits = self.index.search("최대 수강신청 학점")
        self.assertEqual(hits[0]["page"], 2)

    def test_no_hits(self):
        self.assertEqual(self.index.search("quantum chromodynamics"), [])

    def test_read_chunk(self):
        chunk = self.index.read_chunk(self.chunks[0]["chunk_id"])
        self.assertEqual(chunk["page"], 1)
        self.assertIn("error", self.index.read_chunk("missing"))


if __name__ == "__main__":
    unittest.main()
