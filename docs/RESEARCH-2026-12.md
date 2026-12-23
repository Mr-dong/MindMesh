# Agent ecosystem review · Agent 生态调研

GitHub repository metadata and project documentation reviewed on 23 December 2026. Stars are rounded snapshots and change over time. The selection emphasizes personal agents, orchestration and memory infrastructure. It is a reference set, not a ranking of all agents.

| Project | GitHub stars (approx.) | Documented capability | Integration opportunity for MindMesh |
| --- | ---: | --- | --- |
| [OpenClaw](https://github.com/OpenClaw/OpenClaw) | 397k | [Memory provenance](https://docs.openclaw.ai/concepts/memory-provenance) and ingestion controls | Share selected preferences with another host through review. |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | 276k | Agent-curated memory, skill learning and session search in its README | Transfer selected facts between independent profiles with a review step. |
| [LangGraph](https://github.com/langchain-ai/langgraph) | 47k | [Checkpointers and stores](https://docs.langchain.com/oss/python/langgraph/persistence) for thread and long-term state | Export selected current fields for a different runtime. |
| [CrewAI](https://github.com/crewAIInc/crewAI) | 62k | [Scoped memory](https://github.com/crewAIInc/crewAI/blob/main/docs/v1.15.0/en/concepts/memory.mdx) for agents and crews | Explicit handoff across separate profiles. |
| [AutoGen](https://github.com/microsoft/autogen) | 62k | [Memory protocol](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/memory.html) for context updates and retrieval | Adapt reviewed fields at the host boundary. |
| [OpenAI Agents SDK](https://github.com/openai/openai-agents-python) | 32k | [Sessions](https://openai.github.io/openai-agents-python/sessions/) and [sandbox memory](https://openai.github.io/openai-agents-python/sandbox/memory/) | Move selected preferences between independently stored sessions. |
| [Pydantic AI](https://github.com/pydantic/pydantic-ai) | 22k | [Persistence](https://pydantic.dev/docs/ai/core-concepts/persistence/) and durable execution | Exchange a small reviewed memory subset through typed host code. |
| [Mem0](https://github.com/mem0ai/mem0) | 71k | Memory APIs and temporal reasoning in its README | Keep a local, inspectable transfer format for keyed memories. |
| [Graphiti](https://github.com/getzep/graphiti) | 34k | Temporal knowledge graphs and source provenance in its README | Preserve expiry on selected transfers and record the supplied source. |
| [Letta](https://github.com/letta-ai/letta) | 26k | Stateful agents with persistent memory in its README | Review selected fields before adopting them in another profile. |

## What we chose

These projects already provide substantial memory or state features. The opportunity we chose is an explicit interchange workflow for independently configured hosts. A host exports selected current keys, the user chooses a destination and the destination stages each entry for review. A destination change after staging causes a version conflict on acceptance. The host must arrange consent and transport.

This review compares documented capabilities. We did not run comparative benchmarks or establish that any project lacks every form of transfer. The transfer format is a MindMesh format and requires an adapter. It carries the effective value and expiry, not full history, hidden defaults, task checkpoints or an authenticated identity. Source labels and hashes are descriptive and do not prove authorship.

## 参考结论

以上项目已有不同程度的记忆、状态或编排能力。我们选择补充独立宿主之间的字段交接流程。宿主按键导出，用户选择目标，目标逐条排队审核。审核时若目标字段已更新，版本检查会阻止旧建议覆盖新值。传输和授权由宿主负责。星数为当日近似值。此次没有进行跨框架性能排名。
