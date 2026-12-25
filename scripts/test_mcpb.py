"""Exercise the exact stdio command from a built bundle in a temporary home."""

import asyncio
import json
import os
import tempfile
import zipfile
from pathlib import Path

from mcp import Client, StdioServerParameters


async def smoke():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        root = base / "extracted bundle"
        home = base / "private home"
        home.mkdir()
        with zipfile.ZipFile("dist/mcpb/mindmesh.mcpb") as archive:
            archive.extractall(root)
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        launch = manifest["server"]["mcp_config"]
        params = StdioServerParameters(
            command=launch["command"],
            args=[arg.replace("${__dirname}", str(root)) for arg in launch["args"]],
            env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)},
        )
        async with Client(params) as client:
            tools = {tool.name for tool in (await client.list_tools()).tools}
            assert {"memory_refresh", "memory_save", "task_list", "memory_transfer_export", "memory_transfer_stage",
                    "task_receipt_record", "task_receipts", "memory_erase_preview", "memory_erase"} <= tools
            saved = await client.call_tool("memory_save", {"text": "Use bullets", "key": "brief.style"})
            assert not saved.is_error, saved.content
        async with Client(params) as client:
            response = await client.call_tool("memory_refresh", {"keys": ["brief.style"]})
            assert response.structured_content["context"]["memories"][0]["text"] == "Use bullets"
        assert (home / ".mindmesh" / "memory.sqlite3").is_file()
        print(f"Bundle verified with {len(tools)} tools across two processes.")


if __name__ == "__main__":
    asyncio.run(smoke())
