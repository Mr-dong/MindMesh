# MindMesh design notes

## Scope

MindMesh is a memory service that sits beside an agent. It is not an agent runtime, model, or autonomous code-modification system. The integration surface is JSON/HTTP, and the current implementation is an early local, single-process foundation.

## Memory lifecycle

`candidate → retrieved → feedback recorded → verified or forgotten`. A candidate is not automatically treated as truth. Promotion currently requires at least one more helpful than unhelpful vote. A correction supplies replacement text; the store records snapshots before and after updating the candidate, so the change remains auditable. The revision table also records create, reinforcement, feedback, promotion, and forgetting events.

## Data and privacy

SQLite stores namespace and agent identifiers with each record. The local service has no authentication, encryption-at-rest, or multi-tenant authorization layer yet. Keep it on loopback or behind a trusted authenticated proxy. Avoid capturing secrets, credentials, private chain-of-thought, or full transcripts. A production deployment needs tenant authorization, retention controls, encryption, backups, and deletion policy.

## Retrieval

The first backend uses deterministic token overlap, confidence, and a 180-day freshness curve. This is an explainable baseline, not a claim of semantic retrieval quality. `scoring.score` is the replacement seam for embeddings or hybrid ranking. Retrieval is capped at 20 records so an integration cannot accidentally flood a prompt.

## Safe evolution

Evolution means improving which memory is retained and how it is retrieved, based on observed outcomes. It does not mean rewriting model weights or granting the memory service arbitrary tool access. Updates preserve revisions; promotion is gated; forgetting is soft deletion. A future autonomous evaluator should emit a proposed change, evidence, expected impact, and rollback reference. Deployment policy should be able to require human approval.

## Compatibility contract

Adapters should only depend on `remember`, `recall`, and `feedback`. Keep framework-specific imports out of the core package. Stable fields: namespace, agent_id, memory id, type, text, source, confidence, tags, status, and timestamps.

## Limitations and next evaluations

The current foundation does not yet provide vector search, contradiction resolution, concurrent multi-host guarantees, authenticated tenancy, or a benchmark suite. Before making quality claims, evaluate recall precision/coverage, stale-memory harm, correction propagation, token-budget savings, and forgetting behavior on a published dataset with baselines.
