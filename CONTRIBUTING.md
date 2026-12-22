# Contributing

Bug reports and focused pull requests are welcome. Use [GitHub Issues](https://github.com/Mr-dong/MindMesh/issues) for reproducible bugs and feature requests. Report security issues using [SECURITY.md](SECURITY.md).

## Development

Use Python 3.10 or newer. From the repository root run

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[mcp]'
python -m unittest discover -s tests -v
python -m examples.context_refresh
python -m examples.mcp_handoff
```

Add tests for behavior changes. Use synthetic data in examples and tests. Keep user memories, credentials and database files out of commits. Document changes to public APIs in both README languages and the API guide.

## Quality checks

Submit changes through a pull request. The main branch rejects direct updates, deletion and force pushes. The CI job on Python 3.12 checks imports, syntax, undefined names and async mistakes with Ruff, treats Python test warnings as errors and reports combined line and branch coverage. Fix reported problems before merging. The coverage floor is 70% for the in-process suite. Separate MCP subprocess checks run outside that measurement.

```bash
python -m pip install ruff==0.17.8 coverage==7.18.0
python -m ruff check --isolated --target-version py310 --select E4,E7,E9,F,ASYNC mindmesh examples scripts tests
python -W error -m coverage run --branch --source=mindmesh -m unittest discover -s tests -v
python -m coverage report --fail-under=70
```
