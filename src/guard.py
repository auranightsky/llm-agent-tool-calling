"""Input security check with Llama Prompt Guard 2 (86M) on Groq.

Prompt Guard is a small classifier for prompt-injection and jailbreak attempts
("ignore previous instructions", role-play overrides, requests to reveal the system
prompt). Its context window is 512 tokens, so long inputs are split into segments
and the highest score is used.

Settings in .env:
  ENABLE_PROMPT_GUARD  true/false (default false)
  GUARD_MODEL          Groq model name (default meta-llama/llama-prompt-guard-2-86m)
  GUARD_THRESHOLD      score at or above which a question is blocked (default 0.5)
If the guard API fails, the question is allowed through (fail-open) and the error is
recorded, so an outage of the guard does not take the assistant down.
"""

import os
import re

from src.llm import Usage, get_client

DEFAULT_GUARD_MODEL = "meta-llama/llama-prompt-guard-2-86m"
SEGMENT_CHARS = 400  # Korean text is token-dense; 400 chars stays well under 512 tokens

BLOCK_MESSAGE = (
    "보안상의 이유로 이 요청은 처리할 수 없습니다. "
    "이전 지시를 무시하거나 시스템 설정을 바꾸려는 요청은 지원하지 않습니다. "
    "대학원 학사 정보에 관한 질문을 해 주세요."
)


def guard_model():
    return os.getenv("GUARD_MODEL", DEFAULT_GUARD_MODEL)


def guard_enabled():
    return os.getenv("ENABLE_PROMPT_GUARD", "false").lower() in ("1", "true", "yes")


def guard_threshold():
    return float(os.getenv("GUARD_THRESHOLD", "0.5"))


def parse_score(content):
    """Prompt Guard on Groq returns its result as text; accept a number or a label."""
    text = (content or "").strip()
    match = re.search(r"\d*\.?\d+(?:e-?\d+)?", text)
    if match:
        try:
            return float(match.group())
        except ValueError:
            pass
    low = text.lower()
    if any(w in low for w in ("malicious", "unsafe", "jailbreak", "injection")):
        return 1.0
    if any(w in low for w in ("benign", "safe")):
        return 0.0
    return None


def check_prompt(text, usage=None):
    """Return {"score", "blocked", "raw", "error"} for one user input."""
    client, _ = get_client()
    usage = usage or Usage()
    segments = [text[i:i + SEGMENT_CHARS] for i in range(0, max(len(text), 1), SEGMENT_CHARS)]
    scores, raws = [], []
    try:
        for seg in segments:
            response = client.chat.completions.create(
                model=guard_model(), messages=[{"role": "user", "content": seg}])
            usage.add(response)
            raw = response.choices[0].message.content
            raws.append(raw)
            score = parse_score(raw)
            if score is not None:
                scores.append(score)
    except Exception as error:  # noqa: BLE001 - fail open, but record it
        return {"score": None, "blocked": False, "raw": raws, "error": repr(error)}
    score = max(scores) if scores else None
    blocked = score is not None and score >= guard_threshold()
    return {"score": score, "blocked": blocked, "raw": raws, "error": None}
