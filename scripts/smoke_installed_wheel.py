"""Smoke-test the two console scripts in a clean, wheel-installed environment."""
import asyncio
import os
import subprocess
import sys
import sysconfig
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import Client, StdioServerParameters

import mindmesh

KEY = "smoke.installed"
TEXT = "Synthetic wheel installation check"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def executable(name):
    suffix = ".exe" if os.name == "nt" else ""
    path = Path(sysconfig.get_path("scripts")) / (name + suffix)
    require(path.is_file(), f"Missing installed executable: {name}")
    return str(path)


async def write_memory(launcher, profile, env, directory):
    params = StdioServerParameters(command=launcher, args=profile, env=env, cwd=str(directory))
    async with Client(params) as client:
        result = await client.call_tool("memory_save", {
            "key": KEY, "text": TEXT, "source": "synthetic installed-wheel smoke",
        })
        require(not result.is_error, f"MCP write failed: {result.content}")


def run_cli(cli, args, env, directory):
    return subprocess.run([cli, *args], cwd=directory, env=env, check=True,
                          capture_output=True, timeout=30).stdout


def main():
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-reference", required=True, type=Path)
    args = parser.parse_args()
    require(sys.prefix != sys.base_prefix, "Use a dedicated virtual environment")
    installed = Path(mindmesh.__file__).resolve()
    require(installed.is_relative_to(Path(sysconfig.get_path("purelib")).resolve()),
            "MindMesh must be imported from the installed wheel, not the source checkout")
    cli = executable("mindmesh")
    launcher = executable("mindmesh-agent-memory")
    reference = args.skill_reference.read_bytes()

    with TemporaryDirectory() as root:
        directory = Path(root).resolve()
        home = directory / "home"
        home.mkdir()
        env = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT", "WINDIR")
               if name in os.environ}
        env.update(HOME=str(home), USERPROFILE=str(home))
        require(run_cli(cli, ["skill", "show"], env, directory) == reference,
                "Installed Agent Skill differs from the source reference")
        db = directory / "synthetic.sqlite3"
        profile = ["--db", str(db), "--namespace", "smoke", "--agent-id", "writer"]
        asyncio.run(asyncio.wait_for(write_memory(launcher, profile, env, directory),
                                     timeout=30))
        require(db.is_file(), "Installed MCP launcher did not create the selected database")
        context = json.loads(run_cli(cli, ["context", "--key", KEY, *profile], env, directory))
        require([row["text"] for row in context["memories"]] == [TEXT],
                "Installed CLI did not read the MCP-written memory")
        for namespace, agent_id in (("other", "writer"), ("smoke", "other")):
            hidden = json.loads(run_cli(cli, ["context", "--key", KEY, "--db", str(db),
                                             "--namespace", namespace, "--agent-id", agent_id],
                                        env, directory))
            require(hidden["memories"] == [] and hidden["missing_keys"] == [KEY],
                    "A different profile could see the synthetic memory")
    print("Installed console scripts, packaged Agent Skill and profile isolation verified.")


if __name__ == "__main__":
    main()
