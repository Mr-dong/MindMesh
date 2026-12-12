import math
import re
from collections import Counter

STOP = {"the", "and", "for", "with", "that", "this", "from", "have", "are", "was", "what", "where", "how", "的", "了", "是", "我", "你", "在", "和", "请", "吗", "呢"}

def tokens(text):
    words = re.findall(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]", text.lower())
    return [w for w in words if w not in STOP]

def score(query, memory, now):
    q = Counter(tokens(query)); d = Counter(tokens(memory["text"]))
    overlap = sum(min(n, d[t]) for t, n in q.items())
    lexical = overlap / math.sqrt(max(1, sum(q.values()) * sum(d.values())))
    age_days = max(0, (now - memory["updated_at"]) / 86400)
    freshness = math.exp(-age_days / 180)
    confidence = float(memory["confidence"])
    return round(0.72 * lexical + 0.18 * confidence + 0.10 * freshness, 6)
