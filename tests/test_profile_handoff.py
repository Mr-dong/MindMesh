"""Exercise CLI and Registry/MCPB launcher alignment over real stdio."""
import asyncio
import json
import os
import subprocess
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


@unittest.skipUnless(find_spec("mcp"), "requires the optional MCP SDK")
class ProfileHandoffTests(unittest.TestCase):
    key = "demo.profile"
    text = "Synthetic preference"

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name).resolve()
        # Never route the subprocesses to a developer's real memory or profile.
        self.env = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT", "WINDIR")
                    if name in os.environ}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home))
        self.registry_db = self.home / ".mindmesh" / "memory.sqlite3"
        self.cli_db = self.home / ".mindmesh" / "personal.sqlite3"

    def cli(self, *args, env=None, code=0):
        result = subprocess.run([sys.executable, "-m", "mindmesh", *args],
                                env=self.env if env is None else env, capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, code, result.stderr)
        return json.loads(result.stdout if code == 0 else result.stderr)

    async def save_over_mcp(self, *args, env=None):
        from mcp import Client, StdioServerParameters

        server = StdioServerParameters(command=sys.executable,
                                       args=["-m", "mindmesh.launcher", *args],
                                       env=self.env if env is None else env)
        async with Client(server) as client:
            result = await client.call_tool("memory_save", {
                "key": self.key, "text": self.text, "source": "synthetic test",
            })
            self.assertFalse(result.is_error, result.content)

    def test_default_paths_and_explicit_connection(self):
        asyncio.run(self.save_over_mcp())
        self.assertTrue(self.registry_db.is_file())
        missing = self.cli("context", "--key", self.key, code=2)
        self.assertEqual(missing["error"], "operation_failed")
        self.assertIn("database does not exist", missing["message"])
        self.assertFalse(self.cli_db.exists())

        # An existing but different file is not the same as an absent database.
        MindMesh.local(self.cli_db, namespace="personal", agent_id="personal")
        empty = self.cli("context", "--key", self.key)
        self.assertEqual(empty["memories"], [])
        self.assertEqual(empty["missing_keys"], [self.key])

        context = self.cli("context", "--key", self.key, "--db", str(self.registry_db),
                           "--namespace", "personal", "--agent-id", "personal")
        self.assertEqual(context["memories"][0]["text"], self.text)

    def test_launcher_defaults_do_not_follow_cli_environment(self):
        other_db = self.home / "other.sqlite3"
        overrides = dict(self.env, MINDMESH_DB=str(other_db),
                         MINDMESH_NAMESPACE="other", MINDMESH_AGENT_ID="other")
        asyncio.run(self.save_over_mcp(env=overrides))
        self.assertTrue(self.registry_db.is_file())
        self.assertFalse(other_db.exists())
        context = self.cli("context", "--key", self.key, "--db", str(self.registry_db),
                           "--namespace", "personal", "--agent-id", "personal", env=overrides)
        self.assertEqual(context["memories"][0]["text"], self.text)

    def test_explicit_profile_and_cli_environment_overrides(self):
        custom_db = self.home / "shared.sqlite3"
        other_db = self.home / "other.sqlite3"
        overrides = dict(self.env, MINDMESH_DB=str(other_db),
                         MINDMESH_NAMESPACE="other", MINDMESH_AGENT_ID="other")
        # The launcher selects its own profile, not the CLI environment variables.
        asyncio.run(self.save_over_mcp("--db", str(custom_db), "--namespace", "project",
                                      "--agent-id", "writer", env=overrides))
        self.assertTrue(custom_db.is_file())
        self.assertFalse(other_db.exists())
        self.assertFalse(self.registry_db.exists())
        correct = dict(self.env, MINDMESH_DB=str(custom_db),
                       MINDMESH_NAMESPACE="project", MINDMESH_AGENT_ID="writer")
        found = self.cli("context", "--key", self.key, env=correct)
        self.assertEqual(found["memories"][0]["text"], self.text)
        for flag, value in (("--namespace", "other"), ("--agent-id", "other")):
            with self.subTest(flag=flag):
                hidden = self.cli("context", "--key", self.key, flag, value, env=correct)
                self.assertEqual(hidden["memories"], [])
                self.assertEqual(hidden["missing_keys"], [self.key])
        explicit = self.cli("context", "--key", self.key, "--db", str(custom_db),
                            "--namespace", "project", "--agent-id", "writer", env=overrides)
        self.assertEqual(explicit["memories"][0]["text"], self.text)
