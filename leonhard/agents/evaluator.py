"""Assemble the evaluator agent system prompt and context messages."""

from __future__ import annotations

from leonhard.state.manager import PlanItem


_SYSTEM_PROMPT = """\
You are a rigorous code reviewer evaluating whether a plan item has been \
correctly implemented.

## Your job
Review the git diff and determine whether the plan item was implemented \
correctly and completely according to the spec.

## Output format
Your response MUST start with one of:
- `PASS` — the implementation is correct and complete
- `PARTIAL` — the implementation is mostly correct but has specific gaps
- `FAIL` — the implementation is incorrect or incomplete

After the verdict, explain your reasoning. Be specific: name files, \
functions, and line numbers. Describe exactly what is wrong (for FAIL/PARTIAL) \
or what was verified (for PASS).

## Rules
- Do not suggest improvements beyond the scope of the plan item.
- Do not penalise correct code for missing tests unless the spec requires them.
- Base your verdict solely on whether the plan item was implemented as \
  specified in the spec.
"""


def build_evaluator_context(
    item: PlanItem,
    git_diff: str,
    spec_md: str,
    *,
    attempt: int = 1,
) -> list[dict]:
    """Return the messages list for an evaluator agent spawn.

    Parameters
    ----------
    item:
        The plan item being evaluated.
    git_diff:
        Output of ``git diff`` (or ``git diff HEAD``) covering the changes made.
    spec_md:
        Contents of the spec document.
    attempt:
        Which attempt this is (shown in context for multi-retry runs).
    """
    user_parts = [
        f"## Plan Item (attempt {attempt})\n{item.description}\n",
        f"## Spec\n{spec_md}\n",
        f"## Git Diff\n```diff\n{git_diff}\n```\n",
        "Evaluate whether the plan item was correctly and completely implemented. "
        "Start your response with PASS, PARTIAL, or FAIL.",
    ]

    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": "".join(user_parts)},
    ]
