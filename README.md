# MindMesh · Personal AI Agent Memory

> **📬 Contact the author** · Open to partnerships, recruiting opportunities, technical discussions and other collaborations. Email [864878750@qq.com](mailto:864878750@qq.com).

## ⚡ Connect your agent in one sentence

Paste this into the agent you want to connect.

```text
Connect MindMesh to your current agent using the best supported CLI, Skill or MCP method in https://github.com/Mr-dong/MindMesh/blob/main/docs/CONNECT-METHODS.md, preserve existing settings, and verify the connection.
```

Your agent needs access to the guide and the tools required by its chosen method. Approval or a restart may be required. See the [connection methods](docs/CONNECT-METHODS.md) for CLI, Agent Skills, MCP, function calling, Python and HTTP.

[![OpenSSF Baseline](https://www.bestpractices.dev/projects/18512/baseline)](https://www.bestpractices.dev/en/projects/18512/baseline-1) [![MindMesh on Glama](https://glama.ai/mcp/servers/Mr-dong/MindMesh/badges/score.svg)](https://glama.ai/mcp/servers/Mr-dong/MindMesh) [![Scorecard scan](https://github.com/Mr-dong/MindMesh/actions/workflows/scorecard.yml/badge.svg)](https://github.com/Mr-dong/MindMesh/actions/workflows/scorecard.yml) [![M8ven Verified](https://m8ven.ai/badge/mcp/mr-dong/mindmesh?variant=verified)](https://m8ven.ai/mcp/mr-dong/mindmesh?s=readme)

<!-- mcp-name: io.github.Mr-dong/mindmesh -->

[English](README.md) · [简体中文](README-CN.md) · [Connection methods](docs/CONNECT-METHODS.md) · [API and storage](docs/DESIGN.md)

**“I can meet from 10 am most days. Today, make it 2 pm.”** What time should your assistant suggest for tomorrow?

MindMesh is a self-hosted long-term memory layer for personal AI agents. It gives LLM assistants persistent preferences, expiring exceptions and task checkpoints. Use its CLI, Agent Skill, Python SDK, HTTP API, function tools or Model Context Protocol (MCP) server. Data stays in a local SQLite database.

For context engineering, read confirmed constraints by key, find relevant past work by text or label, and pass only the memory that fits your context budget. The assistant can propose new memories for user review.

## Choose an integration

| Interface | Best fit | Start |
| --- | --- | --- |
| CLI | Shell agents and automation | `mindmesh search "meeting"` |
| Agent Skill | Codex, Claude Code, Cursor, Gemini CLI, OpenClaw, Hermes | `mindmesh skill install --agent codex` |
| MCP | Native tool discovery in MCP hosts | [MCP setup](docs/CONNECT-AGENT.md) |
| Function calling | Custom agents and model APIs | `mindmesh tools list --format openai-chat` |
| Python and HTTP | Embedded applications and local services | [Integration methods](docs/CONNECT-METHODS.md) |

## Quick start

From a fresh checkout with Python 3.10 or newer, create a private profile and print a host configuration.

```bash
git clone https://github.com/Mr-dong/MindMesh.git
cd MindMesh
python -m venv .venv
source .venv/bin/activate
python -m pip install '.[mcp]'
python -m mindmesh init --db "$HOME/.mindmesh/personal.sqlite3"
python -m mindmesh doctor --db "$HOME/.mindmesh/personal.sqlite3" --namespace personal
python -m mindmesh config openclaw --db "$HOME/.mindmesh/personal.sqlite3" --namespace personal
```

Merge the printed entry into OpenClaw's configuration and probe it with `openclaw mcp doctor mindmesh --probe`. For Hermes, use `config hermes`. Windows activation and host instructions are in the [integration guide](docs/INTEGRATIONS.md).

## Optional local semantic search

Find a related memory even when the user changes their wording. With a trusted local [Ollama](https://docs.ollama.com/) service and an installed embedding model, enable hybrid lexical and vector retrieval.

```bash
ollama pull bge-m3
python -m mindmesh config openclaw --db "$HOME/.mindmesh/personal.sqlite3" --namespace personal --embedding-model bge-m3
python -m examples.retrieval_benchmark --k 3 --model bge-m3
```

The search result reports `hybrid`, `hybrid_partial` or a lexical fallback. The default needs no model. Queries and indexed text go to the configured local service. See [setup, privacy, indexing and reproducible evaluation](docs/SEMANTIC-RETRIEVAL.md) for details.

**Install the MCP extension** from the [GitHub release](https://github.com/Mr-dong/MindMesh/releases/tag/mcpb-v0.8.1). Verify `mindmesh.mcpb` against `SHA256SUMS` and open it in a client that supports MCPB 0.4 and uv. First launch downloads dependencies from PyPI. The default profile uses `~/.mindmesh/memory.sqlite3`. For separate work and personal databases, follow the [stdio setup guide](docs/INTEGRATIONS.md).

The published v0.8.1 bundle predates semantic search, setup diagnostics, selected memory transfer, health reports, action receipts and key erasure. Use the current source branch for those features.

## Resume with action receipts

Context compaction can hide actions an agent already completed. A [Claude Code report](https://github.com/anthropics/claude-code/issues/75759) describes this failure mode. After the host verifies an action, MindMesh can record a stable event ID, a short result and an evidence reference alongside the task checkpoint. Read the latest receipts before resuming. Retries with the same content return the existing record.

## Review and erase a key's history

Forgetting removes a key from recall while keeping revisions. When the user requests deletion of its stored history, preview the affected record counts, obtain explicit approval, and confirm with the preview token. A changed snapshot requires a new preview. [OpenClaw documents](https://github.com/openclaw/openclaw/blob/main/docs/concepts/memory-provenance.md) why deletion coverage matters. MindMesh's operation covers the selected key in one profile. Backups, transcripts, other keys and SQLite free pages remain outside its scope.

```bash
python -m examples.memory_lifecycle
```

The Python, MCP and HTTP interfaces, retry behavior and deletion limits are in the [action receipts and erasure guide](docs/MEMORY-LIFECYCLE.md). Receipts are host assertions and do not guarantee exactly-once external actions. Explore the [second review of 100 projects](docs/RESEARCH-100-2.md) for the evidence and design choices.

## What the agent community is asking for

| Public feedback | MindMesh's current approach |
| --- | --- |
| [Hermes #66025](https://github.com/NousResearch/hermes-agent/issues/66025) reports stale memory prompts in long sessions. | Refresh selected keys when the host checks for changes. |
| [Hermes #163929](https://github.com/NousResearch/hermes-agent/issues/163929) requests explicit turn origin for memory providers. | Stage host-classified human observations for review. |
| [Hermes #161347](https://github.com/NousResearch/hermes-agent/issues/161347) reports stale task resumption after compression. | Read versioned checkpoints and host-recorded action receipts before resuming. |

These reports describe specific host scenarios. Integration still requires the host to call the tools. Help build [host adapters and tests](CONTRIBUTING.md) or propose a use case in [Issues](https://github.com/Mr-dong/MindMesh/issues).

[Official MCP Registry record](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Mr-dong%2Fmindmesh/versions/0.8.1) · [Glama tool list](https://glama.ai/mcp/servers/Mr-dong/MindMesh/schema) · [OpenSSF Baseline self-assessment](https://www.bestpractices.dev/en/projects/18512/baseline-1)

## Transfer selected memories between agents

A personal writing assistant can pass an approved style preference to a planning assistant without copying its entire memory database. Export selected keys, stage one entry in the destination profile, then ask the user to review it. Changes made to the destination after staging cause a conflict on acceptance.

```bash
python -m examples.memory_transfer
```

Use `export_transfer(keys)` and `stage_transfer(packet, source=...)` in Python, or MCP tools `memory_transfer_export` and `memory_transfer_stage`. The host must authorize disclosure and transport the packet. Packets contain plaintext memory and are untrusted input. They include the current value and expiry, with no audit history or hidden defaults. Stage one entry at a time. See the [transfer guide](docs/MEMORY-TRANSFER.md) and [100-project review](docs/RESEARCH-100.md).

## Review possible memory drift

Long-running agents can keep outdated information or repeat the same unhelpful memory. The profile-scoped health report lists entries with reasons such as low confidence, repeated unhelpful feedback, or old records that are rarely used. It returns metadata and IDs without memory text. It does not change or delete entries.

```python
report = memory.health_report(max_age_days=180)
for item in report["candidates"]:
    print(item["key"], item["reasons"], item["version"])
```

MCP exposes the same read-only report as `memory_health`. Review a candidate with the user, then use the existing correction or forget operation after approval. Age threshold defaults to 180 days. Low confidence is below 0.45, and repeated negative feedback means at least two unhelpful reports outnumber helpful ones. See the [memory health guide](docs/MEMORY-HEALTH.md).

## Refresh memory in long-running sessions

An assistant can keep using an old prompt after another session changes a preference. A [Hermes Agent community report](https://github.com/NousResearch/hermes-agent/issues/66025) describes this with long-running desktop sessions. MindMesh provides a conditional read for exact keys. The host saves the returned token and checks it at turn boundaries. When the effective memory changes, replace the cached block with the returned context. Expired overrides and deleted keys are reflected in the next check.

```bash
python -m examples.context_refresh
```

Use `memory_refresh` over MCP, `context_if_changed` in Python, or `POST /v1/context-if-changed` over HTTP. The check is read-only and returns no context when unchanged. The host must call it and replace its own cached prompt block. [Integration details](docs/INTEGRATIONS.md#refresh-a-cached-context)

## Keep automated turns out of personal memory

A scheduled briefing or compaction summary can arrive labeled as a user message. Hermes Agent has an open issue asking for an explicit turn origin so external memory providers can distinguish those events from human input. OpenClaw documents its own provenance and ingestion controls. [Hermes Agent issue](https://github.com/NousResearch/hermes-agent/issues/163929) · [OpenClaw provenance](https://docs.openclaw.ai/concepts/memory-provenance)

MindMesh gives host adapters a common observation endpoint. When the host marks an observation as human input and supplies session and turn IDs, MindMesh queues a short suggestion for review. Scheduled, injected and unknown inputs are skipped. Replaying the same turn can't create a second proposal for the same key and layer. Approval makes the memory available with a source reference.

```bash
python -m examples.provenance_intake
```

Call `observe` from the host SDK or use `POST /v1/observe`, then review through the existing MCP tools. Map the origin from runtime event metadata. [Host integration guide](docs/INTEGRATIONS.md#capture-human-observations-from-the-host)

## Resume after context compaction or restart

When a long conversation gets compressed or a new session starts, the assistant needs to know **which task is current, what is blocked, and what to do next**. OpenClaw has a public request to verify memory and evidence across compaction and restart. A Hermes Agent report describes compaction bringing back an older, completed task during delegation. [OpenClaw issue](https://github.com/openclaw/openclaw/issues/208542) · [Hermes Agent issue](https://github.com/NousResearch/hermes-agent/issues/161347)

MindMesh gives the host a structured task checkpoint in SQLite. Save the objective, progress, next action, blocker and source after a meaningful change. A fresh session lists active and blocked tasks, then loads the checkpoint by ID. Completed tasks stay out of the default list. A version check protects changes made in other sessions.

From the repository root, run the demo with Python 3.10+.

```bash
python -m examples.task_checkpoint
```

The demo keeps a published podcast episode out of the resume list and shows why the next episode is blocked. The same flow is available over [MCP](docs/INTEGRATIONS.md#resume-a-checkpoint-in-a-new-session) and [HTTP](docs/DESIGN.md#structured-task-checkpoints). The host chooses when to save and resume. The example simulates a fresh session without chat history.

## Start the local service with Docker

With Docker and Docker Compose installed, clone the repository and run:

```bash
git clone https://github.com/Mr-dong/MindMesh.git
cd MindMesh
docker compose up -d --build
curl http://127.0.0.1:8765/health
```

The HTTP API is exposed on the host's loopback address and its SQLite database persists in the `mindmesh-data` Docker volume. Try the HTTP example and see backup, upgrade and troubleshooting instructions in the [deployment guide](docs/DEPLOYMENT.md). Docker provides the HTTP service. MCP remains a separate local stdio integration described in the [agent integration guide](docs/INTEGRATIONS.md).

## Try it in one terminal

Python 3.10+ is enough for the local demo. It uses a temporary SQLite file, sample free slots and a simulated clock. No model key or calendar account is needed.

```bash
git clone https://github.com/Mr-dong/MindMesh.git
cd MindMesh
python -m examples.personal_agent
```

| What the user says or does | What the assistant can do |
| --- | --- |
| “I usually take meetings from 10.” | Suggest 10:00 from the available slots. |
| “Today only, from 2 pm.” | Suggest 14:00 today. Keep the standing preference. |
| “Find a time for tomorrow.” | Check the rule at tomorrow’s meeting time and suggest 10:00, even when asked today. |
| “From now on, make that 11.” | Update the default. Reject a write carrying the old version. |
| “Where did we leave the podcast?” | Recover the last agreed step in a new process. |
| Switch to a separate work profile | Ask for the missing preference. |

[See the scheduling example](examples/personal_agent.py) · [Run the MCP handoff](examples/mcp_handoff.py) · [Build a daily briefing over HTTP](examples/agent_loop.py)

**Resume a task even when the new session has never seen its key.** Ask about the podcast and search for matching tasks. MindMesh searches text, keys and tags, gives contiguous Chinese phrases more weight than scattered matches, and supports type and project filters.

```bash
python -m examples.memory_search
```

The [search demo](examples/memory_search.py) uses synthetic data and SQLite. Use `memory_search` in MCP or `recall(query, kinds=["task"], tags=["personal"], max_chars=200)` in Python. When planning for a future time, read the returned key with `memory_context` at the intended time.

**Proactive memory, with a review step.** When the host notices a possible preference, it can queue a suggestion with its source. The suggestion stays out of context until the user approves it. If another session changed the target memory in the meantime, acceptance fails safely.

```bash
python -m examples.memory_review
```

The [review demo](examples/memory_review.py) shows approval and a stale suggestion. The host decides when to suggest and asks the user before calling the review tool.

Run `python -m unittest discover -s tests -v` to check timezone boundaries, stale writes, profile isolation, search, feedback and local HTTP persistence.

## Plug it into your personal agent

Install the optional MCP integration in a virtual environment. The config command prints paths for the current Python interpreter and database.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install '.[mcp]'
python -m examples.mcp_handoff
python -m mindmesh config openclaw --db ./private.sqlite3 --namespace me
```

Replace `openclaw` with `hermes` or `generic` for other clients. Merge the printed entry into the host configuration. The [integration guide](docs/INTEGRATIONS.md) includes setup instructions, suggested agent instructions and a conversation to try. The MCP example launches two real server processes with the official Python client. Host-specific setup is documented separately.

## How it works

<p align="center"><img src="docs/architecture.svg" alt="Agents use MindMesh through a scoped API. SQLite stores memories and their revisions." width="940" /></p>

**Read current information at the point of use.** A shared key such as `meeting.earliest` has one default and one optional temporary override. Look it up again before planning. The service resolves expiry before returning data, so a matching old value cannot leak into recall while masked.

**Resume with one next step.** Write a checkpoint such as `task.podcast.next` when a step finishes. In a new session list `task.` keys, then request only the selected task. Use the version you read when replacing it.

**Spend context on the task.** Exact keys come first. An optional query fills the remaining space with matching unkeyed notes. The response distinguishes missing fields from fields skipped for space. The budget counts characters of memory text and excludes JSON metadata.

```python
from datetime import datetime, time, timedelta, timezone
from mindmesh import MindMesh

memory = MindMesh.local("private.sqlite3", namespace="me", agent_id="personal")
key = "meeting.earliest"
zone = timezone(timedelta(hours=8))
tomorrow = datetime.now(zone).date() + timedelta(days=1)
midnight = datetime.combine(tomorrow, time.min, tzinfo=zone)

# Use an empty demo profile. Version 0 means create only.
memory.remember("10:00", key=key, kind="preference", source="user", expected_version=0)
memory.remember("14:00", key=key, kind="preference", source="user",
                expires_at=midnight.isoformat(), expected_version=0)
print(memory.context([key])["memories"][0]["text"])  # 14:00
print(memory.context([key], at=midnight.isoformat())["memories"][0]["text"])  # 10:00
```

For HTTP, run `python -m mindmesh serve --db ./private.sqlite3` and use `MindMesh(namespace="me", agent_id="personal")`. Run `python -m examples.agent_loop` in a second terminal to try a daily briefing in a separate demo profile. [See all routes and conflict handling](docs/DESIGN.md).

## What changes with feedback?

<p align="center"><img src="docs/memory-lifecycle.svg" alt="Capture a candidate, recall it in a later task, record evidence and review its history." width="940" /></p>

- A helpful or unhelpful vote adjusts the ranking of matching notes. Its influence is capped at 15% of the base score. A note with zero term overlap stays out.
- A correction saves both versions, clears previous votes and returns the item to candidate status. To restore earlier text, submit it as a new correction from the [revision history](docs/DESIGN.md#feedback-and-recovery).
- Promotion requires more helpful than unhelpful votes. A verified memory returns to candidate status if that support disappears.

## Scope and privacy

MindMesh uses lexical matching by default and can opt in to local semantic retrieval. Your agent interprets the user's language, supplies the timezone and talks to calendars or other services. MindMesh does not book events, wake up on its own, train model weights or parse your entire chat history.

Use one private profile per trust boundary. Namespaces select data and provide no authentication. Keep the HTTP server on loopback. The SQLite file contains plaintext history. Expiry and forgetting remove items from active recall while retaining the audit trail. [Storage and migration details](docs/DESIGN.md)

## Research and contribute

The [architecture review](docs/RESEARCH.md) compares ideas from Mem0, Graphiti, Supermemory and Letta with the capabilities implemented here.

If MindMesh helps your assistant resume a task or remember a preference, give the [project a Star](https://github.com/Mr-dong/MindMesh) to follow development. To report a recall issue, share a short fictional conversation and the expected and actual memories in an [issue](https://github.com/Mr-dong/MindMesh/issues/new).

[Apache-2.0](LICENSE) · Inspired by research on iterative improvement, including [RSIAgent](https://github.com/AetherLabsAI/RSIAgent). MindMesh is an independent project.
