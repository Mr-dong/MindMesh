# Action receipts and key erasure

[中文说明](#中文说明)

## Resume with evidence

Task checkpoints describe the current objective and next step. A receipt records an action the host has already verified, using a stable event ID and a short evidence reference. Before repeating an action after compaction or restart, read the checkpoint and the latest receipts.

```python
task = memory.save_task("podcast", objective="Prepare episode",
                        source="user plan", next_step="Review the draft")
memory.record_receipt("podcast", "draft-saved", action="Draft saved",
                      evidence="draft.md", expected_version=task["version"])
page = memory.list_receipts("podcast", limit=10)
older = memory.list_receipts("podcast", before=page["next"]) if page["next"] else None
```

Use the same event ID and content on retry. An identical retry returns the existing receipt, including after the checkpoint changes. Reusing an ID with different content or a different checkpoint version raises a conflict. New receipts require the current version and an open checkpoint. Receipts are host assertions. MindMesh does not execute actions, validate evidence, grant permission, or guarantee exactly-once effects in external systems. The host should use its own idempotency keys and verify the external state before acting. Avoid secrets in evidence references.

MCP exposes `task_receipt_record` and `task_receipts`. HTTP exposes `POST /v1/task-receipts` and `POST /v1/task-receipts/list`. Requests include the usual namespace and agent ID.

## Erase one key after review

`forget_key` retires a key from recall and retains revision history. For deletion of stored records for one exact key in one profile, first preview the counts and obtain explicit user approval. Then submit the token from that preview.

```python
preview = memory.preview_erasure("writing.style")
# Show preview["counts"] and ask the user to approve this deletion.
result = memory.erase_key("writing.style", preview["token"], confirm=True)
```

The transaction deletes matching memory rows, their revisions and related suggestions, including reviewed suggestions and temporary or forgotten values. Derived embedding vectors are removed with their memory rows. If the selected records change after preview, confirmation fails and a new preview is required. The key and a version floor remain in the database so later writes cannot reuse old versions. A missing key is a no-op.

This is logical deletion from the selected MindMesh tables. It does not securely wipe SQLite pages, WAL files, backups, exports, other profiles, unkeyed notes, task checkpoints, action receipts or host transcripts. Text copied into another key is outside the selection. The host must stop re-ingestion if the user requires it. There is no restore operation for erased rows. The token detects changes and is not an authentication credential.

MCP exposes `memory_erase_preview` and `memory_erase`. HTTP exposes `POST /v1/erasure/preview` and `POST /v1/erasure/confirm`. The latter requires the key, token and boolean `confirm=true`. Keep the HTTP service local or add authentication at the deployment boundary.

Run the synthetic example with `python -m examples.memory_lifecycle`.

## 中文说明

任务检查点保存目标和下一步。宿主验证某个动作完成后，可以用稳定的事件 ID 和证据引用记录行动凭据。会话压缩或重启后，先读取检查点和最近的凭据，再决定是否重复执行。相同内容的重试返回原记录，冲突的事件 ID 或过期版本会报错。凭据由宿主提供，MindMesh 不执行动作、不验证外部证据，也不保证外部操作恰好执行一次。宿主仍需使用外部系统的幂等机制并核实状态。证据引用中不要放入秘密。

`forget_key` 会让字段退出召回，修订历史仍然保留。需要删除一个档案下某个精确字段的存储记录时，先调用 `preview_erasure` 展示数量，取得用户明确同意后再调用 `erase_key` 并传入令牌和 `confirm=True`。预览后记录有变化时需重新预览。清除范围包括该字段的当前值、临时值、已遗忘值、修订和关联建议。数据库会保留字段名及版本下限，防止旧版本号再次出现。

这是对指定表的逻辑删除。SQLite 空闲页、WAL、备份、导出、其他档案、无键笔记、任务检查点、行动凭据和宿主对话不在清除范围内。其他字段里复制的文本也不会被发现。宿主需要自行控制重新导入。已清除记录无法通过本工具恢复。令牌用于检查数据变化，不能替代身份验证。

Python、MCP 和 HTTP 接口名称见上文。可运行 `python -m examples.memory_lifecycle` 查看仅使用虚构数据的示例。
