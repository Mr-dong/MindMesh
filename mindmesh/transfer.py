"""Explicit, review-first transfer of selected current memories between profiles."""

import hashlib
import json

from .store import validate_key


KINDS = ("preference", "task", "fact", "procedure", "lesson")


def export_packet(store, namespace, agent_id, keys):
    """Read only the requested effective keyed memories. No audit history or notes."""
    if not isinstance(keys, list) or not 1 <= len(keys) <= 20:
        raise ValueError("provide 1 to 20 keys")
    for key in keys:
        validate_key(key)
    context = store.context(namespace, agent_id, keys, limit=20, max_chars=8000,
                            track_usage=False)
    entries = []
    for item in context["memories"]:
        entries.append({field: item[field] for field in
                        ("key", "text", "type", "expires_at", "version")})
    return {"format": "mindmesh.transfer.v1", "entries": entries,
            "missing_keys": context["missing_keys"], "omitted_keys": context["omitted_keys"]}


def stage_packet(store, namespace, agent_id, packet, source):
    """Queue one entry for review. The caller chooses the destination profile."""
    if not isinstance(source, str) or not source.strip() or len(source) > 120:
        raise ValueError("source must contain 1 to 120 characters")
    if not isinstance(packet, dict) or packet.get("format") != "mindmesh.transfer.v1":
        raise ValueError("unsupported transfer format")
    entries = packet.get("entries")
    if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
        raise ValueError("stage exactly one selected entry at a time")
    entry = entries[0]
    key, text, kind = entry.get("key"), entry.get("text"), entry.get("type")
    validate_key(key)
    if not isinstance(text, str) or not text.strip() or len(text) > 4000 or kind not in KINDS:
        raise ValueError("invalid transfer text or type")
    # The source version is descriptive. Destination versions are captured by suggest.
    version = entry.get("version")
    if type(version) is not int or version < 1:
        raise ValueError("source version must be a positive integer")
    digest = hashlib.sha256(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    suggestion = store.suggest(namespace, agent_id, key=key, text=text, kind=kind,
                               expires_at=entry.get("expires_at"),
                               source=f"Transfer from {source} (v{version}, sha256:{digest[:16]})")
    return {"status": suggestion["status"], "suggestion": suggestion}
