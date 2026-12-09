"""No-RAG baseline: the same LLM answers the test questions without any documents or tools.

It measures what the assistant adds over simply asking the model (RQ3). The prompt is
deliberately fair: it gives the same student profile and asks the model to say when it
does not know, but provides no official sources.
"""

import time

from src.config import profile_text
from src.llm import DailyLimitReached, Usage, chat, error_message

BASELINE_PROMPT = """
당신은 부산대학교 정보융합공학과 대학원생을 위한 학사 정보 도우미입니다.
학생의 질문에 한국어로 답하세요. 정확히 알지 못하는 내용은 추측하지 말고 모른다고 말하세요.
"""


class NoRagBaseline:
    name = "no_rag_baseline"

    def ask(self, question):
        start = time.perf_counter()
        usage = Usage()
        result = {"system": self.name, "question": question, "intent": "baseline",
                  "tool_calls": [], "retrieved_chunks": [], "error": None}
        try:
            response = chat([{"role": "system", "content": BASELINE_PROMPT},
                             {"role": "system", "content": profile_text()},
                             {"role": "user", "content": question}],
                            usage, temperature=0, max_completion_tokens=900)
            answer = response.choices[0].message.content or ""
        except DailyLimitReached:
            raise
        except Exception as error:  # noqa: BLE001
            answer, result["error"] = error_message(error), repr(error)
        result.update({"answer": answer, "latency_s": round(time.perf_counter() - start, 2), **usage.as_dict()})
        return result
