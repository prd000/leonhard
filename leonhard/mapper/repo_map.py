"""Build a project map: file tree, entry points, and detected dependencies."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

# Directories to always skip when building the file tree
_SKIP_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", ".env",
    "node_modules", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "dist", "build",
}

# Max lines per file when extracting entry-point hints
_ENTRY_SCAN_LINES = 50


def build_repo_map(project_dir: Path) -> str:
    """Return a Markdown-formatted repo map for *project_dir*.

    Sections:
    1. File tree (git-tracked files first, then untracked, skipping ignored)
    2. Detected entry points (main-block guards and ``[project.scripts]`` in pyproject.toml)
    3. Detected dependencies (``pyproject.toml`` / ``requirements*.txt``)
    """
    tree = _build_file_tree(project_dir)
    entry_points = _detect_entry_points(project_dir)
    deps = _detect_dependencies(project_dir)

    parts = ["# Repo Map\n", "## File Tree\n", "```\n", tree, "```\n"]

    if entry_points:
        parts.append("\n## Entry Points\n")
        for ep in entry_points:
            parts.append(f"- {ep}\n")

    if deps:
        parts.append("\n## Dependencies\n")
        for dep in deps:
            parts.append(f"- {dep}\n")

    return "".join(parts)


# ---------------------------------------------------------------------------
# File tree
# ---------------------------------------------------------------------------

def _build_file_tree(project_dir: Path) -> str:
    """Return an indented file tree string."""
    lines: list[str] = []
    _walk(project_dir, project_dir, lines, prefix="")
    return "\n".join(lines) + "\n" if lines else "(empty)\n"


def _walk(root: Path, current: Path, lines: list[str], prefix: str) -> None:
    try:
        children = sorted(current.iterdir(), key=lambda p: (p.is_file(), p.name))
    except PermissionError:
        return

    visible = [c for c in children if not _should_skip(c)]

    for i, child in enumerate(visible):
        is_last = i == len(visible) - 1
        connector = "└── " if is_last else "├── "
        lines.append(f"{prefix}{connector}{child.name}")
        if child.is_dir():
            extension = "    " if is_last else "│   "
            _walk(root, child, lines, prefix + extension)


def _should_skip(path: Path) -> bool:
    name = path.name
    if name.startswith(".") and name not in {".state", ".env"}:
        return True
    if name in _SKIP_DIRS:
        return True
    # egg-info directories
    if name.endswith(".egg-info"):
        return True
    return False


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def _detect_entry_points(project_dir: Path) -> list[str]:
    """Return a list of human-readable entry point descriptions."""
    entry_points: list[str] = []

    # pyproject.toml [project.scripts]
    pyproject = project_dir / "pyproject.toml"
    if pyproject.exists():
        try:
            text = pyproject.read_text(encoding="utf-8")
            in_scripts = False
            for line in text.splitlines():
                if re.match(r"^\[project\.scripts\]", line):
                    in_scripts = True
                    continue
                if in_scripts:
                    if line.startswith("["):
                        break
                    m = re.match(r'^\s*(\S+)\s*=\s*"([^"]+)"', line)
                    if m:
                        entry_points.append(f"CLI: `{m.group(1)}` → `{m.group(2)}`")
        except OSError:
            pass

    # Python files with if __name__ == "__main__"
    for py_file in sorted(project_dir.rglob("*.py")):
        if _should_skip_path(py_file, project_dir):
            continue
        try:
            lines = py_file.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines[:_ENTRY_SCAN_LINES]:
            if re.search(r'if\s+__name__\s*==\s*["\']__main__["\']', line):
                rel = py_file.relative_to(project_dir)
                entry_points.append(f"Module: `{rel}`")
                break

    return entry_points


def _should_skip_path(path: Path, project_dir: Path) -> bool:
    """Return True if any component of path (relative to project_dir) should be skipped."""
    try:
        rel = path.relative_to(project_dir)
    except ValueError:
        return True
    for part in rel.parts:
        if _should_skip(Path(part)):
            return True
    return False


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------

def _detect_dependencies(project_dir: Path) -> list[str]:
    """Return a list of dependency strings from pyproject.toml / requirements*.txt."""
    deps: list[str] = []

    # pyproject.toml [project.dependencies]
    pyproject = project_dir / "pyproject.toml"
    if pyproject.exists():
        try:
            text = pyproject.read_text(encoding="utf-8")
            in_deps = False
            for line in text.splitlines():
                if re.match(r"^\[project\]", line):
                    in_deps = False
                if re.match(r"^dependencies\s*=", line):
                    in_deps = True
                    continue
                if in_deps:
                    stripped = line.strip().strip('",').strip()
                    if (
                        stripped
                        and not stripped.startswith("[")
                        and not stripped.startswith("]")
                        and not stripped.startswith("#")
                    ):
                        deps.append(stripped)
                    if stripped.startswith("[") or stripped == "]":
                        in_deps = False
        except OSError:
            pass

    # requirements*.txt
    for req_file in sorted(project_dir.glob("requirements*.txt")):
        try:
            for line in req_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    deps.append(line)
        except OSError:
            pass

    return deps
