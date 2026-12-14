<p align="center">
  <h1 align="center">MindMesh</h1>
  <strong>让每个 AI Agent 都拥有持久、可进化的记忆。</strong>
</p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong></p>

<p align="center">一个可自托管、跨框架的 Agent 记忆外挂：主动记忆、按需召回、根据反馈更新，并让每次变化都可检查、可追溯。</p>

---

## MindMesh 是什么？

MindMesh 是一个独立的 Agent 记忆服务，可通过标准 HTTP API 或 Python 客户端嵌入现有 Agent。它帮助 Agent 保存有用事实与经验，在新任务中取回相关上下文，并根据任务结果更新记忆。接入时不需要替换 Agent 已有的模型、工具或编排框架。

```text
任意 Agent → MindMesh API → 记忆存储与检索 → 有限上下文返回 Agent
                              ↘ 反馈、证据与修订历史
```

## 它解决什么问题？

开源 Agent 往往能完成当前任务，却很难持续记住跨会话信息。完整历史放入提示词会增加成本和噪声；不同框架自带的记忆实现难以迁移；自动提取的猜测可能被误当作长期事实；记忆过期或彼此冲突时，缺少证据、治理和回滚机制。任务反馈也常常停留在一次性对话里，无法积累成可复用经验。

MindMesh 将记忆作为可独立部署的公共层：Agent 可以主动提交候选记忆，按任务检索有限上下文，使用后反馈是否有效。系统按证据更新状态，并保留来源、置信度和修订历史。这里的“自我进化”指持续改善记忆及其检索效果，不是训练模型权重，也不是不受约束地改写 Agent。

## 架构

<p align="center"><img src="docs/architecture.svg" alt="MindMesh 架构：Agent 连接记忆 API，服务将记忆写入 SQLite，并通过证据与修订账本进行可控演进" width="940" /></p>

架构分为四部分：

| 部分 | 职责 |
| --- | --- |
| Agent / 框架 | 在任务前查询记忆，在任务后提交稳定知识与反馈 |
| MindMesh API | 提供统一 JSON/HTTP 接口、命名空间隔离、采集策略和上下文组装 |
| 记忆存储 | 当前基础版本使用 SQLite，保存候选记忆、事实、来源、置信度、标签和反馈 |
| 演进账本 | 保存记忆修订记录，支持检查、晋升、遗忘与导出 |

## 核心能力

- **跨框架外挂：** HTTP 接口不依赖特定 Agent 框架；Python SDK 可用于快速接入。
- **主动记忆：** 显式提交偏好、事实、流程、决策和经验，避免盲目保存完整对话。
- **上下文管理：** 以相关度、置信度和时间新鲜度排序，并限制返回数量。
- **反馈驱动进化：** 记录有帮助、无帮助或纠正反馈；有证据的候选内容才能晋升。
- **记忆治理：** 检查记录、追溯变更、导出数据、遗忘过时内容。
- **本地优先：** 当前版本只需 Python 和 SQLite，不要求外部数据库或模型服务。

## 记忆如何进化

<p align="center"><img src="docs/memory-lifecycle.svg" alt="MindMesh 记忆演进：观察成为候选记忆，经后续任务反馈后，有证据支持的内容晋升并保留修订历史" width="940" /></p>

1. **记录观察：** Agent 把稳定且可能复用的知识提交为候选记忆，并附带来源与置信度。
2. **在任务中使用：** 后续任务按需召回有限条目，减少上下文噪声。
3. **收集反馈：** 根据执行结果或用户纠正，标记记忆是否有效。
4. **更新状态：** 有支持证据的候选内容可晋升；弱证据或冲突内容保持待观察。
5. **追溯与回退：** 每次更新保留修订记录，可检查、导出或遗忘。

**边界说明：** 当前版本的晋升规则是基础示例，不代表完整的自动评估系统。语义向量检索、矛盾检测、策略学习和公开评测基准仍在路线图中。项目不会声称尚未实现的模型训练或评测收益。

## 快速开始

需要 Python 3.10+，无需第三方依赖：

```bash
git clone https://github.com/Mr-dong/MindMesh.git
cd MindMesh
python -m mindmesh serve --host 127.0.0.1 --port 8765
```

