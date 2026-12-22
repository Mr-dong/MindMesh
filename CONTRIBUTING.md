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
