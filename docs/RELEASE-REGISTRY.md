# Publishing to the MCP Registry

MindMesh publishes a PyPI package and then its metadata to the official MCP Registry. The `server.json` name and the README ownership marker must match. Registry publication proves namespace control and package association. It does not certify security.

## First release

1. Create or sign in to a [PyPI](https://pypi.org/) account. Check that `mindmesh-agent-memory` is available.
2. Add a [pending trusted publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) for project `mindmesh-agent-memory`, owner `Mr-dong`, repository `MindMesh`, workflow `publish.yml`, environment `pypi`.
3. In GitHub, create the `pypi` environment and review its protection settings. Keep repository and registry ownership consistent.
4. Verify the version in `pyproject.toml` and `server.json`, then push a matching tag such as `v0.8.1`. The workflow builds and tests the package, publishes with PyPI Trusted Publishing, then uses GitHub OIDC for the MCP Registry.
5. Check the workflow and the [registry](https://registry.modelcontextprotocol.io/) for the listing. Review the actual results before adding a registry badge.

For local use, the published `mindmesh-agent-memory` command runs MCP stdio with the `mcp` extra installed. It defaults to `~/.mindmesh/memory.sqlite3` and the personal profile. Override with `--db`, `--namespace` and `--agent-id`. The registry entry asks uvx to install the MCP dependency.

## Other directories and security badges

Claim the repository on [Glama](https://glama.ai/mcp) with the owning GitHub account. The root `glama.json` names the maintainer. See [Glama's ownership guide](https://glama.ai/blog/2025-07-08-what-is-glamajson).

For [OpenSSF Best Practices](https://www.bestpractices.dev/), sign in, add the repository and answer each criterion with evidence. The badge is awarded when the selected level is satisfied. [Scorecard](https://scorecard.dev/) runs on main pushes and weekly. Review the published results and fix findings before advertising a score.

首次发布需要项目所有者在 PyPI 配置信任发布者，并在 GitHub 创建 `pypi` 环境。完成后推送对应版本标签。OpenSSF 自评和 Glama 认领需要各自账号登录。详细步骤见上方官方链接。
