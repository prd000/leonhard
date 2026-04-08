"""Execution orchestrator: the /run autonomous loop."""

from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console

from leonhard.adapters.openrouter import OpenRouterAdapter, OpenRouterError, ToolCall
from leonhard.agents.coding import build_coding_context
from leonhard.agents.evaluator import build_evaluator_context
from leonhard.config import Config
from leonhard.state.manager import PlanItem, StateManager
from leonhard.tools.git import git_diff as _git_diff
from leonhard.tools.git import git_commit as _git_commit
from leonhard.tools.registry import ToolRegistry

console = Console()

# Guard against infinite tool-call loops
_MAX_TOOL_ITERATIONS = 50
# Consecutive malformed tool calls before raising
_MAX_MALFORMED = 3


def run_loop(
    config: Config,
    project_dir: Path,
    *,
    state: StateManager | None = None,
    spec_path: Path | None = None,
) -> None:
    """Run the autonomous loop: find next [ ] item, spawn agents, eval, repeat.

    Parameters
    ----------
    config:
        Loaded ``Config`` object (from ``leonhard.yaml``).
    project_dir:
        Absolute path to the project root.
    state:
        Optional ``StateManager`` override (defaults to ``.state/``).
    spec_path:
        Path to the spec document.  If None, inferred from ``project.md``.
    """
    if state is None:
        state = StateManager()

    if not state.state_exists():
        console.print(
            "[red]No .state/ directory found. Run /init <spec-path> first.[/red]"
        )
        return

    # Resolve spec
    project_md = state.read_project()
    if spec_path is None:
        spec_path = _find_spec(project_md, project_dir)
    spec_md = spec_path.read_text(encoding="utf-8") if spec_path and spec_path.exists() else ""

    if not spec_md:
        console.print("[yellow]Warning: spec document not found or empty.[/yellow]")

    # Build adapters and tool registry
    api_key = config.api_key
    coding_adapter = OpenRouterAdapter(
        api_key,
        config.models.coding_agent,
        max_retries=config.execution.max_retries,
    )
    eval_adapter = OpenRouterAdapter(
        api_key,
        config.models.evaluator_agent,
        max_retries=config.execution.max_retries,
    )
    registry = ToolRegistry(project_dir.resolve())

    done, total = state.count_items()
    console.print(f"[bold]Plan: {done}/{total} items complete[/bold]")

    items_processed = 0
    while True:
        item = state.next_pending_item()
        if item is None:
            console.print("\n[green bold]Plan complete — no remaining [ ] items.[/green bold]")
            break

        done, total = state.count_items()
        console.print(f"\n[bold cyan][{done + 1}/{total}] {item.description}[/bold cyan]")

        _run_item(
            item=item,
            config=config,
            coding_adapter=coding_adapter,
            eval_adapter=eval_adapter,
            registry=registry,
            state=state,
            project_dir=project_dir,
            spec_md=spec_md,
        )

        items_processed += 1
        # Mini-checkpoint every 3 items (no log entry, no user prompt)
        if items_processed % 3 == 0:
            _mini_checkpoint(state)


# ---------------------------------------------------------------------------
# Item-level execution
# ---------------------------------------------------------------------------

