"""Validate native framework adapters without model calls or external services."""

import asyncio
import json
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch

from mindmesh import MindMesh
from mindmesh.adapters import langchain_tools, openai_agents_tools


class AdapterTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "memory.sqlite3"
        self.memory = MindMesh.local(self.db, namespace="personal", agent_id="personal")
        self.memory.remember("Take the train", key="travel", source="User")

    def test_adapters_dispatch_and_gate_writes(self):
        class FakeFunctionTool:
            def __init__(self, **kwargs):
                self.__dict__.update(kwargs)

        class FakeStructuredTool:
            @classmethod
            def from_function(cls, **kwargs):
                return FakeFunctionTool(**kwargs)

        agents = ModuleType("agents")
        agents.FunctionTool = FakeFunctionTool
        core = ModuleType("langchain_core")
        tools = ModuleType("langchain_core.tools")
        tools.StructuredTool = FakeStructuredTool
        with patch.dict(sys.modules, {"agents": agents, "langchain_core": core, "langchain_core.tools": tools}):
            native = {tool.name: tool for tool in openai_agents_tools(self.db)}
            self.assertNotIn("memory_save", native)
            result = asyncio.run(native["memory_context"].on_invoke_tool(None, '{"keys":["travel"]}'))
            self.assertEqual(json.loads(result)["memories"][0]["text"], "Take the train")
            calls = []

            def approve(name, arguments):
                calls.append((name, arguments))
                return arguments.get("key") == "approved"

            native = {tool.name: tool for tool in openai_agents_tools(self.db, authorize_write=approve)}
            self.assertTrue(native["memory_save"].needs_approval)
            with self.assertRaises(ValueError):
                asyncio.run(native["memory_save"].on_invoke_tool(None, '{"text":"No","source":"User"}'))
            result = asyncio.run(native["memory_save"].on_invoke_tool(
                None, '{"key":"approved","text":"Yes","source":"User"}'))
            self.assertEqual(json.loads(result)["memory"]["key"], "approved")
            self.assertEqual(len(calls), 2)
            with self.assertRaises(ValueError):
                asyncio.run(native["memory_context"].on_invoke_tool(None, " " * 65537))
            chain = {tool.name: tool for tool in langchain_tools(self.db, authorize_write=approve)}
            result = chain["memory_context"].func(keys=["travel"])
            self.assertEqual(json.loads(result)["memories"][0]["key"], "travel")
            with self.assertRaises(ValueError):
                chain["memory_save"].func(text="No", source="User")

    @unittest.skipUnless(find_spec("agents"), "requires the OpenAI Agents SDK")
    def test_openai_agents_native_tool(self):
        tools = {tool.name: tool for tool in openai_agents_tools(self.db)}
        result = asyncio.run(tools["memory_context"].on_invoke_tool(None, '{"keys":["travel"]}'))
        self.assertEqual(json.loads(result)["memories"][0]["key"], "travel")

    @unittest.skipUnless(find_spec("langchain_core"), "requires LangChain Core")
    def test_langchain_native_tool(self):
        tools = {tool.name: tool for tool in langchain_tools(self.db)}
        result = tools["memory_context"].invoke({"keys": ["travel"]})
        self.assertEqual(json.loads(result)["memories"][0]["key"], "travel")
