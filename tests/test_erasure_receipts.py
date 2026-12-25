"""Scoped history erasure and durable action receipts."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh, VersionConflict


class ErasureReceiptTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "memory.sqlite3"
        self.memory = self.profile()

    def profile(self, agent="personal", namespace="home"):
        return MindMesh.local(self.path, namespace=namespace, agent_id=agent)

    def task(self, **fields):
        return self.memory.save_task("podcast", objective="Prepare episode",
                                     source="user plan", **fields)

    def test_erasure_removes_both_layers_history_and_suggestions_only_in_scope(self):
        first = self.memory.remember("Short", key="style", expected_version=0)["memory"]
        self.memory.remember("Detailed", key="style", expected_version=first["version"])
        self.memory.remember("Today only", key="style", expires_at="2099-01-01T00:00:00Z")
        self.memory.remember("Other", key="other")
        other = self.profile("work")
        other.remember("Private", key="style")
        self.profile(namespace="elsewhere").remember("Separate", key="style")
        accepted = self.memory.suggest("style", "Brief", source="user")
        self.memory.review(accepted["id"], "accept")
        self.memory.suggest("style", "Long", source="user")
        self.memory.suggest("other", "Keep", source="user")
        self.memory.forget_key("style")
        preview = self.memory.preview_erasure("style")
        self.assertEqual(set(preview), {"key", "counts", "token"})
        self.assertEqual(preview["counts"]["memories"], 2)
        self.assertGreater(preview["counts"]["revisions"], 2)
        self.assertEqual(preview["counts"]["suggestions"], 2)
        with self.assertRaises(ValueError):
            self.memory.erase_key("style", preview["token"])
        erased = self.memory.erase_key("style", preview["token"], confirm=True)
        self.assertEqual(erased["erased"], preview["counts"])
        self.assertEqual(self.memory.preview_erasure("style")["counts"],
                         {"memories": 0, "revisions": 0, "suggestions": 0})
        self.assertEqual(len(self.memory.suggestions()), 1)
        self.assertEqual(other.context(["style"])["memories"][0]["text"], "Private")
        self.assertEqual(self.memory.context(["other"])["memories"][0]["text"], "Other")
        with self.assertRaises(LookupError):
            self.memory.get(first["id"])
        recreated = self.memory.remember("New", key="style", expected_version=0)["memory"]
        self.assertGreater(recreated["version"], first["version"])
        with self.assertRaises(VersionConflict):
            self.memory.remember("Stale", key="style", expected_version=first["version"])

    def test_preview_is_bound_to_scope_and_every_change(self):
        item = self.memory.remember("One", key="field")["memory"]
        preview = self.memory.preview_erasure("field")
        with self.assertRaises(VersionConflict):
            self.profile("other").erase_key("field", preview["token"], confirm=True)
        self.memory.feedback(item["id"], "helpful")
        with self.assertRaises(VersionConflict):
            self.memory.erase_key("field", preview["token"], confirm=True)
        preview = self.memory.preview_erasure("field")
        self.memory.suggest("field", "Two", source="user")
        with self.assertRaises(VersionConflict):
            self.memory.erase_key("field", preview["token"], confirm=True)
        preview = self.memory.preview_erasure("field")
        self.memory.erase_key("field", preview["token"], confirm=True)
        with self.assertRaises(VersionConflict):
            self.memory.erase_key("field", preview["token"], confirm=True)
        empty = self.memory.preview_erasure("missing")
        self.assertEqual(self.memory.erase_key("missing", empty["token"], confirm=True)["erased"]["memories"], 0)
        for key, token, confirm in ((" ", "a" * 64, True), ("field", "", True),
                                    ("field", "z" * 64, True), ("field", "a" * 64, 1)):
            with self.subTest(key=key, token=token, confirm=confirm), self.assertRaises(ValueError):
                self.memory.erase_key(key, token, confirm=confirm)

    def test_receipts_are_scoped_idempotent_and_page_newest_first(self):
        task = self.task(next_step="Draft")
        version = task["version"]

        def record(event, action="Draft saved", evidence="draft.md", version=version):
            return self.memory.record_receipt("podcast", event, action=action,
                                              evidence=evidence, expected_version=version)

        first = record("draft")
        self.assertEqual(record("draft"), first)
        with self.assertRaises(VersionConflict):
            record("draft", action="Different")
        second = record("review", action="Reviewed", evidence="review.md")
        page = self.memory.list_receipts("podcast", limit=1)
        self.assertEqual(page["receipts"], [second])
        self.assertEqual(self.memory.list_receipts("podcast", before=page["next"])["receipts"], [first])
        with self.assertRaises(LookupError):
            self.profile("other").list_receipts("podcast")
        updated = self.task(status="done", progress="Published", expected_version=version)
        self.assertEqual(record("draft"), first)
        with self.assertRaises(VersionConflict):
            record("publish")
        with self.assertRaises(ValueError):
            record("publish", version=updated["version"])

    def test_invalid_receipt_requests_do_not_write(self):
        self.task(next_step="Draft")
        for event, action, evidence, version in (
            ("BAD", "Done", "ref", 1), ("x", "", "ref", 1), ("x", "Done", "", 1),
            ("x", "a" * 401, "ref", 1), ("x", "Done", "ref", True), ("x", "Done", "ref", 0),
        ):
            with self.subTest(event=event, version=version), self.assertRaises(ValueError):
                self.memory.record_receipt("podcast", event, action=action, evidence=evidence,
                                           expected_version=version)
        for options in ({"before": 0}, {"before": True}, {"limit": 0}, {"limit": 21}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.memory.list_receipts("podcast", **options)
        with self.assertRaises(LookupError):
            self.memory.record_receipt("missing", "x", action="Done", evidence="ref", expected_version=1)
        with self.assertRaises(ValueError):
            self.memory.list_receipts("../bad")
        self.assertEqual(self.memory.list_receipts("podcast")["receipts"], [])

    def test_mcp_tools_share_the_same_store_and_confirmation_rules(self):
        from importlib.util import find_spec
        if find_spec("mcp") is None:
            self.skipTest("requires optional MCP SDK")
        import asyncio
        from unittest.mock import patch
        from mcp.server import MCPServer
        from mcp.server.mcpserver.exceptions import UnexpectedToolError
        from mindmesh.mcp_server import run

        self.memory.remember("Private", key="style")
        task = self.task(next_step="Draft")

        async def exercise():
            with patch.object(MCPServer, "run", autospec=True) as call:
                run(str(self.path), "home", "personal")
                server = call.call_args.args[0]
            preview = await server.call_tool("memory_erase_preview", {"key": "style"})
            self.assertFalse(preview.is_error)
            with self.assertRaises(UnexpectedToolError):
                await server.call_tool("memory_erase", {
                    "key": "style", "token": preview.structured_content["token"],
                })
            recorded = await server.call_tool("task_receipt_record", {
                "task_id": "podcast", "event_id": "draft", "action": "Draft saved",
                "evidence": "draft.md", "expected_version": task["version"],
            })
            self.assertFalse(recorded.is_error)
            listed = await server.call_tool("task_receipts", {"task_id": "podcast"})
            self.assertEqual(listed.structured_content["receipts"][0]["event_id"], "draft")
            erased = await server.call_tool("memory_erase", {
                "key": "style", "token": preview.structured_content["token"], "confirm": True,
            })
            self.assertFalse(erased.is_error)

        asyncio.run(exercise())
