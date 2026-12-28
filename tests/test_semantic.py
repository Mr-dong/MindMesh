"""Exercise optional retrieval without downloading a model or sending private data."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from mindmesh import MindMesh, server
from mindmesh.diagnostics import doctor
from mindmesh.semantic import (
    EmbeddingError, OllamaEmbedder, checked_vectors, make_embedder, search, sync_index,
)


class FakeEmbedder:
    model_id = "test-model"

    def __init__(self):
        self.calls = []
        self.failure = False
        self.hook = None

    def embed(self, texts):
        self.calls.append(texts)
        if self.failure:
            raise EmbeddingError("offline")
        if self.hook:
            self.hook(texts)
        return [[1.0, 0.0] if any(word in text.lower() for word in
                                  ("train", "commute", "rail", "火车", "通勤"))
                else [0.0, 1.0] for text in texts]


class SemanticTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "memory.sqlite3"
        self.provider = FakeEmbedder()
        self.memory = MindMesh.local(self.path, namespace="home", agent_id="me", embedder=self.provider)
        self.store = self.memory._store

    def test_paraphrase_search_is_scoped_and_filters_before_ranking(self):
        saved = self.memory.remember("Take the train", key="travel", kind="preference", tags=["home"])["memory"]
        self.memory.remember("Buy groceries", key="shopping", tags=["home"])
        self.memory.remember("Train draft", key="draft", kind="task")
        MindMesh.local(self.path, namespace="other").remember("Private train")
        result = self.memory.search("commute", kinds=["preference"], tags=["HOME"])
        self.assertEqual(result["retrieval"]["mode"], "hybrid")
        self.assertEqual([row["id"] for row in result["memories"]], [saved["id"]])
        self.assertEqual(result["memories"][0]["lexical_score"], 0)
        self.assertGreater(result["memories"][0]["semantic_score"], 0)
        self.assertEqual(self.memory.search("通勤", kinds=["preference"])["memories"][0]["key"], "travel")
        self.assertEqual(MindMesh.local(self.path).search("commute")["retrieval"]["reason"], "disabled")

    def test_cache_invalidation_and_erasure_include_derived_vectors(self):
        saved = self.memory.remember("Take the train", key="travel")["memory"]
        sync_index(self.store, "home", "me")
        self.provider.calls.clear()
        self.memory.search("commute")
        self.assertEqual(self.provider.calls, [["commute"]])
        self.memory.remember("Buy groceries", key="travel", expected_version=saved["version"])
        with self.store.db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM memory_embeddings").fetchone()[0], 0)
        self.assertEqual(self.memory.search("commute")["memories"], [])
        preview = self.memory.preview_erasure("travel")
        self.memory.erase_key("travel", preview["token"], confirm=True)
        with self.store.db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM memory_embeddings").fetchone()[0], 0)

    def test_hidden_expired_and_forgotten_values_never_leak(self):
        self.memory.remember("Take the train", key="travel")
        self.memory.remember("Buy groceries", key="travel", expires_at="2099-01-01T00:00:00Z")
        old = self.memory.remember("Train old", key="old")["memory"]
        self.memory.forget(old["id"])
        self.assertEqual(self.memory.search("commute")["memories"], [])
        self.assertNotIn("Take the train", [text for batch in self.provider.calls for text in batch])

    def test_partial_index_rebuild_and_profile_isolation(self):
        for index in range(35):
            self.memory.remember(f"Train {index}", key=f"trip.{index}")
        other = MindMesh.local(self.path, namespace="home", agent_id="other", embedder=self.provider)
        other.remember("Train private", key="private")
        sync_index(other._store, "home", "other")
        result = self.memory.search("commute")
        self.assertEqual(result["retrieval"]["mode"], "hybrid_partial")
        self.assertEqual(result["retrieval"]["indexed"], 32)
        self.assertEqual(sync_index(self.store, "home", "me", limit=2)["pending"], 1)
        self.assertEqual(sync_index(self.store, "home", "me")["pending"], 0)
        self.assertEqual(sync_index(self.store, "home", "me", rebuild=True, limit=1)["pending"], 34)
        self.provider.calls.clear()
        self.assertEqual(sync_index(other._store, "home", "other")["indexed"], 0)
        self.assertEqual(self.provider.calls, [])
        for options in ({"limit": 0}, {"limit": True}, {"rebuild": 1}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                sync_index(self.store, "home", "me", **options)
        with self.assertRaises(ValueError):
            sync_index(MindMesh.local(self.path)._store, "home", "me")

    def test_concurrent_correction_during_embedding_cannot_restore_old_vector(self):
        item = self.memory.remember("Take train", key="travel")["memory"]

        def correct(texts):
            if texts == ["Take train"]:
                self.memory.remember("Buy groceries", key="travel", expected_version=item["version"])

        self.provider.hook = correct
        result = self.memory.search("commute")
        self.assertEqual(result["retrieval"]["mode"], "hybrid_partial")
        self.assertEqual(result["memories"], [])
        self.provider.hook = None
        self.assertEqual(self.memory.search("commute")["memories"], [])

    def test_failure_and_changed_dimensions_fall_back_to_lexical(self):
        self.memory.remember("Take the train", key="travel")
        self.provider.failure = True
        result = self.memory.search("train")
        self.assertEqual(result["retrieval"]["mode"], "lexical")
        self.assertEqual(len(result["memories"]), 1)
        self.provider.failure = False
        sync_index(self.store, "home", "me")
        self.provider.failure = True
        with self.assertRaises(EmbeddingError):
            sync_index(self.store, "home", "me", rebuild=True)
        self.provider.failure = False
        self.assertEqual(sync_index(self.store, "home", "me")["indexed"], 0)
        with self.store.db(write=True) as db:
            db.execute("UPDATE memory_embeddings SET vector='[1,0,0]'")
        self.assertEqual(self.memory.search("train")["retrieval"]["mode"], "lexical")
        sync_index(self.store, "home", "me", rebuild=True)
        with self.store.db(write=True) as db:
            db.execute("UPDATE memory_embeddings SET vector='invalid'")
        self.assertEqual(self.memory.search("train")["retrieval"]["mode"], "lexical")

    def test_vector_validation(self):
        self.assertEqual(checked_vectors([[3, 4]], 1), [[0.6, 0.8]])
        for vectors, count in ((None, 1), ([], 0), ([[1]], 2), ([[]], 1), ([[0, 0]], 1),
                               ([[1], [1, 2]], 2), ([[True]], 1), ([[float("nan")]], 1),
                               ([[float("inf")]], 1), ([[1] * 8193], 1)):
            with self.subTest(vectors=str(vectors)[:30]), self.assertRaises(EmbeddingError):
                checked_vectors(vectors, count)

    def test_local_endpoint_validation_and_transport(self):
        self.assertIsNone(make_embedder())
        self.assertEqual(OllamaEmbedder("bge-m3", "http://localhost:1234").host, "127.0.0.1")
        self.assertEqual(OllamaEmbedder("bge-m3", "http://[::1]:1234").host, "::1")
        for model, url in (("cloud-model", "http://localhost"), ("", "http://localhost"),
                           ("bge-m3", "https://localhost"), ("bge-m3", "http://example.com"),
                           ("bge-m3", "http://user@localhost"), ("bge-m3", "http://localhost/path"),
                           ("bge-m3", "http://localhost?x=1"), ("bge-m3", "http://localhost:0"),
                           ("bge-m3", "http://localhost:bad")):
            with self.subTest(model=model, url=url), self.assertRaises(ValueError):
                OllamaEmbedder(model, url)
        provider = OllamaEmbedder("bge-m3")
        with self.assertRaises(ValueError):
            provider.embed([])
        connection = Mock()
        response = connection.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"embeddings": [[3, 4]]}).encode()
        with patch("mindmesh.semantic.http.client.HTTPConnection", return_value=connection):
            self.assertEqual(provider.embed(["test"]), [[0.6, 0.8]])
            self.assertEqual(connection.request.call_args.args[:2], ("POST", "/api/embed"))
            response.status = 500
            with self.assertRaises(EmbeddingError):
                provider.embed(["test"])
            response.status = 200
            for raw in (b"x" * 8_000_001, b"not json", b"[]", b'{"embeddings": []}'):
                response.read.return_value = raw
                with self.subTest(size=len(raw)), self.assertRaises(EmbeddingError):
                    provider.embed(["test"])
            connection.request.side_effect = OSError("offline")
            with self.assertRaises(EmbeddingError):
                provider.embed(["test"])

    def test_ollama_protocol_and_mcp_use_the_same_local_index(self):
        import asyncio
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from importlib.util import find_spec

        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, data))
                vectors = [[1, 0] if "train" in text.lower() or "commute" in text.lower()
                           else [0, 1] for text in data["input"]]
                body = json.dumps({"embeddings": vectors}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as endpoint:
            thread = threading.Thread(target=endpoint.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{endpoint.server_port}"
                memory = MindMesh.local(self.path, namespace="home", agent_id="me",
                                       embedding_model="bge-m3", embedding_url=url)
                saved = memory.remember("Take the train", key="travel")["memory"]
                self.assertEqual(memory.search("commute")["memories"][0]["id"], saved["id"])
                self.assertTrue(all(path == "/api/embed" and data["model"] == "bge-m3"
                                    for path, data in requests))
                if find_spec("mcp") is not None:
                    from mcp.server import MCPServer
                    from mindmesh.mcp_server import run

                    with patch.object(MCPServer, "run", autospec=True) as start:
                        run(str(self.path), "home", "me", embedding_model="bge-m3", embedding_url=url)
                        server_instance = start.call_args.args[0]

                    async def call_search():
                        response = await server_instance.call_tool("memory_search", {"query": "commute"})
                        self.assertEqual(response.structured_content["retrieval"]["mode"], "hybrid")
                        self.assertEqual(response.structured_content["memories"][0]["id"], saved["id"])

                    asyncio.run(call_search())
            finally:
                endpoint.shutdown()
                thread.join()

    def test_doctor_and_cli_are_read_only_until_index_requested(self):
        missing = self.path.parent / "missing.sqlite3"
        self.assertFalse(doctor(missing, "home", "me")["ok"])
        self.assertFalse(missing.exists())
        broken = self.path.parent / "broken.sqlite3"
        broken.write_text("not sqlite")
        self.assertEqual(doctor(broken, "home", "me")["database"], "unreadable")
        self.memory.remember("Train", key="travel")
        self.assertTrue(doctor(self.path, "home", "me", self.provider)["ok"])
        self.provider.failure = True
        self.assertEqual(doctor(self.path, "home", "me", self.provider)["embedding"], "unavailable")
        self.provider.failure = False

        def cli(*args):
            output = io.StringIO()
            with patch.object(sys, "argv", ["mindmesh", *args]), redirect_stdout(output):
                with patch("mindmesh.server.make_embedder", return_value=self.provider):
                    server.main()
            return output.getvalue()

        scope = ["--db", str(self.path), "--namespace", "home", "--agent-id", "me",
                 "--embedding-model", "bge-m3"]
        self.assertTrue(json.loads(cli("doctor", *scope))["ok"])
        self.assertEqual(json.loads(cli("index", *scope))["indexed"], 1)
        config = json.loads(cli("config", "generic", *scope))["mcpServers"]["mindmesh"]
        self.assertIn("--embedding-model", config["args"])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli("index", "--db", str(missing), "--namespace", "home", "--embedding-model", "bge-m3")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli("index", "--db", str(broken), "--namespace", "home", "--embedding-model", "bge-m3")

    def test_init_is_private_and_never_overwrites(self):
        path = self.path.parent / "new" / "private.sqlite3"
        with patch.object(sys, "argv", ["mindmesh", "init", "--db", str(path)]), redirect_stdout(io.StringIO()):
            server.main()
        if os.name == "posix":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        original = path.read_bytes()
        with patch.object(sys, "argv", ["mindmesh", "init", "--db", str(path)]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                server.main()
        self.assertEqual(path.read_bytes(), original)

    def test_invalid_embedding_configuration(self):
        with self.assertRaises(ValueError):
            MindMesh.local(self.path, embedder=self.provider, embedding_model="bge-m3")
        with self.assertRaises(ValueError):
            make_embedder("bge-m3", "http://remote.example")
        self.assertEqual(search(self.store, "home", "me", "train", 5)["memories"], [])

    def test_reproducible_benchmark_reports_modes_and_rejects_fallback(self):
        from examples.retrieval_benchmark import evaluate, run_benchmark

        report = run_benchmark(k=3, embedder=self.provider, details=True)
        self.assertEqual(report["results"]["lexical"]["queries"], 44)
        self.assertEqual(report["results"]["hybrid"]["queries"], 44)
        self.assertIn("cases", report["results"]["hybrid"])
        self.assertTrue(0 <= report["results"]["hybrid"]["recall@3"] <= 1)
        for mode in ("lexical", "hybrid"):
            result = report["results"][mode]
            cohorts = result["cohorts"]
            self.assertEqual({name: row["queries"] for name, row in cohorts.items()},
                             {"en_to_en": 20, "zh_to_en": 20, "unanswerable": 4})
            for name in ("en_to_en", "zh_to_en"):
                cases = [case for case in result["cases"] if case["cohort"] == name]
                ranks = [case["returned"].index(case["expected"]) + 1
                         for case in cases if case["expected"] in case["returned"]]
                self.assertEqual(cohorts[name]["hits"], len(ranks))
                self.assertAlmostEqual(cohorts[name]["mrr@3"], sum(1 / rank for rank in ranks) / 20)
            self.assertAlmostEqual(result["recall@3"],
                                   (cohorts["en_to_en"]["hits"] + cohorts["zh_to_en"]["hits"]) / 40)
            self.assertEqual(result["negative_rejection_rate"],
                             cohorts["unanswerable"]["rejected"] / 4)
        self.assertEqual(report["results"]["lexical"]["cohorts"]["zh_to_en"]["hits"], 0)
        with self.assertRaises(ValueError):
            run_benchmark(k=0)
        self.provider.failure = True
        with self.assertRaises(EmbeddingError):
            run_benchmark(embedder=self.provider)
        with self.assertRaises(EmbeddingError):
            evaluate(self.memory, {"memories": [{"key": "x", "queries": ["train"]}],
                                   "unanswerable": []}, 1, "hybrid")
