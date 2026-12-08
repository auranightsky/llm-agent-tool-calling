"""Thin wrapper around the Groq client: retries on rate limits and records token usage."""

import os
import time

from groq import APIConnectionError, APIStatusError, Groq

from src.config import get_groq_settings

_client = None
_model = None


def get_client():
    global _client, _model
    if _client is None:
        api_key, _model = get_groq_settings()
        _client = Groq(api_key=api_key)
    return _client, _model


class DailyLimitReached(Exception):
    """Raised when continuing is pointless: a per-day token/request limit was reached,
    or the API key was rejected (HTTP 401/403)."""


class Usage:
    def __init__(self):
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.calls = 0

    def add(self, response):
        self.calls += 1
        usage = getattr(response, "usage", None)
        if usage:
            self.prompt_tokens += usage.prompt_tokens or 0
            self.completion_tokens += usage.completion_tokens or 0

    def as_dict(self):
        return {
            "llm_calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.prompt_tokens + self.completion_tokens,
        }


def chat(messages, usage, max_retries=4, **kwargs):
    """Call Groq chat completions. Waits and retries on HTTP 429 (rate limit)."""
    client, model = get_client()
    # Optional: reasoning models such as openai/gpt-oss-120b accept reasoning_effort
    # (low / medium / high). Set REASONING_EFFORT in .env to use it.
    effort = os.getenv("REASONING_EFFORT")
    if effort and "reasoning_effort" not in kwargs:
        kwargs["reasoning_effort"] = effort
    for attempt in range(max_retries + 1):
        try:
            response = client.chat.completions.create(model=model, messages=messages, **kwargs)
            usage.add(response)
            return response
        except APIStatusError as error:
            if error.status_code in (401, 403):
                raise DailyLimitReached(f"API key rejected (HTTP {error.status_code}). "
                                        "Check GROQ_API_KEY in .env.") from error
            if error.status_code == 429 and _is_daily_limit(error):
                raise DailyLimitReached(str(error)) from error
            if error.status_code == 429 and attempt < max_retries:
                wait = _retry_after(error) or 5 * (attempt + 1)
                print(f"[rate limit] waiting {wait:.0f}s ...")
                time.sleep(wait)
                continue
            raise
        except APIConnectionError:
            if attempt < max_retries:
                time.sleep(3)
                continue
            raise


def _is_daily_limit(error):
    text = str(error).lower()
    return "per day" in text or "tpd" in text or "rpd" in text


def _retry_after(error):
    try:
        value = error.response.headers.get("retry-after")
        return min(float(value), 60.0) if value else None
    except Exception:
        return None


def error_message(error):
    """User-facing Korean message for an API error ."""
    if isinstance(error, APIStatusError):
        if error.status_code == 429:
            return "현재 요청이 많습니다. 잠시 후 다시 시도해 주세요."
        if error.status_code == 413:
            return "질문에 포함된 정보가 너무 많습니다."
        return "AI 서비스에서 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."
    if isinstance(error, APIConnectionError):
        return "AI 서비스에 연결할 수 없습니다. 인터넷 연결을 확인해 주세요."
    return f"오류가 발생했습니다: {error}"
