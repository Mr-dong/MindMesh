"""JSON-oriented local memory commands and Agent Skill installation."""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from . import MindMesh, VersionConflict
from .diagnostics import doctor
from .semantic import add_embedding_arguments
from .skill import AGENTS, install_skill, skill_path, skill_status, skill_text
from .tooling import definitions, invoke_tool, requires_write


CLI_COMMANDS = frozenset((
    "search", "context", "refresh", "save", "suggest", "suggestions", "review",
    "keys", "health", "feedback", "forget", "observe", "task", "skill", "tools",
))
READ_COMMANDS = frozenset(("search", "context", "refresh", "suggestions", "keys", "health"))
KINDS = ("preference", "task", "fact", "procedure", "lesson")


def bounded(minimum, maximum):
    def parse(value):
        number = int(value)
        if not minimum <= number <= maximum:
            raise argparse.ArgumentTypeError(f"must be between {minimum} and {maximum}")
        return number
    return parse


def add_cli_commands(sub):
    """Register commands alongside the existing server commands."""
    profile = argparse.ArgumentParser(add_help=False)
    profile.add_argument("--db", default=os.environ.get("MINDMESH_DB", "~/.mindmesh/personal.sqlite3"))
    profile.add_argument("--namespace", default=os.environ.get("MINDMESH_NAMESPACE", "personal"))
    profile.add_argument("--agent-id", default=os.environ.get("MINDMESH_AGENT_ID", "personal"))

    search = sub.add_parser("search", parents=[profile], help="find memories as JSON")
    search.add_argument("query")
    search.add_argument("--limit", type=bounded(1, 20), default=5)
    search.add_argument("--max-chars", type=bounded(1, 8000), default=1200)
    search.add_argument("--kind", action="append", choices=KINDS, default=[])
    search.add_argument("--tag", action="append", default=[])
    add_embedding_arguments(search)

    context = sub.add_parser("context", parents=[profile], help="read selected context")
    context.add_argument("--key", action="append", default=[])
    context.add_argument("--query", default="")
    context.add_argument("--at", help="future ISO 8601 timestamp with timezone")
    context.add_argument("--limit", type=bounded(1, 20), default=10)
    context.add_argument("--max-chars", type=bounded(1, 8000), default=1200)

    refresh = sub.add_parser("refresh", parents=[profile], help="check a cached key snapshot")
    refresh.add_argument("--key", action="append", required=True)
    refresh.add_argument("--token")
    refresh.add_argument("--limit", type=bounded(1, 20), default=10)
    refresh.add_argument("--max-chars", type=bounded(1, 8000), default=1200)

    save = sub.add_parser("save", parents=[profile], help="save a confirmed memory")
    save.add_argument("--text", required=True, help="memory text, or - to read stdin")
    save.add_argument("--source", required=True)
    save.add_argument("--key")
    save.add_argument("--kind", choices=KINDS, default="fact")
    save.add_argument("--tag", action="append", default=[])
    save.add_argument("--expires-at")
    save.add_argument("--expected-version", type=bounded(0, 2**31 - 1))

    suggest = sub.add_parser("suggest", parents=[profile], help="queue an unconfirmed memory")
    suggest.add_argument("--key", required=True)
    suggest.add_argument("--text", required=True, help="suggestion text, or - to read stdin")
    suggest.add_argument("--source", required=True)
    suggest.add_argument("--kind", choices=KINDS, default="preference")
    suggest.add_argument("--expires-at")
    observe = sub.add_parser("observe", parents=[profile], help="stage a host-classified human observation")
    observe.add_argument("--key", required=True)
    observe.add_argument("--text", required=True, help="observed text, or - to read stdin")
    observe.add_argument("--source", required=True)
    observe.add_argument("--origin", choices=("human", "assistant", "tool", "unknown"), required=True)
    observe.add_argument("--session-id")
    observe.add_argument("--turn-id")
    observe.add_argument("--kind", choices=KINDS, default="preference")
    observe.add_argument("--expires-at")
    suggestions = sub.add_parser("suggestions", parents=[profile], help="list pending suggestions")
    suggestions.add_argument("--limit", type=bounded(1, 100), default=20)
    review = sub.add_parser("review", parents=[profile], help="review a displayed suggestion")
    review.add_argument("suggestion_id")
    review.add_argument("decision", choices=("accept", "dismiss"))
    review.add_argument("--confirm", action="store_true", help="confirm the user's decision")

    keys = sub.add_parser("keys", parents=[profile], help="list memory keys")
    keys.add_argument("--prefix", default="")
    keys.add_argument("--after", default="")
    health = sub.add_parser("health", parents=[profile], help="find memory review candidates")
    health.add_argument("--max-age-days", type=bounded(1, 3650), default=180)
    health.add_argument("--limit", type=bounded(1, 100), default=50)

    feedback = sub.add_parser("feedback", parents=[profile], help="record a known memory outcome")
    feedback.add_argument("memory_id")
    feedback.add_argument("outcome", choices=("helpful", "unhelpful", "correction"))
    feedback.add_argument("--expected-version", type=bounded(1, 2**31 - 1), required=True)
    feedback.add_argument("--corrected-text")
    feedback.add_argument("--note", default="")
    forget = sub.add_parser("forget", parents=[profile], help="retire a key while retaining history")
    forget.add_argument("key")
    forget.add_argument("--expected-version", type=bounded(1, 2**31 - 1), required=True)
    forget.add_argument("--confirm", action="store_true", help="confirm the user's request")

    task = sub.add_parser("task", help="manage task checkpoints and receipts")
    tasks = task.add_subparsers(dest="task_command", required=True)
    listing = tasks.add_parser("list", parents=[profile])
    listing.add_argument("--status", choices=("active", "blocked", "done"))
    listing.add_argument("--after", default="")
    listing.add_argument("--limit", type=bounded(1, 20), default=10)
    get = tasks.add_parser("get", parents=[profile])
    get.add_argument("task_id")
    update = tasks.add_parser("save", parents=[profile])
    update.add_argument("task_id")
    update.add_argument("--objective", required=True)
    update.add_argument("--source", required=True)
    update.add_argument("--status", choices=("active", "blocked", "done"), default="active")
    update.add_argument("--progress", default="")
    update.add_argument("--next-step", default="")
    update.add_argument("--blocker", default="")
    update.add_argument("--expected-version", type=bounded(0, 2**31 - 1), default=0)
    receipts = tasks.add_parser("receipts", parents=[profile])
    receipts.add_argument("task_id")
    receipts.add_argument("--before", type=bounded(1, 2**63 - 1))
    receipts.add_argument("--limit", type=bounded(1, 20), default=10)
    receipt = tasks.add_parser("receipt", parents=[profile])
    receipt.add_argument("task_id")
    receipt.add_argument("event_id")
    receipt.add_argument("--action", required=True)
    receipt.add_argument("--evidence", required=True)
    receipt.add_argument("--expected-version", type=bounded(1, 2**31 - 1), required=True)

    skill = sub.add_parser("skill", help="inspect or install the bundled Agent Skill")
    skills = skill.add_subparsers(dest="skill_command", required=True)
    skills.add_parser("show", help="print the bundled SKILL.md")
    for name in ("status", "install"):
        command = skills.add_parser(name)
        target = command.add_mutually_exclusive_group(required=True)
        target.add_argument("--agent", choices=AGENTS)
        target.add_argument("--directory", help="custom directory containing skill folders")
        command.add_argument("--scope", choices=("user", "project"), default="user")
        command.add_argument("--project-root")
        if name == "install":
            command.add_argument("--dry-run", action="store_true")
            command.add_argument("--replace", action="store_true", help="replace a different SKILL.md")

    tools = sub.add_parser("tools", help="export or call portable function tools")
    tool_commands = tools.add_subparsers(dest="tools_command", required=True)
    listing = tool_commands.add_parser("list")
    listing.add_argument("--format", choices=("openai-chat", "openai-responses", "plain"),
                         default="openai-chat")
    listing.add_argument("--include-writes", action="store_true")
    call = tool_commands.add_parser("call", parents=[profile])
    call.add_argument("name")
    call.add_argument("--arguments", default="-", help="JSON object or - to read stdin")
    call.add_argument("--allow-write", action="store_true", help="authorize this write operation")


