# MindMesh

> **Persistent, evolving memory for every AI agent.**  
> **让每个 AI Agent 都拥有持久、可进化的记忆。**

[English](README.md) · [简体中文](README-CN.md)

<a id="english"></a>

## English

MindMesh is an open, self-hostable memory service that plugs into existing agents as an external memory layer. It helps agents retain useful facts and experience, retrieve relevant context for new tasks, and update memory from outcomes while keeping a transparent change history. Connect through a plain HTTP API or a small Python client; keep your existing model, tools, and orchestration framework.

Open-source agents often forget preferences and project context between conversations. Putting full transcripts into prompts adds cost and noise. Framework-specific memory is difficult to migrate. Guesses can become long-lived “facts,” while stale or conflicting memories lack provenance and rollback. Feedback from completed tasks rarely becomes reusable knowledge.

MindMesh treats memory as independent infrastructure: namespace isolation, bounded retrieval by relevance and freshness, explicit capture of preferences/facts/procedures/lessons, feedback tracking, evidence-gated promotion, and revision history. Memories can be inspected, exported, or forgotten. MindMesh does not train model weights or enable unrestricted self-modification. Here, “self-evolution” means steadily improving memory quality and retrieval from task outcomes, with changes that remain auditable and reversible.

The current release is an early foundational version with a local service, SQLite storage, basic retrieval, feedback, and memory revisions. Semantic vector search, distributed storage, framework-specific adapter packages, and evaluation benchmarks are planned.

Start the service with Python 3.10+ and no third-party dependencies:

```bash
cd mindmesh
python -m mindmesh serve --host 127.0.0.1 --port 8765
```

For detailed API routes, runnable examples, architecture, integration guidance, limitations, and roadmap, continue below.

## Why another memory project?

RSIAgent demonstrates a compelling recursive improvement loop: explore, verify, and reuse persistent knowledge. Its own analysis also identifies hard problems that any self-improving system must handle: exploration can miss the relevant weakness, verification can accept incomplete work, and memory can preserve an incorrect rule. RSIAgent is a research framework for environment exploration and downstream execution. MindMesh focuses on the missing reusable layer between an agent and its long-lived memory: portable integration, context selection, provenance, safe updates, and lifecycle controls.

Open-source agents commonly face a cluster of practical problems:

- Each conversation starts with too little history, while stuffing the full transcript into a prompt is expensive and noisy.
- Useful preferences, project facts, procedures, and lessons are mixed together and hard to retrieve selectively.
- Framework-specific memory makes migration and interoperability costly.
- Automatic updates can silently turn guesses or one-off observations into durable “facts”.
- Stale or contradictory memories accumulate without clear provenance, confidence, or a way to roll back.
- Agents often receive feedback but do not turn it into measured, reusable improvements.

MindMesh addresses these with a small memory service and a conservative evolution loop. The agent decides when to capture; MindMesh scores candidates, stores provenance, retrieves by relevance and recency, records outcomes, and proposes revisions. Promotion is evidence-based and reversible. It does not retrain model weights or claim unrestricted autonomous self-modification.

## Capabilities

| Capability | Current baseline |
|---|---|
| Durable memory | SQLite persistence with namespace isolation |
| Context assembly | Retrieve a bounded set by lexical relevance, type, confidence, and recency |
| Active capture | Store explicit observations, decisions, preferences, and lessons through one API call |
| Safe evolution | Record positive/negative feedback; promote supported candidates; retain revision history |
| Provenance | Track source, tags, confidence, timestamps, and feedback counts |
| Portable integration | HTTP JSON API and a dependency-free Python client |
| User control | Inspect, supersede, forget, export, and audit memories |

## Architecture

<p align="center"><img src="docs/architecture.svg" alt="MindMesh architecture: agents connect to a portable memory API, backed by SQLite and an evidence-based evolution ledger" width="940" /></p>

```mermaid
flowchart LR
  A[Agent / framework] -->|remember, recall, feedback| B[MindMesh API]
  B --> C[Capture & policy]
  C --> D[(SQLite memory store)]
  B --> E[Context composer]
  E --> A
  D --> F[Evidence & revision ledger]
  F --> G[Review / rollback / export]
```

Memory records are scoped by `namespace` and `agent_id`. A record includes its type, text, source, confidence, tags, created/updated times, use count, positive and negative feedback, and status. Retrieval currently uses an explainable lexical score plus freshness and confidence; the storage/retrieval boundary is designed so an embedding or vector backend can be added without changing agent integrations.

## Quick start

Requires Python 3.10+ and no third-party packages.

```bash
cd mindmesh
python -m mindmesh serve --host 127.0.0.1 --port 8765
```

In another terminal:

```bash
curl -s http://127.0.0.1:8765/health
curl -s -X POST http://127.0.0.1:8765/v1/memories \
  -H 'content-type: application/json' \
  -d '{"namespace":"demo","agent_id":"assistant","type":"preference","text":"The user prefers concise answers with concrete examples.","source":"conversation","confidence":0.9,"tags":["style"]}'
curl -s -X POST http://127.0.0.1:8765/v1/recall \
  -H 'content-type: application/json' \
  -d '{"namespace":"demo","agent_id":"assistant","query":"How should I write?","limit":5}'
```

