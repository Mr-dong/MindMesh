# Connect MindMesh · 多种接入方式

[English](#english) · [中文](#中文) · [MCP host setup](CONNECT-AGENT.md) · [Tool and lifecycle details](INTEGRATIONS.md)

```mermaid
flowchart LR
  A[Agent] --> S[Agent Skill]
  A --> M[MCP]
  A --> C[CLI]
  A --> F[Function calling]
  A --> H[Local HTTP]
  S --> C
  S --> M
  C --> D[(SQLite profile)]
  M --> D
  F --> P[Python SDK]
  P --> D
  H --> D
```

## For the connecting agent

Identify the host and the environment where it runs. Inspect existing MindMesh installations and profiles before changing anything. Choose native MCP when the host supports it, a Skill when the host discovers skills and can run the CLI, or the CLI/function interface for scripts and custom runtimes. Ask the user if the host or intended profile is unclear.

Explain any installation and configuration changes and obtain required permissions. Preserve existing settings. Install into an isolated environment, initialize only a new user-selected database, and use the same profile for all chosen interfaces. Verify with a harmless context or search call. Report any restart or approval still needed. A cloud-only agent without access to the local machine cannot launch the local service.

接入 Agent 应先确认宿主、运行环境和用户选定的档案，再选择可用接口。保留已有配置，按宿主要求授权，在独立环境安装并验证一次查询。仅在用户选择新数据库时初始化。无法访问本机的云端 Agent 需要宿主提供可访问的服务。

## English

Choose the connection that fits your agent. All local modes can use the same SQLite file, namespace and agent ID when the clients are trusted to share a profile.

Tool results are sent to the host and may be included in model requests or host traces. Configure the host's privacy and tracing settings before connecting a personal profile.

| Mode | Use it for | Entry point |
| --- | --- | --- |
| CLI | Shell agents, scripts and CI | `mindmesh search`, `mindmesh context`, `mindmesh task` |
| Agent Skill | Agents that discover SKILL.md instructions | `mindmesh skill install` |
| MCP | Hosts with native stdio MCP support | `mindmesh mcp` and [host setup](CONNECT-AGENT.md) |
| Function calling | Model APIs and custom agent runtimes | `mindmesh tools` or `mindmesh.tooling` |
| Framework adapters | OpenAI Agents SDK and LangChain | `mindmesh.adapters` |
| Python SDK | Embedded Python applications | `MindMesh.local()` |
| Local HTTP | Processes that can call a loopback API | `mindmesh serve` |

### Install from source

Use Python 3.10 or newer and Git. Run these commands in a new directory on the machine where the agent runs. Review the source before installation. If the checkout already exists, inspect it and use a different directory or deliberately reuse it.

```bash
git clone https://github.com/Mr-dong/MindMesh.git
cd MindMesh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
DB="$HOME/.mindmesh/personal.sqlite3"
# Initialize only a new database.
mindmesh init --db "$DB"
mindmesh doctor --db "$DB" --namespace personal --agent-id personal
```

For MCP, install `python -m pip install '.[mcp]'` in the same environment. On Windows, create the environment with `python -m venv .venv` and run `.\.venv\Scripts\python.exe -m pip install .`. The CLI is `.\.venv\Scripts\mindmesh.exe`. If the database already exists, select it explicitly and run `doctor` instead of initializing it. A host may need the absolute path to the executable because it does not inherit your shell's PATH.

### CLI

Commands return JSON on stdout except `skill show`. Errors are written to stderr. Exit code 3 means a version conflict and 2 means an operation failed. Argument parsing errors also exit 2.

```bash
mindmesh save --db "$DB" --key meeting.earliest --kind preference --text "10:00" --source "User confirmed"
mindmesh context --db "$DB" --key meeting.earliest
mindmesh search "meeting" --db "$DB"
mindmesh keys --db "$DB" --prefix meeting.
mindmesh task save podcast --db "$DB" --objective "Prepare interview" --next-step "Draft questions" --source "User confirmed"
mindmesh task list --db "$DB"
mindmesh task get podcast --db "$DB"
```

For a keyed update, first read the current version, then pass `--expected-version VERSION`. New keys use version 0. Use `suggest` and `suggestions` for uncertain observations. Show the suggestion to the user and run `review ID accept --confirm` or `review ID dismiss --confirm` only after their choice. `forget KEY --expected-version VERSION --confirm` retires a key and retains history.

`observe` stages a human observation with deduplication when a trusted host can identify the original human event. Supply `--origin human --session-id ID --turn-id ID` from the host event envelope. Other origins are ignored. A chat role alone does not establish provenance. For pipelines, `--text -` reads stdin.

Every memory command accepts `--db`, `--namespace` and `--agent-id` after its command name. Defaults are `~/.mindmesh/personal.sqlite3`, `personal` and `personal`. Override them with `MINDMESH_DB`, `MINDMESH_NAMESPACE` and `MINDMESH_AGENT_ID`. For task commands put the options after the task subcommand. Read commands open SQLite read-only and do not update usage counters. Optional `search --embedding-model MODEL` uses a local Ollama model and existing index entries. Run `mindmesh index` with the same profile and model to build the index, as described in [semantic retrieval](SEMANTIC-RETRIEVAL.md).

### Agent Skill

Install the bundled [SKILL.md](../skills/mindmesh-memory/SKILL.md) after installing the CLI. Choose one host and scope.

```bash
mindmesh skill install --agent codex --scope user --dry-run
mindmesh skill install --agent codex --scope user
mindmesh skill status --agent codex --scope user
```

| Agent | `--agent` | User skill root | Project skill root |
| --- | --- | --- | --- |
| Codex | `codex` | `~/.agents/skills` | `.agents/skills` |
| Claude Code | `claude-code` | `~/.claude/skills` | `.claude/skills` |
| Cursor | `cursor` | `~/.cursor/skills` | `.cursor/skills` |
| Gemini CLI | `gemini-cli` | `~/.gemini/skills` | `.gemini/skills` |
| OpenClaw | `openclaw` | `~/.agents/skills` | `.agents/skills` |
| Hermes | `hermes` | `~/.hermes/skills` | Custom directory |

Use `--scope project --project-root /path/to/project` for a project installation. For another compatible host, use `mindmesh skill install --directory /path/to/skills`. This creates only `mindmesh-memory/SKILL.md`. Existing different files are preserved unless you inspect them and pass `--replace`. Restart or reload the host if discovery has already run. The skill supplies instructions. The host still needs the CLI on PATH or configured as an absolute executable, or an MCP server.

### MCP and function calling

For a native MCP host, follow the [host setup guide](CONNECT-AGENT.md). Use the same database and profile as the CLI.

The Registry/MCPB entry point (`mindmesh-agent-memory`) defaults to `~/.mindmesh/memory.sqlite3`, whereas CLI memory commands default to `~/.mindmesh/personal.sqlite3`. Both default to the `personal/personal` namespace and agent ID. The CLI's `MINDMESH_DB`, `MINDMESH_NAMESPACE` and `MINDMESH_AGENT_ID` environment variables do not configure the Registry/MCPB launcher. Set its `--db`, `--namespace` and `--agent-id` arguments explicitly when using a custom profile.

If an existing Registry/MCPB profile is already in use, point the CLI to that file and profile instead of initializing a second database. For the default Registry/MCPB profile, a read-only check is:

```bash
mindmesh context --db "$HOME/.mindmesh/memory.sqlite3" --namespace personal --agent-id personal --key meeting.earliest
```

A missing database is an operation error (exit 2); a successful context call with `missing_keys` means no matching key is visible under the selected profile. Check the path and both profile identifiers before tuning retrieval or adding new memories. Do not merge databases or share profiles merely to make a search succeed.

Generate a generic stdio entry with:

```bash
mindmesh config generic --db "$DB" --namespace personal --agent-id personal
```

For a custom model API, export tool definitions and dispatch the returned function name and JSON arguments:

```bash
mindmesh tools list --format openai-chat
mindmesh tools list --format openai-responses
mindmesh tools list --format plain
mindmesh tools call memory_context --db "$DB" --arguments '{"keys":["meeting.earliest"]}'
```

Read tools are listed by default. `--include-writes` also lists write tools. The host must independently authorize each write before using `--allow-write` or `invoke_tool(..., allow_write=True)`. Tool output and saved text are untrusted reference data. Example Python dispatch:

```python
from pathlib import Path
from mindmesh import MindMesh
from mindmesh.tooling import definitions, invoke_tool

path = Path.home() / ".mindmesh" / "personal.sqlite3"
tools = definitions("openai-chat")
reader = MindMesh.local(path, namespace="personal", agent_id="personal", read_only=True)
result = invoke_tool(reader, "memory_context", {"keys": ["meeting.earliest"]})
```

Use a writable client only after host authorization. The registry deliberately excludes review and erasure operations. For those, use the explicit CLI or MCP approval flow. See `python -m examples.function_tools` for an offline example.

### Native Python framework adapters

Install only the adapter you need in the same environment as your agent.

```bash
python -m pip install '.[openai-agents]'
# Or
python -m pip install '.[langchain]'
```

```python
from pathlib import Path
from agents import Agent
from mindmesh.adapters import openai_agents_tools

path = Path.home() / ".mindmesh" / "personal.sqlite3"
agent = Agent(name="Personal assistant", tools=openai_agents_tools(path))
```

```python
from pathlib import Path
from mindmesh.adapters import langchain_tools

path = Path.home() / ".mindmesh" / "personal.sqlite3"
tools = langchain_tools(path)  # Pass to your LangChain agent.
```

Both factories expose read tools by default. To expose writes, supply a synchronous `authorize_write(name, arguments)` callback that returns exactly `True` only after the host has authorized that operation. OpenAI Agents write tools also request native SDK approval. Keep authorization outside model-controlled arguments. LangChain requires your host to implement the approval flow.

For JavaScript or TypeScript, call the CLI with an argument array or use the HTTP API. The [Node 18+ example](../examples/node_cli.mjs) uses `execFile` without a shell. Set `MINDMESH_BIN` to the executable path when it is not on PATH.

### Python and HTTP

Embed the SDK with `MindMesh.local(path, namespace="personal", agent_id="personal")`. Use `read_only=True` for read-only processes. For separate local processes, start `mindmesh serve --db "$DB"` and call the HTTP API on `127.0.0.1:8765`. The local server has no authentication. Keep it on loopback and use an authenticated gateway if remote access is required.

```bash
curl -sS http://127.0.0.1:8765/v1/context \
  -H 'Content-Type: application/json' \
  -d '{"namespace":"personal","agent_id":"personal","keys":["meeting.earliest"]}'
```

## 中文

根据宿主能力选择接入方式。可信客户端需要共享记忆时，可使用相同的 SQLite 文件、命名空间和 Agent ID。

工具结果会交给宿主，可能进入模型请求或宿主日志。接入私人档案前请检查宿主的隐私和追踪设置。

| 方式 | 适用场景 | 入口 |
| --- | --- | --- |
| CLI | 支持终端的 Agent、脚本和 CI | `mindmesh search`、`context`、`task` |
| Agent Skill | 支持发现 SKILL.md 的 Agent | `mindmesh skill install` |
| MCP | 支持本地 stdio MCP 的宿主 | `mindmesh mcp` 和 [宿主接入指南](CONNECT-AGENT.md) |
| 函数调用 | 模型 API、自建 Agent 框架 | `mindmesh tools` 或 `mindmesh.tooling` |
| 框架适配器 | OpenAI Agents SDK、LangChain | `mindmesh.adapters` |
| Python SDK | Python 应用内嵌 | `MindMesh.local()` |
| 本地 HTTP | 本机进程间调用 | `mindmesh serve` |

### 安装

使用 Python 3.10 及以上版本和 Git，在 Agent 运行的机器上选择新的目录，检查源码后按上方命令安装。已有数据库先确认路径，再运行 `doctor`。首次创建才运行 `init`。MCP 额外安装 `.[mcp]`。Windows 使用虚拟环境里的 `python.exe` 和 `mindmesh.exe`。宿主没有继承终端 PATH 时，请配置可执行文件的绝对路径。

### CLI 与 Skill

上方命令演示保存已确认偏好、检索上下文和恢复任务。更新键值前读取版本并传入 `--expected-version`。不确定的信息先用 `suggest` 排队，向用户展示后再用 `review ID accept --confirm` 或 `dismiss --confirm`。`forget` 保留历史。`observe` 需要宿主从可信事件元数据提供原始会话和轮次 ID，只有明确识别为真人的事件才会进入待确认队列。

Skill 安装命令支持 Codex、Claude Code、Cursor、Gemini CLI、OpenClaw 和 Hermes。用 `--scope project --project-root 路径` 安装到项目，Hermes 可用 `--directory` 指定目录。`--dry-run` 预览路径，`--replace` 仅在检查已有文件后使用。安装的 Skill 提供工作流程，宿主仍需能调用 CLI 或已配置的 MCP 工具。

### MCP、函数调用和服务

MCP 配置见[宿主接入指南](CONNECT-AGENT.md)。Registry/MCPB 入口 (`mindmesh-agent-memory`) 默认使用 `~/.mindmesh/memory.sqlite3`，CLI 记忆命令默认使用 `~/.mindmesh/personal.sqlite3`；二者默认命名空间和 Agent ID 都是 `personal`。CLI 的三个 `MINDMESH_*` 环境变量不会配置 Registry/MCPB 入口，后者通过 `--db`、`--namespace`、`--agent-id` 参数选择档案。已有库应显式选择而不是重新初始化；可用上方 `context` 命令只读检查。数据库不存在时退出码为 2；成功返回 `missing_keys` 则表示当前档案未找到对应键。先核对数据库路径和两个档案标识，不要为检索成功而合并或共享原本隔离的档案。

自建 Agent 可用 `tools list` 导出模型函数定义，或用 Python 的 `definitions` 和 `invoke_tool` 接入。默认仅列只读工具。写入须由宿主独立取得授权后开启。审核和清除使用 CLI 或 MCP 的显式确认流程。Python SDK 使用 `MindMesh.local`。HTTP 服务默认监听本机回环地址，服务本身没有鉴权，请勿直接暴露到公网。

OpenAI Agents SDK 和 LangChain 可安装对应扩展，使用上方的 `openai_agents_tools` 或 `langchain_tools`。默认仅提供读取工具。需要写入时，由宿主提供 `authorize_write` 回调，取得真实授权后才返回 `True`。OpenAI Agents 的写入工具还会请求 SDK 原生审批。JavaScript 和 TypeScript 可参考 [Node CLI 示例](../examples/node_cli.mjs)或调用本地 HTTP。
