# Related projects · 参考项目

# Refreshing long-running context

On December 22, 2026, GitHub listed approximately 397k stars for OpenClaw and 275k for Hermes Agent. [Hermes Agent #66025](https://github.com/NousResearch/hermes-agent/issues/66025) was open and reported stale memory snapshots in long-running desktop sessions after another session or the user edits memory. This is a community report about that workflow, not a measurement of every host.

MindMesh 0.8 adds conditional current-time reads for exact keys. A host can check a cached block at turn boundaries and replace it when the token changes, including after a temporary override expires. The host must integrate the check. Tests cover separate clients, deletion, expiry, scope and read-only checks.

Repository star counts are a snapshot from 2026-12-16 and change over time. The projects differ in scope and their advertised benchmarks are not measurements of MindMesh.

| Project | Stars at review | Relevant idea | MindMesh implementation |
| --- | ---: | --- | --- |
| [Mem0](https://github.com/mem0ai/mem0) | 70,541 | Developer-oriented memory APIs and multiple retrieval signals | Python, HTTP and MCP entry points. Current retrieval is lexical only. |
| [Graphiti](https://github.com/getzep/graphiti) | 33,584 | Temporal information and incremental memory updates | Time-limited preference overrides and versioned updates. Graph retrieval is not implemented. |
| [Supermemory](https://github.com/supermemoryai/supermemory) | 32,212 | Self-hosting and clear developer onboarding | Local Compose deployment, persistent volume, health check and backup. |
| [Letta](https://github.com/letta-ai/letta) | 25,744 | Stateful agents and inspectable memory | Agent-scoped memory, feedback, reviewable suggestions and revisions. |

This review informed product and architecture choices. It does not copy implementation code. MindMesh remains a small SQLite-based service and does not claim equivalent scale, retrieval quality or feature parity.

## Task continuity across compaction

On December 18, 2026, GitHub listed approximately 396k stars for OpenClaw and 274k for Hermes Agent. Both had public discussions relevant to restoring work after context changes.

| Community report | Implication for an external memory layer |
| --- | --- |
| [OpenClaw #208542](https://github.com/openclaw/openclaw/issues/208542) requests a reproducible check of memory, evidence and conversation access after actual compaction and restart. | Keep a short source reference in the persisted checkpoint and verify it remains readable by a new process. |
| [Hermes Agent #161347](https://github.com/NousResearch/hermes-agent/issues/161347) reports that compaction during delegation can reactivate a completed task. | Look up a specific task by ID and exclude completed work from the default resume list. Preserve the latest blocker with a version check. |

MindMesh implements this at the external storage and tools layer. The host can call the tools around progress and session handoff. The project tests recovery across processes and service restart. Host compaction internals and transcript lineage stay in their respective projects.

## Origin-aware memory intake

On December 21, 2026, GitHub listed approximately 397k stars for OpenClaw and 275k for Hermes Agent. [Hermes Agent #163929](https://github.com/NousResearch/hermes-agent/issues/163929) was open and asked for a turn origin in external memory provider hooks. The report distinguishes genuine user input from automated events and summaries that carry the same chat role. [OpenClaw's provenance documentation](https://docs.openclaw.ai/concepts/memory-provenance) describes origin tracking and admission for its own memory implementation.

MindMesh applies the intake rule at its host adapter boundary. Host-labeled human observations can be staged, reviewed and traced by event reference. Other inputs remain outside the queue. The host supplies the origin and references from its runtime. The examples test MindMesh's boundary and review flow using synthetic events.
