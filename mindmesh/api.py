"""One request contract for embedded, HTTP and MCP integrations."""

import re
from urllib.parse import parse_qs, unquote, urlsplit

from .erasure import erase_key, preview_erasure
from .health import memory_health
from .receipts import list_receipts, record_receipt
from .semantic import search
from .transfer import export_packet, stage_packet


TASK_STATUSES = ("active", "blocked", "done")
TASK_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,95}")


def require_text(data, name):
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value


def observation_reference(data, name):
    value = require_text(data, name)
    if len(value) > 128 or any(char.isspace() or not char.isprintable() for char in value):
        raise ValueError(f"{name} must be an opaque identifier of up to 128 characters")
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


def validate_task_id(value):
    if not isinstance(value, str) or not TASK_ID.fullmatch(value):
        raise ValueError("task_id must start with a lowercase letter or digit and contain "
                         "up to 96 lowercase letters, digits, dots, underscores or hyphens")
    return value


def task_request(store, method, parts, data, namespace, agent_id):
    if len(parts) == 2 and method == "POST":
        status, after, limit = data.get("status"), data.get("after", ""), data.get("limit", 10)
        if status is not None and status not in TASK_STATUSES:
            raise ValueError("status must be active, blocked or done")
        if after != "":
            validate_task_id(after)
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("limit must be an integer between 1 and 20")
        return store.list_tasks(namespace, agent_id, status, after, limit)
    if len(parts) != 3 or method not in ("GET", "POST"):
        raise LookupError("route not found")
    task_id = validate_task_id(unquote(parts[2]))
    if method == "GET":
        task = store.get_task(namespace, agent_id, task_id)
        if task is None:
            raise LookupError("task checkpoint not found")
        return {"task": task}

    status = data.get("status")
    if status not in TASK_STATUSES:
        raise ValueError("status must be active, blocked or done")
    version = data.get("expected_version")
    if type(version) is not int or version < 0:
        raise ValueError("expected_version must be a non-negative integer")
    checkpoint = {"status": status}
    for field, max_chars in (("objective", 240), ("progress", 1200), ("next_step", 400),
                             ("blocker", 400), ("source", 240)):
        value = data.get(field, "")
        if not isinstance(value, str) or len(value) > max_chars:
            raise ValueError(f"{field} must be text of at most {max_chars} characters")
        checkpoint[field] = value.strip()
    if not checkpoint["objective"] or not checkpoint["source"]:
        raise ValueError("objective and source are required")
    if status == "active" and not checkpoint["next_step"]:
        raise ValueError("active tasks require a next_step")
    if status == "blocked" and not checkpoint["blocker"]:
        raise ValueError("blocked tasks require a blocker")
    if status != "blocked" and checkpoint["blocker"]:
        raise ValueError("only blocked tasks can have a blocker")
    if status == "done" and checkpoint["next_step"]:
        raise ValueError("clear next_step when closing a task")
    return {"task": store.save_task(namespace, agent_id, task_id, checkpoint, version)}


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
    if parts[:2] == ["v1", "tasks"]:
        return task_request(store, method, parts, data, ns, agent)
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
        return search(
            store, ns, agent, query, limit, max_chars=budget,
            kinds=recall_filter(data, "kinds"), tags=recall_filter(data, "tags"),
        )

    if url.path == "/v1/context-if-changed":
        return store.context_if_changed(ns, agent, data.get("keys"), data.get("token"),
                                        data.get("limit", 10), data.get("max_chars", 1200))

    if url.path == "/v1/memory-health":
        return memory_health(store, ns, agent, data.get("max_age_days", 180),
                             data.get("limit", 50))
    if url.path == "/v1/task-receipts":
        return {"receipt": record_receipt(
            store, ns, agent, validate_task_id(data.get("task_id")), data.get("event_id"),
            data.get("action"), data.get("evidence"), data.get("expected_version"),
        )}
    if url.path == "/v1/task-receipts/list":
        return list_receipts(store, ns, agent, validate_task_id(data.get("task_id")),
                             data.get("before"), data.get("limit", 10))
    if url.path == "/v1/erasure/preview":
        return preview_erasure(store, ns, agent, require_text(data, "key"))
    if url.path == "/v1/erasure/confirm":
        return erase_key(store, ns, agent, require_text(data, "key"), data.get("token"),
                         confirm=data.get("confirm", False))
    if url.path == "/v1/transfer/export":
        return export_packet(store, ns, agent, data.get("keys"))
    if url.path == "/v1/transfer/stage":
        return stage_packet(store, ns, agent, data.get("packet"), data.get("source"))
    if url.path == "/v1/keys":
        prefix, after = data.get("prefix", ""), data.get("after", "")
        if not isinstance(prefix, str) or not isinstance(after, str):
            raise ValueError("prefix and after must be strings")
        return store.keys(ns, agent, prefix, after)
    if url.path == "/v1/suggestions":
        return {"suggestions": store.suggestions(ns, agent, data.get("limit", 20))}
    if url.path == "/v1/observe":
        # Origin comes from the host's event metadata. Text is never inspected to infer it.
        if data.get("origin") != "human":
            return {"status": "ignored", "reason": "non_human_origin"}
        provenance = {
            "origin": "human",
            "session_id": observation_reference(data, "session_id"),
            "turn_id": observation_reference(data, "turn_id"),
        }
        suggestion = store.suggest(
            ns, agent, key=require_text(data, "key"), text=require_text(data, "text"),
            source=require_text(data, "source"), kind=data.get("kind", "preference"),
            expires_at=data.get("expires_at"), provenance=provenance,
        )
        return {"status": suggestion["status"], "suggestion": suggestion}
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
