"""Deterministic ranking for free-text recall."""

import math
import re
from collections import Counter


STOP = {
    "the", "and", "for", "with", "that", "this", "from", "have", "are", "was",
    "what", "where", "how", "的", "了", "是", "我", "你", "在", "和", "请", "吗", "呢",
}


def tokens(text):
    words = re.findall(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]", text.lower())
    return [word for word in words if word not in STOP]


def score(query, memory, now):
    q, doc = Counter(tokens(query)), Counter(tokens(memory["text"]))
    overlap = sum((q & doc).values())
    if not overlap:
        # Recency and positive feedback must never generate a match on their own.
        return 0.0
    lexical = overlap / math.sqrt(sum(q.values()) * sum(doc.values()))
    age_days = max(0, (now - memory["updated_at"]) / 86400)
    freshness = math.exp(-age_days / 180)
    base = 0.72 * lexical + 0.18 * float(memory["confidence"]) + 0.10 * freshness
    positive = memory.get("helpful", 0)
    negative = memory.get("unhelpful", 0)
    # Two neutral votes damp the influence of the first outcome.
    evidence = (positive - negative) / (positive + negative + 2)
    return round(min(1.0, base * (1 + 0.15 * evidence)), 6)
