# 100-project agent ecosystem review

Reviewed on 24 December 2026. This is a curated reference set across ten engineering areas. It is **not a star ranking** and does not claim that all listed projects lack a capability. Repository activity, stars and interfaces change. Links go to project repositories, which are the primary sources for current implementation and documentation.

## What the review surfaced

Long-lived agent memory can become stale after a user or another session changes the source. Hermes Agent has a public report about stale memory in long-running desktop sessions ([#66025](https://github.com/NousResearch/hermes-agent/issues/66025)). Another report describes treating old memory as authority over current configuration ([#63469](https://github.com/NousResearch/hermes-agent/issues/63469)). These are reports about particular workflows, not prevalence measurements.

Memory also needs clear scope and source labels. Hermes has a community issue collecting cross-session delivery and memory-scope reports ([#143749](https://github.com/NousResearch/hermes-agent/issues/143749)). A separate open report describes conflicts between sources when deciding which fact is current ([#99573](https://github.com/NousResearch/hermes-agent/issues/99573)). LangGraph documents separate thread checkpointers and long-term stores, and OpenAI documents a store for carrying information across sessions. That work shows the importance of choosing the right persistence scope and passing only needed context. ([LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [OpenAI session memory](https://developers.openai.com/api/docs/guides/agents-api/sessions/memory-and-history))

These observations support two small, self-hosted additions in MindMesh.

- **Reviewed memory transfer.** Export only selected current keys. Stage each entry separately in the destination profile. Require the existing review action before it becomes active, and reject a stale write when the destination changed after staging.
- **Memory health report.** Inspect the selected profile for entries that are low-confidence, repeatedly marked unhelpful, or older than a chosen age with almost no reads. Return reasons and identifiers without returning memory text or changing the database. The host can then ask the user whether to correct or remove a candidate.

Neither feature makes an agent remember automatically. The host must call the APIs and obtain user approval for sharing or changing personal memories. Transfer packets are plaintext. Source labels and content hashes are descriptive and do not authenticate their sender. Health signals are review suggestions, not claims that a memory is wrong.

## The 100-project reference set

The set covers agent frameworks, personal and coding agents, memory systems, retrieval, tool protocols, workflow engines, evaluation, security, observability, and sandbox runtimes. Projects were selected for their relevance to one or more of those areas and for publicly inspectable code or documentation. This selection is a research aid, not a feature-completeness or quality score.


### Agent 框架

1. [OpenClaw/OpenClaw](https://github.com/OpenClaw/OpenClaw)
2. [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent)
3. [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph)
4. [crewAIInc/crewAI](https://github.com/crewAIInc/crewAI)
5. [microsoft/autogen](https://github.com/microsoft/autogen)
6. [openai/openai-agents-python](https://github.com/openai/openai-agents-python)
7. [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai)
8. [huggingface/smolagents](https://github.com/huggingface/smolagents)
9. [microsoft/semantic-kernel](https://github.com/microsoft/semantic-kernel)
10. [agno-agi/agno](https://github.com/agno-agi/agno)

### 个人与编码 Agent

11. [OpenHands/OpenHands](https://github.com/OpenHands/OpenHands)
12. [SWE-agent/SWE-agent](https://github.com/SWE-agent/SWE-agent)
13. [Aider-AI/aider](https://github.com/Aider-AI/aider)
14. [openinterpreter/openinterpreter](https://github.com/openinterpreter/openinterpreter)
15. [continuedev/continue](https://github.com/continuedev/continue)
16. [cline/cline](https://github.com/cline/cline)
17. [RooCodeInc/Roo-Code](https://github.com/RooCodeInc/Roo-Code)
18. [aaif-goose/goose](https://github.com/aaif-goose/goose)
19. [browser-use/browser-use](https://github.com/browser-use/browser-use)
20. [HKUDS/Auto-Deep-Research](https://github.com/HKUDS/Auto-Deep-Research)

### 记忆系统

21. [mem0ai/mem0](https://github.com/mem0ai/mem0)
22. [letta-ai/letta](https://github.com/letta-ai/letta)
23. [getzep/graphiti](https://github.com/getzep/graphiti)
24. [supermemoryai/supermemory](https://github.com/supermemoryai/supermemory)
25. [hindsightai/hindsight](https://github.com/hindsightai/hindsight)
26. [NevaMind-AI/memU](https://github.com/NevaMind-AI/memU)
27. [volcengine/OpenViking](https://github.com/volcengine/OpenViking)
28. [plastic-labs/honcho](https://github.com/plastic-labs/honcho)
29. [memvid/memvid](https://github.com/memvid/memvid)
30. [topoteretes/cognee](https://github.com/topoteretes/cognee)

### RAG 与知识检索

31. [run-llama/llama_index](https://github.com/run-llama/llama_index)
32. [infiniflow/ragflow](https://github.com/infiniflow/ragflow)
33. [langgenius/dify](https://github.com/langgenius/dify)
34. [deepset-ai/haystack](https://github.com/deepset-ai/haystack)
35. [neuml/txtai](https://github.com/neuml/txtai)
36. [Mintplex-Labs/anything-llm](https://github.com/Mintplex-Labs/anything-llm)
37. [onyx-dot-app/onyx](https://github.com/onyx-dot-app/onyx)
38. [Cinnamon/kotaemon](https://github.com/Cinnamon/kotaemon)
39. [HKUDS/LightRAG](https://github.com/HKUDS/LightRAG)
40. [HKUDS/RAG-Anything](https://github.com/HKUDS/RAG-Anything)

### MCP 与工具连接

41. [modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk)
42. [modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers)
43. [PrefectHQ/fastmcp](https://github.com/PrefectHQ/fastmcp)
44. [mcp-use/mcp-use](https://github.com/mcp-use/mcp-use)
45. [lastmile-ai/mcp-agent](https://github.com/lastmile-ai/mcp-agent)
46. [googleapis/genai-toolbox](https://github.com/googleapis/genai-toolbox)
47. [apify/actor-mcp-servers](https://github.com/apify/actor-mcp-servers)
48. [firecrawl/firecrawl-mcp-server](https://github.com/firecrawl/firecrawl-mcp-server)
49. [wonderwhy-er/DesktopCommanderMCP](https://github.com/wonderwhy-er/DesktopCommanderMCP)
50. [agentgateway/agentgateway](https://github.com/agentgateway/agentgateway)

### 工作流与编排

51. [n8n-io/n8n](https://github.com/n8n-io/n8n)
52. [activepieces/activepieces](https://github.com/activepieces/activepieces)
53. [dapr/dapr](https://github.com/dapr/dapr)
54. [temporalio/temporal](https://github.com/temporalio/temporal)
55. [hatchet-dev/hatchet](https://github.com/hatchet-dev/hatchet)
56. [inngest/inngest](https://github.com/inngest/inngest)
57. [prefecthq/prefect](https://github.com/prefecthq/prefect)
58. [triggerdotdev/trigger.dev](https://github.com/triggerdotdev/trigger.dev)
59. [langchain-ai/langchain](https://github.com/langchain-ai/langchain)
60. [2FastLabs/agent-squad](https://github.com/2FastLabs/agent-squad)

### 评测与基准

61. [THUDM/AgentBench](https://github.com/THUDM/AgentBench)
62. [ethz-spylab/agentdojo](https://github.com/ethz-spylab/agentdojo)
63. [benchflow-ai/skillsbench](https://github.com/benchflow-ai/skillsbench)
64. [eval-sys/mcpmark](https://github.com/eval-sys/mcpmark)
65. [openai/evals](https://github.com/openai/evals)
66. [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo)
67. [confident-ai/deepeval](https://github.com/confident-ai/deepeval)
68. [explodinggradients/ragas](https://github.com/explodinggradients/ragas)
69. [OpenMOSS/VLABench](https://github.com/OpenMOSS/VLABench)
70. [ServiceNow/BrowserGym](https://github.com/ServiceNow/BrowserGym)

### 安全与策略

71. [NVIDIA-NeMo/Guardrails](https://github.com/NVIDIA-NeMo/Guardrails)
72. [invariantlabs-ai/invariant](https://github.com/invariantlabs-ai/invariant)
73. [snyk/agent-scan](https://github.com/snyk/agent-scan)
74. [Tencent/AICGSecEval](https://github.com/Tencent/AICGSecEval)
75. [NVIDIA/garak](https://github.com/NVIDIA/garak)
76. [protectai/rebuff](https://github.com/protectai/rebuff)
77. [guardrails-ai/guardrails](https://github.com/guardrails-ai/guardrails)
78. [microsoft/promptbench](https://github.com/microsoft/promptbench)
79. [lakeraai/pint-benchmark](https://github.com/lakeraai/pint-benchmark)
80. [agent-infra/sandbox](https://github.com/agent-infra/sandbox)

### 可观测与追踪

81. [langfuse/langfuse](https://github.com/langfuse/langfuse)
82. [Arize-ai/phoenix](https://github.com/Arize-ai/phoenix)
83. [comet-ml/opik](https://github.com/comet-ml/opik)
84. [Helicone/helicone](https://github.com/Helicone/helicone)
85. [traceloop/openllmetry](https://github.com/traceloop/openllmetry)
86. [AgentOps-AI/agentops](https://github.com/AgentOps-AI/agentops)
87. [wandb/weave](https://github.com/wandb/weave)
88. [openlit/openlit](https://github.com/openlit/openlit)
89. [open-telemetry/opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python)
90. [raga-ai-hub/RagaAI-Catalyst](https://github.com/raga-ai-hub/RagaAI-Catalyst)

### 运行时与沙箱

91. [e2b-dev/E2B](https://github.com/e2b-dev/E2B)
92. [daytonaio/daytona](https://github.com/daytonaio/daytona)
93. [docker/compose-for-agents](https://github.com/docker/compose-for-agents)
94. [microsoft/playwright](https://github.com/microsoft/playwright)
95. [trycua/cua](https://github.com/trycua/cua)
96. [modal-labs/modal-client](https://github.com/modal-labs/modal-client)
97. [run-llama/llama_deploy](https://github.com/run-llama/llama_deploy)
98. [astral-sh/uv](https://github.com/astral-sh/uv)
99. [google/adk-python](https://github.com/google/adk-python)
100. [vercel/ai](https://github.com/vercel/ai)

## Method and limits

The discovery pass searched GitHub by topic and description across all ten areas, then removed duplicates and selected a balanced set of 100 repositories. The categories are useful for navigation, not claims that the boundaries are exclusive. We reviewed public repository metadata and official documentation for representative projects and checked community issue reports where directly relevant. We did not audit 100 codebases line by line, compare benchmarks, or infer that an open issue represents a widespread defect. Star counts are omitted because they change and are not a measure of architectural fit.

中文说明：这 100 个仓库是按功能领域整理的参考清单，供开发者查找实现与文档。它不是星数榜，也没有逐行审计 100 个项目。社区 Issue 反映的是具体报告，不代表所有 Agent 都有同类问题。本次实现的是跨 Agent 的审核式记忆交接和只读记忆健康报告，重点覆盖来源、档案隔离、过期信息与用户确认。
