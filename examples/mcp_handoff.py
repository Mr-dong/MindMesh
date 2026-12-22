"""Resume a podcast project across separate MCP processes with one private SQLite file."""

import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import Client, StdioServerParameters

from mindmesh import MindMesh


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
    host = MindMesh.local(path, namespace="demo", agent_id="personal")
    observation = host.observe("briefing.style", "Three bullets", source="Personal chat",
                               origin="human", session_id="chat-7", turn_id="turn-2")
    suggestion = observation["suggestion"]
    async with Client(server) as client:
        tools = await client.list_tools()
        print("Available tools", [tool.name for tool in tools.tools])
        pending = await call(client, "memory_suggestions")
        assert pending["suggestions"][0]["id"] == suggestion["id"]
        assert pending["suggestions"][0]["provenance"]["turn_id"] == "turn-2"
        # Simulate an explicit user approval in this synthetic demo.
        await call(client, "memory_review", suggestion_id=suggestion["id"], decision="accept")
        cached = await call(client, "memory_refresh", keys=["briefing.style"])
        assert cached["changed"]
        saved = await call(client, "memory_save", key=key, kind="task", tags=["personal"],
                           text="Outline approved. Draft three guest questions.", source="user")
        print("Session 1 saved", saved["text"])
        await call(client, "task_save", task_id="episode-12", objective="Prepare the interview",
                   next_step="Draft three guest questions", source="Approved episode outline")

    async with Client(server) as client:
        candidates = await call(client, "task_list")
        checkpoint = await call(client, "task_get", task_id=candidates["tasks"][0]["task_id"])
        assert checkpoint["next_step"] == "Draft three guest questions"
        await call(client, "task_save", task_id=checkpoint["task_id"],
                   objective=checkpoint["objective"], source="Guest questions reviewed",
                   status="done", progress="Three questions drafted",
                   expected_version=checkpoint["version"])
        assert (await call(client, "task_list"))["tasks"] == []
        print("Structured checkpoint resumed and closed")
        style = await call(client, "memory_context", keys=["briefing.style"])
        assert style["memories"][0]["text"] == "Three bullets"
        unchanged = await call(client, "memory_refresh", keys=["briefing.style"], token=cached["token"])
        assert not unchanged["changed"] and unchanged["context"] is None
        await call(client, "memory_save", key="briefing.style", kind="preference",
                   text="Five bullets", source="User update",
                   expected_version=style["memories"][0]["version"])
        refreshed = await call(client, "memory_refresh", keys=["briefing.style"], token=cached["token"])
        assert refreshed["context"]["memories"][0]["text"] == "Five bullets"
        print("Human observation reviewed over MCP and recalled in a new process")
        matches = await call(client, "memory_search", query="podcast", kinds=["task"],
                             tags=["personal"], max_chars=300)
        found = matches["memories"][0]
        assert found["key"] == key
        context = await call(client, "memory_context", keys=[found["key"]], max_chars=300)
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