Or use the Python client:

```python
from mindmesh import MindMesh

memory = MindMesh("http://127.0.0.1:8765", namespace="my-product", agent_id="support-agent")
memory.remember("The billing export is under Settings → Data", kind="procedure", source="verified-task")
context = memory.recall("Where can I export billing data?", limit=5)
prompt_context = "\n".join(f"- {item['text']}" for item in context)
```

## Integrate with any agent

The integration contract is deliberately framework-neutral:

1. Before planning, call `POST /v1/recall` with the user request and a token/item budget.
2. Add the returned memories as a clearly marked context block, preserving source and confidence.
3. After an interaction, call `POST /v1/memories` for stable preferences, verified facts, reusable procedures, or lessons. Do not blindly save chain-of-thought or entire transcripts.
4. After a tool result or user correction, call `POST /v1/feedback` against the relevant memory IDs.
5. Periodically review candidates and stale/contradicted records; promote, supersede, or forget them.

This pattern works with LangChain, LlamaIndex, AutoGen, CrewAI, OpenAI-compatible agents, local agents, and custom loops because the API accepts ordinary JSON over HTTP. Framework adapters can be thin wrappers around the same contract; no framework is required by the core.

### API

- `GET /health` — liveness and storage status
- `POST /v1/memories` — create or merge a memory candidate
- `POST /v1/recall` — retrieve relevant memories; increments usage counters
- `POST /v1/feedback` — record `helpful`, `unhelpful`, or `correction` (corrections require `corrected_text` and create before/after revisions)
- `GET /v1/memories/{id}` — inspect record and revision history
- `POST /v1/memories/{id}/promote` — promote a supported candidate
- `POST /v1/memories/{id}/forget` — soft-delete a record
- `GET /v1/export?namespace=...` — export a namespace as JSON

All writes should be scoped to a namespace and agent identity. The service binds to localhost by default and has no authentication; do not expose it to an untrusted network without placing it behind an authenticated gateway.

## How memory evolves

<p align="center"><img src="docs/memory-lifecycle.svg" alt="MindMesh memory lifecycle: observation, candidate, later task feedback, evidence-gated promotion, and audit" width="940" /></p>

```mermaid
flowchart LR
  O[Observation] --> C[Candidate memory]
  C --> R[Retrieve in a later task]
  R --> F[Outcome feedback]
  F --> P{Evidence threshold}
  P -->|supported| V[Promote new revision]
  P -->|weak or conflicting| Q[Keep tentative / flag review]
  V --> H[History and rollback path]
```

The current implementation records feedback and keeps revision snapshots. Evolution is intentionally bounded: promotion requires more helpful than unhelpful feedback, and corrections update the memory text while keeping before/after snapshots. The future evolution roadmap adds an evaluator interface, contradiction detection, decay policies, and benchmark-driven policy tuning. Any autonomous update must remain inspectable, attributable, and reversible.

## Design principles

- **Memory is not a transcript:** retain compact, reusable knowledge, not every token.
- **Evidence before confidence:** distinguish a candidate from a verified or promoted memory.
- **Retrieval is a budget:** return a small, relevant context instead of flooding the prompt.
- **Corrections are first-class:** negative feedback and supersession are data, not deletion of history.
- **Portable by default:** stable HTTP schema, local-first storage, framework adapters at the edge.
- **User control:** namespace isolation, export, inspect, forget, and auditability.
- **No hidden model claims:** the core is deterministic; an LLM can be supplied by an adapter for extraction or evaluation, but is not required.

## Roadmap

- [x] Local HTTP memory service and Python client
- [x] SQLite storage, namespaces, provenance, recall, feedback, revisions, export, forget
- [ ] Embedding interface and optional vector database backends
- [ ] Framework adapter examples (LangChain, CrewAI, AutoGen, LlamaIndex)
- [ ] Contradiction detection, time-aware decay, and policy-based retention
- [ ] Evaluator hooks and reproducible memory-evolution benchmark
- [ ] Authentication, tenancy, and production deployment profiles
- [ ] Web console for memory inspection and review

## Project layout

```text
mindmesh/
  __init__.py       Python client and public API
  __main__.py       CLI entry point
  server.py         HTTP routes and validation
  store.py          SQLite persistence and evolution ledger
  scoring.py        Explainable lexical retrieval scoring
examples/
  agent_loop.py     Framework-neutral integration example
docs/
  DESIGN.md         Data model, safety boundaries, roadmap
  LAUNCH.md         Public launch copy and contribution asks
```

## Contributing

The highest-value early contributions are framework adapters, retrieval evaluations, memory-quality datasets, and privacy/security review. Please open an issue with a minimal example and expected behavior. See [DESIGN.md](docs/DESIGN.md) for extension points and [LAUNCH.md](docs/LAUNCH.md) for the project announcement draft.

## License

Apache-2.0. See [LICENSE](LICENSE).

## Acknowledgements

MindMesh is inspired by the broader research direction of recursive self-improvement systems, including [AetherLabsAI/RSIAgent](https://github.com/AetherLabsAI/RSIAgent). It is an independent project and is not affiliated with or endorsed by AetherLabsAI.
