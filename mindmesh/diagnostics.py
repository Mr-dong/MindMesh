"""Read-only checks for a local database and optional embedding service."""

import sqlite3
from contextlib import closing
from pathlib import Path

from .semantic import EmbeddingError


def doctor(path, namespace, agent_id, embedder=None):
    path = Path(path).expanduser().resolve()
    result = {"database": "not_initialized", "embedding": "disabled", "nonforgotten_rows": None}
    if path.is_file():
        try:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                healthy = db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
                if not healthy:
                    result["database"] = "integrity_error"
                elif not db.execute("""
                    SELECT 1 FROM sqlite_master WHERE type='table' AND name='memories'
                """).fetchone():
                    result["database"] = "unrecognized"
                else:
                    result["database"] = "ok"
                    result["nonforgotten_rows"] = db.execute("""
                        SELECT count(*) FROM memories WHERE namespace=? AND agent_id=?
                        AND status!='forgotten'
                    """, (namespace, agent_id)).fetchone()[0]
        except sqlite3.Error:
            result["database"] = "unreadable"
    if embedder is not None:
        try:
            embedder.embed(["MindMesh connectivity check"])
            result["embedding"] = "ok"
        except EmbeddingError:
            result["embedding"] = "unavailable"
    result["ok"] = result["database"] == "ok" and result["embedding"] in ("disabled", "ok")
    return result
