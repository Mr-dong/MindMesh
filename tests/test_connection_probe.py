"""Verify the onboarding probe over a real, isolated MCP stdio connection."""
import os
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


@unittest.skipUnless(find_spec("mcp"), "requires the optional MCP SDK")
class ConnectionProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_and_refresh_do_not_record_a_memory_use(self):
        from mcp import Client, StdioServerParameters

        with TemporaryDirectory() as directory:
            home = Path(directory)
            path = home / "probe.sqlite3"
            profile = dict(namespace="demo", agent_id="connection-test")
            key, value = "demo.connection", "Synthetic quokka preference"
            writer = MindMesh.local(path, **profile)
            saved = writer.remember(value, key=key, source="synthetic test",
                                    expected_version=0)["memory"]
            reader = MindMesh.local(path, read_only=True, **profile)

            # Observe persisted state independently of the MCP tool response.
            def uses():
                return reader.get(saved["id"])["uses"]

            self.assertEqual(uses(), 0)
            env = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT", "WINDIR")
                   if name in os.environ}
            env.update(HOME=str(home), USERPROFILE=str(home))
            server = StdioServerParameters(
                command=sys.executable,
                args=["-m", "mindmesh", "mcp", "--db", str(path),
                      "--namespace", profile["namespace"], "--agent-id", profile["agent_id"]],
                env=env,
            )

            async with Client(server) as client:
                async def call(name, **params):
                    result = await client.call_tool(name, params)
                    self.assertFalse(result.is_error, result.content)
                    return result.structured_content

                tools = {tool.name: tool for tool in (await client.list_tools()).tools}
                self.assertIn("does not increment", tools["memory_refresh"].description)
                self.assertIn("use counters are incremented", tools["memory_search"].description)
                self.assertIn("use counters are incremented", tools["memory_context"].description)
                self.assertEqual(uses(), 0)

                first = await call("memory_refresh", keys=[key])
                self.assertTrue(first["changed"])
                self.assertEqual(first["context"]["memories"][0]["text"], value)
                self.assertEqual(uses(), 0)
                same = await call("memory_refresh", keys=[key], token=first["token"])
                self.assertFalse(same["changed"])
                self.assertIsNone(same["context"])
                self.assertEqual(uses(), 0)
                missing = await call("memory_refresh", keys=["demo.absent"])
                self.assertEqual(missing["context"]["missing_keys"], ["demo.absent"])
                self.assertEqual(uses(), 0)

                # Positive controls: the regular retrieval tools record use.
                empty = await call("memory_search", query="unmatchedxyz")
                self.assertEqual(empty["memories"], [])
                self.assertEqual(uses(), 0)
                match = await call("memory_search", query="quokka")
                self.assertEqual([item["id"] for item in match["memories"]], [saved["id"]])
                self.assertEqual(uses(), 1)
                result = await call("memory_context", keys=[key])
                self.assertEqual(result["memories"][0]["id"], saved["id"])
                self.assertEqual(uses(), 2)
                unchanged = await call("memory_refresh", keys=[key], token=first["token"])
                self.assertFalse(unchanged["changed"])
                self.assertEqual(uses(), 2)
