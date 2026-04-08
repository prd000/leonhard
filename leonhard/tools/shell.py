"""Shell tool: execute bash commands sandboxed to the project directory."""

from __future__ import annotations

import subprocess
from pathlib import Path


def bash(
    command: str,
    *,
    project_dir: Path,
    timeout: int = 120,
) -> dict:
    """Execute *command* in a shell with cwd set to *project_dir*.

    Returns a dict with keys:
        stdout  — captured standard output (str)
        stderr  — captured standard error (str)
        returncode — process exit code (int)
    """
    result = subprocess.run(
        command,
        shell=True,
        cwd=str(project_dir),
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",
    )
    return {
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode,
    }
