"""Assemble the coding agent system prompt and context messages."""

from __future__ import annotations

from pathlib import Path

from leonhard.mapper.repo_map import build_repo_map
from leonhard.state.manager import PlanItem


_SYSTEM_PROMPT = """\
You are an expert software engineer implementing a single plan item from a project plan.

## Your job
Implement exactly the plan item described in the user message. Read the project \
context carefully before writing any code. Follow all constraints in the "Do Not" \
section of project.md.

## Rules
- Make only the changes required by the plan item. Do not refactor or improve \
  unrelated code.
- After completing the implementation, stop and let the evaluator review your work.
- Use your tools to read files before editing them.
- If you are uncertain about a requirement, re-read the spec before guessing.
"""


def build_coding_context(
    item: PlanItem,
    project_md: str,
    spec_md: str,
    project_dir: Path,
    *,
    evaluator_feedback: str | None = None,
) -> list[dict]:
    """Return the messages list for a coding agent spawn.

    Parameters
    ----------
    item:
        The plan item to implement.
    project_md:
        Contents of ``.state/project.md``.
    spec_md:
        Contents of the spec document.
    project_dir:
        Absolute path to the project root (used for repo map).
    evaluator_feedback:
        If this is a retry, the evaluator's feedback from the prior attempt.
    """
    repo_map = build_repo_map(project_dir)

    # Extract "Do Not" section from project.md
    do_not = _extract_do_not(project_md)

    user_parts = [
        f"## Plan Item\n{item.description}\n",
        f"## Project State (project.md)\n{project_md}\n",
        f"## Spec\n{spec_md}\n",
        f"## Repo Map\n{repo_map}\n",
    ]

    if do_not:
        user_parts.append(f"## Do Not\n{do_not}\n")

    if evaluator_feedback:
        user_parts.append(
            f"## Evaluator Feedback (fix this before proceeding)\n{evaluator_feedback}\n"
        )

    user_parts.append(
        "Implement the plan item above. When you are done, output a short summary "
        "of what you changed."
    )

    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": "".join(user_parts)},
    ]


def _extract_do_not(project_md: str) -> str:
    """Return the text under the '## Do Not' heading, or empty string."""
    lines = project_md.splitlines()
    in_section = False
    section_lines: list[str] = []

    for line in lines:
        if line.strip().lower() == "## do not":
            in_section = True
            continue
        if in_section:
            if line.startswith("## "):
                break
            section_lines.append(line)

    return "\n".join(section_lines).strip()