def _run_item(
    *,
    item: PlanItem,
    config: Config,
    coding_adapter: OpenRouterAdapter,
    eval_adapter: OpenRouterAdapter,
    registry: ToolRegistry,
    state: StateManager,
    project_dir: Path,
    spec_md: str,
) -> None:
    """Run one plan item through the coding + evaluator cycle with retries."""
    evaluator_feedback: str | None = None
    max_retries = config.execution.max_retries

    for attempt in range(1, max_retries + 2):  # initial + max_retries retries
        if attempt == 1:
            console.print(
                f"  [dim]→ Spawning coding agent ({config.models.coding_agent})[/dim]"
            )
        else:
            retry_num = attempt - 1
            console.print(
                f"  [yellow]→ Retry {retry_num}/{max_retries}: "
                f"Spawning coding agent with evaluator feedback...[/yellow]"
            )

        # --- Spawn coding agent ---
        project_md = state.read_project()
        messages = build_coding_context(
            item,
            project_md,
            spec_md,
            project_dir,
            evaluator_feedback=evaluator_feedback,
        )

        try:
            _messages, tokens_used = _run_agent_with_tools(
                coding_adapter, messages, registry
            )
        except OpenRouterError as exc:
            console.print(f"  [red]→ Coding agent API error: {exc}[/red]")
            state.update_item_status(item.line_index, "!")
            _append_log(
                state,
                item.description,
                "FLAGGED [!]",
                f"Coding agent API error: {exc}",
            )
            return

        console.print(f"  [dim]→ Tokens used: {tokens_used:,}[/dim]")

        # --- Spawn evaluator ---
        console.print(
            f"  [dim]→ Spawning evaluator ({config.models.evaluator_agent})[/dim]"
        )
        diff = _get_diff(project_dir)
        eval_messages = build_evaluator_context(item, diff, spec_md, attempt=attempt)

        try:
            eval_response = eval_adapter.chat(eval_messages)
        except OpenRouterError as exc:
            console.print(f"  [red]→ Evaluator API error: {exc}[/red]")
            state.update_item_status(item.line_index, "!")
            _append_log(
                state,
                item.description,
                "FLAGGED [!]",
                f"Evaluator API error: {exc}",
            )
            return

        verdict_text = (eval_response.content or "").strip()
        verdict = _parse_verdict(verdict_text)

        # Print first line of evaluator response as a summary
        first_line = verdict_text.split("\n")[0]
        console.print(f"  [dim]→ Evaluator: {first_line}[/dim]")

        if verdict == "PASS":
            state.update_item_status(item.line_index, "x")
            _auto_commit(project_dir, item.description)
            console.print(
                f'  [green]→ Auto-committed: "leonhard: {item.description}"[/green]'
            )
            _append_log(state, item.description, "PASS", verdict_text)
            _update_project_after_item(state, item.description)
            console.print("  [green]→ project.md updated[/green]")
            return

        # PARTIAL or FAIL — retry if we have attempts left
        evaluator_feedback = verdict_text
        if attempt > max_retries:
            # Exhausted all retries
            console.print(
                f"  [red]→ Max retries reached. Flagging item [!][/red]"
            )
            state.update_item_status(item.line_index, "!")
            _append_log(state, item.description, "FLAGGED [!]", verdict_text)
            return


# ---------------------------------------------------------------------------
# Agent tool-use loop
# ---------------------------------------------------------------------------

def _run_agent_with_tools(
    adapter: OpenRouterAdapter,
    messages: list[dict],
    registry: ToolRegistry,
) -> tuple[list[dict], int]:
    """Drive an agent through a tool-use conversation until it stops.

    Returns the updated message list and total tokens consumed.
    Raises ``OpenRouterError`` on API failure or too many malformed calls.
    """
    total_tokens = 0
    malformed_count = 0

    for iteration in range(_MAX_TOOL_ITERATIONS):
        response = adapter.chat(messages, tools=registry.schemas())
        total_tokens += response.input_tokens + response.output_tokens

        # Build assistant message
        assistant_msg: dict = {"role": "assistant", "content": response.content}

        if not response.tool_calls:
            messages.append(assistant_msg)
            break

        # Attach tool_calls to the assistant message
        assistant_msg["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.name,
                    "arguments": json.dumps(tc.arguments),
                },
            }
            for tc in response.tool_calls
        ]
        messages.append(assistant_msg)

        # Dispatch each tool call and collect results
        for tc in response.tool_calls:
            result = _dispatch_tool(tc, registry)

            if result is None:
                malformed_count += 1
                if malformed_count >= _MAX_MALFORMED:
                    raise OpenRouterError(
                        f"Too many malformed tool calls ({malformed_count})."
                    )
                result = f"Error: could not dispatch tool '{tc.name}'"

            console.print(
                f"  [dim]  · {tc.name}({_summarize_args(tc.arguments)})[/dim]"
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": str(result),
                }
            )

    else:
        # Loop exhausted without a clean stop — flag as unrecoverable
        raise OpenRouterError(
            f"Coding agent did not stop after {_MAX_TOOL_ITERATIONS} tool iterations."
        )

    return messages, total_tokens


