"""Read-only, scoped suggestions for reviewing long-lived memory."""
def memory_health(store, namespace, agent_id, max_age_days=180, limit=50):
    """List review candidates without changing memory or returning memory text."""
    if type(max_age_days) is not int or not 1 <= max_age_days <= 3650:
        raise ValueError("max_age_days must be an integer from 1 to 3650")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    now = store.clock()
    with store.db() as db:
        rows = list(store._effective(db, namespace, agent_id, now))
    candidates = []
    for row in rows:
        item = store._dict(row)
        age_days = max(0, int((now - item["updated_at"]) // 86400))
        reasons = []
        if item["confidence"] < 0.45:
            reasons.append("low_confidence")
        if item["unhelpful"] >= 2 and item["unhelpful"] > item["helpful"]:
            reasons.append("repeatedly_unhelpful")
        if age_days >= max_age_days and item["uses"] <= 1:
            reasons.append("old_and_rarely_used")
        if not reasons:
            continue
        candidates.append({
            "id": item["id"], "key": item["key"], "type": item["type"],
            "source": item["source"], "version": item["version"],
            "confidence": item["confidence"], "uses": item["uses"],
            "helpful": item["helpful"], "unhelpful": item["unhelpful"],
            "age_days": age_days, "reasons": reasons,
        })
    candidates.sort(key=lambda item: (
        "repeatedly_unhelpful" not in item["reasons"],
        "low_confidence" not in item["reasons"],
        -item["age_days"], item["id"],
    ))
    return {"candidates": candidates[:limit], "checked": len(rows),
            "returned": min(len(candidates), limit), "max_age_days": max_age_days}
