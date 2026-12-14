# Public launch kit

## Short description

MindMesh is an open, self-hostable memory sidecar for AI agents. It gives agents portable long-term memory, bounded context retrieval, evidence-backed updates, and an auditable path for learning from feedback.

## Launch post

Open-source agents can act, but too many still forget useful context between runs. I built **MindMesh**, a small self-hosted memory layer that plugs into existing agents over plain HTTP or Python.

MindMesh stores compact reusable memories, retrieves a bounded context for each task, records whether a memory helped, and keeps a revision trail when knowledge changes. It is framework-neutral and local-first. The current early foundation uses SQLite and explainable lexical retrieval; embeddings, adapters, and evaluation benchmarks are on the roadmap.

The goal is practical: make agent memory portable, inspectable, and safer to improve instead of hiding it inside one framework or silently trusting every generated note.

Repository: https://github.com/Mr-dong/MindMesh

If this is useful, please ⭐ the repo, try the quick start, open an issue with your agent/framework, or contribute an adapter or retrieval evaluation. Early feedback will shape the API.

## Discovery topics

`agent-memory`, `ai-agents`, `llm`, `context-management`, `memory`, `self-hosted`, `sqlite`, `python`, `langchain`, `autogen`, `crewai`

## Suggested launch sequence

1. Publish the public repository with a working quick start and issue templates.
2. Share the launch copy with the repo URL in channels where the author participates (for example, X, Reddit communities that permit project posts, and relevant Discord/Slack communities).
3. Ask early users to report framework, task type, and failure mode so adapter and evaluation priorities come from real usage.

Do not claim benchmark gains or broad framework integrations until those adapters and evaluations exist.
