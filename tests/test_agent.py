"""Agent tests with a mocked Groq client (no API key or network needed)."""

import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("GROQ_API_KEY", "test-key")
os.environ.setdefault("MODEL_NAME", "test-model")

from src.agent import AcademicAgent  # noqa: E402
from src.retrieval import KeywordIndex, chunk_pages  # noqa: E402

PAGES = ["수강신청 안내\n석사과정 학기당 최대 수강신청 학점은 9학점입니다."]


def make_response(content=None, tool_calls=None):
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    usage = SimpleNamespace(prompt_tokens=100, completion_tokens=20)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


def tool_call(call_id, name, args):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=json.dumps(args)))


class TestAcademicAgent(unittest.TestCase):

    def setUp(self):
        index = KeywordIndex(chunk_pages(PAGES, "semester_guidance", "학사 안내", "https://example.com"))
        self.agent = AcademicAgent(index=index, semantic=False)

    def test_department_needs_no_llm(self):
        result = self.agent.ask("정보융합공학과")
        self.assertIn("AI전공", result["answer"])
        self.assertEqual(result["llm_calls"], 0)

    def test_out_of_scope_needs_no_llm(self):
        result = self.agent.ask("오늘 날씨 어때?")
        self.assertIn("대학원 학사 정보", result["answer"])
        self.assertEqual(result["llm_calls"], 0)

    @patch("src.llm.get_client")
    def test_tool_loop(self, mock_get_client):
        chunk_id = self.agent.index.chunks[0]["chunk_id"]
        responses = [
            make_response(tool_calls=[tool_call("1", "keyword_search", {"query": "최대 수강신청 학점"})]),
            make_response(tool_calls=[tool_call("2", "read_chunk", {"chunk_id": chunk_id})]),
            make_response(content="최대 9학점입니다. [출처: 학사 안내 p.1]"),
        ]
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
            create=lambda **kwargs: responses.pop(0))))
        mock_get_client.return_value = (client, "test-model")

        result = self.agent.ask("석사과정 최대 수강신청 학점은?")

        self.assertIn("9학점", result["answer"])
        self.assertEqual(result["llm_calls"], 3)
        self.assertEqual(result["retrieved_chunks"], [chunk_id])
        self.assertEqual([c["tool"] for c in result["tool_calls"]], ["keyword_search", "read_chunk"])
        self.assertEqual(result["total_tokens"], 360)


class TestSemanticSearch(unittest.TestCase):
    """Semantic search with a tiny fake encoder (bag of Hangul bigrams), so no model download."""

    def setUp(self):
        import numpy as np
        from src.retrieval import tokenize

        vocab = {}

        def encode(texts, kind):
            rows = []
            for t in texts:
                vec = np.zeros(512, dtype=np.float32)
                for tok in tokenize(t):
                    vec[vocab.setdefault(tok, len(vocab) % 512)] += 1
                rows.append(vec / (np.linalg.norm(vec) or 1))
            return np.stack(rows)

        encode.model_name = "fake"
        pages = ["수강신청 안내\n석사과정 학기당 최대 수강신청 학점은 10학점입니다.",
                 "재이수\n성적 등급이 C+ 이하인 경우 재이수 가능"]
        index = KeywordIndex(chunk_pages(pages, "semester_guidance", "학사 안내", "https://example.com"))
        self.agent = AcademicAgent(index=index, semantic=True, encoder=encode)

    def test_agent_tools(self):
        names = [t["function"]["name"] for t in self.agent.tools]
        self.assertEqual(names[:3], ["keyword_search", "semantic_search", "read_chunk"])
        self.assertEqual(self.agent.name, "agentic_rag_hybrid")
        self.assertIn("semantic_search", self.agent.system_prompt)

    def test_semantic_tool_returns_page(self):
        trace = {"tool_calls": [], "retrieved_chunks": []}
        hits = self.agent._run_tool("semantic_search", {"query": "재이수 성적 기준"}, trace)
        self.assertEqual(hits[0]["page"], 2)
        self.assertEqual(trace["tool_calls"][0]["tool"], "semantic_search")


if __name__ == "__main__":
    unittest.main()
