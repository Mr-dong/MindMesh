"""Compatibility and validation checks for local memory profiles."""
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh
from mindmesh.api import request
from mindmesh.store import Store


class StorageCompatibilityTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "journal.sqlite3"
        self.profile = {"namespace": "private", "agent_id": "evening"}

    def test_upgrade_preserves_unkeyed_notes_and_new_preferences(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE memories(
                    id TEXT PRIMARY KEY, namespace TEXT NOT NULL, agent_id TEXT NOT NULL,
                    type TEXT NOT NULL, text TEXT NOT NULL, source TEXT, confidence REAL NOT NULL,
                    tags TEXT NOT NULL, status TEXT NOT NULL, created_at REAL NOT NULL,
                    updated_at REAL NOT NULL, uses INTEGER NOT NULL DEFAULT 0,
                    helpful INTEGER NOT NULL DEFAULT 0, unhelpful INTEGER NOT NULL DEFAULT 0)
            """)
            db.execute("""
                INSERT INTO memories VALUES (
                    'legacy', 'private', 'evening', 'fact', 'Pack a jacket', 'notes',
                    0.8, '[]', 'active', 1700000000, 1700000000, 0, 0, 0)
            """)
        memory = MindMesh.local(self.path, **self.profile)
        self.assertEqual(memory.keys()["keys"], [])
        memory.remember("Short", key="digest.style", source="user", kind="preference",
                        expected_version=0)
        reopened = MindMesh.local(self.path, **self.profile)
        note, = reopened.recall("jacket")
        self.assertEqual((note["id"], note["text"], note["version"]),
                         ("legacy", "Pack a jacket", 1))
        self.assertIsNone(note["key"])
        self.assertEqual(reopened.keys()["keys"], ["digest.style"])

    def test_rejected_inputs_leave_the_journal_unchanged(self):
        store = Store(self.path)
        cases = [
            ("/v1/memories", {"tags": [None]}, "tags"),
            ("/v1/memories", {"confidence": 1.01}, "confidence"),
            ("/v1/memories", {"note": 1}, "note"),
            ("/v1/context", {"max_chars": 0}, "max_chars"),
            ("/v1/tasks", {"status": "paused"}, "status"),
            ("/v1/tasks", {"limit": 21}, "limit"),
            ("/v1/tasks/trip", {"status": "unknown"}, "status"),
            ("/v1/tasks/trip", {"status": "active", "expected_version": -1}, "expected_version"),
            ("/v1/tasks/trip", {"status": "active", "expected_version": 0,
                                "objective": "a" * 241}, "objective"),
        ]
        for route, fields, message in cases:
            with self.subTest(route=route, field=message), self.assertRaisesRegex(ValueError, message):
                request(store, "POST", route, {**self.profile, "text": "Trip", **fields})
        self.assertEqual(store.export("private", "evening"), [])
        self.assertEqual(store.list_tasks("private", "evening", None, "", 10)["tasks"], [])
