"""Deterministic ranking for free-text recall."""

import math
import re
from collections import Counter
from unicodedata import normalize


STOP = {
    "the", "and", "for", "with", "that", "this", "from", "have", "are", "was",
    "what", "where", "how", "的", "了", "是", "我", "你", "在", "和", "请", "吗", "呢",
}


def normalize_label(text):
    return normalize("NFKC", text).casefold()


def tokens(text):
    terms = Counter()
    for index, run in enumerate(re.split(r"([\u3400-\u9fff]+)", normalize_label(text))):
        if index % 2:
            terms.update(char for char in run if char not in STOP)
            # Contiguous Chinese words should beat scattered matching characters.
            for first, second in zip(run, run[1:]):
                terms[first + second] += 2
        else:
            terms.update(word for word in re.findall(r"[^\W_]+", run) if word not in STOP)
    return terms


def similarity(query_terms, document):
    document_terms = tokens(document)
    overlap = sum((query_terms & document_terms).values())
    if overlap:
        return overlap / math.sqrt(sum(query_terms.values()) * sum(document_terms.values()))
    return 0.0


def score(query, memory, now):
    query_terms = tokens(query)
    lexical = similarity(query_terms, memory["text"])
    labels = [memory.get("key") or "", *memory.get("tags", [])]
    label_match = max(similarity(query_terms, label) for label in labels)
    lexical = max(lexical, 0.8 * label_match)
    if not lexical:
        # Recency and positive feedback must never generate a match on their own.
        return 0.0
    age_days = max(0, (now - memory["updated_at"]) / 86400)
    freshness = math.exp(-age_days / 180)
    base = 0.72 * lexical + 0.18 * float(memory["confidence"]) + 0.10 * freshness
    positive = memory.get("helpful", 0)
    negative = memory.get("unhelpful", 0)
    # Two neutral votes damp the influence of the first outcome.
    evidence = (positive - negative) / (positive + negative + 2)
    return round(min(1.0, base * (1 + 0.15 * evidence)), 6)
