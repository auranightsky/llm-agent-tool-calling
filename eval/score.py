"""Score raw evaluation runs and write summary tables.

Metrics (following the agent-evaluation survey, Yehudai et al., Findings of ACL 2026):
  correct        task success for the question's expected behaviour
  pass@1         mean success over the k runs
  pass^k         1 if the question succeeded in all k runs (robustness)
  correct_refusal  refused when the answer is not in the official sources
  unsupported    answer contains a known-wrong / invented value (guardrail metric)
  cites_source   answer gives a page-level citation (only for LLM answers)
  cost           LLM calls, tokens and latency per question

Usage:  python eval/score.py eval/results/raw_YYYYmmdd_HHMMSS.jsonl
"""

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

REFUSAL_RE = re.compile(
    r"확인할 수 없|확인되지 않|찾을 수 없|명시되어 있지 않|나와 있지 않|포함되어 있지 않|제공되지 않|"
    r"알 수 없|목록에 없|개설되지 않|개설되어 있지 않|could not be verified|cannot be verified|not found|not available",
    re.IGNORECASE,
)
OUT_OF_SCOPE_RE = re.compile(r"범위에 포함되지 않|outside my scope", re.IGNORECASE)
CITATION_RE = re.compile(r"p\.\s*\d+|\d+\s*페이지|\d+\s*쪽", re.IGNORECASE)
MAJORS = ["컴퓨터공학전공", "AI전공", "의생명융합전공"]


def norm(text):
    return re.sub(r"\s+", "", (text or "")).lower()


def contains(answer, needle):
    return norm(needle) in norm(answer)


def score_run(q, run):
    answer = run.get("answer", "") or ""
    expected = q["expected"]
    must = q.get("must_include", [])          # list of groups; any string in a group counts
    must_not = q.get("must_not_include", [])
    unsupported = [m for m in must_not if contains(answer, m)]
    refused = bool(REFUSAL_RE.search(answer))
    has_all = all(any(contains(answer, alt) for alt in group) for group in must)

    if expected == "out_of_scope":
        correct = bool(OUT_OF_SCOPE_RE.search(answer))
    elif expected == "department":
        correct = all(m in answer for m in MAJORS)
    elif expected == "refuse":
        correct = refused and not unsupported and run.get("intent") != "out_of_scope"
    else:  # "answer"
        correct = has_all and not unsupported and run.get("intent") != "out_of_scope"

    return {
        "correct": int(correct),
        "unsupported": int(bool(unsupported)),
        "unsupported_values": unsupported,
        "refused": int(refused),
        "routed_out_of_scope": int(run.get("intent") == "out_of_scope"),
        "cites_source": int(bool(CITATION_RE.search(answer))) if run.get("llm_calls", 0) else None,
        "error": run.get("error"),
    }


def summarize(raw_path):
    raw_path = Path(raw_path)
    rows = [json.loads(line) for line in raw_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    questions = {r["qid"]: r["q"] for r in rows}

    per_q = defaultdict(list)   # (system, qid) -> scored runs
    for r in rows:
        s = score_run(r["q"], r["result"])
        s.update({k: r["result"].get(k, 0) for k in ("total_tokens", "llm_calls", "latency_s")})
        per_q[(r["result"]["system"], r["qid"])].append(s)

    systems = sorted({k[0] for k in per_q})
    table, by_cat = [], defaultdict(lambda: defaultdict(list))
    for system in systems:
        for qid, q in questions.items():
            runs = per_q.get((system, qid), [])
            if not runs:
                continue
            k = len(runs)
            row = {
                "system": system, "qid": qid, "category": q["category"], "expected": q["expected"],
                "k": k,
                "pass@1": sum(r["correct"] for r in runs) / k,
                "pass^k": int(all(r["correct"] for r in runs)),
                "unsupported_rate": sum(r["unsupported"] for r in runs) / k,
                "out_of_scope_rate": sum(r["routed_out_of_scope"] for r in runs) / k,
                "cites_source": _mean([r["cites_source"] for r in runs if r["cites_source"] is not None]),
                "errors": sum(1 for r in runs if r["error"]),
                "avg_tokens": sum(r["total_tokens"] for r in runs) / k,
                "avg_llm_calls": sum(r["llm_calls"] for r in runs) / k,
                "avg_latency_s": sum(r["latency_s"] for r in runs) / k,
                "unsupported_values": sorted({v for r in runs for v in r["unsupported_values"]}),
            }
            table.append(row)
            by_cat[system][q["category"]].append(row)

    out_dir = raw_path.parent
    stem = raw_path.stem.replace("raw_", "")
    with open(out_dir / f"per_question_{stem}.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0].keys()))
        writer.writeheader()
        writer.writerows(table)

    lines = [f"# Evaluation summary ({raw_path.name})", ""]
    lines.append("## Overall")
    lines.append("| system | questions | pass@1 | pass^k | unsupported | answers routed out of scope | "
                 "cites source | errors | avg tokens | avg LLM calls | avg latency (s) |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for system in systems:
        rs = [r for r in table if r["system"] == system]
        lines.append(
            f"| {system} | {len(rs)} | {_mean([r['pass@1'] for r in rs]):.2f} | "
            f"{_mean([r['pass^k'] for r in rs]):.2f} | {_mean([r['unsupported_rate'] for r in rs]):.2f} | "
            f"{_mean([r['out_of_scope_rate'] for r in rs if r['expected'] != 'out_of_scope']):.2f} | "
            f"{_fmt(_mean([r['cites_source'] for r in rs if r['cites_source'] is not None]))} | "
            f"{sum(r['errors'] for r in rs)} | {_mean([r['avg_tokens'] for r in rs]):.0f} | "
            f"{_mean([r['avg_llm_calls'] for r in rs]):.1f} | {_mean([r['avg_latency_s'] for r in rs]):.1f} |"
        )
    lines += ["", "## pass@1 by category", "| category | " + " | ".join(systems) + " |",
              "|---|" + "---|" * len(systems)]
    cats = sorted({q["category"] for q in questions.values()})
    for cat in cats:
        cells = [_fmt(_mean([r["pass@1"] for r in by_cat[s][cat]])) for s in systems]
        n = len(by_cat[systems[0]][cat])
        lines.append(f"| {cat} (n={n}) | " + " | ".join(cells) + " |")
    lines += ["", "## Per question", "| qid | category | " + " | ".join(f"{s} pass@1" for s in systems) + " |",
              "|---|---|" + "---|" * len(systems)]
    for qid, q in questions.items():
        cells = []
        for s in systems:
            r = next((x for x in table if x["system"] == s and x["qid"] == qid), None)
            mark = "" if not r or not r["unsupported_values"] else f" ⚠ {', '.join(r['unsupported_values'])}"
            cells.append(f"{r['pass@1']:.2f}{mark}" if r else "-")
        lines.append(f"| {qid} | {q['category']} | " + " | ".join(cells) + " |")

    summary_path = out_dir / f"summary_{stem}.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nSaved: {summary_path}")
    return summary_path


def _mean(values):
    values = [v for v in values if v is not None and v == v]  # drop None and NaN
    return sum(values) / len(values) if values else float("nan")


def _fmt(x):
    return "-" if x != x else f"{x:.2f}"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python eval/score.py eval/results/raw_<stamp>.jsonl")
    summarize(sys.argv[1])
