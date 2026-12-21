"""Exercise HTTP persistence, health and a restorable SQLite backup."""
import json
import subprocess
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from mindmesh.server import handler
from mindmesh.store import Store


class DeploymentTests(unittest.TestCase):
    def test_http_restart_and_backup(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "live.sqlite3"
            backup = Path(folder) / "backup.sqlite3"
            scope = {"namespace": "test", "agent_id": "personal"}

            def start():
                server = ThreadingHTTPServer(("127.0.0.1", 0), handler(Store(path)))
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                return server, thread

            def stop(server, thread):
                server.shutdown()
                thread.join()
                server.server_close()

            def call(server, route, payload=None):
                data = None if payload is None else json.dumps({**payload, **scope}).encode()
                req = Request(f"http://127.0.0.1:{server.server_port}{route}", data=data,
                              headers={"Content-Type": "application/json"})
                with urlopen(req, timeout=3) as response:
                    return json.load(response)

            server, thread = start()
            try:
                self.assertEqual(call(server, "/health")["storage"], "ok")
                ignored = call(server, "/v1/observe", {"origin": "cron"})
                self.assertEqual(ignored["status"], "ignored")
                proposal = call(server, "/v1/observe", {
                    "key": "briefing.length", "text": "Three bullets", "source": "Personal chat",
                    "origin": "human", "session_id": "chat-9", "turn_id": "turn-2",
                })
                self.assertEqual(proposal["status"], "pending")
                call(server, "/v1/review", {"id": proposal["suggestion"]["id"], "decision": "accept"})
                call(server, "/v1/memories", {"key": "style", "text": "brief",
                                             "expected_version": 0})
                with self.assertRaises(HTTPError) as conflict:
                    call(server, "/v1/memories", {"key": "style", "text": "long",
                                                 "expected_version": 0})
                self.assertEqual(conflict.exception.code, 409)
                command = [sys.executable, "-m", "mindmesh", "backup", "--db", str(path),
                           "--output", str(backup)]
                subprocess.run(command, check=True, capture_output=True)
                self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            finally:
                stop(server, thread)
            server, thread = start()
            try:
                self.assertEqual(call(server, "/v1/context", {"keys": ["style"]})
                                 ["memories"][0]["text"], "brief")
                matches = call(server, "/v1/recall", {"query": "style", "kinds": ["fact"]})
                self.assertEqual([item["text"] for item in matches["memories"]], ["brief"])
                observed = call(server, "/v1/context", {"keys": ["briefing.length"]})["memories"][0]
                self.assertEqual(observed["provenance"]["turn_id"], "turn-2")
                self.assertEqual(Store(backup).context("test", "personal", ["style"])
                                 ["memories"][0]["text"], "brief")
            finally:
                stop(server, thread)
