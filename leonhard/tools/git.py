"""Git tools: git_commit, git_status, git_diff."""

from __future__ import annotations

import subprocess
from pathlib import Path


def _run_git(args: list[str], *, project_dir: Path) -> dict:
    """Run a git sub-command and return stdout/stderr/returncode."""
    result = subprocess.run(
        ["git", *args],
        cwd=str(project_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return {
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode,
    }


def git_status(*, project_dir: Path) -> dict:
    """Return the output of `git status --short`."""
    return _run_git(["status", "--short"], project_dir=project_dir)


def git_diff(ref: str = "", *, project_dir: Path) -> dict:
    """Return the output of `git diff [ref]`.

    Pass *ref* to diff against a specific commit or ref (e.g. ``"HEAD"``).
    Defaults to the working-tree diff (unstaged changes).
    """
    args = ["diff"]
    if ref:
        args.append(ref)
    return _run_git(args, project_dir=project_dir)


def git_commit(message: str, *, project_dir: Path, add_all: bool = False) -> dict:
    """Stage and commit changes.

    If *add_all* is True, runs ``git add -A`` before committing.
    Returns a dict with stdout/stderr/returncode from the commit command.
    """
    if add_all:
        add_result = _run_git(["add", "-A"], project_dir=project_dir)
        if add_result["returncode"] != 0:
            return add_result

    return _run_git(["commit", "-m", message], project_dir=project_dir)
