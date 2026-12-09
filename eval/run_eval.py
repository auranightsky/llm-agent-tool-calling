"""Run the test questions through the assistant with the Groq API and score the results.

Usage (from the project root):
    python eval/run_eval.py --offline            # all 25 questions, 1 run each
    python eval/run_eval.py --offline --k 2      # 2 runs per question (pass^k)
    python eval/run_eval.py --offline --only F1 S1
    python eval/run_eval.py --offline --baseline # same questions, plain LLM without documents

Output in eval/results/:
    raw_<stamp>.jsonl           every run with answer, tool calls, tokens, latency
    per_question_<stamp>.csv    scores per question
    summary_<stamp>.md          tables used in the report
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.score import summarize  # noqa: E402
from src.agent import AcademicAgent  # noqa: E402
from src.llm import DailyLimitReached, get_client  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=1, help="runs per question")
    parser.add_argument("--offline", action="store_true", help="use the PDFs in ./data")
    parser.add_argument("--sleep", type=float, default=2.0, help="seconds between LLM questions (rate limits)")
    parser.add_argument("--questions", default=str(EVAL_DIR / "questions.json"))
    parser.add_argument("--only", nargs="+", help="run only these question ids")
    parser.add_argument("--baseline", action="store_true", help="plain LLM without documents or tools (no-RAG baseline)")
    args = parser.parse_args()

    _, model = get_client()  # fail early if .env is missing
    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    if args.only:
        questions = [q for q in questions if q["id"] in set(args.only)]

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = EVAL_DIR / "results"
    out_dir.mkdir(exist_ok=True)
    raw_path = out_dir / f"raw_{stamp}.jsonl"
    if args.baseline:
        from eval.baseline import NoRagBaseline
        agent = NoRagBaseline()
    else:
        agent = AcademicAgent(offline=args.offline)

    total = len(questions) * args.k
    done = 0
    with open(raw_path, "w", encoding="utf-8") as f:
        try:
            for q in questions:
                for run in range(args.k):
                    result = agent.ask(q["question"])
                    done += 1
                    status = "ERR" if result.get("error") else "ok"
                    print(f"[{done}/{total}] {q['id']} run{run + 1}: {status} intent={result['intent']} "
                          f"tokens={result.get('total_tokens', 0)} {result['latency_s']}s")
                    f.write(json.dumps({
                        "qid": q["id"], "q": q, "run": run, "model": model,
                        "reasoning_effort": os.getenv("REASONING_EFFORT"),
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                        "result": result}, ensure_ascii=False) + "\n")
                    f.flush()
                    if result.get("llm_calls"):
                        time.sleep(args.sleep)
        except DailyLimitReached as error:
            print(f"\n[stopped] {error}\n"
                  "Partial results are saved and scored below.")

    print(f"\nRaw results: {raw_path}\n")
    summarize(raw_path)


if __name__ == "__main__":
    main()
