"""Portable JSON function schemas and dispatch for agent runtimes."""

from copy import deepcopy
from dataclasses import dataclass


def string(max_length=4000):
    return {"type": "string", "minLength": 1, "maxLength": max_length}


def integer(low, high):
    return {"type": "integer", "minimum": low, "maximum": high}


def strings():
    return {"type": "array", "items": string(128), "maxItems": 20}


KINDS = ("preference", "task", "fact", "procedure", "lesson")
KIND = {"type": "string", "enum": list(KINDS)}
STATUS = {"type": "string", "enum": ["active", "blocked", "done"]}


@dataclass(frozen=True)
class Tool:
    description: str
    properties: dict
    required: tuple = ()
    write: bool = False

    def schema(self):
        return {"type": "object", "properties": deepcopy(self.properties),
                "required": list(self.required), "additionalProperties": False}


TOOLS = {
    "memory_search": Tool("Find relevant memories when exact keys are unknown.",
                          {"query": string(), "limit": integer(1, 20), "max_chars": integer(1, 8000),
                           "kinds": strings(), "tags": strings()}, ("query",)),
    "memory_context": Tool("Read exact keys and optional notes for a time-aware context.",
                           {"keys": strings(), "query": string(), "at": string(80),
                            "limit": integer(1, 20), "max_chars": integer(1, 8000)}),
    "memory_refresh": Tool("Check whether cached current-time key context changed.",
                           {"keys": strings(), "token": string(64), "limit": integer(1, 20),
                            "max_chars": integer(1, 8000)}, ("keys",)),
    "memory_keys": Tool("List current memory keys with an optional prefix and cursor.",
                        {"prefix": string(128), "after": string(128)}),
    "memory_health": Tool("Find potential memory review candidates without changing them.",
                          {"max_age_days": integer(1, 3650), "limit": integer(1, 100)}),
    "memory_suggestions": Tool("List pending suggestions for user review.", {"limit": integer(1, 100)}),
    "task_list": Tool("List task checkpoints, active and blocked by default.",
                      {"status": STATUS, "after": string(96), "limit": integer(1, 20)}),
    "task_get": Tool("Read one task checkpoint before resuming it.", {"task_id": string(96)}, ("task_id",)),
    "task_receipts": Tool("Read recorded action receipts before repeating an action.",
                          {"task_id": string(96), "before": integer(1, 2**63 - 1),
                           "limit": integer(1, 20)}, ("task_id",)),
    "memory_suggest": Tool("Stage a possible memory for user review.",
                           {"key": string(128), "text": string(), "source": string(120),
                            "kind": KIND, "expires_at": string(80)}, ("key", "text", "source"), True),
    "memory_save": Tool("Save a confirmed memory. Use the current version for an update.",
                        {"key": string(128), "text": string(), "source": string(120), "kind": KIND,
                         "tags": strings(), "expires_at": string(80),
                         "expected_version": integer(0, 2**31 - 1)}, ("text", "source"), True),
    "task_save": Tool("Save verified task progress with the current checkpoint version.",
                      {"task_id": string(96), "objective": string(240), "source": string(240),
                       "status": STATUS, "progress": string(1200), "next_step": string(400),
                       "blocker": string(400), "expected_version": integer(0, 2**31 - 1)},
                      ("task_id", "objective", "source", "expected_version"), True),
    "task_receipt_record": Tool("Record a host-verified action using a stable event ID and evidence.",
                                {"task_id": string(96), "event_id": string(96), "action": string(400),
                                 "evidence": string(240), "expected_version": integer(1, 2**31 - 1)},
                                ("task_id", "event_id", "action", "evidence", "expected_version"), True),
}