def read_text(value):
    if value == "-":
        value = sys.stdin.read(4001)
    if not value.strip() or len(value) > 4000:
        raise ValueError("text must contain 1 to 4000 characters")
    return value


def short_source(value):
    if not value.strip() or len(value) > 120:
        raise ValueError("source must contain 1 to 120 characters")
    return value


def run_skill(args):
    if args.skill_command == "show":
        print(skill_text(), end="")
        return None
    path = skill_path(agent=args.agent, scope=args.scope, project_root=args.project_root,
                      directory=args.directory)
    if args.skill_command == "status":
        status = skill_status(path)
    else:
        status = install_skill(path, replace=args.replace, dry_run=args.dry_run)
    return {"path": str(path), "status": status}


def run_memory(args):
    if args.command in ("review", "forget") and not args.confirm:
        raise ValueError("this operation requires --confirm after the user approves")
    path = Path(args.db).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError("database does not exist; run mindmesh init --db PATH first")
    if not args.namespace.strip() or not args.agent_id.strip():
        raise ValueError("namespace and agent-id must be nonempty")
    check = doctor(path, args.namespace, args.agent_id)
    if not check["ok"]:
        raise ValueError(f"database check failed: {check['database']}")
    read_only = args.command in READ_COMMANDS or (
        args.command == "task" and args.task_command in ("list", "get", "receipts")
    )
    if args.command == "tools":
        read_only = not requires_write(args.name)
        if not read_only and not args.allow_write:
            raise ValueError("write tool requires host authorization with --allow-write")
    memory = MindMesh.local(path, namespace=args.namespace, agent_id=args.agent_id,
                            read_only=read_only, embedding_model=getattr(args, "embedding_model", None),
                            **({"embedding_url": args.embedding_url} if args.command == "search" else {}))
    if args.command == "search":
        return memory.search(args.query, args.limit, max_chars=args.max_chars,
                             kinds=args.kind, tags=args.tag)
    if args.command == "tools":
        raw = sys.stdin.read(65537) if args.arguments == "-" else args.arguments
        if len(raw) > 65536:
            raise ValueError("tool arguments exceed 65536 characters")
        return invoke_tool(memory, args.name, json.loads(raw), allow_write=args.allow_write)
    if args.command == "context":
        return memory.context(args.key, query=args.query, at=args.at,
                              limit=args.limit, max_chars=args.max_chars)
    if args.command == "refresh":
        return memory.context_if_changed(args.key, token=args.token, limit=args.limit,
                                         max_chars=args.max_chars)
    if args.command == "save":
        version = args.expected_version
        if args.key is None and version is not None:
            raise ValueError("--expected-version requires --key")
        if args.key is not None and version is None:
            version = 0
        return memory.remember(read_text(args.text), kind=args.kind, source=short_source(args.source),
                               tags=args.tag, key=args.key, expires_at=args.expires_at,
                               expected_version=version)
    if args.command == "suggest":
        return memory.suggest(args.key, read_text(args.text), source=short_source(args.source),
                              kind=args.kind, expires_at=args.expires_at)
    if args.command == "observe":
        return memory.observe(args.key, read_text(args.text), source=short_source(args.source),
                              origin=args.origin, session_id=args.session_id, turn_id=args.turn_id,
                              kind=args.kind, expires_at=args.expires_at)
    if args.command == "suggestions":
        return {"suggestions": memory.suggestions(args.limit)}
    if args.command == "review":
        return memory.review(args.suggestion_id, args.decision)
    if args.command == "keys":
        return memory.keys(args.prefix, args.after)
    if args.command == "health":
        return memory.health_report(max_age_days=args.max_age_days, limit=args.limit)
    if args.command == "feedback":
        if len(args.corrected_text or "") > 4000 or len(args.note) > 500:
            raise ValueError("corrected text is limited to 4000 characters and note to 500")
        return memory.feedback(args.memory_id, args.outcome, args.note, args.corrected_text,
                               expected_version=args.expected_version)
    if args.command == "forget":
        return memory.forget_key(args.key, expected_version=args.expected_version)
    if args.task_command == "list":
        return memory.list_tasks(status=args.status, after=args.after, limit=args.limit)
    if args.task_command == "get":
        return memory.get_task(args.task_id)
    if args.task_command == "save":
        return memory.save_task(args.task_id, objective=args.objective, source=args.source,
                                status=args.status, progress=args.progress, next_step=args.next_step,
                                blocker=args.blocker, expected_version=args.expected_version)
    if args.task_command == "receipts":
        return memory.list_receipts(args.task_id, before=args.before, limit=args.limit)
    return memory.record_receipt(args.task_id, args.event_id, action=args.action,
                                 evidence=args.evidence, expected_version=args.expected_version)


def run_cli(args):
    try:
        if args.command == "skill":
            result = run_skill(args)
        elif args.command == "tools" and args.tools_command == "list":
            result = definitions(args.format, include_writes=args.include_writes)
        else:
            result = run_memory(args)
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except VersionConflict as exc:
        print(json.dumps({"error": "version_conflict", "message": str(exc)}), file=sys.stderr)
        raise SystemExit(3) from exc
    except (ValueError, LookupError, OSError, sqlite3.Error) as exc:
        print(json.dumps({"error": "operation_failed", "message": str(exc)}), file=sys.stderr)
        raise SystemExit(2) from exc
