"""Exercise CLI, portable tools and Agent Skill installation using temporary profiles."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mindmesh import MindMesh, server
from mindmesh.semantic import sync_index
from mindmesh.skill import AGENTS, install_skill, skill_path, skill_status, skill_text
from mindmesh.tooling import definitions, invoke_tool, requires_write


class MultimodeTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.db = self.root / "memory.sqlite3"
        self.profile = ["--db", str(self.db), "--namespace", "home", "--agent-id", "me"]
        self.memory = MindMesh.local(self.db, namespace="home", agent_id="me")

    def cli(self, *args, stdin="", code=0):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["mindmesh", *args]), patch.object(sys, "stdin", io.StringIO(stdin)):
            with redirect_stdout(out), redirect_stderr(err):
                try:
                    server.main()
                    actual = 0
                except SystemExit as exc:
                    actual = exc.code
        self.assertEqual(actual, code, err.getvalue())
        return out.getvalue() if code == 0 else err.getvalue()

    def run_json(self, *args, **kwargs):
        return json.loads(self.cli(*args, **kwargs))

    def test_memory_cli_lifecycle_and_isolation(self):
        saved = self.run_json("save", *self.profile, "--key", "meeting.earliest", "--kind",
                              "preference", "--text", "-", "--source", "User confirmed", stdin="10:00")
        version = saved["memory"]["version"]
        self.assertEqual(self.run_json("context", *self.profile, "--key", "meeting.earliest")
                         ["memories"][0]["text"], "10:00")
        self.assertEqual(self.run_json("search", "meeting", *self.profile)["retrieval"]["mode"], "lexical")
        self.assertEqual(self.run_json("keys", *self.profile, "--prefix", "meeting.")["keys"], ["meeting.earliest"])
        self.assertEqual(self.run_json("keys", "--db", str(self.db), "--namespace", "other")["keys"], [])
        cached = self.run_json("refresh", *self.profile, "--key", "meeting.earliest")
        self.assertTrue(cached["changed"])
        self.assertFalse(self.run_json("refresh", *self.profile, "--key", "meeting.earliest",
                                       "--token", cached["token"])["changed"])
        self.assertIn("candidates", self.run_json("health", *self.profile))
        conflict = self.run_json("save", *self.profile, "--key", "meeting.earliest",
                                 "--text", "11:00", "--source", "User", code=3)
        self.assertEqual(conflict["error"], "version_conflict")
        changed = self.run_json("save", *self.profile, "--key", "meeting.earliest", "--text", "11:00",
                                "--source", "User", "--expected-version", str(version))["memory"]
        self.run_json("feedback", changed["id"], "helpful", *self.profile,
                      "--expected-version", str(changed["version"]))
        self.run_json("forget", "meeting.earliest", *self.profile, "--expected-version",
                      str(changed["version"]), code=2)
        self.run_json("forget", "meeting.earliest", *self.profile, "--expected-version",
                      str(changed["version"]), "--confirm")
        self.assertEqual(self.run_json("context", *self.profile, "--key", "meeting.earliest")
                         ["missing_keys"], ["meeting.earliest"])

    def test_suggestions_and_provenance(self):
        self.run_json("suggest", *self.profile, "--key", "digest.style", "--text", "Short",
                      "--source", "Chat")
        ignored = self.run_json("observe", *self.profile, "--key", "digest.style", "--text", "Long",
                                "--source", "Tool", "--origin", "tool")
        self.assertEqual(ignored["status"], "ignored")
        self.run_json("observe", *self.profile, "--key", "digest.style", "--text", "Brief",
                      "--source", "Chat", "--origin", "human", "--session-id", "s1", "--turn-id", "t1")
        pending = self.run_json("suggestions", *self.profile)["suggestions"]
        self.assertEqual(len(pending), 2)
        self.assertEqual(self.run_json("review", pending[0]["id"], "accept", *self.profile, code=2)
                         ["error"], "operation_failed")
        self.run_json("review", pending[0]["id"], "accept", *self.profile, "--confirm")
        remaining = self.run_json("suggestions", *self.profile)["suggestions"]
        self.run_json("review", remaining[0]["id"], "dismiss", *self.profile, "--confirm")
        self.assertEqual(self.run_json("suggestions", *self.profile)["suggestions"], [])

    def test_task_and_receipt_cli(self):
        task = self.run_json("task", "save", "trip", *self.profile, "--objective", "Plan trip",
                             "--source", "User", "--next-step", "Choose route")
        self.assertEqual(self.run_json("task", "get", "trip", *self.profile), task)
        self.assertEqual(len(self.run_json("task", "list", *self.profile)["tasks"]), 1)
        self.run_json("task", "receipt", "trip", "route", *self.profile, "--action", "Selected route",
                      "--evidence", "User confirmed", "--expected-version", str(task["version"]))
        self.assertEqual(len(self.run_json("task", "receipts", "trip", *self.profile)["receipts"]), 1)
        self.run_json("task", "save", "trip", *self.profile, "--objective", "Plan trip",
                      "--source", "User", "--status", "done", "--expected-version", str(task["version"]))
        self.assertEqual(self.run_json("task", "list", *self.profile)["tasks"], [])

    def test_read_commands_do_not_change_database(self):
        self.memory.remember("Take the train", key="travel", source="User")
        before = self.db.read_bytes()
        self.run_json("search", "train", *self.profile)
        self.run_json("context", "--key", "travel", *self.profile)
        self.run_json("refresh", "--key", "travel", *self.profile)
        self.run_json("tools", "call", "memory_search", *self.profile,
                      "--arguments", '{"query":"train"}')
        self.assertEqual(self.db.read_bytes(), before)
        readonly = MindMesh.local(self.db, namespace="home", agent_id="me", read_only=True)
        with self.assertRaises(PermissionError):
            readonly.remember("Unexpected write")
        missing = self.root / "missing.db"
        self.run_json("search", "train", "--db", str(missing), code=2)
        self.assertFalse(missing.exists())
        with self.assertRaises(FileNotFoundError):
            MindMesh.local(missing, read_only=True)

    def test_readonly_semantic_uses_existing_index_without_writing(self):
        class Embedder:
            model_id = "test"

            def embed(self, texts):
                return [[1.0, 0.0] for _ in texts]

        provider = Embedder()
        writable = MindMesh.local(self.db, namespace="home", agent_id="me", embedder=provider)
        writable.remember("Take the train", key="travel")
        readonly = MindMesh.local(self.db, namespace="home", agent_id="me", embedder=provider, read_only=True)
        before = self.db.read_bytes()
        self.assertEqual(readonly.search("commute")["retrieval"]["mode"], "hybrid_partial")
        self.assertEqual(self.db.read_bytes(), before)
        sync_index(writable._store, "home", "me")
        before = self.db.read_bytes()
        self.assertEqual(readonly.search("commute")["retrieval"]["mode"], "hybrid")
        self.assertEqual(self.db.read_bytes(), before)

    def test_skill_paths_install_and_conflict_handling(self):
        with patch("mindmesh.skill.Path.home", return_value=self.root):
            visited = set()
            for agent in AGENTS:
                with self.subTest(agent=agent):
                    path = skill_path(agent=agent)
                    self.assertTrue(path.is_relative_to(self.root))
                    if path not in visited:
                        self.assertEqual(skill_status(path), "missing")
                        self.assertEqual(install_skill(path, dry_run=True), "would_install")
                        self.assertFalse(path.exists())
                        self.assertEqual(install_skill(path), "installed")
                        visited.add(path)
                    self.assertEqual(install_skill(path), "unchanged")
            path = skill_path(agent="codex", scope="project", project_root=self.root)
            self.assertEqual(path, self.root / ".agents/skills/mindmesh-memory/SKILL.md")
            with self.assertRaises(ValueError):
                skill_path(agent="hermes", scope="project", project_root=self.root)
            with self.assertRaises(ValueError):
                skill_path(agent="codex", project_root=self.root)
            with self.assertRaises(ValueError):
                skill_path(directory=self.root, scope="project")
            with self.assertRaises(ValueError):
                skill_path(agent="unknown")
            with self.assertRaises(ValueError):
                skill_path(agent="codex", scope="invalid")
        path = skill_path(directory=self.root / "custom")
        path.parent.mkdir(parents=True)
        (path.parent / "other.txt").write_text("keep", encoding="utf-8")
        self.assertEqual(skill_status(path), "occupied")
        with self.assertRaises(ValueError):
            install_skill(path, replace=True)
        path.write_text("Existing instructions", encoding="utf-8")
        self.assertEqual(skill_status(path), "different")
        with self.assertRaises(ValueError):
            install_skill(path)
        self.assertEqual(install_skill(path, replace=True, dry_run=True), "would_replace")
        self.assertEqual(install_skill(path, replace=True), "replaced")
        self.assertEqual(path.read_text(encoding="utf-8"), skill_text())
        self.assertEqual((path.parent / "other.txt").read_text(encoding="utf-8"), "keep")

    @unittest.skipIf(os.name == "nt", "symlink creation may require privileges on Windows")
    def test_skill_symlinks_are_never_replaced(self):
        path = skill_path(directory=self.root / "custom")
        path.parent.mkdir(parents=True)
        target = self.root / "target"
        target.write_text("private", encoding="utf-8")
        path.symlink_to(target)
        self.assertEqual(skill_status(path), "symlink")
        with self.assertRaises(ValueError):
            install_skill(path, replace=True)
        self.assertEqual(target.read_text(encoding="utf-8"), "private")

    def test_skill_cli_and_packaged_copy(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual((root / "skills/mindmesh-memory/SKILL.md").read_text(encoding="utf-8"), skill_text())
        self.assertEqual(self.cli("skill", "show"), skill_text())
        target = self.root / "skills"
        result = self.run_json("skill", "install", "--directory", str(target), "--dry-run")
        self.assertEqual(result["status"], "would_install")
        self.assertFalse(target.exists())
        self.run_json("skill", "install", "--directory", str(target))
        self.assertEqual(self.run_json("skill", "status", "--directory", str(target))["status"], "installed")

    def test_tool_formats_dispatch_and_authorization(self):
        chat = definitions()
        self.assertTrue(all(item["type"] == "function" for item in chat))
        self.assertNotIn("memory_save", [item["function"]["name"] for item in chat])
        self.assertIn("memory_save", [item["name"] for item in definitions("plain", include_writes=True)])
        self.assertIn("memory_save", [item["name"] for item in definitions("openai-responses", include_writes=True)])
        plain = definitions("plain")
        plain[0]["parameters"]["properties"]["query"]["type"] = "integer"
        self.assertEqual(definitions("plain")[0]["parameters"]["properties"]["query"]["type"], "string")
        self.assertEqual(self.run_json("tools", "list", "--format", "plain"), definitions("plain"))
        self.assertTrue(requires_write("memory_save"))
        with self.assertRaises(ValueError):
            definitions("bad")
        with self.assertRaises(ValueError):
            requires_write("missing")
        with self.assertRaises(ValueError):
            invoke_tool(self.memory, "memory_save", {"text": "x", "source": "user"})
        self.run_json("tools", "call", "memory_save", *self.profile, "--arguments",
                      '{"text":"Take the train","source":"User","key":"travel"}', code=2)
        saved = self.run_json("tools", "call", "memory_save", *self.profile, "--allow-write",
                              "--arguments", '{"text":"Take the train","source":"User","key":"travel"}')
        self.assertEqual(saved["memory"]["key"], "travel")
        result = self.run_json("tools", "call", "memory_context", *self.profile,
                               stdin='{"keys":["travel"]}')
        self.assertEqual(result["memories"][0]["text"], "Take the train")
        for name, args in (("memory_search", {"query": "train"}), ("memory_refresh", {"keys": ["travel"]}),
                           ("memory_keys", {}), ("memory_health", {}), ("memory_suggestions", {}),
                           ("task_list", {})):
            with self.subTest(name=name):
                self.assertIsInstance(invoke_tool(self.memory, name, args), dict)
        invoke_tool(self.memory, "memory_suggest", {"key": "style", "text": "Short", "source": "User"},
                    allow_write=True)
        invoke_tool(self.memory, "task_save", {"task_id": "trip", "objective": "Plan", "source": "User",
                                              "next_step": "Choose", "expected_version": 0}, allow_write=True)
        self.assertEqual(invoke_tool(self.memory, "task_get", {"task_id": "trip"})["objective"], "Plan")
        invoke_tool(self.memory, "task_receipt_record", {"task_id": "trip", "event_id": "choose",
                                                        "action": "Choose", "evidence": "User",
                                                        "expected_version": 1}, allow_write=True)
        self.assertEqual(len(invoke_tool(self.memory, "task_receipts", {"task_id": "trip"})["receipts"]), 1)
        for args in ([], {}, {"query": 3}, {"query": "x", "limit": True},
                     {"query": "x", "limit": 21}, {"query": "x", "tags": [1]},
                     {"query": "x", "tags": "bad"}, {"query": "x", "extra": 1}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                invoke_tool(self.memory, "memory_search", args)
