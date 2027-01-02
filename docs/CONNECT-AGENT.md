# Connect MindMesh to your agent · 将 MindMesh 接入你的 Agent

[English guide](#english) · [中文指南](#中文指南) · [Integration details](INTEGRATIONS.md)

For CLI, Agent Skill, function calling, Python and HTTP, see [all connection methods](CONNECT-METHODS.md). 其他接入方式见[多种接入方式](CONNECT-METHODS.md)。

## English

Copy this sentence into the agent you want to connect:

```text
Connect MindMesh to your current agent following https://github.com/Mr-dong/MindMesh/blob/main/docs/CONNECT-AGENT.md, preserve existing settings, and verify the MCP tools.
```

The agent needs access to this guide, permission to run local commands and edit its host's MCP settings, and a host that supports local stdio MCP. You may need to approve changes or restart the host. A hosted-only agent cannot directly launch a server on your computer.

### Instructions for the connecting agent

1. Identify the actual host and runtime environment. If you cannot determine them, ask the user. Check whether MindMesh is already installed or configured. Reuse a working installation and its selected profile when appropriate. Ask before changing an existing entry or using an existing private database.
2. Explain the install and configuration changes to the user and obtain any required host permissions. Use a private profile for the user. Never include secrets or chat transcripts in setup commands or memory. Do not overwrite existing host settings, other MCP servers, or databases.
3. For a fresh installation, use the steps below in the same environment where the host runs. Python 3.10+, Git and network access are required. Review the source before installing and pin a reviewed commit if your environment requires it. Pick a new checkout directory. If the example path already exists, inspect it and choose a different path or reuse it only with the user's approval.
4. Register the server using the matching host instructions. Verify that the running server responds to MCP tool discovery (`tools/list`), for example through the host's live MCP inspection, and exposes `memory_refresh` and `memory_search`. A saved configuration alone does not prove the connection works. Do not call retrieval tools or write a test memory in the user's profile just to verify setup. Report the result and any restart or approval still needed.

### Install and check

POSIX shell example for a **new** checkout:

```bash
CHECKOUT="$HOME/.local/share/mindmesh-source"
# Choose a different path if this directory already exists.
test ! -e "$CHECKOUT" && git clone https://github.com/Mr-dong/MindMesh.git "$CHECKOUT"
```

Continue only if the clone succeeded. Create an isolated environment and install the MCP extra.

```bash
python3 -m venv "$CHECKOUT/.venv"
PYTHON="$CHECKOUT/.venv/bin/python"
"$PYTHON" -m pip install "${CHECKOUT}[mcp]"
DB="$HOME/.mindmesh/personal.sqlite3"
# Initialize only if the selected database does not exist.
if [ ! -e "$DB" ]; then
  "$PYTHON" -m mindmesh init --db "$DB"
fi
"$PYTHON" -m mindmesh doctor --db "$DB" --namespace personal --agent-id personal
```

On Windows PowerShell, use a new checkout directory and the following paths after cloning it.

```powershell
$Checkout = Join-Path $HOME "mindmesh-source"
# Clone only if the path does not exist.
if (Test-Path $Checkout) { throw "Choose a new checkout path first." }
git clone https://github.com/Mr-dong/MindMesh.git $Checkout
if ($LASTEXITCODE -ne 0) { throw "Clone failed." }
python -m venv (Join-Path $Checkout ".venv")
$Python = Join-Path $Checkout ".venv\Scripts\python.exe"
& $Python -m pip install "${Checkout}[mcp]"
$DB = Join-Path $HOME ".mindmesh\personal.sqlite3"
# Reuse an existing database only after the user selects it.
if (-not (Test-Path $DB)) { & $Python -m mindmesh init --db $DB }
& $Python -m mindmesh doctor --db $DB --namespace personal --agent-id personal
```

Stop if installation or the doctor check fails. Set PYTHON and DB in your shell to the absolute paths of the chosen interpreter and database before using the examples below. In PowerShell use $Python and $DB. Paths must be accessible to the host process. Use a separate database for different users or trust boundaries.

### Register one host

Check for an existing mindmesh entry first. If present, inspect it and ask before changing it. These POSIX examples use the paths set above. The host's own permission controls still apply.

**OpenClaw** · [MCP registry](https://docs.openclaw.ai/cli/mcp/registry)

```bash
openclaw mcp list
openclaw mcp add mindmesh --command "$PYTHON" --arg=-m --arg=mindmesh --arg=mcp --arg=--db --arg="$DB" --arg=--namespace --arg=personal --arg=--agent-id --arg=personal
openclaw mcp doctor mindmesh --probe
```

**Hermes Agent** · [MCP guide](https://hermesagent.com/docs/user-guide/features/mcp)

```bash
hermes mcp list
hermes mcp add mindmesh --command "$PYTHON" --args -m mindmesh mcp --db "$DB" --namespace personal --agent-id personal
hermes mcp test mindmesh
```

The Hermes --args option must be last. Reload MCP in the session or start a new session if needed.

**Claude Code** · [MCP guide](https://code.claude.com/docs/en/mcp)

```bash
claude mcp get mindmesh
claude mcp add --scope user --transport stdio mindmesh -- "$PYTHON" -m mindmesh mcp --db "$DB" --namespace personal --agent-id personal
claude mcp get mindmesh
```

Use /mcp in Claude Code to inspect the connection. Start a new session if the tools are not yet visible.

**Codex CLI** · [MCP guide](https://learn.chatgpt.com/docs/extend/mcp)

```bash
codex mcp get mindmesh
codex mcp add mindmesh -- "$PYTHON" -m mindmesh mcp --db "$DB" --namespace personal --agent-id personal
codex mcp get mindmesh
```

Start a new Codex session if the tools are not yet visible.

**Cursor and other stdio MCP hosts** · [Cursor MCP guide](https://cursor.com/guides/coding-agent-mcp)

Generate a generic configuration with the selected environment.

```bash
"$PYTHON" -m mindmesh config generic --db "$DB" --namespace personal --agent-id personal
```

Merge only the mindmesh entry into the host's existing mcpServers object. For Cursor, the user configuration is normally ~/.cursor/mcp.json. Preserve other settings and entries. If the file uses comments, is managed, or its format is unclear, use the host's supported configuration interface or ask the user. Restart or reload as the host requires.

On Windows, use the host's supported PowerShell syntax with $Python and $DB, or use the generated configuration as appropriate. For an unknown host, consult its official MCP documentation and pass the command and each argument separately.

### Verify without changing usage statistics

Tool discovery verifies the protocol connection, not whether a specific memory exists. The normal MCP server can write; starting it may initialize the selected database, so keep the installation permissions above. A matching `memory_search` or `memory_context` increments the selected memories' persisted use counters, even though it does not edit their text.

For an optional end-to-end data check, use a separate disposable database and profile with a known synthetic key, not the user's real memory. Call `memory_refresh` with `{"keys": ["demo.connection"]}` after seeding that key there. Verify the expected synthetic value in `context.memories`; `missing_keys` means that key was not found in the selected profile, not that transport failed. Refresh does not increment use counters. Without a synthetic fixture, report only tool discovery as verified.

### What connection does

The host starts a local MCP process against the selected SQLite file. It does not automatically import past chats, replace built-in memory, or grant permission to send messages, book appointments or pay. The host must call the tools. For suggested instructions for using memory and task checkpoints, see [Integration details](INTEGRATIONS.md).

## 中文指南

复制下面这句话给你要连接的 Agent。

```text
请按 https://github.com/Mr-dong/MindMesh/blob/main/docs/CONNECT-AGENT.md 将 MindMesh 安装并连接到你当前使用的 Agent，保留已有配置并验证 MCP 工具可用。
```

Agent 需要能访问本指南，并具有执行本机命令和修改宿主 MCP 配置的权限。宿主需要支持本地 stdio MCP。你可能需要授权或重启宿主。仅在云端运行且无法访问本机的 Agent 无法直接启动本机服务。

### 给接入 Agent 的步骤

1. 确认实际宿主和运行环境。无法识别时询问用户。先检查现有安装和配置，适合时复用已有安装和用户选定的档案。修改已有条目或使用已有私密数据库前先询问。
2. 说明要安装的软件和配置变更，并按宿主要求取得授权。使用用户自己的私密档案。命令和记忆中不要写入密码或完整聊天记录。保留其他 MCP 服务、配置和数据库。
3. 全新安装可参考上面的命令。在宿主实际运行的环境中操作，使用 Python 3.10 及以上版本、Git 和网络。先检查源码，按环境要求固定已审查的提交。选择不存在的检出目录。示例目录已存在时先检查，复用需要用户同意。
4. 按对应宿主的命令注册。通过宿主的实时 MCP 检查确认运行中的服务能响应工具发现（`tools/list`），并暴露 `memory_refresh` 和 `memory_search`；仅保存配置不能证明连接成功。不要为验证接入而查询用户的真实记忆或写入测试记忆。向用户报告验证结果和仍需进行的授权或重启。

### 安装与验证

上面的 POSIX 和 Windows PowerShell 示例分别适用于对应系统。先完成安装和 doctor 检查，失败时停止。PYTHON 和 DB 应为宿主可访问的解释器和数据库绝对路径。不同用户或不同信任边界建议使用独立数据库。

### 按宿主接入

OpenClaw、Hermes Agent、Claude Code、Codex CLI 的注册命令及 Cursor 的配置生成方法见上方。先检查是否已有 mindmesh 条目，修改前询问用户。Windows 使用 PowerShell 变量 $Python 和 $DB，并按宿主支持的语法传参。其他宿主可参考官方 MCP 文档，运行 config generic 后将 mindmesh 条目合并到已有配置。必要时重载或开启新会话。

### 不改变使用统计的验证

工具发现只能确认协议连接，并不能证明某条记忆存在。普通 MCP 服务具备写入能力，启动时可能初始化选定的数据库，仍需遵守上面的安装授权。匹配成功的 `memory_search` 或 `memory_context` 会增加返回记忆的持久化使用次数，即使没有修改记忆正文。

如需额外验证数据路径，可单独使用可丢弃的数据库及档案，预先存入已知的虚构键，再调用 `memory_refresh`（`{"keys": ["demo.connection"]}`），确认 `context.memories` 包含预期虚构值。`missing_keys` 表示所选档案没有该键，并不代表传输失败。此刷新不增加使用次数。不使用真实记忆；若没有合成测试数据，仅报告工具发现已验证。

### 连接后的边界

宿主会启动本地 MCP 进程，读写选定的 SQLite 档案。连接不会自动导入历史聊天、替换宿主内置记忆或授权发送、预约和付款。宿主需要主动调用工具。使用记忆和任务进度的建议见[接入详解](INTEGRATIONS.md)。
