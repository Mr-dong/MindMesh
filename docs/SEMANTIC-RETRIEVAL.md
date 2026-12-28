# Local hybrid retrieval and setup checks

[中文说明](#中文说明)

MindMesh defaults to dependency-free lexical retrieval. Opt in to an Ollama embedding model to find related memories even when the query uses different words. The search combines lexical scores with cosine similarity, after resolving active overrides and profile filters.

## Start locally

From a source checkout, install the MCP extra in a virtual environment. Create a new database at a private path.

```bash
python -m pip install '.[mcp]'
python -m mindmesh init --db "$HOME/.mindmesh/personal.sqlite3"
python -m mindmesh doctor --db "$HOME/.mindmesh/personal.sqlite3" --namespace personal
```

The init command refuses to overwrite a file. Doctor opens an existing database read-only and reports integrity and the count of non-forgotten rows in the selected profile. A missing or invalid database produces a nonzero exit code.

## Enable semantic search

Install and start [Ollama](https://docs.ollama.com/), then download a local embedding model such as [bge-m3](https://ollama.com/library/bge-m3). Model downloads consume disk space. The following commands assume Ollama is listening on its default loopback port.

```bash
ollama pull bge-m3
python -m mindmesh doctor --db "$HOME/.mindmesh/personal.sqlite3" --namespace personal --embedding-model bge-m3
python -m mindmesh config openclaw --db "$HOME/.mindmesh/personal.sqlite3" --namespace personal --embedding-model bge-m3
```

For Hermes, replace `openclaw` with `hermes`. Merge the generated entry into your host configuration and restart or reload the host that owns the connection. See [integration instructions](INTEGRATIONS.md). The config command prints a fragment and does not edit host files.

To precompute vectors for an existing profile, run:

```bash
python -m mindmesh index --db "$HOME/.mindmesh/personal.sqlite3" --namespace personal --embedding-model bge-m3 --limit 10000
```

Repeat until `pending` is zero. Search also indexes up to 32 missing effective records per call. A large first search can take longer. Use `--rebuild` once after changing the model behind an existing tag, then repeat without it if more records remain. Rebuild clears this profile's cache for the selected model before repopulating it. The source memories remain intact.

For Python, open a local client with `MindMesh.local(path, namespace="personal", agent_id="personal", embedding_model="bge-m3")`. Call `memory.search("How do I get to work?")` to inspect `retrieval` and `memories`. Existing `recall` returns only the memories. MCP `memory_search` and HTTP `POST /v1/recall` expose the same retrieval metadata. Configure the HTTP server with `python -m mindmesh serve --db PATH --embedding-model bge-m3`. Exact-key context and free-text notes in `memory_context` keep their existing behavior.

## Behavior and privacy

- The embedding client accepts HTTP loopback addresses only and does not follow redirects or use proxy settings. The configured Ollama service receives query text and up to 8,000 characters of each indexed memory. Verify that the service and model are local and trusted. An independently configured service could forward requests.
- Vectors are stored in the same plaintext SQLite database. Updates invalidate derived vectors. Key erasure removes them through a foreign-key cascade. Backups and copies remain outside that operation.
- Search resolves profile, expiry, overrides and filters before ranking. A failed or incompatible embedding service falls back to lexical search and reports the mode. A partly built cache reports `hybrid_partial`.
- Similarity thresholds and ranking weights are fixed heuristics. Check results on your own data. This implementation scans the selected profile in SQLite and is intended for local personal stores.

## Reproduce the retrieval evaluation

```bash
python -m examples.retrieval_benchmark --k 3
python -m examples.retrieval_benchmark --k 3 --model bge-m3 --details
```

The first command runs the lexical baseline without a model. The second compares it with the configured local model using the same synthetic English and Chinese queries in [retrieval_v1.json](../benchmarks/retrieval_v1.json). Reports include aggregate recall and mean reciprocal rank at k, rejection of four unanswerable queries, latency and failures. The `cohorts` breakdown gives raw hit counts and rates for English-to-English and Chinese-to-English queries separately, plus the unanswered-query rejection count. All 20 stored memories are English, so the Chinese cohort measures cross-language retrieval, not native Chinese paraphrase retrieval. `--details` identifies each query's cohort. Equal-score cutoff ties may vary across fresh runs because stored IDs are random. A model failure stops the comparison. This small single-answer dataset is a smoke benchmark and does not establish general superiority over other memory systems.

## 中文说明

默认使用无需模型的词项检索。启用本机 Ollama 嵌入模型后，搜索结合词项和向量相似度。按上面的命令创建数据库、运行诊断、配置宿主。Hermes 使用 `config hermes`，其他 MCP 客户端可用 `config generic`。配置命令仅打印片段，需要合并到宿主配置。

搜索每次最多补建 32 条有效记忆的向量索引。已有大量记忆时可先运行 `index`，直到 `pending` 为零。模型标签内容发生变化后先执行一次 `--rebuild`，后续补建时去掉该参数。模型不可用时自动回退到词项检索，结果中的 `retrieval.mode` 会说明状态。

嵌入客户端只连接 HTTP 回环地址。查询和每条记忆前 8,000 个字符会发送给所配置的 Ollama 服务，请确认服务及模型可信且不会转发数据。向量与正文一起明文保存在 SQLite。修改记忆会清除旧向量，清除字段历史时也会删除对应向量。备份副本仍需单独处理。

评测使用虚构的个人助理数据，20 条记忆均为英文。除总体召回率、平均倒数排名、无答案拒绝率和耗时外，`cohorts` 分别统计英查英、中查英和无答案查询的命中或拒绝数量及比率；中查英不代表中文记忆的同语改写检索。`--details` 标记每条查询的分组。若分数相同，随机 ID 可能使截断位置的排名略有变化。它适合检查改动和比较本地配置，不能证明项目在所有场景中领先。没有安装模型时可先运行词项基线。
