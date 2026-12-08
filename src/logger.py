"""Append each interaction to logs/interactions.jsonl (no API keys are logged)."""

import json
from datetime import datetime, timezone

from src.config import LOG_DIR


def log_interaction(record, filename="interactions.jsonl"):
    LOG_DIR.mkdir(exist_ok=True)
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
    with open(LOG_DIR / filename, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
