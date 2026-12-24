# Memory health report · 记忆健康报告

The report is a read-only, profile-scoped review aid. It returns identifiers, keys, source labels, versions, confidence, feedback counts, read counts, approximate age and a list of reasons. It never returns note text and never changes the database.

Python:

```python
report = memory.health_report(max_age_days=180, limit=50)
for candidate in report["candidates"]:
    print(candidate["key"], candidate["reasons"])
```

MCP: call `memory_health`. HTTP: POST `/v1/memory-health` with `namespace`, `agent_id` and optional `max_age_days` and `limit`.

The report flags confidence below 0.45, at least two unhelpful votes that outnumber helpful votes, and records at least the requested number of days old with no more than one read. Defaults are 180 days and 50 candidates, with a maximum of 100 results. It examines only the effective current profile values. An active temporary override masks its standing default until expiry. Once an override expires, the default becomes effective and may appear for review.

These are heuristics. A low-confidence or old memory can still be correct. Discuss candidates with the user before using `memory_feedback`, `memory_forget` or `memory_save`. The health tool itself requires no model provider, background job or scheduled service.

本报告按当前档案只读检查，仅返回记录标识、字段、来源标签、版本、可信度、反馈次数、读取次数、大致时间和原因，不返回正文，也不改写或删除记忆。达到任一条件时会建议复核：可信度低于 0.45；无帮助反馈至少两次且多于有帮助反馈；或记录超过设定天数且最多读取过一次。默认检查 180 天，最多返回 50 条。临时值有效时会遮蔽默认值，到期后默认值重新生效。复核建议是启发式判断，请先与用户确认。
