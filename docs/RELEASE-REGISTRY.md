# Publishing to the MCP Registry

The [official registry](https://registry.modelcontextprotocol.io/) verifies namespace control and links to installable packages. A listing does not certify security.

## GitHub release bundle

Run the **Publish MCP bundle** workflow on main for a new version. It builds a source-only MCPB 0.4 archive from an explicit file list, tests two independent stdio processes, and publishes a GitHub release named `mcpb-v<version>`. The release includes its SHA-256 checksum and the exact `server.json` submitted via GitHub OIDC. The workflow verifies the public download before registration. Re-running the same version checks existing assets and refuses to replace them.

Use a host supporting MCPB 0.4 and uv. The first launch downloads dependencies from PyPI. The server runs locally with a personal profile in `~/.mindmesh/memory.sqlite3`. Treat all clients using this profile as trusted. For separate profiles, see [the stdio guide](INTEGRATIONS.md). The archive is unsigned. Compare the checksum before installing.

To reproduce the archive from the tagged source, use Python 3.11+ in a clean environment with uv on PATH.

```bash
python -m pip install 'mcp==2.3.0'
python scripts/build_mcpb.py
python scripts/test_mcpb.py
```

The source tree's `server.json` is the template for the separate PyPI workflow. The bundle builder uses its name, repository, description and version, then replaces the install entry with the GitHub release URL and the hash of the finished bundle. Update all version fields together. Allocate a distinct registry version to each publication method.

## Optional PyPI route

1. Create or sign in to a [PyPI](https://pypi.org/) account. Check that `mindmesh-agent-memory` is available.
2. Add a [pending trusted publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) for project `mindmesh-agent-memory`, owner `Mr-dong`, repository `MindMesh`, workflow `publish.yml`, environment `pypi`.
3. In GitHub, create the `pypi` environment and review its protection settings. Keep repository and registry ownership consistent.
4. Verify the version in `pyproject.toml` and `server.json`, then push a matching tag for a new, unpublished version. The workflow builds and tests the package, publishes with PyPI Trusted Publishing, then uses GitHub OIDC for the MCP Registry.
5. Check the workflow and the [registry](https://registry.modelcontextprotocol.io/) for the listing. Review the actual results before adding a registry badge.

For local use, the published `mindmesh-agent-memory` command runs MCP stdio with the `mcp` extra installed. It defaults to `~/.mindmesh/memory.sqlite3` and the personal profile. Override with `--db`, `--namespace` and `--agent-id`. The registry entry asks uvx to install the MCP dependency.

## Other directories and security badges

Claim the repository on [Glama](https://glama.ai/mcp) with the owning GitHub account. The root `glama.json` names the maintainer. See [Glama's ownership guide](https://glama.ai/blog/2025-07-08-what-is-glamajson).

For [OpenSSF Best Practices](https://www.bestpractices.dev/), sign in, add the repository and answer each criterion with evidence. The badge is awarded when the selected level is satisfied. [Scorecard](https://scorecard.dev/) runs on main pushes and weekly. Review the published results and fix findings before advertising a score.

GitHub 安装包通过手动运行 Publish MCP bundle 工作流发布，支持 MCPB 0.4 和 uv 的客户端可以安装。首次启动会从 PyPI 下载依赖。个人记忆默认保存在本机的 `~/.mindmesh/memory.sqlite3`。安装包未签名，请使用发布页的 SHA256SUMS 校验。单独发布 Python 包需要配置 PyPI 信任发布者。
