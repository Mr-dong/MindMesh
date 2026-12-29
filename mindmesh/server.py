"""Local JSON API and command-line entry point."""

import argparse
import json
import logging
import os
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .api import request
from .cli import CLI_COMMANDS, add_cli_commands, run_cli
from .diagnostics import doctor
from .semantic import DEFAULT_EMBEDDING_URL, EmbeddingError, add_embedding_arguments, make_embedder, sync_index
from .store import Store, VersionConflict


def handler(store):
    class API(BaseHTTPRequestHandler):
        def reply(self, status, body):
            raw = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def dispatch(self):
            try:
                data = None
                if self.command == "POST":
                    n = int(self.headers.get("Content-Length", "0"))
                    if n < 0 or n > 1_000_000:
                        raise ValueError("invalid request size")
                    data = json.loads(self.rfile.read(n) or b"{}")
                result = request(store, self.command, self.path, data)
            except VersionConflict as exc:
                return self.reply(409, {"error": str(exc)})
            except LookupError as exc:
                return self.reply(404, {"error": str(exc)})
            except (ValueError, TypeError, OverflowError) as exc:
                return self.reply(400, {"error": str(exc)})
            except Exception:
                logging.exception("MindMesh request failed")
                return self.reply(500, {"error": "internal error"})
            created = self.command == "POST" and urlsplit(self.path).path == "/v1/memories"
            self.reply(201 if created else 200, result)

        do_GET = do_POST = dispatch

        def log_message(self, fmt, *args):
            pass

    return API


def main():
    parser = argparse.ArgumentParser(description="MindMesh personal agent memory")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="run the HTTP service")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--db", default=os.environ.get("MINDMESH_DB", "mindmesh.sqlite3"))
    mcp = sub.add_parser("mcp", help="run a scoped MCP server over stdio")
    config = sub.add_parser("config", help="print MCP configuration without editing any files")
    config.add_argument("client", choices=("openclaw", "hermes", "generic"))
    backup = sub.add_parser("backup", help="create a consistent SQLite backup")
    backup.add_argument("--db", required=True, help="existing database file")
    backup.add_argument("--output", required=True, help="new backup file (must not already exist)")
    initialize = sub.add_parser("init", help="create a new private database without replacing an existing file")
    initialize.add_argument("--db", required=True)
    index = sub.add_parser("index", help="incrementally index one profile with local embeddings")
    index.add_argument("--limit", type=int, default=256)
    index.add_argument("--rebuild", action="store_true", help="clear this profile's model cache first")
    diagnose = sub.add_parser("doctor", help="read-only database and optional embedding checks")
    serve.add_argument("--embedding-model", help="opt in to a local Ollama embedding model")
    serve.add_argument("--embedding-url", default=DEFAULT_EMBEDDING_URL)
    for command in (mcp, config, index, diagnose):
        command.add_argument("--db", required=True)
        command.add_argument("--namespace", required=True)
        command.add_argument("--agent-id", default="personal")
        add_embedding_arguments(command, required=command is index)
    add_cli_commands(sub)
    args = parser.parse_args()
    if args.command in CLI_COMMANDS:
        run_cli(args)
        return
    if args.command in ("serve", "mcp", "config", "index", "doctor"):
        try:
            embedder = make_embedder(args.embedding_model, args.embedding_url)
        except ValueError as exc:
            parser.error(str(exc))
    if args.command == "doctor":
        result = doctor(args.db, args.namespace, args.agent_id, embedder)
        print(json.dumps(result, indent=2))
        if not result["ok"]:
            raise SystemExit(1)
        return
    if args.command == "init":
        path = Path(args.db).expanduser().resolve()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            parser.error("database already exists")
        os.close(fd)
        try:
            Store(path)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        print(f"Database created at {path}")
        return
    if args.command == "index":
        path = Path(args.db).expanduser().resolve()
        if not path.is_file():
            parser.error("database does not exist")
        if doctor(path, args.namespace, args.agent_id)["database"] != "ok":
            parser.error("database is not a valid MindMesh store")
        try:
            result = sync_index(Store(path, embedder=embedder), args.namespace, args.agent_id,
                                limit=args.limit, rebuild=args.rebuild)
        except (ValueError, EmbeddingError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        return
    if args.command == "backup":
        source = Path(args.db).expanduser().resolve()
        destination = Path(args.output).expanduser().resolve()
        if not source.is_file():
            parser.error("source database does not exist")
        if source == destination:
            parser.error("source and destination must differ")
        try:
            fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            parser.error("backup destination already exists")
        os.close(fd)
        try:
            with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as src:
                with sqlite3.connect(destination) as dst:
                    src.backup(dst)
                    if dst.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                        raise RuntimeError("backup integrity check failed")
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        print(f"Backup created at {destination}")
        return
    if args.command == "config":
        entry = {
            "command": os.path.abspath(sys.executable),
            "args": ["-m", "mindmesh", "mcp", "--db", str(Path(args.db).expanduser().resolve()),
                     "--namespace", args.namespace, "--agent-id", args.agent_id],
        }
        if args.embedding_model:
            entry["args"].extend(["--embedding-model", args.embedding_model,
                                  "--embedding-url", args.embedding_url])
        if args.client == "hermes":
            print("mcp_servers:")
            print("  mindmesh: " + json.dumps(entry, ensure_ascii=False))
        else:
            servers = {"mindmesh": entry}
            root = {"mcp": {"servers": servers}} if args.client == "openclaw" else {"mcpServers": servers}
            print(json.dumps(root, indent=2, ensure_ascii=False))
        return
    if args.command == "mcp":
        from .mcp_server import run
        run(args.db, args.namespace, args.agent_id, embedding_model=args.embedding_model,
            embedding_url=args.embedding_url)
        return
    with ThreadingHTTPServer((args.host, args.port), handler(Store(args.db, embedder=embedder))) as server:
        print(f"MindMesh listening on http://{args.host}:{server.server_port}")
        server.serve_forever()


if __name__ == "__main__":
    main()
