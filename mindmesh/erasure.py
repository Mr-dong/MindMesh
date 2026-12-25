"""Review-first, scoped deletion of a key's stored history."""

import hashlib
import hmac
import json
import re

from .store import VersionConflict, validate_key


def _snapshot(db, namespace, agent_id, key):
    scope = (namespace, agent_id, key)
    memories = [dict(row) for row in db.execute("""
        SELECT * FROM memories WHERE namespace=? AND agent_id=? AND key=? ORDER BY id
    """, scope)]
    revisions = [dict(row) for row in db.execute("""
        SELECT r.* FROM revisions r JOIN memories m ON m.id=r.memory_id
        WHERE m.namespace=? AND m.agent_id=? AND m.key=? ORDER BY r.id
    """, scope)]
    memory_ids = {row["id"] for row in memories}
    suggestions = []
    for row in db.execute("""
        SELECT * FROM suggestions WHERE namespace=? AND agent_id=? ORDER BY id
    """, (namespace, agent_id)):
        if json.loads(row["payload"]).get("key") == key or row["memory_id"] in memory_ids:
            suggestions.append(dict(row))
    floor = db.execute("""
        SELECT version FROM key_version_floors WHERE namespace=? AND agent_id=? AND key=?
    """, scope).fetchone()
    # Bind confirmation to the exact rows, including edits that do not change a version.
    raw = json.dumps([scope, memories, revisions, suggestions, dict(floor) if floor else None],
                     sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    token = hashlib.sha256(raw).hexdigest()
    counts = {"memories": len(memories), "revisions": len(revisions),
              "suggestions": len(suggestions)}
    return memories, revisions, suggestions, counts, token


def preview_erasure(store, namespace, agent_id, key):
    """Return counts and a snapshot token without exposing stored values."""
    validate_key(key)
    with store.db() as db:
        _, _, _, counts, token = _snapshot(db, namespace, agent_id, key)
        return {"key": key, "counts": counts, "token": token}


def erase_key(store, namespace, agent_id, key, token, *, confirm=False):
    """Delete only the previewed key's records, after explicit confirmation."""
    validate_key(key)
    if confirm is not True:
        raise ValueError("explicit confirmation is required")
    if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{64}", token):
        raise ValueError("a valid preview token is required")
    with store.db(write=True) as db:
        memories, revisions, suggestions, counts, current = _snapshot(db, namespace, agent_id, key)
        if not hmac.compare_digest(token, current):
            raise VersionConflict("key history changed; preview again before erasing")
        if memories:
            version = max(row["version"] for row in memories)
            db.execute("""
                INSERT INTO key_version_floors(namespace, agent_id, key, version) VALUES(?,?,?,?)
                ON CONFLICT(namespace, agent_id, key) DO UPDATE SET
                    version=MAX(key_version_floors.version, excluded.version)
            """, (namespace, agent_id, key, version))
        db.executemany("DELETE FROM revisions WHERE id=?", ((row["id"],) for row in revisions))
        db.executemany("DELETE FROM suggestions WHERE id=?", ((row["id"],) for row in suggestions))
        db.executemany("DELETE FROM memories WHERE id=?", ((row["id"],) for row in memories))
        return {"key": key, "erased": counts}