def _dispatch_tool(tc: ToolCall, registry: ToolRegistry) -> str | None:
    """Dispatch a tool call.

    Returns:
        str — result on success, or error description on tool failure.
        None — when the tool name is unknown (signals a malformed call to the
               caller so it can count persistent bad calls and flag [!]).
    """
    try:
        result = registry.dispatch(tc.name, tc.arguments)
        return str(result)
    except KeyError:
        # Unknown tool name: return None so the caller increments malformed_count.
        # The caller appends an error message to the conversation so the model
        # knows to fix the call (spec: "Ask the model to fix the call").
        return None
    except Exception as exc:  # noqa: BLE001
        return f"Error running {tc.name}: {exc}"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_verdict(text: str) -> str:
    """Return PASS, PARTIAL, FAIL, or FAIL (default) from evaluator text."""
    first_word = text.strip().split()[0].upper() if text.strip() else ""
    return first_word if first_word in ("PASS", "PARTIAL", "FAIL") else "FAIL"


def _get_diff(project_dir: Path) -> str:
    """Return git diff against HEAD, or empty string on error."""
    try:
        return _git_diff(ref="HEAD", project_dir=project_dir)
    except Exception:  # noqa: BLE001
        return ""


def _auto_commit(project_dir: Path, description: str) -> None:
    """Stage all changes and commit."""
    try:
        _git_commit(
            f"leonhard: {description}",
            project_dir=project_dir,
            add_all=True,
        )
    except Exception as exc:  # noqa: BLE001
        console.print(f"  [yellow]→ Auto-commit failed: {exc}[/yellow]")


def _append_log(
    state: StateManager,
    description: str,
    verdict: str,
    notes: str,
) -> None:
    """Append a structured entry to log.md."""
    state.append_log(
        f"**Item:** {description}\n\n"
        f"**Verdict:** {verdict}\n\n"
        f"**Evaluator notes:**\n{notes}"
    )


def _update_project_after_item(state: StateManager, completed_description: str) -> None:
    """Rewrite project.md to reflect the just-completed item.

    Updates:
    - ``**Progress:**`` line with current done/total count.
    - ``## What's Next`` section body with the next pending item (or "Plan complete.").
    - ``## Active Work`` section body to "None." once item is done.
    """
    project_md = state.read_project()
    done, total = state.count_items()
    items = state.parse_plan_items()
    pending = [it for it in items if it.status == " "]
    next_desc = pending[0].description if pending else "Plan complete."

    lines = project_md.splitlines()
    updated: list[str] = []
    in_whats_next = False
    in_active_work = False
    whats_next_replaced = False
    active_work_replaced = False

    for line in lines:
        # Update progress line
        if line.startswith("**Progress:**"):
            line = f"**Progress:** {done}/{total} items complete"
            updated.append(line)
            continue

        # Track section boundaries
        if line.startswith("## "):
            in_whats_next = line.strip() == "## What's Next"
            in_active_work = line.strip() == "## Active Work"
            updated.append(line)
            continue

        if in_whats_next and not whats_next_replaced:
            stripped = line.strip()
            if stripped:
                # Replace first non-blank body line with the next item description
                updated.append(next_desc)
                whats_next_replaced = True
                continue

        if in_active_work and not active_work_replaced:
            stripped = line.strip()
            if stripped:
                updated.append("None.")
                active_work_replaced = True
                continue

        updated.append(line)

    state.write_project("\n".join(updated))


def _mini_checkpoint(state: StateManager) -> None:
    """Update the progress line in project.md (no log entry, no prompt)."""
    _update_project_after_item(state, "")


def _find_spec(project_md: str, project_dir: Path) -> Path | None:
    """Extract the spec path from project.md '## Spec Reference' section."""
    lines = project_md.splitlines()
    in_section = False
    for line in lines:
        if line.strip().lower() == "## spec reference":
            in_section = True
            continue
        if in_section:
            stripped = line.strip()
            if stripped.startswith("## "):
                break
            if stripped:
                candidate = project_dir / stripped
                return candidate
    # Fallback
    default = project_dir / "spec.md"
    return default if default.exists() else None


def _summarize_args(args: dict) -> str:
    """One-line summary of tool arguments for console display."""
    if not args:
        return ""
    parts = []
    for k, v in list(args.items())[:3]:
        v_str = str(v)
        if len(v_str) > 40:
            v_str = v_str[:37] + "..."
        parts.append(f"{k}={v_str!r}")
    if len(args) > 3:
        parts.append("...")
    return ", ".join(parts)
