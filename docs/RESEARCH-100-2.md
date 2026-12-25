# 第二批 100 个项目调研

本次于 2026-12-25 UTC 读取 GitHub 仓库元数据和 README，按十个方向筛选。清单与[第一批 100 个项目](RESEARCH-100.md)按仓库名及可解析的重定向去重。星数为读取时的 GitHub 快照，会随时间变化。选择兼顾社区采用度和与个人 Agent 的技术相关性，部分专项 SDK、研究数据集的星数较低。这里没有声称它们是 GitHub 全站按星数排序的前 100 名。

调研使用 GitHub 主题搜索、项目介绍和 README 中的相关章节。较长 README 仅取前 45,000 字符。表格中的建议是我们对 MindMesh 设计的启发。它们不代表对各项目全部源码、性能或安全性的审计。

## 热门 Agent 的实际反馈

| 公开证据 | 观察 | 本次处理 |
| --- | --- | --- |
| [Claude Code #75759](https://github.com/anthropics/claude-code/issues/75759) | 历史反馈指出压缩后可能忘记已执行的动作。该议题已关闭，不能据此判断最新版本仍有故障。 | 新增任务行动凭据，稳定事件 ID 支持重复提交，恢复时可分页读取。宿主仍需核实外部状态。 |
| [Hermes Agent #76883](https://github.com/NousResearch/hermes-agent/issues/76883) 和 [#35186](https://github.com/NousResearch/hermes-agent/issues/35186) | 历史反馈提出删除与归档语义不清的问题。两个议题均已关闭，具体行为以其当前版本为准。 | 区分保留历史的遗忘与需预览确认的字段历史清除。清除不提供恢复功能。 |
| [OpenClaw 来源与删除文档](https://github.com/openclaw/openclaw/blob/main/docs/concepts/memory-provenance.md) | 文档明确区分可追踪来源的清理、原始对话和外部副本的保留。 | 清楚列出清除范围，保留防止版本复用的字段名和版本下限。按来源跨字段清除尚未实现。 |
| [Hermes Agent #163929](https://github.com/NousResearch/hermes-agent/issues/163929) | 开放议题希望给外部记忆提供明确的轮次来源。 | 已有观察入口要求宿主标注来源；实际识别依赖宿主。 |
| [Hermes Agent #66025](https://github.com/NousResearch/hermes-agent/issues/66025) | 开放议题报告长会话中的记忆提示可能过时。 | 已有按字段检查变更的接口，宿主需要每轮刷新缓存。 |
| [Hermes Agent #161347](https://github.com/NousResearch/hermes-agent/issues/161347) 和 [OpenClaw #208542](https://github.com/openclaw/openclaw/issues/208542) | 开放议题涉及压缩后恢复过时任务或连续性验证。 | 检查点保存当前状态，新增行动凭据补充已完成的动作。不会自动执行或验证外部操作。 |

议题状态为本次读取时的快照。社区反馈说明特定场景的需求，不能推导所有部署均存在相同故障。

## 可继续贡献的方向

- 来源关联的跨键清除和重新摄入控制。当前清除仅覆盖一个档案的精确字段。
- 自动识别并验证外部动作结果。当前凭据由宿主提交，不能保证外部操作恰好一次。
- 更完整的主流宿主事件适配与端到端评测。当前来源和刷新时机由宿主提供。
- 多设备同步和带身份验证的服务部署。当前 SQLite 以本地单机使用为主，HTTP 服务没有内置身份认证。

## 项目清单

每条链接指向对应项目 README。参考点是可借鉴的设计方向，不表示 MindMesh 已实现该项目的全部能力。

### 记忆存储与用户档案

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [MemoriLabs/Memori](https://github.com/MemoriLabs/Memori#readme) | 18,966 | 将工具执行中的知识纳入记忆，提示记录行动结果 |
| [EverMind-AI/EverOS](https://github.com/EverMind-AI/EverOS#readme) | 14,165 | 跨不同编码助理共享本地 Markdown，便于人工检查 |
| [MemTensor/MemOS](https://github.com/MemTensor/MemOS#readme) | 12,701 | 将持久记忆和混合检索组合，关注写入与召回链路 |
| [memodb-io/memobase](https://github.com/memodb-io/memobase#readme) | 2,985 | 以用户档案组织长期信息，提示按人隔离 |
| [MemMachine/MemMachine](https://github.com/MemMachine/MemMachine#readme) | 3,099 | 独立记忆层支持不同 Agent 集成，关注适配边界 |
| [TencentCloud/TencentDB-Agent-Memory](https://github.com/TencentCloud/TencentDB-Agent-Memory#readme) | 31,657 | 通过服务与代理分层部署，关注自托管运维 |
| [moorcheh-ai/memanto](https://github.com/moorcheh-ai/memanto#readme) | 2,539 | 将矛盾处理和过期退休纳入记忆生命周期 |
| [langchain-ai/langmem](https://github.com/langchain-ai/langmem#readme) | 1,830 | 提供提取原语与 LangGraph 存储集成，关注框架边界 |
| [doobidoo/mcp-memory-service](https://github.com/doobidoo/mcp-memory-service#readme) | 2,235 | 用 MCP 和 REST 共享记忆，关注服务契约 |
| [tigerless-labs/agent-memory](https://github.com/tigerless-labs/agent-memory#readme) | 2,880 | 以 Markdown 为事实来源并分层读取，关注可审查性 |

### 个人助理

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [khoj-ai/khoj](https://github.com/khoj-ai/khoj#readme) | 38,536 | 连接个人文档和网络搜索，关注来源可追踪 |
| [lobehub/lobehub](https://github.com/lobehub/lobehub#readme) | 86,905 | 多 Agent 聊天工作区，关注个人设置迁移 |
| [LibreChat-AI/LibreChat](https://github.com/LibreChat-AI/LibreChat#readme) | 48,576 | 统一多个模型与工具入口，关注跨模型偏好 |
| [leon-ai/leon](https://github.com/leon-ai/leon#readme) | 17,796 | 个人助理的本地运行方式，关注部署门槛 |
| [zhayujie/CowAgent](https://github.com/zhayujie/CowAgent#readme) | 48,493 | 任务、工具和技能编排，关注跨任务状态 |
| [RedPlanetHQ/core](https://github.com/RedPlanetHQ/core#readme) | 2,044 | 个人 AI 工作区，关注记忆与工作入口衔接 |
| [Mirix-AI/MIRIX](https://github.com/Mirix-AI/MIRIX#readme) | 3,537 | 结合屏幕活动与多 Agent 记忆，关注隐私边界 |
| [felinics/Memoh](https://github.com/felinics/Memoh#readme) | 2,858 | 独立运行环境服务多个 Agent，关注档案隔离 |
| [HKUDS/nanobot](https://github.com/HKUDS/nanobot#readme) | 50,983 | 轻量个人 Agent，关注低配置接入 |
| [Significant-Gravitas/AutoGPT](https://github.com/Significant-Gravitas/AutoGPT#readme) | 188,714 | 工作流与多专家协作，关注交接状态 |

### Agent 框架与执行

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [microsoft/agent-framework](https://github.com/microsoft/agent-framework#readme) | 488 | 跨语言 Agent 编排，关注执行与存储解耦 |
| [google-gemini/gemini-cli](https://github.com/google-gemini/gemini-cli#readme) | 110,237 | 终端 Agent 的上下文入口，关注压缩后的恢复 |
| [anthropics/claude-agent-sdk-python](https://github.com/anthropics/claude-agent-sdk-python#readme) | 8,857 | Python SDK 的会话调用，关注宿主适配边界 |
| [anthropics/claude-code](https://github.com/anthropics/claude-code#readme) | 160,354 | 编码 Agent 的工具调用与会话，关注操作凭据 |
| [openai/codex](https://github.com/openai/codex#readme) | 139,945 | 终端编码任务，关注恢复前核实外部状态 |
| [anomalyco/opencode](https://github.com/anomalyco/opencode#readme) | 236,049 | 开源编码 Agent，关注工具结果与会话边界 |
| [strands-agents/harness-sdk](https://github.com/strands-agents/harness-sdk#readme) | 9,563 | Agent harness 控制面，关注执行生命周期 |
| [CopilotKit/CopilotKit](https://github.com/CopilotKit/CopilotKit#readme) | 39,403 | 前端 Agent 状态呈现，关注让用户审阅变更 |
| [langchain4j/langchain4j](https://github.com/langchain4j/langchain4j#readme) | 13,561 | Java Agent 组件，关注 HTTP 接入的语言中立性 |
| [eigent-ai/eigent](https://github.com/eigent-ai/eigent#readme) | 16,065 | 多 Agent 工作区，关注工具协作与本地部署 |

### 检索与向量存储

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [chroma-core/chroma](https://github.com/chroma-core/chroma#readme) | 29,939 | 为检索应用提供集合与元数据过滤 |
| [qdrant/qdrant](https://github.com/qdrant/qdrant#readme) | 36,182 | 向量检索支持过滤，关注档案筛选 |
| [weaviate/weaviate](https://github.com/weaviate/weaviate#readme) | 17,015 | 对象与向量结合，关注属性与语义联合查询 |
| [milvus-io/milvus](https://github.com/milvus-io/milvus#readme) | 46,949 | 大规模向量集合，关注索引与数据管理分离 |
| [pgvector/pgvector](https://github.com/pgvector/pgvector#readme) | 24,113 | Postgres 向量扩展，关注数据库内检索 |
| [lancedb/lancedb](https://github.com/lancedb/lancedb#readme) | 12,142 | 嵌入式多模态检索，关注本地数据路径 |
| [facebookresearch/faiss](https://github.com/facebookresearch/faiss#readme) | 42,179 | 高效向量相似度搜索，关注索引评测 |
| [meilisearch/meilisearch](https://github.com/meilisearch/meilisearch#readme) | 60,319 | 全文与混合搜索，关注词项召回补充 |
| [VectifyAI/PageIndex](https://github.com/VectifyAI/PageIndex#readme) | 41,426 | 文档树索引，关注无向量的结构化检索 |
| [redis/redis-vl-python](https://github.com/redis/redis-vl-python#readme) | 436 | Redis 检索客户端，关注已有基础设施复用 |

### 知识图谱与索引

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [neo4j/neo4j](https://github.com/neo4j/neo4j#readme) | 17,622 | 图数据库事务，关注实体关系与变更一致性 |
| [neo4j-labs/agent-memory](https://github.com/neo4j-labs/agent-memory#readme) | 630 | 图原生记忆，关注对话与推理关系 |
| [microsoft/graphrag](https://github.com/microsoft/graphrag#readme) | 37,206 | 图检索增强生成，关注社区摘要的来源 |
| [dgraph-io/dgraph](https://github.com/dgraph-io/dgraph#readme) | 21,870 | 分布式图查询，关注规模与一致性取舍 |
| [vesoft-inc/nebula](https://github.com/vesoft-inc/nebula#readme) | 12,508 | 分布式图存储，关注关系遍历能力 |
| [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify#readme) | 164,709 | 代码与文档建图，关注跨来源关系导航 |
| [cocoindex-io/cocoindex](https://github.com/cocoindex-io/cocoindex#readme) | 12,076 | 增量索引引擎，关注变化后的索引更新 |
| [semantica-agi/semantica](https://github.com/semantica-agi/semantica#readme) | 15,173 | 语义层组织知识，关注可追溯的实体关系 |
| [apache/jena](https://github.com/apache/jena#readme) | 1,543 | Java 语义网框架，关注 RDF 数据标准 |
| [RDFLib/rdflib](https://github.com/RDFLib/rdflib#readme) | 2,586 | Python RDF 工具，关注可交换的图表示 |

### MCP 与工具

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [microsoft/mcp](https://github.com/microsoft/mcp#readme) | 3,954 | 官方 MCP 服务目录，关注工具接入示例 |
| [modelcontextprotocol/typescript-sdk](https://github.com/modelcontextprotocol/typescript-sdk#readme) | 13,988 | TypeScript MCP SDK，关注类型化工具契约 |
| [modelcontextprotocol/go-sdk](https://github.com/modelcontextprotocol/go-sdk#readme) | 5,507 | Go MCP SDK，关注跨语言客户端接入 |
| [modelcontextprotocol/inspector](https://github.com/modelcontextprotocol/inspector#readme) | 11,559 | MCP 检查器，关注工具调用和协议验证 |
| [modelcontextprotocol/registry](https://github.com/modelcontextprotocol/registry#readme) | 7,599 | MCP 注册服务，关注工具发现与元数据 |
| [punkpeye/fastmcp](https://github.com/punkpeye/fastmcp#readme) | 3,295 | TypeScript MCP 服务框架，关注快速定义工具 |
| [IBM/mcp-context-forge](https://github.com/IBM/mcp-context-forge#readme) | 5,071 | 网关与注册表，关注工具治理边界 |
| [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp#readme) | 41,439 | 浏览器 MCP 工具，关注外部内容的来源标记 |
| [mcpjungle/MCPJungle](https://github.com/mcpjungle/MCPJungle#readme) | 1,670 | MCP 管理入口，关注服务清单集中管理 |
| [awslabs/mcp](https://github.com/awslabs/mcp#readme) | 10,063 | 云服务 MCP 集合，关注配置与权限边界 |

### 上下文与记忆评测

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [microsoft/LLMLingua](https://github.com/microsoft/LLMLingua#readme) | 7,142 | 提示压缩工具，关注预算与信息损失 |
| [snap-research/locomo](https://github.com/snap-research/locomo#readme) | 1,323 | 长对话记忆数据集，关注跨轮事实回忆 |
| [xiaowu0162/LongMemEval](https://github.com/xiaowu0162/LongMemEval#readme) | 1,295 | 长时交互记忆评测，关注时间变化和更新 |
| [THUDM/LongBench](https://github.com/THUDM/LongBench#readme) | 1,256 | 长上下文评测，关注跨文档理解 |
| [NVIDIA/RULER](https://github.com/NVIDIA/RULER#readme) | 1,659 | 上下文长度压力测试，关注有效窗口大小 |
| [stanford-crfm/helm](https://github.com/stanford-crfm/helm#readme) | 2,996 | 模型评估框架，关注可复现的比较 |
| [EleutherAI/lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness#readme) | 14,746 | 语言模型评测任务，关注标准化运行记录 |
| [gepa-ai/gepa](https://github.com/gepa-ai/gepa#readme) | 7,978 | 反思式优化，关注优化结果的验证 |
| [truera/trulens](https://github.com/truera/trulens#readme) | 3,734 | LLM 追踪与评估，关注逐步诊断 |
| [gkamradt/needle-in-a-haystack](https://github.com/gkamradt/needle-in-a-haystack#readme) | 2,421 | 长上下文检索测试，关注信息位置影响 |

### 安全与隐私

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [microsoft/agent-governance-toolkit](https://github.com/microsoft/agent-governance-toolkit#readme) | 6,860 | Agent 治理工具，关注最小权限和执行边界 |
| [microsoft/PyRIT](https://github.com/microsoft/PyRIT#readme) | 5,448 | AI 红队测试，关注输入输出的风险评估 |
| [meta-llama/PurpleLlama](https://github.com/meta-llama/PurpleLlama#readme) | 4,540 | 模型安全工具集合，关注安全测试覆盖 |
| [ibm-granite/granite-guardian](https://github.com/ibm-granite/granite-guardian#readme) | 195 | 提示与响应风险检测，关注模型防护边界 |
| [confident-ai/deepteam](https://github.com/confident-ai/deepteam#readme) | 3,177 | Agent 红队框架已迁移至 DeepEval，关注测试入口变化 |
| [Giskard-AI/giskard-oss](https://github.com/Giskard-AI/giskard-oss#readme) | 6,027 | Agent 评估工具，关注检查项与回归验证 |
| [NVIDIA/SkillSpector](https://github.com/NVIDIA/SkillSpector#readme) | 30,552 | 技能安全扫描，关注第三方技能风险 |
| [microsoft/AI-Red-Teaming-Playground-Labs](https://github.com/microsoft/AI-Red-Teaming-Playground-Labs#readme) | 2,408 | 红队实验环境，关注隔离的安全练习 |
| [superagent-ai/superagent](https://github.com/superagent-ai/superagent#readme) | 6,926 | 提示注入防护项目，关注外部内容风险 |
| [Tencent/AI-Infra-Guard](https://github.com/Tencent/AI-Infra-Guard#readme) | 8,078 | AI 设施安全评估，关注 Agent 与技能扫描 |

### 持久执行与工作流

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [camunda/camunda](https://github.com/camunda/camunda#readme) | 4,390 | 流程编排平台，关注人工审核与流程状态 |
| [conductor-oss/conductor](https://github.com/conductor-oss/conductor#readme) | 32,607 | 持久工作流，关注故障后的继续执行 |
| [vercel/workflow](https://github.com/vercel/workflow#readme) | 2,586 | TypeScript 工作流，关注步骤持久化 |
| [restatedev/restate](https://github.com/restatedev/restate#readme) | 4,872 | 可靠执行服务，关注跨故障的状态恢复 |
| [dbos-inc/dbos-transact-py](https://github.com/dbos-inc/dbos-transact-py#readme) | 1,780 | 数据库驱动工作流，关注事务和重试边界 |
| [dagucloud/dagu](https://github.com/dagucloud/dagu#readme) | 4,920 | 自托管编排，关注任务执行可观察性 |
| [rivet-dev/agents](https://github.com/rivet-dev/agents#readme) | 1,679 | 有状态 Agent 进程，关注重启后的恢复 |
| [microsoft/pg_durable](https://github.com/microsoft/pg_durable#readme) | 2,878 | Postgres 内持久执行，关注数据库内状态 |
| [apache/airflow](https://github.com/apache/airflow#readme) | 48,064 | 工作流调度平台，关注任务依赖与运行记录 |
| [dagster-io/dagster](https://github.com/dagster-io/dagster#readme) | 16,585 | 数据编排平台，关注资产和运行记录 |

### 观测与运行记录

| 项目 | Star 快照 | 参考点 |
| --- | ---: | --- |
| [mlflow/mlflow](https://github.com/mlflow/mlflow#readme) | 30,071 | 模型与 Agent 工程平台，关注实验和追踪 |
| [pydantic/logfire](https://github.com/pydantic/logfire#readme) | 4,617 | LLM 可观测性，关注调用记录与排障 |
| [lmnr-ai/lmnr](https://github.com/lmnr-ai/lmnr#readme) | 3,594 | Agent 追踪平台，关注链路与评估关联 |
| [Scale3-Labs/langtrace](https://github.com/Scale3-Labs/langtrace#readme) | 1,241 | 基于 OpenTelemetry 的追踪，关注标准化导出 |
| [coze-dev/coze-loop](https://github.com/coze-dev/coze-loop#readme) | 5,830 | Agent 优化平台，关注评测反馈闭环 |
| [braintrustdata/braintrust-sdk-python](https://github.com/braintrustdata/braintrust-sdk-python#readme) | 25 | Python 追踪与评测 SDK，关注运行数据采集 |
| [langwatch/langwatch](https://github.com/langwatch/langwatch#readme) | 5,097 | Agent 可观测性与评估，关注质量回归 |
| [open-telemetry/opentelemetry-collector](https://github.com/open-telemetry/opentelemetry-collector#readme) | 7,925 | 遥测收集器，关注采集和导出边界 |
| [getsentry/sentry-python](https://github.com/getsentry/sentry-python#readme) | 2,227 | 错误报告 SDK，关注异常与隐私过滤 |
| [microsoft/promptflow](https://github.com/microsoft/promptflow#readme) | 11,298 | 提示流程工具，关注原型到部署的执行记录 |


