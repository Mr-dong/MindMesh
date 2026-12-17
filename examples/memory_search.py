"""Find a forgotten task key using a local SQLite profile and no model."""

from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


def demo(path):
    first = MindMesh.local(path, namespace="private", agent_id="personal")
    first.remember("确认嘉宾的录音时间", key="task.podcast.next", kind="task",
                   tags=["播客", "personal"], source="user-confirmed")
    first.remember("确认写作大纲", key="task.newsletter.next", kind="task",
                   tags=["newsletter", "personal"], source="user-confirmed")
    first.remember("把录音检查清单放在笔记首页", kind="procedure", tags=["播客"])
    first.remember("Confirm the sound check", key="task.live_show.next", kind="task",
                   tags=["live-show"], source="user-confirmed")

    second = MindMesh.local(path, namespace="private", agent_id="personal")
    matches = second.recall("上次播客做到哪了", kinds=["task"], tags=["personal"], max_chars=200)
    for item in matches:
        print(item["key"], item["text"])

    matches = second.recall("live show", kinds=["task"], limit=1, max_chars=200)
    for item in matches:
        print(item["key"], item["text"])


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        demo(Path(directory) / "memory.sqlite3")
