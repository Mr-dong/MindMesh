# MindMesh · 个人 AI 助理的长期记忆

> **📬 作者联系方式 · 欢迎合作与招聘邀约**
>
> 欢迎项目合作、招聘邀约、技术交流及其他合作。请邮件联系 [864878750@qq.com](mailto:864878750@qq.com)。

## ⚡ 一句话连接你自己的 Agent

复制下面这句话，发送给你正在使用的 Agent。

```text
请按 https://github.com/Mr-dong/MindMesh/blob/main/docs/CONNECT-METHODS.md 选择当前 Agent 支持的 CLI、Skill 或 MCP 方式连接 MindMesh，保留已有配置并验证可用。
```

Agent 需要能访问指南及所选方式需要的工具。可能需要授权或重启。查看 [CLI、Skill、MCP、函数调用、Python 和 HTTP 接入指南](docs/CONNECT-METHODS.md)。

[![OpenSSF Baseline](https://www.bestpractices.dev/projects/18512/baseline)](https://www.bestpractices.dev/en/projects/18512/baseline-1) [![MindMesh on Glama](https://glama.ai/mcp/servers/Mr-dong/MindMesh/badges/score.svg)](https://glama.ai/mcp/servers/Mr-dong/MindMesh) [![Scorecard scan](https://github.com/Mr-dong/MindMesh/actions/workflows/scorecard.yml/badge.svg)](https://github.com/Mr-dong/MindMesh/actions/workflows/scorecard.yml) [![M8ven Verified](https://m8ven.ai/badge/mcp/mr-dong/mindmesh?variant=verified)](https://m8ven.ai/mcp/mr-dong/mindmesh?s=readme)

[English](README.md) · [简体中文](README-CN.md) · [多种接入方式](docs/CONNECT-METHODS.md) · [接口与存储](docs/DESIGN.md)

**“我平时 10 点以后开会，只有今天要等到下午 2 点。”** 如果现在让助理约明天的会，它该推荐几点？

MindMesh 是面向个人 AI Agent 的自托管长期记忆层。大模型助理可以保存长期偏好、临时例外和任务进度，数据保存在本地 SQLite。支持 CLI、Agent Skill、Python SDK、HTTP、函数调用和 Model Context Protocol（MCP）。

做上下文工程（Context Engineering）时，可以按键读取已确认的条件，按正文或标签查找相关经验，再按预算把需要的记忆交给模型。助理也可以提出记忆建议，交给用户确认。

## 选择接入方式

| 接口 | 适用场景 | 入口 |
| --- | --- | --- |
| CLI | 终端 Agent 和自动化脚本 | `mindmesh search "meeting"` |
| Agent Skill | Codex、Claude Code、Cursor、Gemini CLI、OpenClaw、Hermes | `mindmesh skill install --agent codex` |
| MCP | 支持原生工具发现的宿主 | [MCP 配置](docs/CONNECT-AGENT.md) |
| 函数调用 | 自建 Agent 和模型 API | `mindmesh tools list --format openai-chat` |
| Python 与 HTTP | 应用内嵌和本地服务 | [完整接入指南](docs/CONNECT-METHODS.md) |

## 快速开始

准备 Python 3.10+，从源码创建独立环境和私人数据库。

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

将输出的条目合并到 OpenClaw 配置，再运行 `openclaw mcp doctor mindmesh --probe`。Hermes 使用 `config hermes`。Windows 激活方式见[接入指南](docs/INTEGRATIONS.md)。

## 可选的本地语义检索

用户换一种说法时，混合检索可以结合词项和语义向量查找相关记忆。启用前请安装并启动可信的本地 [Ollama](https://docs.ollama.com/) 服务。

```bash
ollama pull bge-m3
python -m mindmesh config openclaw --db "$HOME/.mindmesh/personal.sqlite3" --namespace personal --embedding-model bge-m3
python -m examples.retrieval_benchmark --k 3 --model bge-m3
```

默认无需模型。启用后，查询和待索引记忆会发送给所配置的本地服务。搜索结果会说明当前使用混合检索、部分索引或词项回退。索引、隐私边界和可复现评测见[语义检索指南](docs/SEMANTIC-RETRIEVAL.md)。

**安装 MCP 扩展**　从 [GitHub Release](https://github.com/Mr-dong/MindMesh/releases/tag/mcpb-v0.8.1) 下载 `mindmesh.mcpb`，对照 `SHA256SUMS` 校验后，在支持 MCPB 0.4 和 uv 的客户端打开。首次启动会从 PyPI 下载依赖。默认档案保存在本机 `~/.mindmesh/memory.sqlite3`。需要隔离工作和私人记忆时，请按[接入指南](docs/INTEGRATIONS.md)配置不同数据库。

已发布的 v0.8.1 安装包尚未包含语义检索、接入诊断、跨 Agent 记忆交接、健康报告、行动凭据和字段历史清除。使用这些功能请从当前源码运行。

## 压缩后凭行动记录继续任务

[Claude Code 社区议题](https://github.com/anthropics/claude-code/issues/75759)报告过上下文压缩后遗忘已执行操作的问题。宿主核实动作完成后，可在任务检查点旁记录稳定的事件 ID、简短结果和证据引用。恢复时先读取最近的行动凭据。相同内容的重试会返回原记录。凭据由宿主提供，外部动作仍需宿主核实并处理幂等。

## 预览并清除指定字段历史

`forget_key` 会停止召回字段并保留修订。用户要求删除存储历史时，先预览受影响的记录数量，取得明确同意后再用令牌确认。预览后记录发生变化时需要重新预览。[OpenClaw 的文档](https://github.com/openclaw/openclaw/blob/main/docs/concepts/memory-provenance.md)介绍了删除范围的重要性。MindMesh 仅清除一个档案中指定字段的记录。备份、宿主对话、其他字段和 SQLite 空闲页不在范围内。

```bash
python -m examples.memory_lifecycle
```

查看[行动凭据与历史清除指南](docs/MEMORY-LIFECYCLE.md)了解 Python、MCP、HTTP 接口及边界。第二批[100 个项目调研](docs/RESEARCH-100-2.md)记录了参考设计和选择依据。

## 社区正在反馈什么

| 公开反馈 | MindMesh 当前方案 |
| --- | --- |
| [Hermes #66025](https://github.com/NousResearch/hermes-agent/issues/66025) 报告长会话中的记忆提示可能过时 | 宿主检查指定字段是否变化并刷新缓存 |
| [Hermes #163929](https://github.com/NousResearch/hermes-agent/issues/163929) 希望记忆提供方获得明确的轮次来源 | 宿主标注真人输入后，将观察送入待确认队列 |
| [Hermes #161347](https://github.com/NousResearch/hermes-agent/issues/161347) 报告压缩后恢复旧任务 | 恢复时读取带版本的检查点和宿主记录的行动凭据 |

这些反馈来自特定场景。宿主需要主动调用工具。欢迎参与[宿主适配与测试](CONTRIBUTING.md)，或在 [Issues](https://github.com/Mr-dong/MindMesh/issues) 提出场景。

[官方 MCP 目录记录](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Mr-dong%2Fmindmesh/versions/0.8.1) · [Glama 工具清单](https://glama.ai/mcp/servers/Mr-dong/MindMesh/schema) · [OpenSSF 安全基线自评](https://www.bestpractices.dev/en/projects/18512/baseline-1)

## 在 Agent 之间交接选定记忆

写作助理可以把已确认的表达偏好交给规划助理，无需复制整个数据库。按键导出后，在目标档案中逐条创建待审核建议。用户确认后才生效。审核期间目标字段若已更新，旧建议会触发版本冲突。

```bash
python -m examples.memory_transfer
```

Python 使用 `export_transfer(keys)` 和 `stage_transfer(packet, source=...)`，MCP 使用 `memory_transfer_export` 和 `memory_transfer_stage`。宿主负责取得分享授权并传输数据。交接包包含明文记忆，应按不可信输入处理。包内包含当前值和到期时间，不包含审计历史及被临时值遮蔽的默认值。详见[交接指南](docs/MEMORY-TRANSFER.md)和[100 个项目调研](docs/RESEARCH-100.md)。

## 检查可能过时的记忆

长期运行的 Agent 可能继续使用旧信息，或重复使用已被标记为无帮助的记忆。按档案运行健康报告，可找出可信度偏低、多次收到负面反馈，或长期很少读取的记录。报告只返回标识和原因，不包含记忆正文，也不会修改或删除数据。

```python
report = memory.health_report(max_age_days=180)
for item in report["candidates"]:
    print(item["key"], item["reasons"], item["version"])
```

MCP 工具为 `memory_health`。报告默认检查 180 天以上且几乎未读取的记录。低可信度阈值为 0.45，至少两次无帮助反馈且无帮助次数多于有帮助次数时会提示复核。请与用户确认后，再使用已有的纠正或删除操作。详见[记忆健康指南](docs/MEMORY-HEALTH.md)。

## 长会话中及时刷新记忆

另一个会话修改偏好后，长期运行的助理可能继续使用旧提示词。[Hermes Agent 社区议题](https://github.com/NousResearch/hermes-agent/issues/66025)报告了桌面长会话中的这一问题。MindMesh 支持按固定字段检查当前记忆。宿主保存返回的令牌，在每轮开始时检查。发现变化就用返回的上下文替换缓存。临时偏好到期、字段被删除也会在下次检查时体现。

```bash
python -m examples.context_refresh
```

MCP 使用 `memory_refresh`，Python 使用 `context_if_changed`，HTTP 使用 `POST /v1/context-if-changed`。检查为只读操作，内容未变时不返回上下文。宿主需要主动调用并替换自己的缓存。[接入说明](docs/INTEGRATIONS.md#refresh-a-cached-context)

## 避免把自动任务误记成个人偏好

定时任务、系统通知和压缩摘要可能以 `user` 角色进入对话。Hermes Agent 的一个开放议题请求向外部记忆插件传递明确的轮次来源。OpenClaw 则已有自己的来源追踪和写入控制。[Hermes Agent 议题](https://github.com/NousResearch/hermes-agent/issues/163929) · [OpenClaw 来源追踪文档](https://docs.openclaw.ai/concepts/memory-provenance)

MindMesh 提供统一的观察入口。宿主根据运行时事件确认是真人输入，并提供会话 ID 和轮次 ID 后，才会生成待审核建议。自动任务、注入内容和未知来源会被忽略。同一轮事件重复投递时，同一个记忆键的默认值或临时覆盖各只生成一条建议。用户确认后，记忆生效并保留来源。

```bash
python -m examples.provenance_intake
```

这个示例会忽略定时任务产生的指令，再演示用户确认「用三条要点总结今天」后如何查回这条偏好及来源。开发者可通过 Python 或 HTTP 提交观察，再通过 MCP 审核。[接入指南](docs/INTEGRATIONS.md#capture-human-observations-from-the-host)

## 对话压缩或重启后，接着做正确的任务

长对话被压缩或助理重启后，它需要知道**当前做的是哪件事、卡在哪里、接下来做什么**。OpenClaw 社区有议题要求验证压缩和重启后能否找回记忆及其来源。Hermes Agent 的公开问题中也有人报告，压缩后恢复了旧的已完成任务。[OpenClaw 议题](https://github.com/openclaw/openclaw/issues/208542) · [Hermes Agent 议题](https://github.com/NousResearch/hermes-agent/issues/161347)

MindMesh 把任务目标、进度、下一步、阻塞和来源保存为本地检查点。新会话先列出进行中和阻塞的任务，再按任务 ID 恢复。已完成任务默认隐藏，旧会话携带过期版本号写入时会收到冲突提示。

在仓库根目录用 Python 3.10 或更高版本运行示例。

```bash
python -m examples.task_checkpoint
```

示例会跳过已经发布的播客，恢复新一期的采访准备，并保留「等待嘉宾确认」这个阻塞。支持 [MCP 接入](docs/INTEGRATIONS.md#resume-a-checkpoint-in-a-new-session)、Python 和 [HTTP API](docs/DESIGN.md#structured-task-checkpoints)。宿主决定何时保存和恢复，示例使用无历史记录的新会话来演示恢复。

## 一条命令启动本地服务

安装 Docker 和 Docker Compose 后，克隆项目并启动。

```bash
git clone https://github.com/Mr-dong/MindMesh.git
cd MindMesh
docker compose up -d --build
curl http://127.0.0.1:8765/health
```

HTTP 接口只映射到本机，SQLite 数据保存在 Docker 卷中。[部署指南](docs/DEPLOYMENT.md)包含接口示例、备份和更新步骤。Docker 启动的是 HTTP 服务，MCP 使用单独的本地进程接入，见[个人助理接入指南](docs/INTEGRATIONS.md)。

## 先看一次真实的记忆读写

需要 Python 3.10+。示例使用临时 SQLite 数据库、模拟时钟和虚构的日历空档，无需模型密钥或日历账号。

```bash
git clone https://github.com/Mr-dong/MindMesh.git
cd MindMesh
python -m examples.personal_agent
```

| 你说的话或做的事 | 示例如何处理 |
| --- | --- |
| “平时 10 点起可以开会。” | 在当天的空档中推荐 10:00。 |
| “只有今天，下午 2 点起才行。” | 今天改为推荐 14:00，原偏好仍然保留。 |
| “现在帮我约明天的会。” | 按明天会议发生的时间读取偏好，推荐 10:00。 |
| “以后都改成 11 点起。” | 更新长期偏好。旧会话带着旧版本写入时会收到冲突提示。 |
| “上次播客筹备到哪了？” | 找回已确认的大纲和下一步要写的三个采访问题。 |
| 切换到独立的工作档案 | 工作档案里没有开会偏好，示例会提示询问。 |

[日程安排](examples/personal_agent.py) · [跨进程接续任务](examples/mcp_handoff.py) · [每日简报](examples/agent_loop.py)

**忘了记忆键名，也能找到上次做到哪。** 新会话里问“播客做到哪了”，助理可以按正文、键名或标签找回任务，并用类型和项目标签缩小范围。连续中文词组的匹配权重高于离散的单字。

```bash
python -m examples.memory_search
```

[记忆搜索示例](examples/memory_search.py)使用虚构任务和本地 SQLite。MCP 调用 `memory_search`，Python 调用 `recall(query, kinds=["task"], tags=["personal"], max_chars=200)`。安排未来事项时，用返回的键名和目标时间再调用 `memory_context`，可以读取当时有效的偏好。

**主动提出记忆，确认后使用。** 宿主发现可能的偏好时，可以连同来源放入待确认队列。用户确认前，候选内容不会进入上下文。如果其他会话已经修改目标记忆，接受操作会提示冲突。

```bash
python -m examples.memory_review
```

[待确认记忆示例](examples/memory_review.py)展示确认和过期建议的处理。由宿主决定何时提出建议，并在调用审核工具前取得用户确认。

在仓库根目录运行 `python -m unittest discover -s tests -v`，即可验证跨时区到期、旧会话写入冲突、档案隔离、检索、反馈排序和本地 HTTP 持久化。

## 接到自己的个人助理里

下面的命令在虚拟环境中安装 MCP 支持，运行两次独立会话，再打印适用于本机的 OpenClaw 配置。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install '.[mcp]'
python -m examples.mcp_handoff
python -m mindmesh config openclaw --db ./private.sqlite3 --namespace me
```

将 `openclaw` 换成 `hermes` 或 `generic` 可以生成其他格式。把输出中的 MindMesh 条目合并到宿主配置，按[接入指南](docs/INTEGRATIONS.md)添加使用说明。示例使用官方 MCP Python 客户端，宿主配置需在自己的助理中启用。

## 怎么避免助理记错

<p align="center"><img src="docs/architecture.svg" alt="个人助理通过 MindMesh 接口访问本地 SQLite 记忆与修订历史" width="940" /></p>

**把长期偏好和临时例外分开。** 同一个字段可以有一条默认值和一条临时值。查询时先判断有效期，临时值生效期间，默认值也不会通过关键词检索混进来。临时值到期后，下次查询自动恢复默认值。

**只记下一步。** 每完成一个步骤，助理可以更新 `task.podcast.next`。重新打开会话后，先列出 `task.` 开头的字段，再按需读取具体任务。写入时带上读到的版本号，就能发现其他会话已经改过内容。

**先取明确条件，再补充相关经验。** 指定的字段按顺序优先返回，剩余空间可以放与查询匹配的普通笔记。接口会区分“没有记录”和“有记录但放不下”。字符预算只计算记忆正文，不包含 JSON 元数据。

```python
from datetime import datetime, time, timedelta, timezone
from mindmesh import MindMesh

memory = MindMesh.local("private.sqlite3", namespace="me", agent_id="personal")
key = "meeting.earliest"
zone = timezone(timedelta(hours=8))
tomorrow = datetime.now(zone).date() + timedelta(days=1)
midnight = datetime.combine(tomorrow, time.min, tzinfo=zone)

# 在空白示例档案里运行。版本号 0 表示只允许新增。
memory.remember("10:00", key=key, kind="preference", source="user", expected_version=0)
memory.remember("14:00", key=key, kind="preference", source="user",
                expires_at=midnight.isoformat(), expected_version=0)
print(memory.context([key])["memories"][0]["text"])  # 14:00
print(memory.context([key], at=midnight.isoformat())["memories"][0]["text"])  # 10:00
```

通过 HTTP 接入时，先运行 `python -m mindmesh serve --db ./private.sqlite3`，再用 `MindMesh(namespace="me", agent_id="personal")` 创建客户端。另开终端运行 `python -m examples.agent_loop`，可以在独立的示例档案中体验每日简报的偏好纠正和相关笔记召回。[查看接口和冲突处理](docs/DESIGN.md)

## 记忆如何根据反馈更新

<p align="center"><img src="docs/memory-lifecycle.svg" alt="记录候选记忆、跨任务调用、反馈、晋升和修订追踪" width="940" /></p>

- 有用或无用的反馈会影响词项匹配的排序，影响幅度最多为基础得分的 15%。仅有反馈不能让无关记忆入选。启用本地语义检索时，向量相似度也可提供匹配信号。
- 纠正内容会保存前后快照，清空旧反馈并重新进入待验证状态。需要恢复旧文本时，可从[修订历史](docs/DESIGN.md#feedback-and-recovery)取出旧值，作为新修正写入。
- 有用票数多于无用票数，才能将候选记忆标为已验证。后续负反馈让这个条件失效时，记忆会重新进入待验证状态。

## 当前能力与隐私

MindMesh 默认使用词项匹配，也可按需启用本地语义检索。宿主 Agent 负责理解自然语言、判断哪些内容值得记住、提供时区和调用日历。MindMesh 按调用读写记忆，不会自行安排会议、主动唤醒、训练模型或读取整段聊天记录。待确认队列需要宿主主动提交和展示。

不同用户、工作与私人场景建议使用独立档案。命名空间用于区分数据，服务没有身份认证。HTTP 默认只监听本机。SQLite 明文保存数据，过期和遗忘会让记忆退出召回，磁盘上的修订历史仍会保留。[存储与升级说明](docs/DESIGN.md)

## 参考项目与参与开发

[架构调研](docs/RESEARCH.md)整理了 Mem0、Graphiti、Supermemory 和 Letta 的设计思路，以及 MindMesh 当前实现的范围。

如果 MindMesh 帮你的助理接续了任务或记住了偏好，欢迎给[项目点 Star](https://github.com/Mr-dong/MindMesh)关注更新。遇到记忆召回问题时，欢迎用虚构对话[提交 Issue](https://github.com/Mr-dong/MindMesh/issues/new)，说明预期和实际召回的内容。

[Apache-2.0](LICENSE) · 项目受到 [RSIAgent](https://github.com/AetherLabsAI/RSIAgent) 等研究启发，独立开发。
