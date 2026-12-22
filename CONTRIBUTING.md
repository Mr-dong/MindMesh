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

Submit changes through a pull request. The main branch rejects direct updates, deletion and force pushes. Use Python 3.12 for the full suite, including the MCP SDK.

```bash
python -m pip install -r scripts/requirements-quality.txt
python scripts/check_quality.py
```

CI and both release builds run the same script. Ruff checks imports, syntax, undefined names and async mistakes. Python warnings fail the tests. Coverage must reach 80% of branches and 70% across statements and branches combined. The branch check uses exact counts before rounding. MCP tests use the SDK and disposable profiles. A separate stdio smoke test exercises handoffs across processes outside that measurement.

## Release review

Before tagging a production release or publishing a bundle, check the GitHub CodeQL results for the candidate commit and the CI results. Resolve findings or document false positives before releasing. Include user-facing changes, upgrade requirements and identifiers of publicly disclosed vulnerabilities fixed in the release in the [release notes](https://github.com/Mr-dong/MindMesh/releases).
