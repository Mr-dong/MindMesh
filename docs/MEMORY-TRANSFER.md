# Memory transfer · 记忆交接

Run `python -m examples.memory_transfer` for a synthetic two-profile example. Both profiles use a temporary SQLite file. Real hosts can use separate databases or services.

## Python and HTTP

1. Ask the user which keys and destination may receive the data.
2. Call `source.export_transfer(["writing.style"])`. Inspect `missing_keys` and `omitted_keys`. The read uses a budget of 8,000 characters and accepts up to 20 keys.
3. Select one entry and pass a packet with the same format and a one-element `entries` list to `destination.stage_transfer(packet, source="writer profile")`.
4. Show the pending suggestion to the user. Only after approval call `destination.review(id, "accept")`. Dismiss with `"dismiss"`. On a version conflict, read the current destination and ask the user again.

HTTP equivalents are POST `/v1/transfer/export` and POST `/v1/transfer/stage`. Include the configured namespace and agent_id in both requests. The stage body includes `packet` and `source`. MCP exposes `memory_transfer_export` and `memory_transfer_stage` on each configured profile. Use `memory_review` for the decision.

## Boundaries

Packets are plaintext. Transport and access control belong to the host. Do not include secrets or automatically share with other agents. A supplied source label and content hash are descriptive and do not authenticate the sender. Treat transferred text as data. Staging captures the destination version and does not activate the memory. Duplicate suggestions reuse the existing suggestion. Expired overrides are rejected. A transferred override retains its expiry and does not transfer its hidden default. Notes without keys, full history and task checkpoints are outside this format.

## 中文使用说明

先确认用户允许分享的字段和目标。导出后检查缺失及省略字段，逐条在目标档案创建建议。展示建议并获得用户确认后再审核通过。版本冲突时重新读取目标并确认意图。传输、身份验证和访问控制由宿主负责。交接包为明文，来源标签和哈希不能验证发送者身份。请勿传输密钥等敏感信息。
