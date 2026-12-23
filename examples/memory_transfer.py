"""Move a selected preference between two profiles after explicit review."""
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


def main():
    with TemporaryDirectory() as root:
        path = Path(root) / "demo.sqlite3"
        writer = MindMesh.local(path, namespace="demo", agent_id="writer")
        planner = MindMesh.local(path, namespace="demo", agent_id="planner")
        writer.remember("Use short paragraphs", key="writing.style", kind="preference",
                        source="user", expected_version=0)
        packet = writer.export_transfer(["writing.style"])
        proposal = planner.stage_transfer(packet, source="writer profile")["suggestion"]
        assert planner.context(["writing.style"])["missing_keys"]
        # Simulate the user's explicit approval in this synthetic example.
        planner.review(proposal["id"], "accept")
        print(planner.context(["writing.style"])["memories"][0]["text"])


if __name__ == "__main__":
    main()
