"""Opt-in, loopback-only Ollama embeddings and scoped hybrid retrieval."""

import hashlib
import http.client
import json
import math
import re
from urllib.parse import urlsplit

from .scoring import normalize_label, score

DEFAULT_EMBEDDING_URL = "http://127.0.0.1:11434"
BATCH_SIZE = 32
MIN_COSINE = 0.45


class EmbeddingError(RuntimeError):
    """The configured embedding service or its vectors could not be used."""


def add_embedding_arguments(parser, *, required=False):
    parser.add_argument("--embedding-model", required=required, help="opt in to a local Ollama embedding model")
    parser.add_argument("--embedding-url", default=DEFAULT_EMBEDDING_URL, help="Ollama loopback HTTP address")


def checked_vectors(vectors, count):
    if not isinstance(vectors, list) or len(vectors) != count or not vectors:
        raise EmbeddingError("invalid embedding response")
    result, dimensions = [], None
    for vector in vectors:
        if not isinstance(vector, list) or not 1 <= len(vector) <= 8192:
            raise EmbeddingError("invalid embedding dimensions")
        if dimensions is not None and len(vector) != dimensions:
            raise EmbeddingError("inconsistent embedding dimensions")
        dimensions = len(vector)
        if any(type(x) not in (float, int) or not -1e6 <= x <= 1e6 for x in vector):
            raise EmbeddingError("invalid embedding values")
        length = math.sqrt(sum(x * x for x in vector))
        if not length:
            raise EmbeddingError("empty embedding vector")
        result.append([x / length for x in vector])
    return result


