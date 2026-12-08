"""Agentic RAG agent: intent routing + LLM tool calling over official PNU documents.

Flow
  1. classify_input() routes the question (no LLM for department / out-of-scope).
     A bare major name ("AI?", "AI전공") gets the three-part major summary (src/summary.py).
  2. For academic questions the LLM is given retrieval tools - keyword_search (BM25),
     semantic_search (multilingual embeddings, if available) and read_chunk - and
     decides itself what to search for and which chunks to read (A-RAG style).
  3. The final answer must cite [출처: 문서명 p.N]; missing information is stated
     as unverifiable.
If the model produces a malformed tool call, the agent falls back to a fixed
pipeline (top-5 keyword search, then answer) and records that it did so.
"""

import json
import time

from groq import APIStatusError

from src.config import profile_text
from src.guard import BLOCK_MESSAGE, check_prompt, guard_enabled
from src.intent import classify_input
from src.llm import DailyLimitReached, Usage, chat, error_message
from src.prompts import FINAL_ROUND_MESSAGE, PIPELINE_PROMPT, build_system_prompt, build_tools
from src.catalog import Catalog
from src.retrieval import build_index
from src.summary import build_major_summary
from src.tools import load_official_documents

MAX_TOOL_ROUNDS = 5


class AcademicAgent:
    """semantic: True = keyword + semantic tools (fails if embeddings are unavailable),
    False = keyword only, "auto" = use semantic search if sentence-transformers is installed."""

    def __init__(self, offline=False, index=None, documents=None, semantic="auto", encoder=None, catalog=None):
        if index is None:
            documents = load_official_documents(offline=offline)
            index = build_index(documents)
        self.documents = documents or []
        self.index = index
        self.semantic_index = None
        if semantic:
            self.semantic_index = self._build_semantic(encoder, required=(semantic is True))
        self.catalog = catalog if catalog is not None else Catalog()
        has_offerings = bool(self.catalog.offerings)
        self.name = "agentic_rag_hybrid" if self.semantic_index else "agentic_rag_keyword_only"
        self.system_prompt = build_system_prompt(semantic=bool(self.semantic_index), offerings=has_offerings)
        self.tools = build_tools(semantic=bool(self.semantic_index), offerings=has_offerings)

    def _build_semantic(self, encoder, required):
        from src.embeddings import SemanticIndex, load_encoder
        cache = encoder is None  # cache embeddings only for real models
        encoder = encoder or load_encoder()
        if encoder is None:
            if required:
                raise RuntimeError("semantic search needs: pip install -r requirements-embeddings.txt")
            print("[info] sentence-transformers not installed: using keyword search only.")
            return None
        print(f"[info] semantic search enabled ({getattr(encoder, 'model_name', 'custom')})")
        return SemanticIndex(self.index.chunks, encoder, cache=cache)

    # ---------------------------------------------------------------- tools
    def _run_tool(self, name, arguments, trace):
        if name == "keyword_search":
            results = self.index.search(arguments.get("query", ""), top_k=5)
            trace["tool_calls"].append({"tool": name, "args": arguments,
                                        "hits": [r["chunk_id"] for r in results]})
            return results or {"result": "검색 결과 없음"}
        if name == "semantic_search" and self.semantic_index:
            results = self.semantic_index.search(arguments.get("query", ""), top_k=5)
            trace["tool_calls"].append({"tool": name, "args": arguments,
                                        "hits": [r["chunk_id"] for r in results]})
            return results or {"result": "검색 결과 없음"}
        if name == "course_offerings":
            results = self.catalog.search(arguments.get("query", ""))
            trace["tool_calls"].append({"tool": name, "args": arguments,
                                        "hits": [f"{r['code']}-{r['section']}" for r in results]})
            return results or {"result": "이번 학기 개설강좌일람표에서 찾을 수 없음",
                               "loaded_majors": self.catalog.majors}
        if name == "read_chunk":
            chunk = self.index.read_chunk(arguments.get("chunk_id", ""))
            trace["tool_calls"].append({"tool": name, "args": arguments})
            if "error" not in chunk:
                trace["retrieved_chunks"].append(chunk["chunk_id"])
            return chunk
        return {"error": f"unknown tool {name}"}

    # ---------------------------------------------------------------- main
    def ask(self, question):
        start = time.perf_counter()
        usage = Usage()
        intent = classify_input(question)
        trace = {"system": self.name, "question": question, "intent": intent["type"],
                 "tool_calls": [], "retrieved_chunks": [], "fallback": False, "error": None,
                 "guard": None}

        # Security: screen questions that would reach the LLM (optional, ENABLE_PROMPT_GUARD=true)
        if guard_enabled() and intent["type"] in ("major", "academic"):
            trace["guard"] = check_prompt(question)
            if trace["guard"]["blocked"]:
                trace.update({"intent": "blocked", "answer": BLOCK_MESSAGE,
                              "latency_s": round(time.perf_counter() - start, 2), **usage.as_dict()})
                return trace

        if intent["type"] == "out_of_scope":
            answer = "이 질문은 제 답변 범위에 포함되지 않습니다. 저는 대학원 학사 정보만 제공합니다."
        elif intent["type"] == "department":
            answer = f"학과: {intent['name']}\n대학원 전공:\n" + "\n".join(f"- {m}" for m in intent["majors"])
        elif intent["type"] == "major":
            try:
                answer = build_major_summary(intent["name"], self.documents, self.index, self.catalog, usage, trace)
            except DailyLimitReached:
                raise
            except Exception as error:  # noqa: BLE001
                answer, trace["error"] = error_message(error), repr(error)
        else:
            try:
                answer = self._agent_loop(question, usage, trace)
            except DailyLimitReached:
                raise
            except APIStatusError as error:
                if error.status_code == 400:  # malformed tool call from the model
                    trace["fallback"] = True
                    try:
                        answer = self._pipeline_answer(question, usage, trace)
                    except DailyLimitReached:
                        raise
                    except Exception as error2:  # noqa: BLE001
                        answer, trace["error"] = error_message(error2), repr(error2)
                else:
                    answer, trace["error"] = error_message(error), f"APIStatusError {error.status_code}"
            except Exception as error:  # noqa: BLE001
                answer, trace["error"] = error_message(error), repr(error)

        trace.update({"answer": answer, "latency_s": round(time.perf_counter() - start, 2), **usage.as_dict()})
        return trace

    def _base_messages(self, question):
        return [
            {"role": "system", "content": self.system_prompt},
            {"role": "system", "content": profile_text()},
            {"role": "user", "content": question},
        ]

    def _agent_loop(self, question, usage, trace):
        messages = self._base_messages(question)
        for round_no in range(MAX_TOOL_ROUNDS + 1):
            last_round = round_no == MAX_TOOL_ROUNDS
            if last_round:
                # Tell the model explicitly; otherwise some models still emit a tool call,
                # which Groq rejects with HTTP 400 when tool_choice is "none".
                messages.append({"role": "user", "content": FINAL_ROUND_MESSAGE})
            response = chat(messages, usage, tools=self.tools,
                            tool_choice="none" if last_round else "auto",
                            temperature=0, max_completion_tokens=1500)
            message = response.choices[0].message
            if not message.tool_calls:
                return message.content or "답변을 생성하지 못했습니다."
            messages.append({
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in message.tool_calls
                ],
            })
            for tc in message.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = self._run_tool(tc.function.name, args, trace)
                messages.append({"role": "tool", "tool_call_id": tc.id,
                                 "content": json.dumps(result, ensure_ascii=False)})
        return "답변을 생성하지 못했습니다."

    def _pipeline_answer(self, question, usage, trace):
        hits = self.index.search(question, top_k=5)
        chunks = [self.index.read_chunk(h["chunk_id"]) for h in hits]
        trace["retrieved_chunks"].extend(c["chunk_id"] for c in chunks)
        trace["tool_calls"].append({"tool": "pipeline_search", "args": {"query": question},
                                    "hits": [h["chunk_id"] for h in hits]})
        context = "\n\n".join(f"[{c['source']} p.{c['page']}] ({c['url']})\n{c['text']}" for c in chunks)
        messages = [
            {"role": "system", "content": PIPELINE_PROMPT},
            {"role": "system", "content": profile_text()},
            {"role": "system", "content": f"검색된 공식 자료:\n{context or '(없음)'}"},
            {"role": "user", "content": question},
        ]
        response = chat(messages, usage, temperature=0, max_completion_tokens=1500)
        return response.choices[0].message.content or "답변을 생성하지 못했습니다."
