"""Demonstrate a provider-neutral function call without an API key."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh
from mindmesh.tooling import definitions, invoke_tool


def main():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "personal.sqlite3"
        writer = MindMesh.local(path, namespace="personal", agent_id="personal")
        writer.remember("Meetings after 10:00", key="meeting.earliest",
                        kind="preference", source="Example user", expected_version=0)
        # Supply these definitions to a model's function calling API.
        tools = definitions("openai-chat")
        assert any(tool["function"]["name"] == "memory_context" for tool in tools)
        # Dispatch a model-proposed call with a read-only profile.
        reader = MindMesh.local(path, namespace="personal", agent_id="personal", read_only=True)
        result = invoke_tool(reader, "memory_context", {"keys": ["meeting.earliest"]})
        print(json.dumps({"tool_result": result}, ensure_ascii=False))


if __name__ == "__main__":
    main()