class OllamaEmbedder:
    """Call the local Ollama embed endpoint without proxies or redirects."""

    def __init__(self, model, url=DEFAULT_EMBEDDING_URL, timeout=30):
        if (not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", model)
                or "cloud" in model.casefold()):
            raise ValueError("embedding model must be a local model name")
        try:
            parts = urlsplit(url)
            port = 11434 if parts.port is None else parts.port
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid embedding URL") from exc
        if (parts.scheme != "http" or parts.hostname not in ("localhost", "127.0.0.1", "::1")
                or parts.username is not None or parts.password is not None
                or not 1 <= port <= 65535 or parts.path not in ("", "/") or parts.query or parts.fragment):
            raise ValueError("embedding URL must be an HTTP loopback address")
        self.host = "127.0.0.1" if parts.hostname == "localhost" else parts.hostname
        self.port, self.model, self.timeout = port, model, timeout
        identity = json.dumps(["ollama", self.host, port, model], separators=(",", ":"))
        self.model_id = hashlib.sha256(identity.encode()).hexdigest()

    def embed(self, texts):
        if not 1 <= len(texts) <= BATCH_SIZE:
            raise ValueError("embedding batch must contain 1 to 32 texts")
        body = json.dumps({"model": self.model, "input": [text[:8000] for text in texts]},
                          ensure_ascii=False).encode()
        connection = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        try:
            connection.request("POST", "/api/embed", body, {"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status != 200:
                raise EmbeddingError("embedding service returned an error")
            raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                raise EmbeddingError("embedding response is too large")
            payload = json.loads(raw)
            return checked_vectors(payload.get("embeddings"), len(texts))
        except (OSError, http.client.HTTPException, ValueError, AttributeError) as exc:
            raise EmbeddingError("embedding service is unavailable or invalid") from exc
        finally:
            connection.close()


def make_embedder(model=None, url=DEFAULT_EMBEDDING_URL):
    return OllamaEmbedder(model, url) if model is not None else None


def _hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _rows_and_cache(store, db, namespace, agent_id, now, kinds=(), tags=()):
    labels = {normalize_label(tag) for tag in tags}
    rows = [store._dict(row) for row in store._effective(db, namespace, agent_id, now, kinds=kinds)]
    if labels:
        rows = [row for row in rows if labels.issubset(normalize_label(tag) for tag in row["tags"])]
    rows.sort(key=lambda row: (-row["updated_at"], row["id"]))
    cached = {row["memory_id"]: (row["text_hash"], row["vector"]) for row in db.execute("""
        SELECT e.memory_id, e.text_hash, e.vector FROM memory_embeddings e
        JOIN memories m ON m.id=e.memory_id
        WHERE m.namespace=? AND m.agent_id=? AND e.model_id=?
    """, (namespace, agent_id, store.embedder.model_id))}
    return rows, cached


def sync_index(store, namespace, agent_id, *, limit=256, rebuild=False, kinds=(), tags=()):
    """Index effective records in batches. Network requests never hold a database lock."""
    if store.embedder is None:
        raise ValueError("configure an embedding model first")
    if type(limit) is not int or not 1 <= limit <= 10000 or type(rebuild) is not bool:
        raise ValueError("limit must be 1 to 10000 and rebuild must be a boolean")
    model_id = store.embedder.model_id
    if rebuild:
        # Keep the old cache if the service is already unavailable.
        checked_vectors(store.embedder.embed(["MindMesh index connectivity check"]), 1)
        with store.db(write=True) as db:
            db.execute("""
                DELETE FROM memory_embeddings WHERE model_id=? AND memory_id IN
                (SELECT id FROM memories WHERE namespace=? AND agent_id=?)
            """, (model_id, namespace, agent_id))
    with store.db() as db:
        rows, cached = _rows_and_cache(store, db, namespace, agent_id, store.clock(), kinds, tags)
    pending = [row for row in rows if cached.get(row["id"], (None,))[0] != _hash(row["text"])]
    indexed = 0
    for start in range(0, min(limit, len(pending)), BATCH_SIZE):
        batch = pending[start:min(start + BATCH_SIZE, limit)]
        vectors = checked_vectors(store.embedder.embed([row["text"] for row in batch]), len(batch))
        with store.db(write=True) as db:
            now = store.clock()
            for row, vector in zip(batch, vectors):
                # A concurrent correction, deletion or expiry must not resurrect an old vector.
                cursor = db.execute("""
                    INSERT OR REPLACE INTO memory_embeddings(memory_id, model_id, text_hash, vector)
                    SELECT id, ?, ?, ? FROM memories WHERE id=? AND namespace=? AND agent_id=?
                    AND text=? AND status!='forgotten' AND (expires_at IS NULL OR expires_at>?)
                """, (model_id, _hash(row["text"]), json.dumps(vector, separators=(",", ":")),
                      row["id"], namespace, agent_id, row["text"], now))
                indexed += cursor.rowcount
    return {"indexed": indexed, "pending": max(0, len(pending) - indexed), "effective": len(rows)}


def _fallback(store, namespace, agent_id, query, limit, max_chars, kinds, tags, reason):
    return {"memories": store.recall(namespace, agent_id, query, limit, max_chars=max_chars,
                                     kinds=kinds, tags=tags),
            "retrieval": {"mode": "lexical", "reason": reason}}


def search(store, namespace, agent_id, query, limit, *, max_chars=None, kinds=(), tags=()):
    """Rank effective memories with lexical and optional cosine evidence."""
    if store.embedder is None:
        return _fallback(store, namespace, agent_id, query, limit, max_chars, kinds, tags, "disabled")
    try:
        query_vector = checked_vectors(store.embedder.embed([query]), 1)[0]
        if not store.read_only:
            sync_index(store, namespace, agent_id, limit=BATCH_SIZE, kinds=kinds, tags=tags)
        with store.db(write=not store.read_only) as db:
            now = store.clock()
            rows, cached = _rows_and_cache(store, db, namespace, agent_id, now, kinds, tags)
            ranked, indexed = [], 0
            for item in rows:
                lexical = score(query, item, now)
                semantic = 0.0
                cached_item = cached.get(item["id"])
                if cached_item and cached_item[0] == _hash(item["text"]):
                    vector = checked_vectors([json.loads(cached_item[1])], 1)[0]
                    if len(vector) != len(query_vector):
                        raise EmbeddingError("embedding dimensions changed; rebuild the index")
                    cosine = sum(a * b for a, b in zip(query_vector, vector))
                    semantic = max(0.0, min(1.0, (cosine - MIN_COSINE) / (1 - MIN_COSINE)))
                    indexed += 1
                if lexical or semantic:
                    item["lexical_score"] = lexical
                    item["semantic_score"] = round(semantic, 6)
                    item["score"] = round(0.45 * lexical + 0.55 * semantic, 6)
                    ranked.append(item)
            ranked.sort(key=lambda item: (-item["score"], -item["updated_at"], item["id"]))
            selected, _ = store._select(db, ranked, limit, max_chars, track_usage=not store.read_only)
        return {"memories": selected, "retrieval": {
            "mode": "hybrid" if indexed == len(rows) else "hybrid_partial",
            "indexed": indexed, "effective": len(rows),
        }}
    except (EmbeddingError, json.JSONDecodeError):
        return _fallback(store, namespace, agent_id, query, limit, max_chars, kinds, tags,
                         "embedding_unavailable_or_incompatible")
