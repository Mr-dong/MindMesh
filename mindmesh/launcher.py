"""MCP Registry entry point for a local private profile."""

import argparse
from pathlib import Path

from .mcp_server import run
from .semantic import add_embedding_arguments


def main():
    parser = argparse.ArgumentParser(description="Run MindMesh over MCP stdio")
    parser.add_argument("--db", default=str(Path.home() / ".mindmesh" / "memory.sqlite3"))
    parser.add_argument("--namespace", default="personal")
    parser.add_argument("--agent-id", default="personal")
    add_embedding_arguments(parser)
    args = parser.parse_args()
    run(str(Path(args.db).expanduser().resolve()), args.namespace, args.agent_id,
        embedding_model=args.embedding_model, embedding_url=args.embedding_url)


if __name__ == "__main__":
    main()
