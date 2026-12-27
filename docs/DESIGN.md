# MindMesh memory API

# Conditional context reads

`POST /v1/context-if-changed` accepts a scoped list of exact keys, an optional previous token, and optional limit and character budget. It returns `changed`, `token` and `context`. The context is null when unchanged. The SHA-256 token is derived from the request scope and selected snapshot, excluding usage counters. Expiration is evaluated at read time. This is a read-only snapshot check and does not deliver a stream of events or update host prompts automatically.

[Personal agent examples](../README.md) · [MCP setup](INTEGRATIONS.md) · [简体中文](../README-CN.md)

## Profiles and storage

For an embedded assistant, use `MindMesh.local("assistant.sqlite3", namespace="me", agent_id="personal")`. For HTTP, start `python -m mindmesh serve --db ./assistant.sqlite3` and use `MindMesh(namespace="me", agent_id="personal")`. Both paths use the same request handler and SQLite schema.

A profile is the pair `(namespace, agent_id)`. The MCP process binds that pair at startup. HTTP trusts the caller to supply both values. Use separate databases for separate trust boundaries and keep the unauthenticated HTTP service on loopback. Administrative export and audit views can include expired and forgotten text. The MCP tools omit those views.

On first open, the store adds nullable `key` and `expires_at` columns plus `version` with default 1. Existing memories remain searchable unkeyed notes. Existing snapshots retain their original fields. Stop older writers before upgrading and back up the file. An older server does not understand overrides.

## HTTP reference

Every POST accepts a JSON object including `namespace` and `agent_id`. Pass both in the query string for GET detail. Write requests return `{"memory": ...}` unless noted. Errors use `{"error": ...}`.

| Request | Fields and result |
| --- | --- |
| `GET /health` | Service liveness |
| `POST /v1/memories` | `text` plus optional `type`, `key`, `expires_at`, `source`, `confidence`, `tags` and `expected_version` |
| `POST /v1/keys` | Optional `prefix` and `after`. Up to 50 effective names plus a `next` cursor |
| `POST /v1/suggest` | `key`, `text`, `source`, optional `kind` and `expires_at`. Queue a suggestion without changing active memory |
| `POST /v1/observe` | Capture a host-labeled human observation for review. Returns `status` with either `suggestion` or an ignore reason |
| `POST /v1/suggestions` | Optional `limit` (1–100). List pending suggestions for the profile |
| `POST /v1/review` | `id` and `decision` (`accept` or `dismiss`). Acceptance checks the captured target version atomically |
| `POST /v1/context` | Up to 20 ordered `keys` and/or `query`. Optional `at`, `limit` and `max_chars`. Returns memories, used_chars, missing_keys and omitted_keys |
| `POST /v1/recall` | `query` over effective text, keys and tags. Optional `limit`, `max_chars`, `kinds` and `tags`. Returns `memories` and `retrieval` mode metadata |
| `POST /v1/tasks` | List checkpoint summaries. Optional `status`, `after` and `limit`. Returns `tasks` and `next` |
| `GET /v1/tasks/{task_id}` | Read one task checkpoint in the requested profile |
| `POST /v1/tasks/{task_id}` | Replace a checkpoint with the expected version. See field requirements below |
| `POST /v1/task-receipts` | Record a host-verified action with `task_id`, `event_id`, `action`, `evidence` and `expected_version` |
| `POST /v1/task-receipts/list` | List receipts newest first with `task_id`, optional `before` and `limit` |
| `POST /v1/feedback` | `memory_id`, `outcome`, optional `note` and `expected_version`. Corrections require `corrected_text` |
| `POST /v1/memory-health` | Optional `max_age_days` and `limit`. Read-only review candidates for one profile, without memory text |
| `POST /v1/transfer/export` | Explicit `keys`. Returns current selected fields in a versioned transfer packet |
| `POST /v1/transfer/stage` | One-entry `packet` and descriptive `source`. Creates a pending suggestion that requires `POST /v1/review` |
| `GET /v1/memories/{id}` | Current record with a `revisions` array in write order |
| `POST /v1/memories/{id}/promote` | Requires more helpful than unhelpful votes. Optional `expected_version` and `note` |
| `POST /v1/memories/{id}/forget` | Retire one record. Retiring an override reveals any default. Optional `expected_version` and `note` |
| `POST /v1/forget-key` | `key` and optional `expected_version`. Retire both layers atomically. Returns a `forgotten` count |
| `POST /v1/erasure/preview` | Preview counts and a token for one exact `key` in the profile |
| `POST /v1/erasure/confirm` | Delete previewed rows with `key`, `token` and `confirm=true`. Changed snapshots cause a conflict |
| `GET /v1/export?namespace=me&agent_id=personal` | Administrative export. Omitting `agent_id` exports the whole namespace, including all agents |

