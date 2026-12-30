"""Offline check: each planned MCP Registry submission must have a unique name/version."""
import argparse
import json
from pathlib import Path


def check(paths):
    seen = {}
    for path in paths:
        spec = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(spec, dict):
            raise ValueError(f"{path}: expected a server.json object")
        name, version = spec.get("name"), spec.get("version")
        if not all(isinstance(value, str) and value.strip() for value in (name, version)):
            raise ValueError(f"{path}: name and version must be nonempty strings")
        identity = (name, version)
        if identity in seen:
            raise ValueError(
                f"Duplicate registry publication {name}@{version}: {seen[identity]} and {path}. "
                "Choose one submission (with all intended packages) or distinct server versions."
            )
        seen[identity] = path
    return len(seen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("specs", nargs="+", type=Path, help="one JSON file per planned publication")
    args = parser.parse_args()
    try:
        count = check(args.specs)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"{count} distinct planned registry publications (offline only).")


if __name__ == "__main__":
    main()
