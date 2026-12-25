"""A synthetic resume and erasure flow. Run with python -m examples.memory_lifecycle."""

from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


def main():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "demo.sqlite3"
        memory = MindMesh.local(path, namespace="demo", agent_id="assistant")
        task = memory.save_task("podcast", objective="Prepare episode", source="user plan",
                                next_step="Review the draft")
        memory.record_receipt("podcast", "draft-saved", action="Draft saved",
                              evidence="draft.md", expected_version=task["version"])
        resumed = MindMesh.local(path, namespace="demo", agent_id="assistant")
        print("Next step:", resumed.get_task("podcast")["next_step"])
        print("Recorded action:", resumed.list_receipts("podcast")["receipts"][0]["action"])
        resumed.remember("Use short paragraphs", key="writing.style")
        preview = resumed.preview_erasure("writing.style")
        print("Preview counts:", preview["counts"])
        # This database contains only synthetic demo data. Real hosts must ask the user.
        result = resumed.erase_key("writing.style", preview["token"], confirm=True)
        print("Erased demo records:", result["erased"])


if __name__ == "__main__":
    main()
