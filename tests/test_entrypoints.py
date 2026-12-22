"""Check the CLI and the real MCP tool registry against disposable personal profiles."""
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mindmesh import MindMesh, launcher, server


class CliTests(unittest.TestCase):
    def invoke(self, *args):
        output = io.StringIO()
        with patch.object(sys, "argv", ["mindmesh", *args]), redirect_stdout(output):
            server.main()
        return output.getvalue()

    def test_printed_config_selects_one_profile_without_creating_a_database(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "personal notes.sqlite3"
            for client in ("generic", "openclaw", "hermes"):
                with self.subTest(client=client):
                    raw = self.invoke("config", client, "--db", str(path),
                                      "--namespace", "journal", "--agent-id", "evening")
                    if client == "hermes":
                        self.assertTrue(raw.startswith("mcp_servers:\n  mindmesh: "))
                        command = json.loads(raw.split("mindmesh: ", 1)[1])
                    elif client == "openclaw":
                        command = json.loads(raw)["mcp"]["servers"]["mindmesh"]
                    else:
                        command = json.loads(raw)["mcpServers"]["mindmesh"]
                    self.assertEqual(command["args"], [
                        "-m", "mindmesh", "mcp", "--db", str(path.resolve()),
                        "--namespace", "journal", "--agent-id", "evening",
                    ])
            self.assertFalse(path.exists())

    def test_backup_preserves_the_original_and_refuses_to_replace_a_snapshot(self):
        with TemporaryDirectory() as root:
            source, target = (Path(root) / name for name in ("notes.db", "snapshot.db"))
            args = ["backup", "--db", str(source), "--output"]
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                self.invoke(*args, str(target))
            self.assertFalse(source.exists())
            profile = dict(namespace="journal", agent_id="evening")
            MindMesh.local(source, **profile).remember("Late train", key="trip", kind="fact",
                                                       source="calendar", expected_version=0)
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                self.invoke(*args, str(source))
            self.invoke(*args, str(target))
            original = target.read_bytes()
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                self.invoke(*args, str(target))
            self.assertEqual(target.read_bytes(), original)
            restored = MindMesh.local(target, **profile).context(["trip"])
            self.assertEqual(restored["memories"][0]["text"], "Late train")


@unittest.skipUnless(find_spec("mcp"), "requires the optional MCP SDK")
class McpTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = str(Path(directory.name) / "memory.sqlite3")
        self.session = self.launch()

    def launch(self, namespace="personal"):
        from mcp.server import MCPServer

        # Keep the registered tools and SDK validation real. Only skip blocking stdio.
        argv = ["mindmesh-agent-memory", "--db", self.path, "--namespace", namespace]
        with patch.object(sys, "argv", argv), patch.object(MCPServer, "run", autospec=True) as run:
            launcher.main()
            run.assert_called_once()
            return run.call_args.args[0]

    async def call(self, name, **params):
        result = await self.session.call_tool(name, params)
        self.assertFalse(result.is_error, result.content)
        return result.structured_content

    async def test_review_refresh_and_forget_across_sessions(self):
        key = "digest.style"
        await self.call("memory_suggest", key=key, text="One paragraph", source="test chat")
        pending = await self.call("memory_suggestions")
        self.assertEqual((await self.call("memory_context", keys=[key]))["memories"], [])
        await self.call("memory_review", suggestion_id=pending["suggestions"][0]["id"],
                        decision="accept")
        cached = await self.call("memory_refresh", keys=[key])
        current = cached["context"]["memories"][0]
        self.assertEqual(current["text"], "One paragraph")
        self.session = self.launch("other")
        self.assertEqual((await self.call("memory_keys"))["keys"], [])
        self.session = self.launch()
        self.assertEqual((await self.call("memory_keys", prefix="digest."))["keys"], [key])
        unchanged = await self.call("memory_refresh", keys=[key], token=cached["token"])
        self.assertFalse(unchanged["changed"])
        await self.call("memory_forget", key=key, expected_version=current["version"])
        refreshed = await self.call("memory_refresh", keys=[key], token=cached["token"])
        self.assertTrue(refreshed["changed"])
        self.assertEqual(refreshed["context"]["memories"], [])

    async def test_note_correction_search_and_removal(self):
        note = await self.call("memory_save", text="Take the train")
        new = await self.call("memory_feedback", memory_id=note["id"], outcome="correction",
                              corrected_text="Take the tram", expected_version=note["version"])
        matches = await self.call("memory_search", query="tram")
        self.assertEqual([item["text"] for item in matches["memories"]], ["Take the tram"])
        await self.call("memory_forget", memory_id=new["id"], expected_version=new["version"])
        self.assertEqual((await self.call("memory_search", query="tram"))["memories"], [])

    async def test_checkpoint_survives_a_new_server(self):
        await self.call("task_save", task_id="trip", objective="Prepare a route",
                        source="test chat", next_step="Choose a train")
        self.session = self.launch()
        tasks = await self.call("task_list")
        task = await self.call("task_get", task_id=tasks["tasks"][0]["task_id"])
        self.assertEqual(task["next_step"], "Choose a train")
