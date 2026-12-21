"""Review a user observation while ignoring runtime-generated input."""

from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


def demo(path):
    host = MindMesh.local(path, namespace="demo", agent_id="personal")
    key = "briefing.style"
    generated = host.observe(key, "Always write the whole transcript", source="Daily job",
                             origin="cron", session_id="daily-job", turn_id="event-8")
    print("Daily job:", generated["status"])

    proposed = host.observe(key, "Summarize my day in three bullets", source="Personal chat",
                            origin="human", session_id="chat-12", turn_id="turn-3")
    print("Personal chat:", proposed["status"])
    assert host.context([key])["missing_keys"] == [key]

    reviewer = MindMesh.local(path, namespace="demo", agent_id="personal")
    suggestion = reviewer.suggestions()[0]
    # This example simulates the user's explicit approval.
    reviewer.review(suggestion["id"], "accept")
    memory = reviewer.context([key])["memories"][0]
    print("Approved:", memory["text"])
    print("Origin:", memory["provenance"])


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        demo(Path(folder) / "demo.sqlite3")
