"""Offline checks that need no LLM or API key.

1. Routing: how the router classifies every test question.
2. Retrieval: Recall@k of the keyword index, using the raw question as the query
   (a lower bound; the agent can rewrite its own queries).
3. PDF extraction: on the curriculum table pages, is each course code on the same
   line as its course name?

Usage: python eval/retrieval_check.py [--offline] [--chunk 900]
Writes eval/results/offline_checks.md
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent import classify_input  # noqa: E402
from src.retrieval import build_index  # noqa: E402
from src.tools import load_official_documents  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
CODE_RE = re.compile(r"\b(?:AI|IC|RD|RS)\d{7}\b")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--chunk", type=int, default=900)
    parser.add_argument("--no-semantic", action="store_true", help="skip the embedding comparison")
    args = parser.parse_args()

    questions = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    docs = load_official_documents(offline=args.offline)
    index = build_index(docs, max_chars=args.chunk)
    out = ["# Offline checks (no LLM)", ""]

    # 1. Routing
    llm_types = {"major", "academic"}
    out += ["## 1. Routing", "| qid | expected | router intent |", "|---|---|---|"]
    ok = 0
    for q in questions:
        got = classify_input(q["question"])["type"]
        want_llm = q["expected"] in ("answer", "refuse")
        ok += (got in llm_types) if want_llm else (got == q["expected"])
        out.append(f"| {q['id']} | {q['expected']} | {got} |")
    out += ["", f"Correct routing: {ok}/{len(questions)} ({ok/len(questions):.0%})", ""]

    # 2. Retrieval
    out += ["## 2. Keyword retrieval (raw question as query)",
            f"Chunks: {len(index.chunks)} (max {args.chunk} chars, split at line boundaries, never across pages)", "",
            "| qid | gold pages | top-5 hits | hit@1 | hit@5 |", "|---|---|---|---|---|"]
    gold_qs = [q for q in questions if q.get("gold")]
    h1 = h5 = 0
    for q in gold_qs:
        gold = {(s, p) for s, p in q["gold"]}
        hits = index.search(q["question"], top_k=5)
        pages = [(index.by_id[h["chunk_id"]]["source_id"], h["page"]) for h in hits]
        a1 = bool(pages[:1]) and pages[0] in gold
        a5 = any(p in gold for p in pages)
        h1 += a1
        h5 += a5
        out.append(f"| {q['id']} | {', '.join(f'{s}:p{p}' for s, p in sorted(gold))} | "
                   f"{', '.join(f'{s[:3]}:p{p}' for s, p in pages) or '-'} | {int(a1)} | {int(a5)} |")
    out += ["", f"Recall@1 {h1}/{len(gold_qs)} ({h1/len(gold_qs):.0%}), Recall@5 {h5}/{len(gold_qs)} ({h5/len(gold_qs):.0%})", ""]

    # 2b. Keyword vs semantic vs hybrid
    if not args.no_semantic:
        out += compare_retrievers(index, gold_qs)

    # 3. PDF extraction of the table pages
    by_id = {d["id"]: d for d in docs}
    out += ["## 3. PDF table extraction (pypdf)", "| page | course codes on page | codes on the same line as a course name |", "|---|---|---|"]
    for page_no in (1, 2):
        lines = by_id["curriculum"]["pages"][page_no - 1].splitlines()
        codes = [ln for ln in lines if CODE_RE.search(ln)]
        paired = [ln for ln in codes if re.search(r"[가-힣]", ln)]
        out.append(f"| curriculum p.{page_no} | {len(codes)} | {len(paired)} |")
    out += ["", "On the table pages, pypdf outputs the code column, then the name column, then the credit column, "
            "so code-to-name pairs are lost. The course-description pages (3-7) keep each code next to its name.", ""]

    text = "\n".join(out)
    path = EVAL_DIR / "results" / "offline_checks.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")
    print(text)


def compare_retrievers(index, gold_qs):
    from src.embeddings import SemanticIndex, hybrid_search, load_encoder

    encode = load_encoder()
    if encode is None:
        return ["## 2b. Keyword vs semantic vs hybrid",
                "Skipped: install sentence-transformers (pip install -r requirements-embeddings.txt).", ""]
    semantic = SemanticIndex(index.chunks, encode)
    retrievers = {
        "keyword (BM25)": lambda q: index.search(q, top_k=5),
        f"semantic ({encode.model_name})": lambda q: semantic.search(q, top_k=5),
        "hybrid (RRF)": lambda q: hybrid_search(index, semantic, q, top_k=5),
    }
    out = ["## 2b. Keyword vs semantic vs hybrid retrieval (raw question as query)",
           "| retriever | Recall@1 | Recall@5 | MRR@5 |", "|---|---|---|---|"]
    per_q = {}
    for name, fn in retrievers.items():
        r1 = r5 = mrr = 0.0
        for q in gold_qs:
            gold = {(s, p) for s, p in q["gold"]}
            pages = [(index.by_id[h["chunk_id"]]["source_id"], h["page"]) for h in fn(q["question"])]
            rank = next((i + 1 for i, pg in enumerate(pages) if pg in gold), None)
            r1 += rank == 1
            r5 += rank is not None
            mrr += 1 / rank if rank else 0
            per_q.setdefault(q["id"], []).append(rank or "-")
        n = len(gold_qs)
        out.append(f"| {name} | {r1/n:.0%} | {r5/n:.0%} | {mrr/n:.2f} |")
    out += ["", "Rank of the first correct page per question (keyword / semantic / hybrid):", "",
            "| qid | keyword | semantic | hybrid |", "|---|---|---|---|"]
    out += [f"| {qid} | " + " | ".join(str(r) for r in ranks) + " |" for qid, ranks in per_q.items()]
    out.append("")
    return out


if __name__ == "__main__":
    main()
