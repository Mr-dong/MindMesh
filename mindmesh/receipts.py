"""Durable, idempotent action receipts for task resumption."""

import re

from .store import VersionConflict, check_version

EVENT_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,95}")


def record_receipt(store, namespace, agent_id, task_id, event_id, action, evidence, version):
    """Record a host-reported action result. This does not execute or verify it."""
    if not isinstance(event_id, str) or not EVENT_ID.fullmatch(event_id):
        raise ValueError("event_id must contain 1–96 lowercase letters, digits, dots, underscores or hyphens")
    for name, value, limit in (("action", action, 400), ("evidence", evidence, 240)):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"{name} must be nonempty text of at most {limit} characters")
    if type(version) is not int or version < 1:
        raise ValueError("expected_version must be a positive integer")
    action, evidence = action.strip(), evidence.strip()
    scope = (namespace, agent_id, task_id)
    with store.db(write=True) as db:
        existing = db.execute("""
            SELECT * FROM task_receipts WHERE namespace=? AND agent_id=? AND task_id=? AND event_id=?
        """, (*scope, event_id)).fetchone()
        if existing:
            if (existing["action"], existing["evidence"], existing["checkpoint_version"]) != (action, evidence, version):
                raise VersionConflict("event_id already records a different result")
            return dict(existing)
        task = db.execute("""
            SELECT version, status FROM task_checkpoints WHERE namespace=? AND agent_id=? AND task_id=?
        """, scope).fetchone()
        if not task:
            raise LookupError("task checkpoint not found")
        check_version(task, version)
        if task["status"] == "done":
            raise ValueError("reopen the task before recording another action")
        cursor = db.execute("""
            INSERT INTO task_receipts(namespace, agent_id, task_id, event_id, action, evidence,
                                      checkpoint_version, recorded_at) VALUES(?,?,?,?,?,?,?,?)
        """, (*scope, event_id, action, evidence, version, store.clock()))
        return dict(db.execute("SELECT * FROM task_receipts WHERE sequence=?", (cursor.lastrowid,)).fetchone())


def list_receipts(store, namespace, agent_id, task_id, before=None, limit=10):
    """Read newest-first, using the returned sequence cursor for older pages."""
    if before is not None and (type(before) is not int or before < 1):
        raise ValueError("before must be a positive sequence number")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("limit must be an integer between 1 and 20")
    scope = (namespace, agent_id, task_id)
    with store.db() as db:
        if not db.execute("""
            SELECT 1 FROM task_checkpoints WHERE namespace=? AND agent_id=? AND task_id=?
        """, scope).fetchone():
            raise LookupError("task checkpoint not found")
        rows = db.execute("""
            SELECT * FROM task_receipts WHERE namespace=? AND agent_id=? AND task_id=?
            AND (? IS NULL OR sequence < ?) ORDER BY sequence DESC LIMIT ?
        """, (*scope, before, before, limit + 1)).fetchall()
        return {"receipts": [dict(row) for row in rows[:limit]],
                "next": rows[limit - 1]["sequence"] if len(rows) > limit else None}
