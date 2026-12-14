# MindMesh · Personal agent memory

[Repository](https://github.com/Mr-dong/MindMesh) · [Run the demo](../examples/personal_agent.py) · [Connect over MCP](INTEGRATIONS.md)

## English

I built MindMesh around a scheduling mistake that's easy to make. I usually accept meetings from 10 am, but today I can only start at 2 pm. When I ask my assistant to find time tomorrow, which rule does it use?

MindMesh stores a standing preference and a temporary exception separately. It resolves them for the time of the proposed meeting. The same SQLite database can hold a project's next step across sessions. Older writes can be rejected by version, and feedback influences the order of relevant notes.

Run `python -m examples.personal_agent` from the repo to try it without a model key. There's also a stdio MCP server, Python client and local HTTP API. If you find it useful, star the repo or share a fictional example of a preference your assistant keeps getting wrong.

## 中文

我做 MindMesh 的出发点是一个很小的日程问题。平时 10 点能开会，只有今天要等到 14 点。如果我现在让助理约明天，它会不会把今天的例外带到明天？

MindMesh 把长期偏好和临时要求分开保存，按会议发生的时间决定该用哪一条。个人助理还可以记录正在做的任务、换会话后找到下一步，并根据实际反馈调整相关笔记的排序。

克隆仓库后运行 `python -m examples.personal_agent` 就能体验。支持本地 Python、HTTP 和 MCP 接入。如果这个方向对你有帮助，欢迎点 Star，或用虚构对话分享你的助理经常记错的偏好。
