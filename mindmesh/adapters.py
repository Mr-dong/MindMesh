"""Optional native adapters for OpenAI Agents SDK and LangChain."""

import asyncio
import json

from . import MindMesh
from .tooling import TOOLS, invoke_tool


def _execute(path, namespace, agent_id, name, arguments, authorize_write):
    write = TOOLS[name].write
    if write and (authorize_write is None or authorize_write(name, arguments) is not True):
        raise ValueError("write tool requires host authorization")
    memory = MindMesh.local(path, namespace=namespace, agent_id=agent_id, read_only=not write)
    result = invoke_tool(memory, name, arguments, allow_write=write)
    return json.dumps(result, ensure_ascii=False, allow_nan=False)


def _selected(authorize_write):
    return ((name, tool) for name, tool in TOOLS.items() if not tool.write or authorize_write is not None)


def openai_agents_tools(path, *, namespace="personal", agent_id="personal", authorize_write=None):
    """Build FunctionTools. Writes also request the Agents SDK's native approval."""
    from agents import FunctionTool

    def handler(name):
        async def invoke(_context, raw):
            if len(raw) > 65536:
                raise ValueError("tool arguments exceed 65536 characters")
            arguments = json.loads(raw)
            return await asyncio.to_thread(_execute, path, namespace, agent_id, name, arguments, authorize_write)
        return invoke

    return [
        FunctionTool(name=name, description=tool.description, params_json_schema=tool.schema(),
                     on_invoke_tool=handler(name), strict_json_schema=False, needs_approval=tool.write)
        for name, tool in _selected(authorize_write)
    ]


def langchain_tools(path, *, namespace="personal", agent_id="personal", authorize_write=None):
    """Build StructuredTools. The host must authorize every write through the callback."""
    from langchain_core.tools import StructuredTool

    def handler(name):
        def invoke(**arguments):
            return _execute(path, namespace, agent_id, name, arguments, authorize_write)
        return invoke

    return [
        StructuredTool.from_function(func=handler(name), name=name, description=tool.description,
                                     args_schema=tool.schema(), infer_schema=False)
        for name, tool in _selected(authorize_write)
    ]
