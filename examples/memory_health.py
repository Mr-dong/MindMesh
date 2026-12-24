"""Inspect a synthetic profile and review memory metadata without editing it."""
from pathlib import Path
from tempfile import TemporaryDirectory

from mindmesh import MindMesh


def main():
    with TemporaryDirectory() as root:
        memory = MindMesh.local(Path(root) / "private.sqlite3", namespace="demo",
                                agent_id="personal", clock=lambda: 1_800_000_000)
        memory.remember("Prefer long replies", key="writing.length", source="old chat",
                        confidence=0.3, expected_version=0)
        report = memory.health_report()
        for item in report["candidates"]:
            print(item["key"], item["reasons"], f'version={item["version"]}')


if __name__ == "__main__":
    main()
