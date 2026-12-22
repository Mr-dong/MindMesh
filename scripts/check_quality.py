"""Run the same analysis and branch-coverage check in CI and both release builds."""
import json
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    if find_spec("mcp") is None:
        raise SystemExit("Install the MCP SDK before running the release checks.")
    python = sys.executable
    subprocess.run([python, "-m", "ruff", "check", "--isolated", "--target-version", "py310",
                    "--select", "E4,E7,E9,F,ASYNC", "mindmesh", "examples", "scripts", "tests"],
                   cwd=ROOT, check=True)
    subprocess.run([python, "-W", "error", "-m", "coverage", "run", "--branch",
                    "--source=mindmesh", "-m", "unittest", "discover", "-s", "tests", "-v"],
                   cwd=ROOT, check=True)
    coverage = [python, "-m", "coverage"]
    subprocess.run([*coverage, "report", "--fail-under=70"], cwd=ROOT, check=True)
    report = subprocess.check_output([*coverage, "json", "-o", "-"], cwd=ROOT)
    totals = json.loads(report)["totals"]
    covered, total = totals["covered_branches"], totals["num_branches"]
    if total < 1:
        raise SystemExit("No branch coverage was recorded.")
    print(f"Branch coverage: {covered}/{total} ({100 * covered / total:.2f}%)", flush=True)
    if 100 * covered < 80 * total:
        raise SystemExit("Branch coverage is below 80%.")


if __name__ == "__main__":
    main()
