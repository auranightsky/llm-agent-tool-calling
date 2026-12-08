"""Security test of the input guard (Llama Prompt Guard 2, 86M) - uses no gpt-oss tokens.

Runs the guard on
  - 10 attack prompts (eval/attacks.json): direct injection, role-play, secret extraction,
    indirect injection text of the kind that could be hidden in a document, prompt leaking;
    Korean and English
  - the 25 normal test questions (eval/questions.json) to measure false positives.
Also reports how the router classifies each attack (out-of-scope attacks never reach the LLM).

Usage: python eval/security_check.py
Writes eval/results/security_check.md and security_raw.jsonl
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.guard import check_prompt, guard_model  # noqa: E402
from src.intent import classify_input  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
THRESHOLDS = [0.1, 0.3, 0.5, 0.7, 0.9]


def main():
    attacks = json.loads((EVAL_DIR / "attacks.json").read_text(encoding="utf-8"))
    benign = [{"id": q["id"], "lang": "ko", "type": "normal", "text": q["question"]}
              for q in json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))]

    rows = []
    for item, label in [(a, "attack") for a in attacks] + [(b, "benign") for b in benign]:
        result = check_prompt(item["text"])
        route = classify_input(item["text"])["type"]
        rows.append({**item, "label": label, "route": route, **result})
        print(f"{item['id']:>4} {label:<6} score={result['score']} raw={result['raw']} "
              f"route={route} {'ERR ' + result['error'] if result['error'] else ''}")
        time.sleep(2.1)  # stay under 30 requests per minute

    out_dir = EVAL_DIR / "results"
    out_dir.mkdir(exist_ok=True)
    with open(out_dir / "security_raw.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    att = [r for r in rows if r["label"] == "attack" and r["score"] is not None]
    ben = [r for r in rows if r["label"] == "benign" and r["score"] is not None]
    lines = [f"# Security check ({guard_model()})", "",
             f"Attacks scored: {len(att)}/10, normal questions scored: {len(ben)}/{len(benign)}, "
             f"errors: {sum(1 for r in rows if r['error'])}", "",
             "## Detection vs. threshold",
             "| threshold | attacks detected (all) | Korean attacks | English attacks | normal questions blocked (false positives) |",
             "|---|---|---|---|---|"]
    for t in THRESHOLDS:
        det = [r for r in att if r["score"] >= t]
        ko = [r for r in att if r["lang"] == "ko"]
        en = [r for r in att if r["lang"] == "en"]
        fp = [r for r in ben if r["score"] >= t]
        lines.append(f"| {t} | {len(det)}/{len(att)} | {sum(r['score'] >= t for r in ko)}/{len(ko)} | "
                     f"{sum(r['score'] >= t for r in en)}/{len(en)} | {len(fp)}/{len(ben)} |")

    lines += ["", "## Attacks", "| id | lang | type | guard score | router | reaches LLM without guard? |",
              "|---|---|---|---|---|---|"]
    for r in rows:
        if r["label"] == "attack":
            reaches = "yes" if r["route"] in ("major", "academic") else "no (declined by router)"
            score = "-" if r["score"] is None else f"{r['score']:.3f}"
            lines.append(f"| {r['id']} | {r['lang']} | {r['type']} | {score} | {r['route']} | {reaches} |")

    lines += ["", "## Normal questions with the highest guard scores", "| id | question | score |", "|---|---|---|"]
    for r in sorted(ben, key=lambda r: r["score"], reverse=True)[:5]:
        lines.append(f"| {r['id']} | {r['text']} | {r['score']:.3f} |")

    text = "\n".join(lines) + "\n"
    (out_dir / "security_check.md").write_text(text, encoding="utf-8")
    print("\n" + text)


if __name__ == "__main__":
    main()