```bash
curl -s http://127.0.0.1:8765/v1/memories \
  -H 'Content-Type: application/json' \
  -d '{"namespace":"demo","agent_id":"personal","key":"briefing.style","type":"preference","text":"Three bullets, then one next step.","source":"user","expected_version":0}'
curl -s http://127.0.0.1:8765/v1/context \
  -H 'Content-Type: application/json' \
  -d '{"namespace":"demo","agent_id":"personal","keys":["briefing.style","task.podcast.next"],"max_chars":300}'
```

## Structured task checkpoints

Task checkpoints persist independently of free-text memory and are read by a stable `task_id`. IDs contain 1–96 lowercase ASCII letters, digits, dots, underscores or hyphens, starting with a letter or digit. A task belongs to one `(namespace, agent_id)` profile. Each write replaces the checkpoint in full and returns `{"task": ...}` with the new version and updated timestamp.

| Field | Use |
| --- | --- |
| `objective`, `source` | Required. Up to 240 characters each. Give a goal and a short traceable reference or description |
| `progress` | Up to 1,200 characters of confirmed progress |
| `status` | `active`, `blocked` or `done` |
| `next_step`, `blocker` | Up to 400 characters each. An active task needs a next step. A blocked task needs a blocker. Clear both when done |
| `expected_version` | Required. Use 0 for creation and the last read version for replacement. An obsolete version produces HTTP 409 or a local `VersionConflict` |

List results contain IDs, objectives, statuses, versions and update times. The default view contains active and blocked tasks. Pass `status="done"` to list completed tasks. Results are ordered by ID. The limit defaults to 10 and accepts 1–20. Pass the returned `next` as `after` to continue. Use exact task lookup for progress and blockers.

Opening a database from an earlier version creates the checkpoint table on startup. Existing memories, including older `task.*` keys, keep their existing behavior. Checkpoint lookups return the current snapshot. The SQLite backup includes the table. The existing JSON memory export and search operate on the memory table.

## Resolving preferences and deadlines

A named key has at most one live default and one temporary override. Both take effect immediately. An override applies strictly before its deadline. Resolve it again for each proposed event using `at`. Omit `at` for now. Both timestamps require ISO 8601 with an explicit offset and must be in the future. Responses show UTC. The service does not infer the meaning of “tonight”, schedule future activation or maintain recurring rules.

| Intent | Keyed write | Expected version |
| --- | --- | --- |
| Create a default | Omit `expires_at` | 0 |
| Add first temporary exception | Supply `expires_at` | 0 |
| Change an exception | Supply its new deadline | Current exception's `version` |
| Change the standing rule | Omit `expires_at` | Current default's `version`, or `default_version` while masked |

A version identifies text and its deadline. Feedback votes and usage counters do not increment it. Supplying `expected_version` prevents overwriting a different version of the target layer. For legacy Python and HTTP clients omission permits unconditional writes. MCP uses create-only by default. A mismatch raises `VersionConflict` locally or returns HTTP 409. Re-read and resolve the conflict. An expired override counts as absent for creation. Reusing its slot assigns a fresh version.

