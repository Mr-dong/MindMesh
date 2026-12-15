"""Resume a podcast project across separate MCP processes with one private SQLite file."""

import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import Client, StdioServerParameters


async def call(client, name, **args):
    result = await client.call_tool(name, args)
    if result.is_error:
        raise RuntimeError(result.content)
    return result.structured_content


async def handoff(path):
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mindmesh", "mcp", "--db", str(path), "--namespace", "demo"],
    )
    key = "task.podcast.next"
    async with Client(server) as client:
        tools = await client.list_tools()
        print("Available tools", [tool.name for tool in tools.tools])
        suggestion = await call(client, "memory_suggest", key="briefing.style",
                                text="Three bullets", source="User requested shorter briefings")
        pending = await call(client, "memory_suggestions")
        assert pending["suggestions"][0]["id"] == suggestion["id"]
        # Simulate an explicit user approval in this synthetic demo.
        await call(client, "memory_review", suggestion_id=suggestion["id"], decision="accept")
        saved = await call(client, "memory_save", key=key, kind="task",
                           text="Outline approved. Draft three guest questions.", source="user")
        print("Session 1 saved", saved["text"])

    async with Client(server) as client:
        style = await call(client, "memory_context", keys=["briefing.style"])
        assert style["memories"][0]["text"] == "Three bullets"
        page = await call(client, "memory_keys", prefix="task.")
        context = await call(client, "memory_context", keys=page["keys"], max_chars=300)
        task = context["memories"][0]
        print("Session 2 resumed", task["text"])
        await call(client, "memory_feedback", memory_id=task["id"],
                   expected_version=task["version"], outcome="helpful")
        updated = await call(client, "memory_save", key=key, kind="task",
                             expected_version=task["version"], source="task-result",
                             text="Questions drafted. Confirm the recording time.")
        print("Next step", updated["text"])
        await call(client, "memory_forget", key=key, expected_version=updated["version"])
        print("After closing the task", await call(client, "memory_keys", prefix="task."))


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        asyncio.run(handoff(Path(folder) / "private.sqlite3"))