def definitions(format="openai-chat", *, include_writes=False):
    """Return function definitions for chat, Responses, or a plain registry."""
    if format not in ("openai-chat", "openai-responses", "plain"):
        raise ValueError("unknown tool definition format")
    result = []
    for name, tool in TOOLS.items():
        if tool.write and not include_writes:
            continue
        function = {"name": name, "description": tool.description, "parameters": tool.schema()}
        if format == "openai-chat":
            result.append({"type": "function", "function": function})
        elif format == "openai-responses":
            result.append({"type": "function", **function, "strict": False})
        else:
            result.append(function)
    return result


def requires_write(name):
    if name not in TOOLS:
        raise ValueError("unknown MindMesh tool")
    return TOOLS[name].write


def validate(value, schema, name):
    kind = schema["type"]
    if kind == "string":
        if not isinstance(value, str):
            raise ValueError(f"{name} must be a string")
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 2**31):
            raise ValueError(f"{name} has an invalid length")
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError(f"{name} has an invalid value")
    elif kind == "integer":
        if type(value) is not int or not schema["minimum"] <= value <= schema["maximum"]:
            raise ValueError(f"{name} must be an integer in range")
    elif kind == "array":
        if not isinstance(value, list) or len(value) > schema["maxItems"]:
            raise ValueError(f"{name} must be a bounded array")
        for item in value:
            validate(item, schema["items"], name)


def invoke_tool(memory, name, arguments, *, allow_write=False):
    """Dispatch only known functions. The host must authorize each write."""
    if requires_write(name) and not allow_write:
        raise ValueError("write tool requires host authorization")
    tool = TOOLS[name]
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object")
    if set(arguments) - set(tool.properties) or set(tool.required) - set(arguments):
        raise ValueError("arguments contain unknown fields or omit required fields")
    for key, value in arguments.items():
        validate(value, tool.properties[key], key)
    a = arguments
    if name == "memory_search":
        return memory.search(a["query"], a.get("limit", 5), max_chars=a.get("max_chars", 1200),
                             kinds=a.get("kinds"), tags=a.get("tags"))
    if name == "memory_context":
        return memory.context(a.get("keys"), query=a.get("query", ""), at=a.get("at"),
                              limit=a.get("limit", 10), max_chars=a.get("max_chars", 1200))
    if name == "memory_refresh":
        return memory.context_if_changed(a["keys"], token=a.get("token"), limit=a.get("limit", 10),
                                         max_chars=a.get("max_chars", 1200))
    if name == "memory_keys":
        return memory.keys(a.get("prefix", ""), a.get("after", ""))
    if name == "memory_health":
        return memory.health_report(max_age_days=a.get("max_age_days", 180), limit=a.get("limit", 50))
    if name == "memory_suggestions":
        return {"suggestions": memory.suggestions(a.get("limit", 20))}
    if name == "task_list":
        return memory.list_tasks(status=a.get("status"), after=a.get("after", ""), limit=a.get("limit", 10))
    if name == "task_get":
        return memory.get_task(a["task_id"])
    if name == "task_receipts":
        return memory.list_receipts(a["task_id"], before=a.get("before"), limit=a.get("limit", 10))
    if name == "memory_suggest":
        return {"suggestion": memory.suggest(a["key"], a["text"], source=a["source"],
                                              kind=a.get("kind", "preference"), expires_at=a.get("expires_at"))}
    if name == "memory_save":
        version = a.get("expected_version", 0) if "key" in a else None
        if "key" not in a and "expected_version" in a:
            raise ValueError("expected_version requires a key")
        return memory.remember(a["text"], kind=a.get("kind", "fact"), source=a["source"], tags=a.get("tags"),
                               key=a.get("key"), expires_at=a.get("expires_at"), expected_version=version)
    if name == "task_save":
        return memory.save_task(a["task_id"], objective=a["objective"], source=a["source"],
                                status=a.get("status", "active"), progress=a.get("progress", ""),
                                next_step=a.get("next_step", ""), blocker=a.get("blocker", ""),
                                expected_version=a["expected_version"])
    return memory.record_receipt(a["task_id"], a["event_id"], action=a["action"], evidence=a["evidence"],
                                 expected_version=a["expected_version"])
