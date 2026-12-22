"""Run two independent sessions against a temporary shared memory file."""

from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


def main():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "shared.sqlite3"
        assistant = MindMesh.local(path)
        other = MindMesh.local(path)
        original = other.remember("Meetings after 10", key="meeting.time", expected_version=0)["memory"]
        first = assistant.context_if_changed(["meeting.time"])
        print("Initial:", first["context"]["memories"][0]["text"])
        print("Unchanged:", not assistant.context_if_changed(["meeting.time"], token=first["token"])["changed"])
        other.remember("Meetings after 11", key="meeting.time", expected_version=original["version"])
        updated = assistant.context_if_changed(["meeting.time"], token=first["token"])
        print("Refreshed:", updated["context"]["memories"][0]["text"])


if __name__ == "__main__":
    main()
