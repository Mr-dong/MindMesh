"""One request contract for embedded, HTTP and MCP integrations."""

from urllib.parse import parse_qs, unquote, urlsplit


def require_text(data, name):
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value


def found(item):
    if item is None:
        raise LookupError("memory not found")
    return item


def recall_filter(data, name):
    values = data.get(name, [])
    if not isinstance(values, list) or len(values) > 20 or any(
        not isinstance(value, str) or not value.strip() or len(value) > 128 for value in values
    ):
        raise ValueError(f"{name} must be a list of up to 20 nonempty strings (128 characters each)")
    return values


def request(store, method, path, data=None):
    url = urlsplit(path)
    if method == "GET":
        if url.path == "/health":
            with store.db() as db:
                db.execute("SELECT count(*) FROM memories").fetchone()
            return {"ok": True, "service": "mindmesh", "storage": "ok"}
        data = {k: v[0] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
    if not isinstance(data, dict):
        raise ValueError("a JSON object is required")

    ns = require_text(data, "namespace")
    if method == "GET" and url.path == "/v1/export":
        agent = require_text(data, "agent_id") if "agent_id" in data else None
        return {"memories": store.export(ns, agent)}

    agent = require_text(data, "agent_id")
    parts = url.path.strip("/").split("/")
    if method == "GET" and len(parts) == 3 and parts[:2] == ["v1", "memories"]:
        return found(store.get(unquote(parts[2]), ns, agent))
    if method != "POST":
        raise LookupError("route not found")

    if not isinstance(data.get("note", ""), str):
        raise ValueError("note must be a string")
    if url.path == "/v1/memories":
        require_text(data, "text")
        for field in ("source", "type"):
            if field in data:
                require_text(data, field)
        tags = data.get("tags", [])
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            raise ValueError("tags must be a list of strings")
        confidence = data.get("confidence", 0.6)
        if not isinstance(confidence, (str, int, float)) or not 0 <= float(confidence) <= 1:
            raise ValueError("confidence must be between 0 and 1")
        return {"memory": store.remember(data)}

    if url.path in ("/v1/recall", "/v1/context"):
        context = url.path == "/v1/context"
        limit = max(1, min(20, int(data.get("limit", 10 if context else 5))))
        budget = data.get("max_chars", 1200 if context else None)
        if (context or budget is not None) and (type(budget) is not int or budget < 1):
            raise ValueError("max_chars must be a positive integer")
        if context:
            query = data.get("query", "")
            if not isinstance(query, str):
                raise ValueError("query must be a string")
            return store.context(ns, agent, data.get("keys", []), query, limit, budget, data.get("at"))
        query = require_text(data, "query")
        return {"memories": store.recall(
            ns, agent, query, limit, max_chars=budget,
            kinds=recall_filter(data, "kinds"), tags=recall_filter(data, "tags"),
        )}

    if url.path == "/v1/keys":
        prefix, after = data.get("prefix", ""), data.get("after", "")
        if not isinstance(prefix, str) or not isinstance(after, str):
            raise ValueError("prefix and after must be strings")
        return store.keys(ns, agent, prefix, after)
    if url.path == "/v1/suggestions":
        return {"suggestions": store.suggestions(ns, agent, data.get("limit", 20))}
    if url.path == "/v1/suggest":
        return {"suggestion": store.suggest(
            ns, agent, key=require_text(data, "key"), text=require_text(data, "text"),
            source=require_text(data, "source"), kind=data.get("kind", "preference"),
            expires_at=data.get("expires_at"),
        )}
    if url.path == "/v1/review":
        return {"suggestion": found(store.review(
            ns, agent, require_text(data, "id"), require_text(data, "decision")
        ))}
    if url.path == "/v1/forget-key":
        return store.forget_key(ns, agent, require_text(data, "key"), data.get("expected_version"))
    if url.path == "/v1/feedback":
        require_text(data, "memory_id")
        require_text(data, "outcome")
        return {"memory": found(store.feedback(data))}
    if len(parts) == 4 and parts[:2] == ["v1", "memories"] and parts[3] in ("promote", "forget"):
        item = store.transition(unquote(parts[2]), ns, agent, parts[3], data.get("note", ""),
                                data.get("expected_version"))
        return {"memory": found(item)}
    raise LookupError("route not found")
