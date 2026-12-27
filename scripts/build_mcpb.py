"""Build a deterministic source bundle and matching MCP Registry metadata with Python 3.11+."""

import hashlib
import json
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(out):
    manifest = json.loads((ROOT / "mcpb/manifest.json").read_text(encoding="utf-8"))
    spec = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    version = spec["version"]
    for path in ("pyproject.toml", "mcpb/pyproject.toml"):
        if tomllib.loads((ROOT / path).read_text(encoding="utf-8"))["project"]["version"] != version:
            raise ValueError(f"Version mismatch in {path}")
    if manifest["version"] != version:
        raise ValueError("Version mismatch in manifest.json")
    out.mkdir(parents=True, exist_ok=True)
    bundle = out / "mindmesh.mcpb"
    # No working directories, databases or environment files enter this archive.
    entries = {n: ROOT / "mcpb" / n for n in ("manifest.json", "start.py", "pyproject.toml")}
    entries["LICENSE"] = ROOT / "LICENSE"
    for module in ("__init__", "__main__", "api", "diagnostics", "erasure", "health", "launcher", "mcp_server", "receipts", "scoring", "semantic", "server", "store", "transfer"):
        path = f"mindmesh/{module}.py"
        entries[path] = ROOT / path
    with zipfile.ZipFile(bundle, "w") as archive:
        for name, path in sorted(entries.items()):
            data = path.read_text(encoding="utf-8").encode("utf-8")
            entry = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    url = f"https://github.com/Mr-dong/MindMesh/releases/download/mcpb-v{version}/{bundle.name}"
    spec["packages"] = [{"registryType": "mcpb", "identifier": url,
                         "fileSha256": digest, "transport": {"type": "stdio"}}]
    (out / "server.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    (out / "SHA256SUMS").write_text(f"{digest}  {bundle.name}\n", encoding="ascii")
    return bundle


if __name__ == "__main__":
    print(build(ROOT / "dist/mcpb"))
