"""Filesystem tools: read, write, edit, list, search — sandboxed to project directory."""

from __future__ import annotations

import re
from pathlib import Path


class SandboxError(PermissionError):
    """Raised when a path escapes the project sandbox."""


def _resolve(project_dir: Path, path: str) -> Path:
    """Resolve *path* relative to *project_dir* and verify it stays inside."""
    resolved = (project_dir / path).resolve()
    try:
        resolved.relative_to(project_dir.resolve())
    except ValueError:
        raise SandboxError(
            f"Path {path!r} resolves outside the project directory."
        )
    return resolved


def read_file(path: str, *, project_dir: Path) -> str:
    """Return the UTF-8 contents of *path*."""
    target = _resolve(project_dir, path)
    return target.read_text(encoding="utf-8")


def write_file(path: str, content: str, *, project_dir: Path) -> str:
    """Create or overwrite *path* with *content*. Returns a status message."""
    target = _resolve(project_dir, path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} characters to {path}"


def edit_file(
    path: str,
    old_string: str,
    new_string: str,
    *,
    project_dir: Path,
    replace_all: bool = False,
) -> str:
    """Replace *old_string* with *new_string* in *path*.

    If *replace_all* is False (default) the replacement is performed exactly
    once and raises ValueError if *old_string* appears more than once.
    """
    target = _resolve(project_dir, path)
    original = target.read_text(encoding="utf-8")

    if old_string not in original:
        raise ValueError(f"old_string not found in {path!r}")

    if not replace_all:
        count = original.count(old_string)
        if count > 1:
            raise ValueError(
                f"old_string appears {count} times in {path!r}; "
                "use replace_all=True or provide more context to make it unique."
            )
        updated = original.replace(old_string, new_string, 1)
    else:
        updated = original.replace(old_string, new_string)

    target.write_text(updated, encoding="utf-8")
    return f"Edited {path}"


def list_directory(path: str = ".", *, project_dir: Path) -> list[dict]:
    """Return a list of entries in *path* with name, type, and size."""
    target = _resolve(project_dir, path)
    if not target.exists():
        raise FileNotFoundError(f"Directory not found: {path!r}")
    if not target.is_dir():
        raise NotADirectoryError(f"Not a directory: {path!r}")

    entries = []
    for child in sorted(target.iterdir(), key=lambda p: (p.is_file(), p.name)):
        entry: dict = {"name": child.name, "type": "file" if child.is_file() else "directory"}
        if child.is_file():
            entry["size"] = child.stat().st_size
        entries.append(entry)
    return entries


def search_files(
    pattern: str,
    path: str = ".",
    *,
    project_dir: Path,
    glob: str = "**/*",
    max_results: int = 200,
) -> list[dict]:
    """Search file contents for *pattern* (regex). Returns matches with file and line info."""
    target = _resolve(project_dir, path)
    regex = re.compile(pattern)
    results: list[dict] = []

    for file_path in sorted(target.glob(glob)):
        if not file_path.is_file():
            continue
        try:
            text = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if regex.search(line):
                rel = str(file_path.relative_to(project_dir.resolve()))
                results.append({"file": rel, "line": lineno, "content": line.rstrip()})
                if len(results) >= max_results:
                    return results
    return results
