"""Review-first handoffs between independent personal profiles."""
import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh, VersionConflict


class TransferTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "memory.db"
        self.a = MindMesh.local(self.path, namespace="personal", agent_id="writer")
        self.b = MindMesh.local(self.path, namespace="personal", agent_id="planner")
        self.a.remember("Use short paragraphs", key="writing.style", kind="preference",
                        source="user", expected_version=0)

    def packet(self):
        return self.a.export_transfer(["writing.style"])

    def test_selected_fields_are_staged_and_require_review(self):
        self.a.remember("Private detail", key="private.note", source="user")
        packet = self.a.export_transfer(["writing.style", "missing"])
        self.assertEqual(packet["missing_keys"], ["missing"])
        self.assertEqual([e["key"] for e in packet["entries"]], ["writing.style"])
        staged = self.b.stage_transfer(packet, source="writer profile")
        self.assertEqual(staged["status"], "pending")
        self.assertEqual(self.b.context(["writing.style"])["missing_keys"], ["writing.style"])
        self.assertEqual(self.b.stage_transfer(packet, source="writer profile")["suggestion"]["id"],
                         staged["suggestion"]["id"])
        self.b.review(staged["suggestion"]["id"], "accept")
        result = self.b.context(["writing.style"])["memories"][0]
        self.assertEqual(result["text"], "Use short paragraphs")
        self.assertIn("writer profile", result["source"])
        self.assertEqual(self.b.context(["private.note"])["missing_keys"], ["private.note"])

    def test_review_does_not_overwrite_a_newer_destination(self):
        self.b.remember("Initial", key="writing.style", source="user", expected_version=0)
        staged = self.b.stage_transfer(self.packet(), source="writer")
        self.b.remember("Updated", key="writing.style", source="user", expected_version=1)
        with self.assertRaises(VersionConflict):
            self.b.review(staged["suggestion"]["id"], "accept")
        self.assertEqual(self.b.context(["writing.style"])["memories"][0]["text"], "Updated")
        self.assertEqual(len(self.b.suggestions()), 1)

    def test_invalid_packets_and_keys_are_rejected(self):
        packet = self.packet()
        for bad in ({}, {"format": packet["format"], "entries": []},
                    {**packet, "entries": packet["entries"] * 2}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.b.stage_transfer(bad, source="writer")
        for field, value in (("key", " "), ("text", ""), ("type", "system"), ("version", 0)):
            bad = copy.deepcopy(packet)
            bad["entries"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.b.stage_transfer(bad, source="writer")
        with self.assertRaises(ValueError):
            self.b.stage_transfer(packet, source="")
        for keys in ([], "writing.style", [" "], ["x"] * 21):
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                self.a.export_transfer(keys)
        self.assertEqual(self.b.suggestions(), [])

    def test_export_is_read_only_and_does_not_include_audit_or_source_profile(self):
        before = self.a.context(["writing.style"])["memories"][0]["uses"]
        packet = self.packet()
        self.assertEqual(set(packet["entries"][0]), {"key", "text", "type", "expires_at", "version"})
        after = self.a.context(["writing.style"])["memories"][0]["uses"]
        self.assertEqual(after, before + 1)

    def test_expired_override_cannot_be_imported(self):
        packet = self.packet()
        packet["entries"][0]["expires_at"] = "2000-01-01T00:00:00Z"
        with self.assertRaises(ValueError):
            self.b.stage_transfer(packet, source="writer")

    def test_temporary_override_keeps_expiry(self):
        self.a.remember("Bullets today", key="writing.style", kind="preference", source="user",
                        expires_at="2099-01-01T00:00:00Z", expected_version=0)
        packet = self.packet()
        self.assertIsNotNone(packet["entries"][0]["expires_at"])
        proposal = self.b.stage_transfer(packet, source="writer")["suggestion"]
        self.b.review(proposal["id"], "accept")
        self.assertEqual(self.b.context(["writing.style"])["memories"][0]["text"], "Bullets today")

    def test_mcp_tools_use_the_same_review_path(self):
        from importlib.util import find_spec
        if find_spec("mcp") is None:
            self.skipTest("requires optional MCP SDK")
        import asyncio
        from unittest.mock import patch
        from mcp.server import MCPServer
        from mindmesh.mcp_server import run

        def server_for(agent):
            with patch.object(MCPServer, "run", autospec=True) as call:
                run(str(self.path), "personal", agent)
                return call.call_args.args[0]

        async def exercise():
            a, b = server_for("writer"), server_for("planner")
            exported = await a.call_tool("memory_transfer_export", {"keys": ["writing.style"]})
            self.assertFalse(exported.is_error)
            staged = await b.call_tool("memory_transfer_stage", {
                "packet": exported.structured_content, "source": "writer",
            })
            self.assertFalse(staged.is_error)
            self.assertEqual(staged.structured_content["status"], "pending")
            self.assertEqual(self.b.context(["writing.style"])["missing_keys"], ["writing.style"])

        asyncio.run(exercise())