## Context budget and ranking

`context` defaults to 10 items and 1,200 Unicode characters of memory text. `recall` defaults to five items without a character cap. The item limit is clamped to 1–20. The MCP context tool accepts up to 8,000 characters. JSON, metadata and the rest of the model prompt need their own budget.

Requested keys come first in caller order. Values that cannot fit are skipped whole. Resolve `omitted_keys` with a narrower request or a larger budget. Ask the user for necessary `missing_keys`. The optional context query searches unkeyed notes only. Free-text recall also searches visible keyed values. Revisions and pending suggestions stay outside both retrieval paths.

Default search requires lexical overlap with the text, key or a tag. It normalizes Unicode width and case, matches words and Chinese characters, and gives adjacent Chinese character pairs more weight. The lexical score is the better of the text match and the strongest label match scaled by 0.8. The base score combines this signal (72%), confidence (18%) and freshness (10%, exponential decay over 180 days). Multiply by `1 + 0.15 × (helpful − unhelpful) / (helpful + unhelpful + 2)` and cap at 1. Feedback adjusts matching memories. Exact key lookup follows the current time rules.

With a configured local Ollama model, recall also uses normalized cosine similarity. Similarity above 0.45 is scaled to the range 0–1 and combined with the lexical score at weights 55% and 45%. The service caches vectors per model and memory, invalidates them on updates and removes them on erasure. It reports partial indexing or lexical fallback in `retrieval`. See the [semantic retrieval guide](SEMANTIC-RETRIEVAL.md) for setup and limits.

Pass `kinds` to match any of the given stored types. Pass `tags` to require every given tag after width and case normalization. Kind names match exactly. Empty lists leave those filters open. MCP exposes this path as `memory_search`. The query is still required with filters.

## Suggested memories

Use `memory.suggest(key, text, source="...")` for an uncertain observation. Display the pending items from `memory.suggestions()` and call `memory.review(id, "accept")` or `"dismiss"` after the user's decision. Suggestions are scoped to the same profile and excluded from context until accepted. Repeating an identical suggestion returns its existing state, including a dismissal. Acceptance uses the target layer's version at suggestion time. If it changed, the operation leaves the suggestion pending and raises a conflict. An expired temporary suggestion must be dismissed. The queue stores source and text in plaintext. The host is responsible for obtaining consent and avoiding sensitive data.

### Observation provenance

`observe` accepts `origin`, `session_id`, `turn_id`, and the same memory fields as `suggest`. The exact origin `human` is eligible for review and requires both IDs. Use opaque references up to 128 characters without whitespace or control characters. Any other origin, including absence, receives `{"status":"ignored","reason":"non_human_origin"}` before any suggestion is written. For a human observation, `status` mirrors the suggestion's state. Resubmitting the same session, turn, key and layer returns the first stored proposal, even if extraction wording changes.

Approval stores `provenance` with the current memory. Python and HTTP reads can inspect it. Corrections preserve previous provenance in the revision history and clear it from the corrected version. Existing databases acquire a nullable column on open, and existing memories read as before. The source IDs are stored with data and backups. Use non-sensitive IDs from the host, where the event origin is established. Explicit memory writes and manual suggestions keep their existing behavior.

## Feedback and recovery

Use feedback on the exact version consumed. A text change records before and after snapshots, clears votes and usage, and returns the record to candidate status. Review prior text before writing a new correction. This preserves the change history and the current deadline.

```python
item = memory.get(memory_id)
older = next(r for r in reversed(item["revisions"]) if r["action"] == "correction_before")
memory.feedback(memory_id, "correction", note="Restore reviewed text",
                corrected_text=older["snapshot"]["text"], expected_version=item["version"])
```

Forget is a soft deletion. Feedback cannot reactivate forgotten or expired records. SQLite files and backups remain sensitive. No training, automatic chat extraction or third-party model call occurs inside MindMesh.
