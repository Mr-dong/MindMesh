"""SQLite persistence, scoped retrieval and revision history."""

import json
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .scoring import score


class VersionConflict(ValueError):
    """A caller tried to change a memory using stale information."""


def check_version(row, expected):
    if expected is None:
        return
    if type(expected) is not int or expected < 0:
        raise ValueError("expected_version must be a non-negative integer")
    actual = row["version"] if row else 0
    if expected != actual:
        raise VersionConflict("memory changed, read the current value before retrying")


def validate_key(key):
    if not isinstance(key, str) or not key or len(key) > 128 or key != key.strip():
        raise ValueError("keys must have 1-128 characters without surrounding whitespace")


def future_timestamp(value, now, field="expires_at"):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO 8601 timestamp with timezone")
    dt = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    if dt.tzinfo is None or dt.timestamp() <= now:
        raise ValueError(f"{field} must be in the future with an explicit timezone")
    return dt.timestamp()


def public_item(item):
    """Expose a readable UTC deadline. Keep older snapshots readable too."""
    item = dict(item)
    ts = item.get("expires_at")
    if ts is not None:
        item["expires_at"] = datetime.fromtimestamp(ts, timezone.utc).isoformat()
    return item


class Store:
    def __init__(self, path="mindmesh.sqlite3", *, clock=time.time):
        self.clock = clock
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("use a file path so memory survives between connections")
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.db(write=True) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS memories(
                    id TEXT PRIMARY KEY, namespace TEXT NOT NULL, agent_id TEXT NOT NULL,
                    type TEXT NOT NULL, text TEXT NOT NULL, source TEXT, confidence REAL NOT NULL,
                    tags TEXT NOT NULL, status TEXT NOT NULL, created_at REAL NOT NULL,
                    updated_at REAL NOT NULL, uses INTEGER NOT NULL DEFAULT 0,
                    helpful INTEGER NOT NULL DEFAULT 0, unhelpful INTEGER NOT NULL DEFAULT 0,
                    key TEXT, expires_at REAL, version INTEGER NOT NULL DEFAULT 1)
            """)
            # Older databases hold ordinary text memories. Leave them unkeyed.
            columns = {col["name"] for col in db.execute("PRAGMA table_info(memories)")}
            if "key" not in columns:
                db.execute("ALTER TABLE memories ADD COLUMN key TEXT")
            if "expires_at" not in columns:
                db.execute("ALTER TABLE memories ADD COLUMN expires_at REAL")
            if "version" not in columns:
                db.execute("ALTER TABLE memories ADD COLUMN version INTEGER NOT NULL DEFAULT 1")
            db.execute("""CREATE INDEX IF NOT EXISTS memories_scope
                          ON memories(namespace, agent_id, status)""")
            db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS active_memory_key
                          ON memories(namespace, agent_id, key, (expires_at IS NOT NULL))
                          WHERE key IS NOT NULL AND status != 'forgotten'""")
            db.execute("""
                CREATE TABLE IF NOT EXISTS revisions(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, memory_id TEXT NOT NULL,
                    at REAL NOT NULL, action TEXT NOT NULL, snapshot TEXT NOT NULL, note TEXT)
            """)
            db.execute("""CREATE INDEX IF NOT EXISTS revisions_by_memory
                          ON revisions(memory_id, id)""")

    @contextmanager
    def db(self, write=False):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            with db:
                if write:
                    # Serialize the read, version check, mutation and audit entry.
                    db.execute("BEGIN IMMEDIATE")
                else:
                    db.execute("BEGIN")
                yield db

    @staticmethod
    def _dict(row):
        if row is None:
            return None
        item = dict(row)
        item["tags"] = json.loads(item["tags"])
        return item

    def _by_id(self, db, ident, namespace, agent_id):
        return self._dict(db.execute(
            "SELECT * FROM memories WHERE id=? AND namespace=? AND agent_id=?",
            (ident, namespace, agent_id),
        ).fetchone())

    @staticmethod
    def _snapshot(db, item, action, note, now):
        db.execute(
            "INSERT INTO revisions(memory_id, at, action, snapshot, note) VALUES(?,?,?,?,?)",
            (item["id"], now, action, json.dumps(item, ensure_ascii=False), note),
        )

    def _save(self, db, item, action, note, now):
        # An unhelpful vote must not make an old note look newly observed.
        if action != "feedback":
            item["updated_at"] = now
        params = {**item, "tags": json.dumps(item["tags"], ensure_ascii=False)}
        db.execute("""
            INSERT INTO memories(id, namespace, agent_id, type, text, source, confidence,
                                 tags, status, created_at, updated_at, uses, helpful,
                                 unhelpful, key, expires_at, version)
            VALUES(:id, :namespace, :agent_id, :type, :text, :source, :confidence,
                   :tags, :status, :created_at, :updated_at, :uses, :helpful,
                   :unhelpful, :key, :expires_at, :version)
            ON CONFLICT(id) DO UPDATE SET
                type=excluded.type, text=excluded.text, source=excluded.source,
                confidence=excluded.confidence, tags=excluded.tags, status=excluded.status,
                updated_at=excluded.updated_at, uses=excluded.uses, helpful=excluded.helpful,
                unhelpful=excluded.unhelpful, version=excluded.version,
                expires_at=excluded.expires_at
        """, params)
        self._snapshot(db, item, action, note, now)
        return public_item(item)

    @staticmethod
    def _next_version(db, namespace, agent_id, key):
        # Never reuse a version across temporary and permanent values, even
        # when recreating a forgotten key.
        return db.execute("""
            SELECT COALESCE(MAX(version), 0) + 1 FROM memories
            WHERE namespace=? AND agent_id=? AND key=?
        """, (namespace, agent_id, key)).fetchone()[0]

    def _replace(self, db, item, text, source, note, now, confidence=0.6):
        self._snapshot(db, item, "correction_before", note, now)
        version = item["version"] + 1
        if item["key"] is not None:
            version = self._next_version(db, item["namespace"], item["agent_id"], item["key"])
        item.update(text=text, source=source, confidence=confidence, status="candidate",
                    version=version, helpful=0, unhelpful=0, uses=0)

    def remember(self, data):
        scope = (data["namespace"], data["agent_id"])
        text = data["text"].strip()
        key = data.get("key")
        if key is not None:
            validate_key(key)
        elif data.get("expected_version") is not None or data.get("expires_at") is not None:
            raise ValueError("expected_version and expires_at require a key on remember")
        confidence = float(data.get("confidence", 0.6))
        source = data.get("source", "agent")
        tags = sorted(set(data.get("tags", [])))
        with self.db(write=True) as db:
            now = self.clock()
            expires_at = future_timestamp(data.get("expires_at"), now)
            if key is None:
                row = db.execute("""
                    SELECT * FROM memories WHERE namespace=? AND agent_id=?
                    AND key IS NULL AND text=? AND status!='forgotten'
                """, (*scope, text)).fetchone()
            else:
                row = db.execute("""
                    SELECT * FROM memories WHERE namespace=? AND agent_id=?
                    AND key=? AND status!='forgotten'
                    AND (expires_at IS NOT NULL)=?
                """, (*scope, key, expires_at is not None)).fetchone()
            expired = row is not None and row["expires_at"] is not None and row["expires_at"] <= now
            check_version(None if expired else row, data.get("expected_version"))
            item = self._dict(row)
            if not item:
                version = self._next_version(db, *scope, key) if key is not None else 1
                item = dict(id=str(uuid.uuid4()), namespace=scope[0], agent_id=scope[1],
                            key=key, version=version, type=data.get("type", "fact"),
                            text=text, source=source, confidence=confidence, tags=tags,
                            status="candidate", created_at=now, uses=0, helpful=0, unhelpful=0)
                action = "created"
            elif item["text"] == text and item["expires_at"] == expires_at:
                item.update(source=source, confidence=max(item["confidence"], confidence),
                            tags=sorted(set(item["tags"]).union(tags)))
                action = "reinforced"
            else:
                self._replace(db, item, text, source, source, now, confidence)
                item.update(tags=tags, type=data.get("type", item["type"]))
                action = "correction"
            item["expires_at"] = expires_at
            return self._save(db, item, action, source, now)

    @staticmethod
    def _effective(db, namespace, agent_id, now, keys=None, notes=True):
        # Resolve overrides before considering relevance. A query matching only
        # the hidden default must not put it back into the prompt.
        params = [namespace, agent_id, now, now]
        selection = ""
        if keys is not None:
            choices = ["m.key IS NULL"] if notes else []
            if keys:
                choices.append("m.key IN (" + ",".join("?" for _ in keys) + ")")
                params.extend(keys)
            selection = " AND (" + " OR ".join(choices) + ")"
        return db.execute("""
            SELECT m.* FROM memories m
            WHERE m.namespace=? AND m.agent_id=? AND m.status!='forgotten'
              AND (m.expires_at IS NULL OR m.expires_at>?)
              AND (m.key IS NULL OR m.expires_at IS NOT NULL OR NOT EXISTS (
                    SELECT 1 FROM memories t WHERE t.namespace=m.namespace
                    AND t.agent_id=m.agent_id AND t.key=m.key
                    AND t.status!='forgotten' AND t.expires_at>?))
        """ + selection, params)

    @staticmethod
    def _select(db, items, limit, max_chars):
        chosen, omitted = [], []
        for item in items:
            size = len(item["text"])
            if len(chosen) >= limit or (max_chars is not None and size > max_chars):
                if item["key"] is not None:
                    omitted.append(item["key"])
                continue
            if max_chars is not None:
                max_chars -= size
            item["uses"] += 1
            chosen.append(public_item(item))
        db.executemany("UPDATE memories SET uses=uses+1 WHERE id=?",
                       [(item["id"],) for item in chosen])
        return chosen, omitted

    def _rank(self, rows, query, now, score_fn):
        matches = []
        for row in rows:
            item = self._dict(row)
            item["score"] = score_fn(query, item, now)
            if item["score"] > 0:
                matches.append(item)
        return sorted(matches, key=lambda m: (-m["score"], -m["updated_at"], m["id"]))

    def recall(self, namespace, agent_id, query, limit, score_fn=score, max_chars=None):
        with self.db(write=True) as db:
            now = self.clock()
            rows = self._effective(db, namespace, agent_id, now)
            ranked = self._rank(rows, query, now, score_fn)
            return self._select(db, ranked, limit, max_chars)[0]

    def context(self, namespace, agent_id, keys, query="", limit=10, max_chars=1200, at=None):
        """Read current fields in caller order, then use remaining room for notes."""
        if not isinstance(keys, list) or len(keys) > 20:
            raise ValueError("keys must be a list of up to 20 strings")
        for key in keys:
            validate_key(key)
        keys = list(dict.fromkeys(keys))
        if not keys and not query.strip():
            raise ValueError("provide keys or a query")
        with self.db(write=True) as db:
            now = self.clock()
            target = future_timestamp(at, now, "at") if at is not None else now
            rows = self._effective(db, namespace, agent_id, target, keys, bool(query.strip()))
            fields, notes = {}, []
            for row in rows:
                if row["key"] is None:
                    notes.append(row)
                else:
                    fields[row["key"]] = self._dict(row)
            ordered = [fields[key] for key in keys if key in fields]
            ordered.extend(self._rank(notes, query, now, score))
            chosen, omitted = self._select(db, ordered, limit, max_chars)
            for item in chosen:
                if item["expires_at"] is not None:
                    default = db.execute("""
                        SELECT version FROM memories WHERE namespace=? AND agent_id=?
                        AND key=? AND expires_at IS NULL AND status!='forgotten'
                    """, (namespace, agent_id, item["key"])).fetchone()
                    item["default_version"] = default["version"] if default else 0
            return {
                "memories": chosen,
                "missing_keys": [key for key in keys if key not in fields],
                "omitted_keys": omitted,
                "used_chars": sum(len(item["text"]) for item in chosen),
            }

    @staticmethod
    def _active(item, now):
        return item and item["status"] != "forgotten" and (
            item["expires_at"] is None or item["expires_at"] > now
        )

    def feedback(self, data):
        outcome = data["outcome"]
        if outcome not in ("helpful", "unhelpful", "correction"):
            raise ValueError("outcome must be helpful, unhelpful, or correction")
        note = data.get("note", "")
        with self.db(write=True) as db:
            now = self.clock()
            item = self._by_id(db, data["memory_id"], data["namespace"], data["agent_id"])
            if not self._active(item, now):
                return None
            check_version(item, data.get("expected_version"))
            if outcome == "correction":
                text = data.get("corrected_text")
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("corrected_text is required for correction feedback")
                self._replace(db, item, text.strip(), "correction", note, now)
                action = "correction"
            else:
                item[outcome] += 1
                note = f"{outcome}: {note}"
                action = "feedback"
                if item["helpful"] <= item["unhelpful"]:
                    item["status"] = "candidate"
            return self._save(db, item, action, note, now)

    def get(self, ident, namespace, agent_id):
        with self.db() as db:
            item = self._by_id(db, ident, namespace, agent_id)
            if not item:
                return None
            rows = db.execute("""
                SELECT at, action, snapshot, note FROM revisions WHERE memory_id=? ORDER BY id
            """, (ident,))
            item["revisions"] = [
                {**dict(row), "snapshot": public_item(json.loads(row["snapshot"]))}
                for row in rows
            ]
            return public_item(item)

    def transition(self, ident, namespace, agent_id, action, note="", expected_version=None):
        if action not in ("promote", "forget"):
            raise ValueError("unsupported action")
        with self.db(write=True) as db:
            now = self.clock()
            item = self._by_id(db, ident, namespace, agent_id)
            if not item or item["status"] == "forgotten":
                return None
            check_version(item, expected_version)
            if action == "promote":
                if not self._active(item, now):
                    return None
                if item["helpful"] <= item["unhelpful"]:
                    raise ValueError("promotion requires more helpful than unhelpful feedback")
                item["status"] = "verified"
            else:
                item["status"] = "forgotten"
            return self._save(db, item, action, note, now)

    def keys(self, namespace, agent_id, prefix="", after=""):
        """List effective field names without loading their values into the prompt."""
        with self.db() as db:
            rows = db.execute("""
                SELECT DISTINCT key FROM memories
                WHERE namespace=? AND agent_id=? AND key>? AND instr(key, ?)=1
                  AND status!='forgotten' AND (expires_at IS NULL OR expires_at>?)
                ORDER BY key LIMIT 51
            """, (namespace, agent_id, after, prefix, self.clock()))
            names = [row["key"] for row in rows]
            return {"keys": names[:50], "next": names[49] if len(names) > 50 else None}

    def forget_key(self, namespace, agent_id, key, expected_version=None):
        """Retire both layers together so the old default does not reappear."""
        validate_key(key)
        with self.db(write=True) as db:
            now = self.clock()
            current = self._effective(db, namespace, agent_id, now, [key], False).fetchone()
            check_version(current, expected_version)
            rows = db.execute("""
                SELECT * FROM memories WHERE namespace=? AND agent_id=?
                AND key=? AND status!='forgotten'
            """, (namespace, agent_id, key)).fetchall()
            for row in rows:
                item = self._dict(row)
                item["status"] = "forgotten"
                self._save(db, item, "forget", "forgot key", now)
            return {"forgotten": len(rows)}

    def export(self, namespace, agent_id=None):
        sql = "SELECT * FROM memories WHERE namespace=?"
        args = [namespace]
        if agent_id is not None:
            sql += " AND agent_id=?"
            args.append(agent_id)
        with self.db() as db:
            return [public_item(self._dict(row))
                    for row in db.execute(sql + " ORDER BY created_at", args)]
