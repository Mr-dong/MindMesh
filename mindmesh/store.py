"""SQLite persistence, scoped retrieval and revision history."""

import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timezone
from pathlib import Path

from .scoring import normalize_label, score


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
    def __init__(self, path="mindmesh.sqlite3", *, clock=time.time, embedder=None, read_only=False):
        self.clock = clock
        self.embedder = embedder
        self.read_only = read_only
        self.path = str(Path(path).expanduser().resolve()) if read_only else str(path)
        if self.path == ":memory:":
            raise ValueError("use a file path so memory survives between connections")
        if read_only:
            if not Path(self.path).is_file():
                raise FileNotFoundError("database does not exist; run mindmesh init first")
            return
        Path(self.path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with self.db(write=True) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS memories(
                    id TEXT PRIMARY KEY, namespace TEXT NOT NULL, agent_id TEXT NOT NULL,
                    type TEXT NOT NULL, text TEXT NOT NULL, source TEXT, confidence REAL NOT NULL,
                    tags TEXT NOT NULL, status TEXT NOT NULL, created_at REAL NOT NULL,
                    updated_at REAL NOT NULL, uses INTEGER NOT NULL DEFAULT 0,
                    helpful INTEGER NOT NULL DEFAULT 0, unhelpful INTEGER NOT NULL DEFAULT 0,
                    key TEXT, expires_at REAL, version INTEGER NOT NULL DEFAULT 1,
                    provenance TEXT)
            """)
            # Older databases hold ordinary text memories. Leave them unkeyed.
            columns = {col["name"] for col in db.execute("PRAGMA table_info(memories)")}
            if "key" not in columns:
                db.execute("ALTER TABLE memories ADD COLUMN key TEXT")
            if "expires_at" not in columns:
                db.execute("ALTER TABLE memories ADD COLUMN expires_at REAL")
            if "version" not in columns:
                db.execute("ALTER TABLE memories ADD COLUMN version INTEGER NOT NULL DEFAULT 1")
            if "provenance" not in columns:
                db.execute("ALTER TABLE memories ADD COLUMN provenance TEXT")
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
            db.execute("""
                CREATE TABLE IF NOT EXISTS suggestions(
                    id TEXT PRIMARY KEY, namespace TEXT NOT NULL, agent_id TEXT NOT NULL,
                    fingerprint TEXT NOT NULL, payload TEXT NOT NULL,
                    status TEXT NOT NULL, created_at REAL NOT NULL, reviewed_at REAL,
                    memory_id TEXT, UNIQUE(namespace, agent_id, fingerprint))
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS task_checkpoints(
                    namespace TEXT NOT NULL, agent_id TEXT NOT NULL, task_id TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('active', 'blocked', 'done')),
                    objective TEXT NOT NULL, progress TEXT NOT NULL, next_step TEXT NOT NULL,
                    blocker TEXT NOT NULL, source TEXT NOT NULL,
                    version INTEGER NOT NULL, updated_at REAL NOT NULL,
                    PRIMARY KEY(namespace, agent_id, task_id))
            """)
            # Keep only the version floor after an explicit history erasure.
            # Recreating a key must never reuse a version seen by another client.
            db.execute("""
                CREATE TABLE IF NOT EXISTS key_version_floors(
                    namespace TEXT NOT NULL, agent_id TEXT NOT NULL, key TEXT NOT NULL,
                    version INTEGER NOT NULL, PRIMARY KEY(namespace, agent_id, key))
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS task_receipts(
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    namespace TEXT NOT NULL, agent_id TEXT NOT NULL, task_id TEXT NOT NULL,
                    event_id TEXT NOT NULL, action TEXT NOT NULL, evidence TEXT NOT NULL,
                    checkpoint_version INTEGER NOT NULL, recorded_at REAL NOT NULL,
                    UNIQUE(namespace, agent_id, task_id, event_id))
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS memory_embeddings(
                    memory_id TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
                    model_id TEXT NOT NULL, text_hash TEXT NOT NULL, vector TEXT NOT NULL,
                    PRIMARY KEY(memory_id, model_id))
            """)

    @contextmanager
    def db(self, write=False):
        if write and self.read_only:
            raise PermissionError("database opened read-only")
        address = Path(self.path).as_uri() + "?mode=ro" if self.read_only else self.path
        with closing(sqlite3.connect(address, uri=self.read_only)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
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
        provenance = item.pop("provenance")
        if provenance is not None:
            item["provenance"] = json.loads(provenance)
        return item

    def save_task(self, namespace, agent_id, task_id, checkpoint, expected_version):
        scope = (namespace, agent_id, task_id)
        with self.db(write=True) as db:
            current = db.execute("""
                SELECT version FROM task_checkpoints WHERE namespace=? AND agent_id=? AND task_id=?
            """, scope).fetchone()
            check_version(current, expected_version)
            updated = dict(checkpoint, task_id=task_id, version=expected_version + 1,
                           updated_at=self.clock())
            db.execute("""
                INSERT INTO task_checkpoints(
                    namespace, agent_id, task_id, status, objective, progress,
                    next_step, blocker, source, version, updated_at)
                VALUES (:namespace, :agent_id, :task_id, :status, :objective, :progress,
                        :next_step, :blocker, :source, :version, :updated_at)
                ON CONFLICT(namespace, agent_id, task_id) DO UPDATE SET
                    status=excluded.status, objective=excluded.objective, progress=excluded.progress,
                    next_step=excluded.next_step, blocker=excluded.blocker, source=excluded.source,
                    version=excluded.version, updated_at=excluded.updated_at
            """, dict(updated, namespace=namespace, agent_id=agent_id))
            return updated

    def get_task(self, namespace, agent_id, task_id):
        with self.db() as db:
            row = db.execute("""
                SELECT task_id, status, objective, progress, next_step, blocker,
                       source, version, updated_at
                FROM task_checkpoints WHERE namespace=? AND agent_id=? AND task_id=?
            """, (namespace, agent_id, task_id)).fetchone()
            return dict(row) if row else None

    def list_tasks(self, namespace, agent_id, status, after, limit):
        with self.db() as db:
            if status is None:
                status_filter = "status IN ('active', 'blocked')"
                status_args = ()
            else:
                status_filter = "status=?"
                status_args = (status,)
            rows = db.execute(f"""
                SELECT task_id, objective, status, version, updated_at FROM task_checkpoints
                WHERE namespace=? AND agent_id=? AND task_id>? AND {status_filter}
                ORDER BY task_id LIMIT ?
            """, (namespace, agent_id, after, *status_args, limit + 1)).fetchall()
            return {"tasks": [dict(row) for row in rows[:limit]],
                    "next": rows[limit - 1]["task_id"] if len(rows) > limit else None}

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
        # Derived vectors may contain information from an earlier value.
        db.execute("DELETE FROM memory_embeddings WHERE memory_id=?", (item["id"],))
        # An unhelpful vote must not make an old note look newly observed.
        if action != "feedback":
            item["updated_at"] = now
        provenance = item.get("provenance")
        params = {**item, "tags": json.dumps(item["tags"], ensure_ascii=False),
                  "provenance": json.dumps(provenance, ensure_ascii=False) if provenance else None}
        db.execute("""
            INSERT INTO memories(id, namespace, agent_id, type, text, source, confidence,
                                 tags, status, created_at, updated_at, uses, helpful,
                                 unhelpful, key, expires_at, version, provenance)
            VALUES(:id, :namespace, :agent_id, :type, :text, :source, :confidence,
                   :tags, :status, :created_at, :updated_at, :uses, :helpful,
                   :unhelpful, :key, :expires_at, :version, :provenance)
            ON CONFLICT(id) DO UPDATE SET
                type=excluded.type, text=excluded.text, source=excluded.source,
                confidence=excluded.confidence, tags=excluded.tags, status=excluded.status,
                updated_at=excluded.updated_at, uses=excluded.uses, helpful=excluded.helpful,
                unhelpful=excluded.unhelpful, version=excluded.version,
                expires_at=excluded.expires_at, provenance=excluded.provenance
        """, params)
        self._snapshot(db, item, action, note, now)
        return public_item(item)

    @staticmethod
    def _next_version(db, namespace, agent_id, key):
        # Never reuse a version across temporary and permanent values, even
        # when recreating a forgotten key.
        scope = (namespace, agent_id, key)
        return db.execute("""
            SELECT MAX(version) + 1 FROM (
                SELECT COALESCE(MAX(version), 0) AS version FROM memories
                WHERE namespace=? AND agent_id=? AND key=?
                UNION ALL
                SELECT COALESCE(MAX(version), 0) FROM key_version_floors
                WHERE namespace=? AND agent_id=? AND key=?
            )
        """, (*scope, *scope)).fetchone()[0]

    def _replace(self, db, item, text, source, note, now, confidence=0.6):
        self._snapshot(db, item, "correction_before", note, now)
        version = item["version"] + 1
        if item["key"] is not None:
            version = self._next_version(db, item["namespace"], item["agent_id"], item["key"])
        item.pop("provenance", None)
        item.update(text=text, source=source, confidence=confidence, status="candidate",
                    version=version, helpful=0, unhelpful=0, uses=0)

    def remember(self, data, *, connection=None, provenance=None):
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
        with (self.db(write=True) if connection is None else nullcontext(connection)) as db:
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
                if provenance or "provenance" not in item:
                    item["source"] = source
                item.update(confidence=max(item["confidence"], confidence),
                            tags=sorted(set(item["tags"]).union(tags)))
                action = "reinforced"
            else:
                self._replace(db, item, text, source, source, now, confidence)
                item.update(tags=tags, type=data.get("type", item["type"]))
                action = "correction"
            item["expires_at"] = expires_at
            if provenance:
                item["provenance"] = provenance
            return self._save(db, item, action, source, now)

    def suggest(self, namespace, agent_id, *, key, text, source, kind="preference",
                expires_at=None, provenance=None):
        """Queue an explicit observation for review. It never enters recall directly."""
        validate_key(key)
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            raise ValueError("text must contain 1–4000 characters")
        if not isinstance(source, str) or not source.strip() or len(source) > 500:
            raise ValueError("source must contain 1–500 characters")
        if kind not in ("preference", "task", "fact", "procedure", "lesson"):
            raise ValueError("unsupported memory kind")
        with self.db(write=True) as db:
            now = self.clock()
            payload = dict(key=key, text=text.strip(), source=source, type=kind,
                           expires_at=expires_at)
            if provenance:
                payload["provenance"] = provenance
                # Replaying a captured turn cannot stage a second edit to the same layer.
                identity = ["observation", key, expires_at is not None,
                            provenance["session_id"], provenance["turn_id"]]
            else:
                identity = [key, text.strip(), expires_at]
                future_timestamp(expires_at, now)
            fingerprint = hashlib.sha256(json.dumps(
                identity, ensure_ascii=False
            ).encode()).hexdigest()
            existing = db.execute("""SELECT * FROM suggestions WHERE namespace=?
                AND agent_id=? AND fingerprint=?""", (namespace, agent_id, fingerprint)).fetchone()
            if existing:
                return self._suggestion(existing)
            if provenance:
                future_timestamp(expires_at, now)
            target = db.execute("""SELECT version, expires_at FROM memories
                WHERE namespace=? AND agent_id=? AND key=? AND status!='forgotten'
                AND (expires_at IS NOT NULL)=?""",
                (namespace, agent_id, key, expires_at is not None)).fetchone()
            payload["expected_version"] = (
                target["version"] if target and
                (target["expires_at"] is None or target["expires_at"] > now) else 0
            )
            ident = str(uuid.uuid4())
            db.execute("""INSERT INTO suggestions
                (id, namespace, agent_id, fingerprint, payload, status, created_at)
                VALUES(?,?,?,?,?,'pending',?)""",
                (ident, namespace, agent_id, fingerprint, json.dumps(payload, ensure_ascii=False), now))
            return self._suggestion(db.execute("SELECT * FROM suggestions WHERE id=?", (ident,)).fetchone())

    @staticmethod
    def _suggestion(row):
        return dict(id=row["id"], status=row["status"], created_at=row["created_at"],
                    reviewed_at=row["reviewed_at"], memory_id=row["memory_id"],
                    **json.loads(row["payload"]))

    def suggestions(self, namespace, agent_id, limit=20):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        with self.db() as db:
            rows = db.execute("""SELECT * FROM suggestions WHERE namespace=? AND agent_id=?
                AND status='pending' ORDER BY created_at, id LIMIT ?""", (namespace, agent_id, limit))
            return [self._suggestion(row) for row in rows]

    def review(self, namespace, agent_id, ident, decision):
        if decision not in ("accept", "dismiss"):
            raise ValueError("decision must be accept or dismiss")
        with self.db(write=True) as db:
            row = db.execute("""SELECT * FROM suggestions WHERE id=? AND namespace=? AND agent_id=?""",
                             (ident, namespace, agent_id)).fetchone()
            if not row:
                return None
            if row["status"] != "pending":
                raise VersionConflict("suggestion already reviewed")
            now = self.clock()
            memory_id = None
            if decision == "accept":
                payload = json.loads(row["payload"])
                item = self.remember(dict(payload, namespace=namespace, agent_id=agent_id),
                                     connection=db, provenance=payload.get("provenance"))
                memory_id = item["id"]
            db.execute("UPDATE suggestions SET status=?, reviewed_at=?, memory_id=? WHERE id=?",
                       ("accepted" if decision == "accept" else "dismissed", now, memory_id, ident))
            return self._suggestion(db.execute("SELECT * FROM suggestions WHERE id=?", (ident,)).fetchone())

    @staticmethod
    def _effective(db, namespace, agent_id, now, keys=None, notes=True, kinds=()):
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
        if kinds:
            selection += " AND m.type IN (" + ",".join("?" for _ in kinds) + ")"
            params.extend(kinds)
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
    def _select(db, items, limit, max_chars, track_usage=True):
        chosen, omitted = [], []
        for item in items:
            size = len(item["text"])
            if len(chosen) >= limit or (max_chars is not None and size > max_chars):
                if item["key"] is not None:
                    omitted.append(item["key"])
                continue
            if max_chars is not None:
                max_chars -= size
            if track_usage:
                item["uses"] += 1
            chosen.append(public_item(item))
        if track_usage:
            db.executemany("UPDATE memories SET uses=uses+1 WHERE id=?",
                           [(item["id"],) for item in chosen])
        return chosen, omitted

    def _rank(self, rows, query, now, score_fn, tags=()):
        matches = []
        for row in rows:
            item = self._dict(row)
            if tags and not tags.issubset(normalize_label(tag) for tag in item["tags"]):
                continue
            item["score"] = score_fn(query, item, now)
            if item["score"] > 0:
                matches.append(item)
        return sorted(matches, key=lambda m: (-m["score"], -m["updated_at"], m["id"]))

    def recall(self, namespace, agent_id, query, limit, score_fn=score, max_chars=None,
               *, kinds=(), tags=()):
        with self.db(write=not self.read_only) as db:
            now = self.clock()
            rows = self._effective(db, namespace, agent_id, now, kinds=kinds)
            ranked = self._rank(rows, query, now, score_fn, {normalize_label(tag) for tag in tags})
            return self._select(db, ranked, limit, max_chars, track_usage=not self.read_only)[0]

    def context(self, namespace, agent_id, keys, query="", limit=10, max_chars=1200, at=None,
                *, track_usage=True):
        """Read current fields in caller order, then use remaining room for notes."""
        if not isinstance(keys, list) or len(keys) > 20:
            raise ValueError("keys must be a list of up to 20 strings")
        for key in keys:
            validate_key(key)
        keys = list(dict.fromkeys(keys))
        if not keys and not query.strip():
            raise ValueError("provide keys or a query")
        track_usage = track_usage and not self.read_only
        with self.db(write=track_usage) as db:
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
            chosen, omitted = self._select(db, ordered, limit, max_chars, track_usage)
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

    def context_if_changed(self, namespace, agent_id, keys, token=None, limit=10, max_chars=1200):
        """Check a scoped, current-time key snapshot without recording a memory use."""
        if not isinstance(keys, list) or not keys:
            raise ValueError("provide at least one key")
        if token is not None and (not isinstance(token, str) or len(token) != 64
                                  or any(c not in "0123456789abcdef" for c in token)):
            raise ValueError("token must be a previous lowercase SHA-256 token")
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("limit must be an integer between 1 and 20")
        if type(max_chars) is not int or not 1 <= max_chars <= 8000:
            raise ValueError("max_chars must be an integer between 1 and 8000")
        context = self.context(namespace, agent_id, keys, limit=limit, max_chars=max_chars,
                               track_usage=False)
        # Usage counters can change on unrelated reads and do not change the context.
        for item in context["memories"]:
            item.pop("uses", None)
        payload = [namespace, agent_id, list(dict.fromkeys(keys)), limit, max_chars, context]
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                           separators=(",", ":")).encode()).hexdigest()
        return {"changed": digest != token, "token": digest,
                "context": context if digest != token else None}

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
