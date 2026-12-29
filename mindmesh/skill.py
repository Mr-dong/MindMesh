"""Install the bundled Agent Skill into a selected host's skill directory."""

import os
import tempfile
from importlib.resources import files
from pathlib import Path


SKILL_NAME = "mindmesh-memory"
AGENTS = ("codex", "claude-code", "cursor", "gemini-cli", "openclaw", "hermes")
ROOTS = {
    "codex": (".agents/skills", ".agents/skills"),
    "claude-code": (".claude/skills", ".claude/skills"),
    "cursor": (".cursor/skills", ".cursor/skills"),
    "gemini-cli": (".gemini/skills", ".gemini/skills"),
    "openclaw": (".agents/skills", ".agents/skills"),
    "hermes": (".hermes/skills", None),
}


def skill_text():
    return files("mindmesh").joinpath("skills", SKILL_NAME, "SKILL.md").read_text(encoding="utf-8")


def skill_path(*, agent=None, scope="user", project_root=None, directory=None):
    """Return the destination file without creating or changing anything."""
    if directory is not None:
        if agent is not None or project_root is not None or scope != "user":
            raise ValueError("use --directory alone for a custom skill root")
        root = Path(directory).expanduser().resolve()
    elif agent in ROOTS:
        if scope == "user":
            if project_root is not None:
                raise ValueError("--project-root requires --scope project")
            root = Path.home() / ROOTS[agent][0]
        elif scope == "project":
            relative = ROOTS[agent][1]
            if relative is None:
                raise ValueError("Hermes has no default project skill root; use --directory")
            project = Path(project_root or Path.cwd()).expanduser().resolve()
            if not project.is_dir():
                raise ValueError("project root must be an existing directory")
            root = project / relative
        else:
            raise ValueError("scope must be user or project")
    else:
        raise ValueError("select a supported agent or a custom skill directory")
    return root / SKILL_NAME / "SKILL.md"


def skill_status(path):
    """Inspect the skill without modifying the host configuration."""
    if path.parent.is_symlink() or path.is_symlink():
        return "symlink"
    if path.is_file():
        return "installed" if path.read_text(encoding="utf-8") == skill_text() else "different"
    if path.exists() or (path.parent.exists() and any(path.parent.iterdir())):
        return "occupied"
    return "missing"


def install_skill(path, *, replace=False, dry_run=False):
    """Install one file. Never replace a different skill without explicit opt-in."""
    status = skill_status(path)
    if status == "installed":
        return "unchanged"
    if status in ("symlink", "occupied"):
        raise ValueError("destination is a symlink or contains other files; inspect it first")
    if status == "different" and not replace:
        raise ValueError("a different SKILL.md exists; inspect it and use --replace to update")
    if dry_run:
        return "would_replace" if status == "different" else "would_install"
    path.parent.mkdir(parents=True, exist_ok=True)
    if status == "missing":
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(skill_text())
        return "installed"
    # Replace only SKILL.md, leaving any other files in the skill directory intact.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                     dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(skill_text())
            stream.flush()
            os.chmod(temporary, path.stat().st_mode & 0o777)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return "replaced"