另开终端保存记忆并召回相关内容：

```bash
curl -X POST http://127.0.0.1:8765/v1/memories \
  -H 'content-type: application/json' \
  -d '{"namespace":"demo","agent_id":"assistant","type":"preference","text":"用户偏好简洁并包含具体示例","source":"conversation","confidence":0.9,"tags":["style"]}'

curl -X POST http://127.0.0.1:8765/v1/recall \
  -H 'content-type: application/json' \
  -d '{"namespace":"demo","agent_id":"assistant","query":"回答风格偏好是什么？","limit":5}'
```

Python SDK 示例：

```python
from mindmesh import MindMesh

memory = MindMesh("http://127.0.0.1:8765", namespace="my-product", agent_id="support-agent")
memory.remember("账单导出入口在 设置 → 数据", kind="procedure", source="verified-task")
context = memory.recall("在哪里导出账单？", limit=5)
prompt_context = "\n".join(f"- {item['text']}" for item in context)
```

## 接入任意 Agent 的方式

```text
任务开始：POST /v1/recall  → 把返回的有限记忆作为上下文
任务完成：POST /v1/memories → 记录可复用事实或经验
获得结果：POST /v1/feedback → 反馈哪些记忆有帮助或需要纠正
```

LangChain、LlamaIndex、AutoGen、CrewAI、本地 Agent 或自研 Agent 都可以调用标准 HTTP JSON API。MindMesh 核心不要求安装这些框架；具体框架适配器可作为薄封装独立添加。

## API 概览

| 接口 | 用途 |
| --- | --- |
| `GET /health` | 检查服务状态 |
| `POST /v1/memories` | 创建或合并候选记忆 |
| `POST /v1/recall` | 按查询召回记忆，最多返回 20 条 |
| `POST /v1/feedback` | 记录有帮助、无帮助或纠正反馈 |
| `GET /v1/memories/{id}` | 查看记忆及修订历史 |
| `POST /v1/memories/{id}/promote` | 晋升有反馈证据支持的候选记忆 |
| `POST /v1/memories/{id}/forget` | 软删除记忆 |
| `GET /v1/export?namespace=...` | 导出指定命名空间数据 |

所有写入和读取均应提供 `namespace` 与 `agent_id`，以隔离不同产品和 Agent 的记忆。

## 项目状态与路线图

当前处于早期基础版本：本地 HTTP 服务、SQLite 存储、基础词项检索、Python 客户端、反馈和修订账本已实现。提交纠正反馈时可附上 `corrected_text`，系统会更新记忆文本并保存修正前后的修订快照。

- [x] 本地记忆 API 与 Python 客户端
- [x] 命名空间、来源、置信度、标签、反馈和修订历史
- [x] 基础相关度与时间新鲜度排序
- [ ] Embedding 接口和可选向量数据库
- [ ] LangChain、CrewAI、AutoGen、LlamaIndex 适配示例
- [ ] 矛盾检测、时间衰减和留存策略
- [ ] 可复现的记忆进化评测基准
- [ ] 认证、多租户和生产部署方案

## 安全与隐私

服务默认绑定 `127.0.0.1`，当前版本尚未提供身份认证或多租户授权。不要在没有可信认证网关的情况下暴露到不可信网络。避免保存凭据、密钥、私有思维链或完整对话；生产环境还需配置访问控制、加密、留存期限、备份与删除策略。详细设计见 [`docs/DESIGN.md`](docs/DESIGN.md)。

## 参与贡献

欢迎贡献框架适配、检索评估、记忆质量数据集和隐私安全审查。请通过 GitHub Issues 提供最小复现和预期行为。项目发布介绍与传播文案见 [`docs/LAUNCH.md`](docs/LAUNCH.md)。

## 致谢

MindMesh 受到递归自我改进与 Agent 记忆研究方向启发，包括 [AetherLabsAI/RSIAgent](https://github.com/AetherLabsAI/RSIAgent)。MindMesh 是独立项目，与 AetherLabsAI 无隶属或背书关系。

## License

Apache-2.0，详见 [LICENSE](LICENSE)。
