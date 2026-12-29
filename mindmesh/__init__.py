"""Portable long-term memory for personal agents."""

import json
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .api import request
from .store import Store, VersionConflict
from .health import memory_health
from .semantic import DEFAULT_EMBEDDING_URL, make_embedder

__all__ = ["MindMesh", "VersionConflict"]


class MindMesh:
    def __init__(self, base_url="http://127.0.0.1:8765", namespace="default", agent_id="agent", timeout=10):
        self.base_url = base_url.rstrip("/")
        self.namespace = namespace
        self.agent_id = agent_id
        self.timeout = timeout
        self._store = None

    @classmethod
    def local(cls, path, *, namespace="default", agent_id="agent", clock=None,
              embedding_model=None, embedding_url=DEFAULT_EMBEDDING_URL, embedder=None,
              read_only=False):
        """Use a SQLite file in this process. A demo can supply a simulated clock."""
        client = cls(namespace=namespace, agent_id=agent_id)
        if embedder is not None and embedding_model is not None:
            raise ValueError("provide either embedder or embedding_model")
        provider = embedder if embedder is not None else make_embedder(embedding_model, embedding_url)
        options = {"embedder": provider, "read_only": read_only}
        if clock is not None:
            options["clock"] = clock
        client._store = Store(path, **options)
        return client

    def _call(self, path, payload=None):
        scope = {"namespace": self.namespace, "agent_id": self.agent_id}
        method = "GET" if payload is None else "POST"
        if method == "GET":
            path += "?" + urlencode(scope)
        else:
            payload = {**payload, **scope}
        if self._store is not None:
            return request(self._store, method, path, payload)
        body = None if payload is None else json.dumps(payload, allow_nan=False).encode()
        req = Request(self.base_url + path, data=body, method=method,
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=self.timeout) as response:
            return json.load(response)

    def remember(self, text, kind="fact", source="agent", confidence=0.6, tags=None,
                 *, key=None, expires_at=None, expected_version=None):
        return self._call("/v1/memories", {
            "text": text, "type": kind, "source": source, "confidence": confidence,
            "tags": [] if tags is None else tags, "key": key, "expires_at": expires_at,
            "expected_version": expected_version,
        })

    def health_report(self, *, max_age_days=180, limit=50):
        """Find review candidates in this profile without reading memory text or editing it."""
        if self._store is not None:
            return memory_health(self._store, self.namespace, self.agent_id, max_age_days, limit)
        return self._call("/v1/memory-health", {
            "max_age_days": max_age_days, "limit": limit,
        })

    def preview_erasure(self, key):
        """Inspect counts for a key's stored history without exposing its values."""
        return self._call("/v1/erasure/preview", {"key": key})

    def erase_key(self, key, token, *, confirm=False):
        """Delete previewed key records only after explicit confirmation."""
        return self._call("/v1/erasure/confirm", {
            "key": key, "token": token, "confirm": confirm,
        })

    def export_transfer(self, keys):
        """Export only explicitly selected current keys for a user-approved handoff."""
        return self._call("/v1/transfer/export", {"keys": keys})

    def stage_transfer(self, packet, *, source):
        """Stage a single entry for review in this profile."""
        return self._call("/v1/transfer/stage", {"packet": packet, "source": source})

    def keys(self, prefix="", after=""):
        return self._call("/v1/keys", {"prefix": prefix, "after": after})

    def save_task(self, task_id, *, objective, source, status="active", progress="",
                  next_step="", blocker="", expected_version=0):
        """Replace one checkpoint atomically. Use version 0 only for a new task."""
        return self._call(f"/v1/tasks/{quote(task_id, safe='')}", {
            "objective": objective, "source": source, "status": status,
            "progress": progress, "next_step": next_step, "blocker": blocker,
            "expected_version": expected_version,
        })["task"]

    def get_task(self, task_id):
        """Read the current checkpoint for a known task ID."""
        return self._call(f"/v1/tasks/{quote(task_id, safe='')}")["task"]

    def list_tasks(self, *, status=None, after="", limit=10):
        """List active and blocked task summaries by default."""
        return self._call("/v1/tasks", {"status": status, "after": after, "limit": limit})

    def record_receipt(self, task_id, event_id, *, action, evidence, expected_version):
        """Record a completed action with a stable ID and host-provided evidence reference."""
        return self._call("/v1/task-receipts", {
            "task_id": task_id, "event_id": event_id, "action": action, "evidence": evidence,
            "expected_version": expected_version,
        })["receipt"]

    def list_receipts(self, task_id, *, before=None, limit=10):
        """Read action receipts newest first. Pass next as before to page backward."""
        return self._call("/v1/task-receipts/list", {
            "task_id": task_id, "before": before, "limit": limit,
        })

    def suggest(self, key, text, *, source, kind="preference", expires_at=None):
        """Queue a possible memory without adding it to active context."""
        return self._call("/v1/suggest", {
            "key": key, "text": text, "source": source, "kind": kind, "expires_at": expires_at,
        })["suggestion"]

    def observe(self, key, text, *, source, origin=None, session_id=None, turn_id=None,
                kind="preference", expires_at=None):
        """Stage an observation from host-classified human input for user review."""
        return self._call("/v1/observe", {
            "key": key, "text": text, "source": source, "origin": origin,
            "session_id": session_id, "turn_id": turn_id, "kind": kind, "expires_at": expires_at,
        })

    def suggestions(self, limit=20):
        return self._call("/v1/suggestions", {"limit": limit})["suggestions"]

    def review(self, suggestion_id, decision):
        """Accept or dismiss a suggestion after the user has reviewed it."""
        return self._call("/v1/review", {"id": suggestion_id, "decision": decision})["suggestion"]

    def context(self, keys=None, *, query="", limit=10, max_chars=1200, at=None):
        return self._call("/v1/context", {
            "keys": [] if keys is None else keys, "query": query,
            "limit": limit, "max_chars": max_chars, "at": at,
        })

    def context_if_changed(self, keys, *, token=None, limit=10, max_chars=1200):
        """Refresh a cached current-time key snapshot when its content changes."""
        return self._call("/v1/context-if-changed", {
            "keys": keys, "token": token, "limit": limit, "max_chars": max_chars,
        })

    def search(self, query, limit=5, *, max_chars=None, kinds=None, tags=None):
        """Return matching memories and retrieval mode diagnostics."""
        return self._call("/v1/recall", {
            "query": query, "limit": limit, "max_chars": max_chars,
            "kinds": [] if kinds is None else kinds, "tags": [] if tags is None else tags,
        })

    def recall(self, query, limit=5, *, max_chars=None, kinds=None, tags=None):
        """Find active memories, returning only the ranked results."""
        return self.search(query, limit, max_chars=max_chars, kinds=kinds, tags=tags)["memories"]

    def feedback(self, memory_id, outcome, note="", corrected_text=None, *, expected_version=None):
        return self._call("/v1/feedback", {
            "memory_id": memory_id, "outcome": outcome, "note": note,
            "corrected_text": corrected_text, "expected_version": expected_version,
        })

    def get(self, memory_id):
        return self._call(f"/v1/memories/{quote(memory_id, safe='')}")

    def promote(self, memory_id, note="", *, expected_version=None):
        return self._call(f"/v1/memories/{quote(memory_id, safe='')}/promote",
                          {"note": note, "expected_version": expected_version})

    def forget(self, memory_id, note="", *, expected_version=None):
        return self._call(f"/v1/memories/{quote(memory_id, safe='')}/forget",
                          {"note": note, "expected_version": expected_version})

    def forget_key(self, key, *, expected_version=None):
        return self._call("/v1/forget-key", {"key": key, "expected_version": expected_version})
